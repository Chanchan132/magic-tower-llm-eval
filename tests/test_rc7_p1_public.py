"""Check the published pilot without accessing the private bank or host logs."""
from collections import Counter
import csv
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree

from scripts.rc7_site import four_tower_blocks, paired_rows, question_grid

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/rc7/p1"
KINDS = {"反轉": "switch", "確定": "certain", "歧義": "ambiguous"}
CHOICES = {"不問": "PASS", "查門票": "ASK GATE", "查守衛": "ASK GUARD"}


def read(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class PublicPilot(unittest.TestCase):
    def test_joint_study(self):
        grid = question_grid(ROOT)
        self.assertEqual([row.count('class="asked"') for row in grid.splitlines()], [1, 29])
        blocks = four_tower_blocks(ROOT)
        for lang in ("", "en"):
            docs = ROOT / "docs" / lang
            study = (docs / "leaderboard/rc7/index.html").read_text(encoding="utf-8")
            home = (docs / "index.html").read_text(encoding="utf-8")
            for page in (home, study):
                self.assertIn('rc7/research/RC7-p0-p1-study-zh-Hant.pdf', page)
                self.assertIn('<span>1 / 40</span><strong>2.5%</strong>', page)
                self.assertIn('<span>29 / 40</span><strong>72.5%</strong>', page)
            self.assertIn('id="both" name="set" checked', study)
            self.assertIn(paired_rows(ROOT), study)
            self.assertIn('id="pilot"', study)
            self.assertIn('href="p1/"', study)
            if not lang:
                self.assertIn(grid, home)
                self.assertIn(grid, study)
                for key in ("choices-p0", "choices-p1", "choices-both"):
                    self.assertIn(blocks[key], study)

    def test_paired_download_matches_host_report(self):
        folder = ROOT / "docs/rc7/research"
        report = (folder / "RC7-p0-p1-study-zh-Hant.html").read_text(encoding="utf-8")
        self.assertNotRegex(report, r"B[0-9]{3}|[a-f0-9]{64}|prompt_hash|best_questions")
        table = re.search(r'<table class="cost">.*?</table>', report, flags=re.S)
        self.assertIsNotNone(table)
        printed = ElementTree.fromstring(table.group()).findall("tbody/tr")
        pairs = read("../research/paired.csv")
        self.assertEqual(len(pairs), 5)
        for row, tr in zip(pairs, printed, strict=True):
            self.assertEqual(row["pairs"], "8")
            self.assertEqual([row[k] for k in ("model", "median_time_ratio", "median_reasoning_ratio",
                                               "p0_median_seconds", "p1_median_seconds", "combined_median_seconds")],
                             [cell.text for cell in tr[:6]])

    def test_counts_and_usage(self):
        totals = read("RC7-p1-all5-verified.csv")
        groups = read("RC7-all5-by-type.csv")
        lookup = {(r["階段"], r["模型"], r["題型"]): r for r in groups}
        self.assertEqual(len(totals), 5)
        self.assertEqual(len({r["模型標籤"] for r in totals}), 5)
        self.assertEqual(len(groups), 30)
        self.assertEqual(len(lookup), 30)
        public = [r for r in read("../trials.csv") if r["stage"] == "question"]
        self.assertEqual(len(public), 80)
        for row in totals:
            model = row["模型標籤"]
            for key, value in {"階段": "question", "模式": "ask", "已測塔數": "4",
                               "雙對塔數": "4", "反轉題數": "8", "反轉答對": "8",
                               "首答數": "16", "合法首答": "16", "無效提交": "0"}.items():
                self.assertEqual(row[key], value, (model, key))
            for kind, group in KINDS.items():
                p0, p1 = (lookup[p, model, kind] for p in ("p0", "p1"))
                trials = [r for r in public if r["model"] == model and r["group"] == group]
                counts = Counter(r["query"] for r in trials)
                for part in (p0, p1):
                    n = int(part["首答數"])
                    self.assertEqual(n, 8 if group == "switch" else 4)
                    self.assertEqual(sum(int(part[c]) for c in CHOICES), n)
                for choice, command in CHOICES.items():
                    self.assertEqual(int(p0[choice]), counts[command], (model, kind, command))
                    self.assertEqual(p1[choice], row[f"{kind}_{choice}"])
                self.assertEqual(p1["首答數"], row[f"{kind}_題數"])
                self.assertEqual(p1["合計毫秒"], row[f"{kind}_合計毫秒"])
                self.assertEqual(p1["推理用量合計"], row[f"{kind}_推理tokens"])
                self.assertEqual(p1["推理欄位"], row["推理欄位"])
            for key, column in (("推理_tokens", "推理用量合計"), ("合計耗時_毫秒", "合計毫秒")):
                self.assertEqual(int(row[key]), sum(int(lookup["p1", model, k][column]) for k in KINDS))

    def test_bilingual_report_and_downloads(self):
        files = {"RC7-p1-all5-verified.csv", "RC7-all5-by-type.csv", "RC7-all5.html"}
        self.assertEqual({p.name for p in DATA.iterdir()}, files)
        for name in files:
            self.assertNotRegex((DATA / name).read_text(encoding="utf-8-sig"),
                                r"B[0-9]{3}|[a-f0-9]{64}|prompt_hash|best_questions|bank\.json|keys\.json")
        for lang in ("", "en"):
            page = (ROOT / "docs" / lang / "leaderboard/rc7/p1/index.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('class="split"'), 15)
            for name in files:
                self.assertIn("rc7/p1/" + name, page)
            if lang == "en":
                # The shared language switch is labelled in its target language.
                self.assertNotRegex(page.split("<main", 1)[1], r"[\u4e00-\u9fff]")
            else:
                for block in four_tower_blocks(ROOT).values():
                    self.assertIn(block, page)
