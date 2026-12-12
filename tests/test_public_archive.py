"""The public roll-up, run links and interactive replay must match the archive."""
from collections import defaultdict
import re
import unittest
from urllib.parse import unquote

from scripts.build_saltwatch_replay import render
from scripts.update_archive import ROOT, changes, counts, display_points, load_archive


class PublicArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = (ROOT / "docs/index.html").read_text(encoding="utf-8")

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
        table = self.report.split('id="versions"', 1)[1].split("</table>", 1)[0]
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
            section = self.report.split(f'id="{anchor}"', 1)[1].split("</section>", 1)[0]
            links = re.findall(r'href="[^"]+/(results/[^"]+\.json)"', section)
            files = (ROOT / "results" / version).glob("*.json")
            self.assertCountEqual([unquote(link) for link in links],
                                  [p.relative_to(ROOT).as_posix() for p in files])

    def test_saltwatch_replay(self):
        public = (ROOT / "docs/v0.10-replay/data.json").read_text(encoding="utf-8")
        self.assertTrue(render() == public, "Run python -m scripts.build_saltwatch_replay")
