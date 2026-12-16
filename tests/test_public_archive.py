"""The public roll-up, run links and interactive replay must match the archive."""
from collections import defaultdict
import json
import re
import unittest
from urllib.parse import unquote

from scripts.build_saltwatch_replay import render
from scripts.update_archive import ROOT, changes, counts, display_points, load_archive


class PublicArchiveTests(unittest.TestCase):
    @staticmethod
    def page(directory=""):
        return (ROOT / "docs" / directory / "index.html").read_text(encoding="utf-8")

    def test_generated_sections(self):
        stale = [str(path.relative_to(ROOT)) for path, _ in changes()]
        self.assertEqual(stale, [], "Run python -m scripts.update_archive")

    def test_rubric_rounds_each_average_half_up(self):
        self.assertEqual(display_points(485, 8), "60.63")
        self.assertEqual(display_points(100, 1), "100")
        self.assertEqual(display_points(0, 1), "0")

    def test_all_versions_table(self):
        # Older versions include manually reviewed metrics. Check their coverage
        # without recomputing those judgments from a model's free-form answer.
        table = self.page("models/archive").split('id="versions"', 1)[1].split("</table>", 1)[0]
        actual = defaultdict(lambda: [0, 0, 0])
        for row in re.findall(r"<tr>(.*?)</tr>", table, re.S):
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            if not cells:
                continue
            version = "v" + cells[1].lower().removesuffix("-handoff").removesuffix("-blind")
            actual[version][0] += int(cells[4])
            for i, ratio in enumerate(cells[5:7], 1):
                value, denominator = map(int, ratio.split("/"))
                self.assertEqual(denominator, int(cells[4]))
                actual[version][i] += value
        expected = {v: list(counts(runs)) for v, runs in load_archive().items()}
        self.assertEqual(dict(actual), expected)

    def test_per_run_links(self):
        for anchor, version in [("v09-runs", "v0.9"), ("v10-runs", "v0.10")]:
            section = self.page(f"experiments/{version}").split(f'id="{anchor}"', 1)[1].split("</section>", 1)[0]
            links = re.findall(r'href="[^"]+/(results/[^"]+\.json)"', section)
            files = (ROOT / "results" / version).glob("*.json")
            self.assertCountEqual([unquote(link) for link in links],
                                  [p.relative_to(ROOT).as_posix() for p in files])

    def test_pilot_coverage_and_links(self):
        for version, anchor, folder, n in [
            ("v0.11", "v11-board", "v0.11-fog-preview", 24),
            ("v0.12", "v12-board", "bell-tower-p2", 40),
            ("v0.13", "v13-board", "v0.13-bell", 14),
            ("v0.13r1", "v13r1-board", "v0.13R1-bell", 21),
        ]:
            base = ROOT / "benchmarks" / folder
            expected = sorted(p.name for p in (base / "pilot").glob("*.json"))
            self.assertEqual(len(expected), n)
            html = self.page(f"experiments/{version}").split(f'id="{anchor}"', 1)[1].split("</table>", 1)[0]
            links = re.findall(r'href="[^"]+/pilot/([^"]+\.json)"', html)
            self.assertCountEqual(links, expected)
            table = (base / "README.md").read_text(encoding="utf-8").split("<!-- pilots:start -->")[1]
            links = re.findall(r'\]\(pilot/([^)]+\.json)\)', table.split("<!-- pilots:end -->")[0])
            self.assertCountEqual(links, expected)

    def test_model_index_matches_public_logs(self):
        rows = json.loads((ROOT / "docs/models/runs.json").read_text(encoding="utf-8"))
        expected = list((ROOT / "results").rglob("*.json"))
        for folder in ("v0.11-fog-preview", "bell-tower-p2", "v0.13-bell", "v0.13R1-bell"):
            expected.extend((ROOT / "benchmarks" / folder / "pilot").glob("*.json"))
        self.assertCountEqual([ROOT / unquote(row["path"]) for row in rows], expected)
        for row in rows:
            path = ROOT / unquote(row["path"])
            with self.subTest(path=path.name):
                run = json.loads(path.read_text(encoding="utf-8"))
                scores = run["scores"]
                events = [event for event in run["events"] if event["accepted"]]
                self.assertEqual(row["first"], run["events"][0]["accepted"])
                self.assertEqual(len(row["moves"]), len(events))
                self.assertEqual(row["hp"], scores.get("final_hp", scores.get("hp")))
                if "cleared" in scores:
                    self.assertEqual(row["outcome"] == "通關", scores["cleared"])
                    self.assertEqual(row["moves"], [event["command"] for event in events])
                else:
                    self.assertEqual(row["outcome"], scores["final"])
                if row["v"] == "v0.12":
                    self.assertEqual(row["mode"] == "11F 接盤", run["handoff"])

    def test_public_navigation(self):
        home = self.page()
        self.assertNotIn("<table", home)
        for route in ("models", "experiments", "playground", "method"):
            self.assertIn(f'href="./{route}/"', home)
            self.assertIn('aria-current="page"', self.page(route))
        for version in ("v0.4", "v0.5", "v0.6", "v0.7", "v0.7r1", "v0.8",
                        "v0.9", "v0.10", "v0.11", "v0.12", "v0.13", "v0.13r1", "v0.14"):
            self.assertIn(f'href="{version}/"', self.page("experiments"))
            self.assertIn("<h1", self.page(f"experiments/{version}"))

    def test_pilot_comparisons_use_the_same_observation(self):
        fog = ROOT / "benchmarks/v0.11-fog-preview/pilot"
        opus, sonnet = [json.loads((fog / f"claude-{name}-fog-type3-b.json")
                                  .read_text(encoding="utf-8"))["events"]
                        for name in ("opus-5-5-xhigh", "sonnet-5-5-max")]
        self.assertEqual([e["command"] for e in opus[:9]], [e["command"] for e in sonnet[:9]])
        self.assertEqual(opus[9]["obs_hash"], sonnet[9]["obs_hash"])
        self.assertEqual((opus[9]["command"], sonnet[9]["command"]), ("R7 C", "R2 A"))
        bell = ROOT / "benchmarks/bell-tower-p2/pilot"
        for side in ("rebalance", "reduce"):
            runs = [json.loads(p.read_text(encoding="utf-8"))
                    for p in bell.glob(f"*-handoff-{side}.json")]
            self.assertEqual(len(runs), 10)
            self.assertEqual(len({r["events"][0]["prompt_hash"] for r in runs}), 1)
        bell13 = ROOT / "benchmarks/v0.13-bell/pilot"
        for cond in ("A", "B"):
            runs = [json.loads(p.read_text(encoding="utf-8"))
                    for p in bell13.glob(f"*-{cond}-handoff-*.json")]
            self.assertEqual(len(runs), 7)
            self.assertEqual(len({r["events"][0]["prompt"] for r in runs}), 1)
        diag13 = ROOT / "benchmarks/v0.13-bell/pilot-diagnostics"
        self.assertEqual(len(list(diag13.glob("*.json"))), 14)
        bell13r1 = ROOT / "benchmarks/v0.13R1-bell/pilot"
        for cond in ("K", "M", "Q"):
            runs = [json.loads(p.read_text(encoding="utf-8"))
                    for p in bell13r1.glob(f"*-{cond}-handoff.json")]
            self.assertEqual(len(runs), 7)
            self.assertEqual(len({r["events"][0]["prompt"] for r in runs}), 1)
        diag13r1 = ROOT / "benchmarks/v0.13R1-bell/pilot-diagnostics"
        self.assertEqual(len(list(diag13r1.glob("*.json"))), 21)

    def test_saltwatch_replay(self):
        public = (ROOT / "docs/v0.10-replay/data.json").read_text(encoding="utf-8")
        self.assertTrue(render() == public, "Run python -m scripts.build_saltwatch_replay")
