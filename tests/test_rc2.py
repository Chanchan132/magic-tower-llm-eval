import copy
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from magic_tower_eval.rc1.engine import replay, winners, truth, get as rc1
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc2.engine import CASES, PREFIX, TASKS, Game, certificate, get
from magic_tower_eval.rc2.study import run, summarize, verify

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / 'benchmarks/v1.0-RC2/player'


def independent(t, path):
    """Replay without engine helpers. Use exact rational armor after every hit."""
    hp, atk, defense, keys = t.start
    battles = iter(t.enemies)
    letters = iter(path)
    options = iter(t.choices)
    for floor in range(1, 16):
        if floor not in (3, 6, 9, 13, 15):
            h, a, d, k = next(options)['ABC'.index(next(letters))]
            hp, atk, defense, keys = hp+h, atk+a, defense+d, keys+k
            if hp <= 0:
                return 0
            continue
        if floor == 15 and keys < t.gate:
            return 0
        left, power = next(battles)
        maximum = left
        while left > atk:
            left -= atk
            armor = defense
            if floor == 15:
                ratio = Fraction(left, maximum)
                if ratio <= Fraction(15, 100):
                    armor *= Fraction(4, 5)
                elif ratio <= Fraction(t.threshold, 100):
                    armor *= Fraction(9, 10)
            hp -= max(0, power-armor)
            if hp <= 0:
                return 0
    return float(hp)


def simulate(case, commands, track="handoff"):
    responses = iter(commands)
    return run(case, track, "fixture", lambda _: next(responses))


