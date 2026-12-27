from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import reset_census as c
from reset_census import p, source


class Census(TestCase):
    def test_capacity(self):
        groups = {i:24 for i in range(564)}
        groups.update({-i:20 for i in range(1,126)})
        self.assertEqual(c.capacity(groups,{0,-1}),dict(journals=689,capable=564,
                         blocks=564,eligible=True,train=2500,fresh_capable=563))
        groups[-2] -= 1
        self.assertFalse(c.capacity(groups,set())["eligible"])
        groups[0] = 23
        self.assertFalse(c.capacity(groups,set())["eligible"])

    def test_bind_every_retrieval_without_opening_answers(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            for part in ("inputs","receipts"):
                (folder/part).mkdir()
            name = "1990-0000.json"
            years = {1990:["3","4"]}
            request = p.digest(p.frame.query("efetch",p.params(years[1990])).encode())
            raw = source.encoded([{"id":"3"},{"id":"4"}])
            ticket = source.encoded(dict(request=request,inputs=p.digest(raw),projected="fixture"))
            (folder/"inputs"/name).write_bytes(raw)
            (folder/"receipts"/name).write_bytes(ticket)
            (folder/"1990-pages.json").write_bytes(source.encoded({name:p.digest(ticket)}))
            key = dict(endpoint="efetch",request=request)
            success = source.encoded(dict(**key,projected="fixture"))
            log = folder/"metadata.jsonl"
            log.write_bytes(source.encoded(dict(**key,error="IncompleteRead")))
            with self.assertRaisesRegex(ValueError,"without recovery"):
                list(c.rows(folder,years))
            log.write_bytes(log.read_bytes()+success)
            self.assertEqual(c.receipts(folder)[1],Counter(IncompleteRead=1))
            self.assertEqual([r["id"] for y,r in c.rows(folder,years)],years[1990])
            with self.assertRaisesRegex(ValueError,"unmatched"):
                list(c.rows(folder,{1990:["4","3"]}))
            log.write_bytes(success+success)
            with self.assertRaisesRegex(ValueError,"duplicate"):
                list(c.rows(folder,years))
