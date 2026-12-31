"""Annual range validation with the original Boolean and cardinality checks."""
import unittest

import more_search as m
from test_enumeration import data, response


class Dates(unittest.TestCase):
    def test_interval(self):
        text = response()["querytranslation"].replace("2021[", "2021/01/01:2021/12/31[")
        page = data(querytranslation=text)
        self.assertEqual(m.checked(page, 2021), (["100", "19", "999"], text))
        with self.assertRaises(ValueError):
            m.e.parse_page(page, 2021)
        for change in [text.replace("12/31", "12/30"), text.replace("01/01", "02/01"),
                       text.replace("2021/12", "2020/12"), text.replace("Publication]", "Create]"),
                       text.replace("English", "French").replace("english", "french"),
                       text.replace("noexp", "expanded"), text.replace(" AND ", " OR ", 1)]:
            with self.assertRaises(ValueError):
                m.checked(data(querytranslation=change), 2021)
        with self.assertRaises(ValueError):
            m.checked(page, 2022)


if __name__ == "__main__":
    unittest.main()
