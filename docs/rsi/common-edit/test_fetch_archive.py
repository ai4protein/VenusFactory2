"""The acquisition step uses identifiers alone."""
import unittest
import fetch_archive as a


def source(ids):
    return ("<PubmedArticleSet>" + "".join(
        f"<PubmedArticle><MedlineCitation><PMID>{i}</PMID></MedlineCitation></PubmedArticle>"
        for i in ids) + "</PubmedArticleSet>").encode()


class Packets(unittest.TestCase):
    def test_order(self):
        values = ["19", "333", "99"]
        data = source(values)
        self.assertEqual(list(a.verify(data, values[::-1])), values)
        for bad in [source(["19", "19", "99"]), source(["19", "3", "99"]), source(["19", "333"]),
                    data.replace(b"PMID", b"Number"), data.replace(b"Article", b"Book"),
                    data.replace(b"19", b"19</PMID><PMID>21"), b"<!ENTITY bad>" + data]:
            with self.assertRaises(ValueError):
                a.verify(bad, values)

    def test_requests(self):
        sample = [(2020, str(10**8 + j)) for j in range(8000)]
        full = list(a.requests(sample))
        self.assertEqual(len({v for v, _, _ in full}), 80)
        self.assertEqual([n for _, packet, _ in full for n in packet], [k for _, k in sample])
        self.assertTrue(all(len(url) < 1900 for _, _, url in full))
        with self.assertRaises(ValueError):
            list(a.requests(sample[:-1]))


if __name__ == "__main__":
    unittest.main()
