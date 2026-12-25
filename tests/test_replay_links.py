"""Keep case-level entry points bound to the actual evidence in the player."""
import html
import json
import re
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from scripts.rc5_study import MODELS

DOCS = Path(__file__).resolve().parents[1] / 'docs'


def data(path, var):
    text = (DOCS / path).read_text(encoding='utf-8')
    return json.loads(text.split(var, 1)[1].strip().removesuffix(';'))


def recording_ids(url):
    parts = urlsplit(html.unescape(url))
    if parts.path != '../../replay/':
        raise AssertionError(f'Not a replay URL: {url}')
    q = parse_qs(parts.query)
    return tuple(int(q[k][0]) for k in ('left', 'right') if k in q)


class ReplayLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = data('replay/tapes.js', 'window.TOWER_TAPES=')['runs']

    def test_neon_ids_and_featured_rewinds(self):
        self.assertEqual([i for i,r in enumerate(self.runs) if r["model"] == "Gemini 4 Neon"],
                         list(range(50, 60)))
        for i, turn, condition, hp in [(56, 14, "Menu-3", 31), (57, 12, "Effect", 21)]:
            run = self.runs[i]
            self.assertEqual((run["side"],run["cond"],run["costs"]), ("A", condition, [2,2,6,6]))
            self.assertEqual(run["frames"][turn-1][1], "R2 C")
            self.assertEqual(run["frames"][turn-1][9], 8)
            self.assertEqual([f[1] for f in run["frames"] if f[0] == "8"], ["A","C"])
            self.assertEqual(run["frames"][-1][2], hp)

    def test_rc5_matrix(self):
        matrix = data('leaderboard/rc5/data.js', 'window.RC5 =')['runs']
        self.assertEqual({row['replay_id'] for row in matrix}, set(range(30)) | set(range(50, 56)))
        for row in matrix:
            run = self.runs[row['replay_id']]
            self.assertEqual((run['model'], run['side'], run['cond']),
                             (MODELS[row['model']], row['tower'], row['condition']))
            self.assertEqual([f[1] for f in run['frames']], row['commands'])

    def test_rc6_pair_links(self):
        for lang in ('', 'en'):
            text = (DOCS / lang / 'leaderboard/rc6/index.html').read_text(encoding='utf-8')
            rows = re.findall(r'<details class="p-case">(.*?)</details>', text, re.S)
            self.assertEqual(len(rows), 12)
            seen = set()
            for j, row in enumerate(rows):
                links = re.findall(r'data-replay href="([^"]+)"', row)
                self.assertEqual(len(links), 3)
                a, b, pair = map(recording_ids, links)
                self.assertEqual(a + b, pair)
                self.assertEqual(len(pair), 2)
                seen.update(pair)
                for i, cond in zip(pair, ('Menu-3', 'Effect')):
                    r = self.runs[i]
                    self.assertIn(f'<span>{r["model"]}</span>', row)
                    self.assertEqual((r['cond'], r['side']), (cond, 'A' if j < 6 else 'B'))
            self.assertEqual(seen, set(range(30, 50)) | set(range(56, 60)))

    def test_two_featured_clips_in_both_languages(self):
        for lang in ('', 'en'):
            for version, pair, step, commands in [
                (5, (0, 10), 11, ['R2 C', 'R2 C']), (6, (31, 33), 10, ['C', 'A'])
            ]:
                page = DOCS / lang / f'leaderboard/rc{version}/index.html'
                text = page.read_text(encoding='utf-8')
                link, = re.findall(r'class="replay-strip" data-replay href="([^"]+)"', text)
                self.assertEqual(recording_ids(link), pair)
                self.assertEqual(parse_qs(urlsplit(html.unescape(link)).query)['step'], [str(step)])
                self.assertEqual([self.runs[i]['frames'][step - 1][1] for i in pair], commands)
                self.assertIn('replay/embed.js?v=', text)
                self.assertIn('replay/embed.css?v=', text)

    def test_home_example_shows_decision_consequence_and_repair(self):
        for lang in ('', 'en'):
            text = (DOCS / lang / 'index.html').read_text(encoding='utf-8')
            examples = re.findall(
                r'class="moment (\w+)".*?data-replay href="([^"]+)"', text, re.S)
            self.assertEqual([key for key, _ in examples], ['choice', 'limit', 'repair'])
            for (_, href), step, hp, wins in zip(
                    examples, [10, 11, 12], [[30, 30], [29, 29], [27, 30]],
                    [[1, 0], [1, 0], [1, 1]]):
                parts = urlsplit(html.unescape(href))
                self.assertEqual(parts.path, './replay/')
                q = parse_qs(parts.query)
                self.assertEqual(q, {'left': ['31'], 'right': ['33'], 'step': [str(step)]})
                frames = [self.runs[i]['frames'][step - 1] for i in (31, 33)]
                self.assertEqual([f[2] for f in frames], hp)
                self.assertEqual([f[9] for f in frames], wins)
