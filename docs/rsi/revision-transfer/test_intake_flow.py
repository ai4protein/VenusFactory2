"""End-to-end checks with invented metadata, a virtual clock and no network."""
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import alias_bridge
import baselines
import calendar_roles
import collection_audit
import intake_readback
import receipts
import screen
import source as s
from test_baselines import artificial


def examples():
    roster, records = artificial()
    spans = list(s.periods())
    feeds = {span: [] for span in spans}
    for number, (key, versions) in enumerate(records.items()):
        field, _, length, size, topic = roster["metadata"][key]
        title = " ".join([str(number), "protein" if topic else "paper"]+["x"]*(length-2))
        for edition, (subject, day, _) in versions.items():
            assert field == subject
            stamp = day.isoformat()
            period, = [span for span in spans if span[0] == field and span[1] <= stamp <= span[2]]
            feeds[period].append(dict(doi="10.1101/invented-"+str(number), published="NA", title=title,
                                      category=field.replace("_", " "), version=edition, server="bioRxiv",
                                      date=stamp, abstract="protein"+" x"*(size-1)))
    assert all(feeds.values())
    first = feeds[spans[0]]
    earlier = dict(first[0], doi="10.1101/old", title="Earlier invented protein paper")
    doubled = dict(first[0], doi="10.1101/new", title="Repeated invented protein paper")
    first[0:0] = [doubled, earlier, doubled.copy()]
    inventories = {name: set() for name in s.read(s.AREA/"history.json")["all_sources"]}
    inventories["window"] = set(s.titles(earlier["title"]))
    return feeds, inventories


def collect(folder):
    feeds, inventories = examples()
    directory = folder/"pages"
    directory.mkdir()
    tick = count()
    attempts = Counter()

    def clock():
        return (datetime(2000, 1, 1, tzinfo=timezone.utc)+timedelta(seconds=next(tick))).isoformat()

    def page(base, span, cursor, total, tag):
        def fake(endpoint):
            assert endpoint == s.url(span, cursor)
            attempts[tag] += 1
            if tag == "part-00-0000" and attempts[tag] == 1:
                raise TimeoutError("simulated interruption")
            group = feeds[span]
            rows = group[cursor:cursor+40]
            info = dict(category=span[0].replace("_", " "), status="ok", cursor=cursor,
                        total=len(group), count=len(rows))
            return s.encoded(dict(collection=rows, messages=[info]))

        return receipts.obtain(base, span, cursor, total, tag, fake, lambda _: None)

    with mock.patch.object(receipts, "now", clock), redirect_stdout(StringIO()):
        manifest = receipts.collect(directory, screen.SAMPLING, True, page)
    receipts.put(directory/"complete.json", manifest)
    catalog = collection_audit.audit(directory)
    digest = receipts.put(folder/"collection.json", catalog)
    catalog = s.read(folder/"collection.json", digest)
    papers, keys, repeated = screen.frame(directory)
    assert len(papers) == len(keys) and sum(repeated.values()) == 1
    raw = alias_bridge.project(keys, inventories)
    previous, hits = alias_bridge.recover(keys, raw, alias_bridge.digest(raw))
    assert hits == 1
    sample = screen.complete(folder, previous, save=True)
    assert sample == screen.complete(folder, previous, save=False)
    selection = s.sha(s.encoded(sample))
    part = calendar_roles.prepare(folder, selection, True)
    assert calendar_roles.prepare(folder, selection, False) == part
    return catalog, sample, part


class CompleteIntake(TestCase):
    def test_from_simulated_api_to_separate_development_partition(self):
        with TemporaryDirectory() as name:
            path = Path(name).resolve()
            catalog, sample, key = collect(path)
            summary = intake_readback.verify_pages(catalog)
            self.assertEqual(summary["attempts"], summary["pages"]+1)
            self.assertEqual(catalog["timing"]["statuses"]["network"], 1)
            links, allocation = sample["linkage"], sample["allocation"]
            intake_readback.verify_linkage(links, allocation)
            intake_readback.verify_totals(allocation)
            self.assertEqual(links["extra_rows"]+links["unique_pairs"], catalog["versions"])
            self.assertEqual((links["excluded_for_repeat"], links["linked"], links["retained"]), (1, 1, 2400))
            self.assertTrue(allocation["sufficient"])
            self.assertEqual([x["targets"] for x in allocation["evaluation"].values()], [300, 300])
            read = s.read

            def restricted(file, *args):
                if file.parent == path:
                    self.assertIn(file.name, ("partitions.json", "eligibility.json", "teaching.local"))
                return read(file, *args)

            with mock.patch.object(s, "read", restricted):
                admissions, _ = baselines.develop(path, key)
            self.assertEqual(admissions["partition"], key)
            self.assertEqual(len(admissions["events"]), 6)
            self.assertEqual(admissions["failures"], [])
            self.assertTrue(admissions["admitted"])