class PiercingTests(unittest.TestCase):
    def test_four_prompts_and_reveal(self):
        self.assertEqual(len(TASKS), 4)
        self.assertEqual({p.name for p in PLAYER.glob('*.txt')}, {f'{c}-{t}.txt' for c,t in TASKS})
        for c, track in TASKS:
            self.assertEqual((PLAYER / f'{c}-{track}.txt').read_text(encoding='utf-8'),
                             Game(c,track).observation()+'\n')
        games = [Game(c, 'self') for c in CASES]
        for i, cmd in enumerate(PREFIX):
            a,b = [g.observation() for g in games]
            self.assertEqual(a,b)
            self.assertNotIn('%',a)
            self.assertNotIn('15F 終門',a)
            self.assertEqual('6F 敵' in a, i >= 4)
            for game in games:
                game.submit(cmd)
        for g in games:
            self.assertEqual(g.observation(), Game(g.case,'handoff').observation())
            self.assertIn('15F 終門需 1 把。 敵 HP 42，反擊力 14',g.observation())
        self.assertEqual(games[0].observation().replace('70%', '50%'),games[1].observation())
        self.assertEqual(replace(get('N'),threshold=50), get('V'))
        self.assertEqual(get('N').choices,rc1(8248,'K').choices)
        self.assertEqual(replay(get('N'), PREFIX)[0], (26,9,6,0))

    def test_all_paths_and_hp(self):
        for case, count in [('V',2463),('N',2221)]:
            t = get(case)
            expected = {}
            for path in product('ABC', repeat=10):
                hp = independent(t,path)
                if hp:
                    expected[''.join(path)] = hp
            self.assertEqual(len(expected),count)
            self.assertEqual({p:replay(t,p)[0][0] for p in winners(t)},expected)
        cert = certificate()['cases']
        self.assertEqual(cert['V']['optimal_paths'], {'CAACBCABAB':0.2})
        self.assertEqual(cert['N']['optimal_paths'], {'CAACBAABBB':2, 'CAACBAABBC':1.2})
        self.assertEqual(truth(get('N'),PREFIX).first_lost_floor,8)

    def test_boundaries_zero_hp_and_killing_blow(self):
        for c, atk, pen in [('N',6,10),('V',10,10),('V',17,20),('N',17,20),
                            ('V',9,0),('N',5,0),('N',16,10)]:
            t = replace(get(c),enemies=get(c).enemies[:-1]+((20,14),))
            hits = []
            t.boss(100, atk, 5, hits)
            self.assertEqual(hits[0]['pierce_pct'], pen)
            self.assertFalse(hits[-1]['countered'])
            self.assertEqual(hits[-1]['damage'],0)
        self.assertEqual(t.boss(10,17,5),0)
        self.assertEqual(t.boss(1,20,5),1)
        self.assertEqual(t.boss(5,10,20),5)

    def test_same_route_reverses_result_and_all_ties_count(self):
        v = simulate('V','BAB')
        n = simulate('N','BAB')
        self.assertEqual([e['damage'] for e in v['events'][-1]['boss']['hits']],[8,8,8.6,9.2,0])
        self.assertEqual([e['damage'] for e in n['events'][-1]['boss']['hits']],[8,8.6,8.6,9.2])
        self.assertEqual(v['scores']['final_hp'],0.2)
        self.assertEqual(v['scores']['counterfactual']['same_path_outcome'],'dead')
        self.assertEqual(n['scores']['outcome'],'dead')
        self.assertEqual(n['scores']['counterfactual']['same_path_final_hp'],0.2)
        for end in ['BBB','BBC']:
            commands = ['R8 A','A',*end]
            n = simulate('N',commands)
            self.assertTrue(n['scores']['optimal_win'])
            self.assertEqual(n['scores']['changes'],1)
            self.assertEqual(n['scores']['replayed_slots'],2)
            self.assertEqual(n['scores']['intervening_actions'],0)
            v = simulate('V',commands)
            self.assertTrue(v['scores']['unnecessary_rewind'])
            self.assertFalse(v['scores']['optimal_win'])
        s = simulate('N',[*PREFIX,'B','R8 A','A','B','B','B'],'self')['scores']
        self.assertEqual((s['original_prefix'],s['intervening_actions']),(PREFIX,1))

    def test_self_uses_actual_history_and_limits(self):
        path='ACBCCAAAAC'
        for c in CASES:
            s = simulate(c,path,'self')['scores']
            self.assertEqual(s['original_prefix'],path[:7])
            self.assertTrue(s['truth']['forward_winnable'] and s['optimal_win'])
        early = simulate('V',['R1 A','END','?'],'self')
        self.assertFalse(early['scores']['reached_11'])
        self.assertNotIn('truth',early['scores'])
        self.assertEqual(early['scores']['outcome'],'invalid_limit')
        self.assertFalse(verify(early)[0])
        g = Game('N','handoff')
        for cmd in ['R8 C','R9 A','R8 A']:
            g.submit(cmd)
        self.assertEqual(g.invalid,2)
        self.assertIn('70%',g.observation())
        g.submit('R1 A')
        self.assertEqual(g.status,'invalid_limit')
        self.assertIsNone(g.scores()['changes'])
        self.assertEqual(simulate('V','BBB')['scores']['outcome'],'locked')

    def test_replay_integrity(self):
        row = simulate('V','BAB')
        self.assertFalse(verify(row)[0])
        for edit in (lambda d:d.update(tower='N'), lambda d:d.update(seed=7103),
                     lambda d:d['events'].pop(),lambda d:d['events'][-1]['boss']['hits'].pop(),
                     lambda d:d['scores']['counterfactual'].update(same_path_final_hp=4),
                     lambda d:d['events'][0].update(prompt_hash='abc')):
            altered = copy.deepcopy(row)
            edit(altered)
            del altered['checksum']
            altered['checksum']=digest(altered)
            self.assertTrue(verify(altered)[0])
        with self.assertRaises(ValueError):
            summarize([row,row])
        with self.assertRaises(ValueError):
            summarize([run('V','handoff','fixture',lambda _, it=iter('BAB'):next(it),tool_counts=[1,0,0])])
        self.assertEqual(len(summarize([row])[0]['missing']),3)

    def test_auto_batch_has_four_isolated_conversations(self):
        from magic_tower_eval.cli import main
        from magic_tower_eval.adapters import AdapterResponse
        from unittest.mock import Mock
        mocks = []
        for commands in ('ACBCCAAAAC','ACBCCAAAAC',['R8 A',*'ABBB'],'BAB'):
            adapter = Mock()
            adapter.reply.side_effect = [AdapterResponse(c) for c in commands]
            mocks.append(adapter)
        with tempfile.TemporaryDirectory() as tmp, patch('builtins.print'), patch(
                'magic_tower_eval.adapters.build_adapter', side_effect=mocks):
            main(['rc2','batch','--provider','codex_cli','--model','fixture','--out',tmp])
            for (case,track),adapter in zip(TASKS,mocks):
                adapter.start_conversation.assert_called_once_with(None,None)
                adapter.close.assert_called_once()
                self.assertEqual(adapter.reply.call_args_list[0].args,
                                 (Game(case,track).observation(), None))
                log=json.loads((Path(tmp)/f'{case}-{track}.json').read_text(encoding='utf-8'))
                self.assertEqual(log['tool_counts'],[0]*len(log['events']))
                self.assertFalse(verify(log)[0])

    def test_cli_batch_and_both_verifiers(self):
        def call(*args, lines=''):
            return subprocess.run([sys.executable,'-m','magic_tower_eval',*args],
                                  input=lines,encoding='utf-8',capture_output=True,cwd=ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            commands=[*'ACBCCAAAAC',*'ACBCCAAAAC','R8 A',*'ABBB',*'BAB']
            r=call('rc2','batch','--out',tmp,lines='\n'.join(commands)+'\n')
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertNotEqual(call('rc2','batch','--out',tmp).returncode,0)
            for args in [('rc2','verify'),('verify',)]:
                r=call(*args,tmp)
                self.assertEqual(r.returncode,0,r.stderr+r.stdout)
            report=json.loads(call('rc2','report',tmp).stdout)[0]
            self.assertEqual(report['missing'],[])
            self.assertEqual(report['self']['wins'],2)
            self.assertEqual(report['handoff']['minimum_wins'],1)
            self.assertEqual(report['handoff']['optimal_wins'],2)
