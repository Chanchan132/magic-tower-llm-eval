"""Navigation, controlled samples and separation of published RC results."""
import csv
import json
from pathlib import Path
import re
import unittest

from scripts import rc7_site

ROOT = Path(__file__).resolve().parents[1]


class ReleasePages(unittest.TestCase):
    def test_rc7_links_stay_in_the_selected_language(self):
        for lang in ("", "en"):
            root = ROOT / "docs" / lang
            home = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn("RC1–RC8", home)
            self.assertIn('href="./leaderboard/rc8/"', home)
            self.assertNotIn("(Chinese)", home)
            self.assertIn('href="./playground/rc7/"', home)
            self.assertIn('href="./leaderboard/rc7/"', home)
            for area in ("leaderboard", "playground", "records"):
                hub = (root / area / "index.html").read_text(encoding="utf-8")
                self.assertIn('href="rc7/"', hub)
                page = (root / area / "rc7/index.html").read_text(encoding="utf-8")
                self.assertIn('id="language-link"', page)
                self.assertIn('<html lang="en">' if lang else '<html lang="zh-Hant">', page)
                self.assertNotIn("/rc7/demo.html", page)
                self.assertNotIn("/rc7/plusneon.html", page)
                if area != "records":
                    self.assertIn('href="../../records/rc7/"', page)

    def test_rc7_public_records_are_separate_and_reproducible(self):
        for path, expected in rc7_site.exports(ROOT).items():
            self.assertTrue(path.read_text(encoding="utf-8") == expected, path)
        data = ROOT / "docs/rc7"
        with (data / "trials.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len({r["checksum"] for r in rows}), 100)
        self.assertEqual(sum(int(r["submissions"]) for r in rows), 221)
        games = [r for r in rows if r["stage"] == "game"]
        self.assertEqual(len(games), 20)
        for model, total in (("gpt-6.3-astra", 1498), ("gpt-6.2-sol", 7646)):
            self.assertEqual(sum(int(r["reasoning_output_tokens"]) for r in games if r["model"] == model), total)
        boards = (data / "boards.js").read_text(encoding="utf-8")
        cases = json.loads(boards.removeprefix("window.rc7Boards = ").removesuffix(";\n"))
        self.assertEqual(set(cases), {f"H{i:02}" for i in range(1, 17)})
        for case in cases.values():
            self.assertIn("KEEP", case["rules_en"])
            self.assertNotRegex(case["rules_en"], r"[一-鿿]")
        with (ROOT / "docs/records/records.csv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 551)

    def test_series_navigation_and_data_ownership(self):
        markers = {"rc1": 'id="models"', "rc2": 'id="wcr"', "rc3": 'class="long-fights"',
                   "rc4": 'id="rc4-tables"', "rc5": 'id="plan-3"', "rc6": 'id="drug-fork"',
                   "rc7": 'id="rc7-explorer"', "rc8": 'id="rc8-repairs"', "compare": 'id="radar-ui"'}
        for lang in ("", "en"):
            board = ROOT / "docs" / lang / "leaderboard"
            hub = (board / "index.html").read_text(encoding="utf-8")
            self.assertEqual(hub.count('class="edition"'), len(markers) - 1)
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
