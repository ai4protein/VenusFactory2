from copy import deepcopy
import json
from unittest import TestCase

import access_schema as schema
import access_packets as gen
import practice_access as sim
from availability import sha, pack


class Packets(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = sim.examples()
        cls.priors = [dict(case=k, rule=value if value["rank"] != "invalid" else None)
                      for k, value in sim.fake_replies(1).items()]
        cls.second = sim.fixture(2, cls.priors, "a"*64, cls.sample)

    def test_names(self):
        keys = []
        for g in schema.ROUNDS:
            grouped = schema.groups(g)
            self.assertEqual(grouped, gen.writer.schedule(g))
            keys.extend(k for group in grouped for k in group)
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(keys), 156)
        with self.assertRaises(ValueError):
            schema.histories(self.priors[1:], 2)

    def test_replay(self):
        batch = sim.d.Round(2, *self.second)
        self.assertEqual(len(batch.jobs), 12)
        for trio in batch.jobs:
            obj = {job.key.split("-")[2]: json.loads(text[len(self.second[2]):]) for job, text in trio}
            self.assertEqual(len({pack(z["proposals"]) for z in obj.values()}), 1)
            self.assertEqual(len({pack(z["fit"]) for z in obj.values()}), 1)
            self.assertIsNone(obj["withheld"]["report"])
            self.assertEqual(obj["paired"]["report"]["positives"], obj["displaced"]["report"]["positives"])

    def test_fresh_waves(self):
        panels = deepcopy(self.sample)
        panels["wave2"] = panels["wave3"] = panels["wave4"] = ()
        values, details = gen.generate(2, "1"*64, "a"*64, self.priors, panels, self.second[2], self.second[3])
        self.assertEqual(details, self.second[0])
        self.assertEqual(values, self.second[1])

    def test_message_limits(self):
        plan, packet, intro, sizes, earlier = self.second
        key = next(k for k in packet if "-paired-" in k)
        source = json.loads(packet[key][len(intro):])
        prior = schema.histories(earlier, 2)[key]
        for item in range(7):
            body, details = deepcopy(source), deepcopy(plan["details"][key])
            if item == 0:
                body["report"]["name"] = "unlisted"
            elif item == 1:
                body["report"]["rank"][0] = 1001
            elif item == 2:
                body["report"]["losses"][0] = True
            elif item == 3:
                body["proposals"][0] = {"probe": "0"}
            elif item == 4:
                body["fit"]["counts"][2] += 1
            elif item == 5:
                details["locations"][1][0] = details["locations"][0][0]
            else:
                body["report"]["examples"][0][4][0] = "text"
            details["report"] = sha(pack(body["report"]))
            text = intro+"\n"+pack(body).decode("ascii")
            with self.subTest(item=item), self.assertRaises(ValueError):
                schema.validate(text, intro, details, 2, "paired", sizes, prior)
        with self.assertRaises(ValueError):
            schema.validate(packet[key], intro, plan["details"][key], 2, "withheld", sizes, prior)
