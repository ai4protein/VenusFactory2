"""Record the provenance of a reconciled token total without saving raw events."""
from contextlib import contextmanager
import json
from types import SimpleNamespace


def check(usage,source):
    left,right,total = (usage[k] for k in ("input_tokens","output_tokens","total_tokens"))
    if source not in ("reported","summed","unknown"):
        raise ValueError("Unrecognized provenance")
    if (total is None)!=(source=="unknown"):
        raise ValueError("Total unavailable")
    if source=="summed" and None in (left,right):
        raise ValueError("Missing component")
    if None not in (left,right) and left+right!=total:
        raise ValueError("Disagreement")


def turn_class(meter):
    class Observed(meter.MeteredTurn):
        explicit_total = False

        def observe(self,line,elapsed):
            super().observe(line,elapsed)
            try:
                event = json.loads(line,object_pairs_hook=meter.delivery._unique)
            except (ValueError,RecursionError):
                return
            if type(event) is dict:
                for d in (event,event.get("turn"),event.get("response")):
                    if type(d) is dict and type(d.get("usage")) is dict:
                        u = d["usage"]
                        if type(u.get("total_tokens")) is int:
                            try:
                                meter.delivery._counts(u)
                            except ValueError:
                                continue
                            self.explicit_total = True

        def finalize(self,row,fields,*,timeout=False):
            super().finalize(row,fields,timeout=timeout)
            row["explicit_total"] = self.explicit_total
    return Observed


@contextmanager
def annotate(adapter,meter):
    """Scope to the single-use dispatch process. Each future owns its local flag."""
    original = adapter.deliver
    before = meter.delivery._Turn
    def deliver(runtime,job,receipts):
        flags = []
        def verify(row):
            runtime.verify(row)
            flags.append(bool(row.get("explicit_total")))
        rec = original(SimpleNamespace(verify=verify,delivery=runtime.delivery),job,receipts)
        direct, = flags
        source = "unknown" if rec["usage"]["total_tokens"] is None else ("reported" if direct else "summed")
        check(rec["usage"],source)
        rec["total_source"] = source
        return rec
    try:
        meter.delivery._Turn = turn_class(meter)
        adapter.deliver = deliver
        yield
    finally:
        meter.delivery._Turn = before
        adapter.deliver = original
