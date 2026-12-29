from unittest import TestCase
from projection import forecast, menu_order, test_batch as make


class Projection(TestCase):
    def test_short(self):
        v = {str(i): [[i, 200], [i % 2, 0]] for i in range(50)}
        with self.assertRaises(ValueError):
            forecast(["1"], v, ["1"])
        pred = forecast(["1", "2", "3"], v, ["4"])
        self.assertEqual(len(pred["4"]), 2)
        self.assertEqual(pred["4"][1][-1], 0)
        self.assertEqual(sorted(menu_order("a")), list(range(9)))

    def test_skip_reserved(self):
        g = {"fit": ["0", "1"], "seen": [str(i) for i in range(2, 22)], "reserved": ["22"]}
        rows = [({"i": str(i), "ok": True, "p": "%04d" % (1990+i)},
                 [[i, 300], [i % 2, 0]]) for i in range(22)]
        data = rows + [({"i": "22"}, None)]
        a, b = make(data, g, {"seen"}, ["seen"], ["fit"])
        self.assertEqual(a["strict"], [True])
        self.assertEqual(b["seen"], 1)
        self.assertEqual(b["tied"], 0)
        self.assertEqual(b["train_articles"], 2)
        self.assertEqual(len(a["rows"][0][0][0]), 20)
        rows[-1][1][1][0] ^= 1
        x, y = make(data, g, {"seen"}, ["seen"], ["fit"])
        self.assertEqual(x["rows"][0][0][0], a["rows"][0][0][0])
        self.assertNotEqual(y["signature"], b["signature"])
