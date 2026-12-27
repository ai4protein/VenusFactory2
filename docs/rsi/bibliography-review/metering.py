"""Isolate desktop event accounting without modifying earlier experiments."""
from importlib.util import spec_from_file_location, module_from_spec
import json

from tally import ROOT, need

_source = ROOT.parent/"version-links"/"delivery.py"
_spec = spec_from_file_location("bibliographic_desktop",_source)
delivery = module_from_spec(_spec)
_spec.loader.exec_module(delivery)


def reconcile(samples):
    """One turn can report the same counters under more than one event."""
    merged = {}
    for key in delivery.COUNTERS:
        known = {s[key] for s in samples if s[key] is not None}
        need(len(known)<=1,"inconsistent event accounting")
        merged[key] = next(iter(known),None)
    counters = delivery._counts(merged)
    total = counters["total_tokens"]
    left = counters["input_tokens"]
    right = counters["output_tokens"]
    if left is None:
        left = counters["cached_input_tokens"] or 0
    if right is None:
        right = counters["reasoning_output_tokens"] or 0
    need(total is None or left+right<=total,"inconsistent token subsets")
    return counters


class MeteredTurn(delivery._Turn):
    def __init__(self):
        super().__init__()
        self.samples = []
        self.effort_seen = False

    def observe(self,line,elapsed):
        super().observe(line,elapsed)
        try:
            event = json.loads(line,object_pairs_hook=delivery._unique)
        except (ValueError,RecursionError):
            return
        if type(event) is not dict:
            return
        for data in (event,event.get("turn"),event.get("response")):
            if type(data) is not dict:
                continue
            nested = data.get("reasoning")
            for value in (data.get("reasoning_effort"),data.get("model_reasoning_effort"),
                          nested.get("effort") if type(nested) is dict else None):
                if value is not None:
                    if value==delivery.EFFORT:
                        self.effort_seen = True
                    else:
                        self.fail("effort_mismatch")
            if data.get("usage") is not None:
                try:
                    self.samples.append(delivery._counts(data["usage"]))
                except ValueError:
                    self.fail("invalid_usage")

    def finalize(self,row,fields,*,timeout=False):
        row.update(usage_events=self.samples,observed_effort=delivery.EFFORT if self.effort_seen else None)
        try:
            self.counters = reconcile(self.samples)
        except ValueError:
            self.counters = dict.fromkeys(delivery.COUNTERS)
            self.fail("invalid_usage")
        super().finalize(row,fields,timeout=timeout)


# Private module instance for this experiment only. Earlier ledgers stay untouched.
delivery._Turn = MeteredTurn


def verify(row):
    samples = row.get("usage_events",[])
    need(type(samples) is list and row.get("observed_effort") in (delivery.EFFORT,None),"telemetry")
    for s in samples:
        need(type(s) is dict and set(s)==set(delivery.COUNTERS) and delivery._counts(s)==s,
             "usage fields")
    try:
        totals = reconcile(samples)
    except ValueError:
        need("invalid_usage" in row["problems"],"conflict without failure")
        totals = dict.fromkeys(delivery.COUNTERS)
    need(all(row[k]==v for k,v in totals.items()),"usage changed")
