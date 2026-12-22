"""Navigation, controlled samples and separation of published RC results."""
import csv
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleasePages(unittest.TestCase):
    def test_series_navigation_and_data_ownership(self):
        markers = {"rc1": 'id="models"', "rc2": 'id="wcr"', "rc3": 'class="long-fights"',
                   "rc4": 'id="rc4-tables"', "rc5": 'id="plan-3"', "rc6": 'id="drug-fork"',
                   "compare": 'id="radar-ui"'}
        for lang in ("", "en"):
            board = ROOT / "docs" / lang / "leaderboard"
            hub = (board / "index.html").read_text(encoding="utf-8")
            self.assertEqual(hub.count('class="edition"'), 6)
            self.assertNotIn("<table", hub)
            for slug, marker in markers.items():
                self.assertIn(f'href="{slug}/', hub)
                page = (board / slug / "index.html").read_text(encoding="utf-8")
                nav = page.split('class="series"', 1)[1].split("</nav>", 1)[0]
                for other, token in markers.items():
                    self.assertIn(f'href="../{other}/"', nav)
                    self.assertEqual(token in page, other == slug, (slug, token))
                self.assertEqual(nav.count('aria-current="page"'), 1)
                self.assertEqual(page.count("<h1"), 1)
                self.assertIn(marker, page)

    def test_rc3_annotates_repeats_and_invalid_input(self):
        with (ROOT / "reports/rc3-261208/cases.csv").open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(sum(r["trial"] == "1" for r in rows), 16)
        self.assertEqual(sum(r["trial"] == "2" for r in rows), 8)
        self.assertEqual(sum(r["optimal"] == "True" for r in rows), 24)
        self.assertEqual(sum(r["commands"].count("INVALID") for r in rows), 1)
        for r in rows:
            self.assertEqual(r["changes"], r["minimum"])
            for cmd in r["commands"].split(" / "):
                self.assertRegex(cmd, r"^(INVALID|(R[0-9]+ )?[ABC])$")
        for lang in ("", "en"):
            page = (ROOT / "docs" / lang / "leaderboard/rc3/index.html").read_text(encoding="utf-8")
            cells = re.findall(r"<td><code>([A-C]+)</code><small><span>[^<]*?(\d+)[^<]*</span> · ([.\d]+) HP", page)
            self.assertCountEqual(cells, [(r["prefix"], r["changes"], r["hp"])
                                         for r in rows if r["track"] == "self"])
