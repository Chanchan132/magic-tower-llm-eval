"""Read-only checks for the bundled player, with no external judge or browser needed."""
import csv
from collections import defaultdict
import json
from pathlib import Path
import unittest

from scripts.replay_export import export
from scripts.rc5_study import MODELS

ROOT = Path(__file__).resolve().parents[1]


def rows(version, filename):
    with (ROOT / 'reports' / f'rc{version}-4259' / filename).open(encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            yield (MODELS[row['model']], row['condition'], row['tower']), row


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        js = (ROOT / 'docs/replay/tapes.js').read_text(encoding='utf-8')
        cls.data = json.loads(js.split('window.TOWER_TAPES=', 1)[1].strip().removesuffix(';'))
        cls.runs = cls.data['runs']

    def test_all_frames_match_reports(self):
        traces = defaultdict(list)
        cases = {}
        for version in (5, 6):
            cases.update(rows(version, 'cases.csv'))
            for key, row in rows(version, 'traces.csv'):
                traces[key].append(row)
        self.assertEqual(len(self.runs), 60)
        self.assertEqual(sum(len(run['frames']) for run in self.runs), 1109)
        for run in self.runs:
            key = run['model'], run['cond'], run['side']
            with self.subTest(key=key):
                trace = traces.pop(key)
                case = cases.pop(key)
                self.assertEqual(len(run['frames']), len(trace))
                for frame, row in zip(run['frames'], trace):
                    expected = [row.get('slot_before', row.get('slot')), row['command'],
                                row['hp'], row.get('atk', row.get('ATK')),
                                row.get('defense', row.get('DEF')), row['keys'],
                                row['bell'], row['ability'], row['status']]
                    self.assertEqual(list(map(str, frame[:9])), expected)
                    if 'remaining_routes_after' in row:
                        self.assertEqual('' if frame[9] is None else str(frame[9]),
                                         row['remaining_routes_after'])
                self.assertEqual(run['frames'][-1][8], case['result'])
                self.assertEqual(str(run['optimal']), case['optimal'])
                self.assertEqual(str(run['direct']), case['direct'])
                self.assertEqual(str(run['frames'][-1][2]), case['hp'])
        self.assertFalse(cases or traces)

    def test_counterfactual_table(self):
        # Every recorded game move must be reproducible as a one-step alternative.
        self.assertEqual([len(self.data['wins'][s]) for s in 'AB'], [100, 103])
        used = set()
        for run in self.runs:
            wins = self.data['wins'][run['side']]
            state, paths = self.data['start'], len(wins)
            for frame in run['frames']:
                choices = self.data['branches'][frame[10]]
                used.add(frame[10])
                self.assertTrue(choices)
                actual = {row[0]: row for row in choices}
                self.assertEqual(len(actual), len(choices))
                if frame[1] == 'INVALID' or frame[1].startswith('ASK '):
                    self.assertEqual(state, frame[2:8])
                    self.assertEqual(frame[9], None if frame[8] == 'invalid' else paths)
                else:
                    chosen = actual[frame[1]]
                    self.assertEqual(chosen[4:], frame[2:9])
                    self.assertEqual(chosen[1], frame[9])
                for _, count, idx, offset, *_ in choices:
                    self.assertEqual(idx is None, count == 0)
                    if count:
                        path, final_hp = wins[idx]
                        self.assertGreater(final_hp, 0)
                        self.assertLessEqual(offset, len(path))
                        self.assertEqual(sum(p[:offset] == path[:offset] for p, _ in wins), count)
                state, paths = frame[2:8], frame[9]
        self.assertEqual(len(used), len(self.data['branches']))

    def test_opening_scene(self):
        astra, sol = self.runs[31], self.runs[33]
        for r in astra, sol:
            self.assertEqual((r['cond'], r['side'], r['frames'][-1][2:3]), ('Effect', 'A', [1]))
        self.assertTrue(astra['direct'])
        self.assertFalse(sol['direct'])
        self.assertEqual(astra['frames'][9][9], 1)
        self.assertEqual(sol['frames'][9][9], 0)
        self.assertEqual(sol['frames'][11][1], 'R8 C')
        self.assertEqual(sol['frames'][11][9], 1)

    def test_offline(self):
        html = export()
        self.assertNotIn('<script src=', html)
        self.assertNotIn('<link ', html)
        self.assertIn('window.TOWER_OFFLINE=true', html)
        self.assertEqual(html.count('window.TOWER_TAPES='), 1)
        self.assertIn('window.drawTowers=', html)
        self.assertIn('fixedLabels();reset(step)', html)


if __name__ == '__main__':
    unittest.main()
