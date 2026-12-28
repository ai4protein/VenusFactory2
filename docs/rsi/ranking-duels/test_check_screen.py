"""Synthetic boundary tests of the raw ranking-duel gates."""

import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


_spec = spec_from_file_location("_raw_screen", Path(__file__).with_name("check_screen.py"))
_screen = module_from_spec(_spec)
_spec.loader.exec_module(_screen)


def _row(n, full=False):
    row = dict(paid=n, app=n, choice="H", probe=False, result=None, applied=[0, 1])
    if full:
        row["local"] = {k: dict(app=0, choice="H", applied=[0, 2])
                        for k in ("generate", "approve", "zero")}
    return row


def _stream(i, n):
    training = []
    for choice, result in zip("HHAARR", (1, -1, -1, 1, -1, 1)):
        training.append(dict(_row(1), choice=choice, probe=True, result=result if i < 4 else 0))
    direct = [f"direct{i}" for i in range(7)]
    common = ["full", "cold", "approve", "generate", "unconditional", "no_return"] + direct
    live = {a: [_row(int(a == "full")) for _ in range(n)] for a in common + ["always", "never"]}
    challenge = {}
    for g in range(5):
        arms = common + ["constant", "supervised"]
        if g == 4:
            arms.extend(["drop_errors", "drop_correct", "rotate"])
            arms.extend(f"shift{k}" for k in range(1, 8))
            arms.extend(f"del{k}" for k in range(32))
        challenge[str(g)] = {
            a: [_row(int(a == "full" and g >= 3), a == "full") for _ in range(n)]
            for a in arms
        }
    return dict(training=training, live=live, challenge=challenge)


def _fixture(first=16):
    return [_stream(i, 12 if i else first) for i in range(8)]


class ScreenTests(unittest.TestCase):
    def flags(self, streams, **changes):
        expected = dict(coverage=True, challenge=True, late=True, continuation=True)
        self.assertEqual(_screen.tally(streams), dict(expected, **changes))

    def test_probes_and_final_decision(self):
        streams = _fixture()
        self.flags(streams)  # Success at the last decision counts.
        first = streams[0]["training"]
        first[-1], first[-2] = first[-2], first[-1]
        self.flags(streams, coverage=False)  # A final mistake cannot teach.
        first.append(_row(0))  # Even a nonprobe is a later decision.
        self.flags(streams)
        first[0]["result"] = 0
        streams[1]["training"] *= 10
        self.flags(streams, coverage=False)  # Extra observations in one stream cannot help.

    def test_matched_coverage_and_effect(self):
        streams = _fixture()
        terminals = [x["challenge"]["4"]["full"][1::2] for x in streams]
        for rows in terminals:
            for row in rows:
                row["local"]["generate"]["applied"] = [0, 1]
                row["local"]["generate"]["app"] = 1
        for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
            terminals[i][j]["local"]["generate"].update(applied=[0, 2], app=0)
        self.flags(streams, coverage=False)
        terminals[1][1]["local"]["generate"].update(applied=[0, 1], app=1)
        terminals[2][0]["local"]["generate"].update(applied=[0, 2], app=0)
        self.flags(streams)
        for rows in terminals:
            for row in rows:
                row["local"]["approve"]["app"] = 1
        self.flags(streams, challenge=False)

    def test_threshold_and_leave_one_out(self):
        # 100 paid and 50 terminal pairs. Two and one hits exactly meet
        # the margins. Concentrating both in one stream fails omission.
        for n in (16, 17):
            streams = _fixture(n)
            for stream in streams:
                rows = stream["challenge"]["4"]["full"]
                for j, row in enumerate(rows):
                    x = int(stream is streams[0] and j < 2)
                    row.update(paid=x, app=x)
            self.flags(streams, challenge=(n == 16), late=False)

    def test_terminal_skips_odd_tail_and_restarts(self):
        streams = _fixture(17)
        # A whole-task terminal tie against a direct arm survives winning
        # on every first pool and the last unpaired pool.
        for stream in streams:
            for row in stream["challenge"]["4"]["direct3"][1::2]:
                row.update(app=1, paid=1)
        self.flags(streams, challenge=False)
        streams[0]["challenge"]["4"]["direct3"][1].update(app=0, paid=0)
        self.flags(streams)

    def test_shifts_averaged_and_optional_controls_excluded(self):
        streams = _fixture()
        for stream in streams:
            arms = stream["challenge"]["4"]
            for arm in ("shift1", "shift2", "shift3", "shift4", "shift5", "shift6",
                        "constant", "del0", "del31", "drop_correct"):
                for row in arms[arm]:
                    row.update(app=1, paid=1)
            for row in arms["full"]:
                row["local"]["zero"].update(applied=[0, 1], app=1)
        self.flags(streams)
        for stream in streams:
            for row in stream["challenge"]["4"]["shift7"]:
                row.update(app=1, paid=1)
        self.flags(streams, challenge=False)

    def test_strict_late_and_paid_continuation(self):
        streams = _fixture()
        for stream in streams:
            for g in ("1", "2"):
                for row in stream["challenge"][g]["full"][1::2]:
                    row.update(app=1, paid=1)
        self.flags(streams, late=False)
        for stream in streams:
            for row in stream["live"]["cold"]:
                row.update(app=2, paid=1)
        self.flags(streams, late=False, continuation=False)

    def test_fixed_winner_uses_pooled_hits(self):
        streams = _fixture()
        for i, stream in enumerate(streams):
            for row in stream["live"][f"direct{i % 7}"]:
                row.update(app=2, paid=2)
        self.flags(streams)
        for stream in streams:
            for row in stream["live"]["direct6"]:
                row.update(app=1, paid=1)
        self.flags(streams, continuation=False)


if __name__ == "__main__":
    unittest.main()
