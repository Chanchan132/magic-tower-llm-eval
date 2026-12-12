"""Regenerate the static Pages replay from the archived main-tower logs."""
import csv
import json
from pathlib import Path
from urllib.parse import quote

from magic_tower_eval.engine import find_winning_paths, replay
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'https://github.com/Chanchan132/magic-tower-llm-eval/blob/main/'
STYLES = {
    'gemini-4-neon (xhigh)': ('Neon', '#27634e'),
    'gemini-4-hydrogen (xhigh)': ('Hydrogen', '#568538'),
    'gpt-6.2-sol (max)': ('Sol', '#5a559f'),
    'gpt-6.2-astra (max)': ('Astra', '#336c91'),
    'gpt-6.1-terra (max)': ('Terra', '#94620a'),
    'gpt-6-luna (max)': ('Luna', '#a54444'),
    'claude-opus-5-5 (xhigh)': ('Opus · xhigh', '#9c5433'),
    'claude-opus-5-5 (max)': ('Opus · max', '#73361c'),
    'claude-sonnet-5-5 (xhigh)': ('Sonnet · xhigh', '#88478a'),
    'claude-sonnet-5-5 (max)': ('Sonnet · max', '#563173'),
}


def build():
    registry = default_registry(ROOT / 'specs')
    (_, tower), = registry.select_targets('v0.10')
    wins = find_winning_paths(tower)
    floors = [step.floor for step in tower.steps]
    assert len(wins) == 5 and wins[0][1] == 8

    def metric(path):
        matching = [hp for winning, hp in wins if winning[:len(path)] == tuple(path)]
        return len(matching), max(matching, default=None)

    def state(path):
        s = replay(tower, path)
        count, best = metric(path)
        return dict(floor=s.floor, hp=s.hp, attack=s.atk, armor=s.armor, keys=s.keys,
                    potion=s.potions, phase=s.phase, wins=count, best=best,
                    path=''.join(path), lines=s.lines)

    def rescue(path):
        commands = [f'R{floors[i]} {c}' for i, old in enumerate(path)
                    for c in 'ABC' if c != old and metric([*path[:i], c])[0]]
        return dict(total=2 * len(path), commands=commands)

    models = []
    archive = ROOT / 'results/v0.10'
    with (archive / 'runs.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert sorted(r['log_file'] for r in rows) == sorted(p.name for p in archive.glob('*.json'))
    for row in rows:
        file = archive / row['log_file']
        assert verify_log_file(file, registry).ok, file
        d = json.loads(file.read_text(encoding='utf-8'))
        assert row['model'] == d['model'] and int(row['submissions']) == len(d['events'])
        label, color = STYLES[d['model']]
        states = [dict(state([]), command='開局', sourceFloor=None, rewind=False)]
        for e in d['events']:
            assert e['accepted']
            cmd = e['raw'].splitlines()[0].strip()
            assert cmd in 'ABC' or cmd.startswith('R'), cmd
            states.append(dict(state(e['path']), command=cmd, sourceFloor=replay(tower, e['path_before']).floor,
                               rewind=cmd.startswith('R')))
        models.append(dict(label=label, color=color, states=states, model=d['model'],
                           url=SOURCE + quote(file.relative_to(ROOT).as_posix())))
    labels = [m['label'] for m in models]
    terra_idx = labels.index('Terra')

    # Align by decision floor. Only Terra progresses during the rewind and catch-up.
    rounds = [0] * len(models)
    timeline = [dict(label='開局', rounds=rounds[:])]
    marks = {0:'開局'}
    for floor in floors:
        for i,m in enumerate(models):
            if rounds[i]+1 < len(m['states']) and m['states'][rounds[i]+1]['sourceFloor'] == floor:
                rounds[i] += 1
        if floor == 14:
            assert models[terra_idx]['states'][rounds[terra_idx]]['command'] == 'R2 C'
            marks[len(timeline)] = 'Terra 14F 回溯'
            timeline.append(dict(label='Terra：14F → 2F',rounds=rounds[:]))
            while models[terra_idx]['states'][rounds[terra_idx]+1]['sourceFloor'] < 14:
                rounds[terra_idx] += 1
                source = models[terra_idx]['states'][rounds[terra_idx]]['sourceFloor']
                timeline.append(dict(label=f'Terra 重走 {source}F',rounds=rounds[:]))
            rounds[terra_idx] += 1
            timeline.append(dict(label='Terra 重走至 14F',rounds=rounds[:]))
            continue
        if floor in (1,2,9,20,24):
            marks[len(timeline)] = {1:'Luna 1F',2:'Terra 2F',9:'9F 分流',20:'Luna 21F 戰敗',24:'25F 結果'}[floor]
        timeline.append(dict(label=f'完成 {floor}F 選擇',rounds=rounds[:]))
    assert rounds == [len(m['states'])-1 for m in models]
    luna = models[labels.index('Luna')]['states'][-2]
    luna_options = [state(luna['path'] + code) for code in 'ABC']
    terra = next(s for s in models[terra_idx]['states'] if s['floor'] == 14)
    assert luna['floor'] == 20 and all(s['floor'] == 21 and s['phase'] == 'loss' for s in luna_options)
    assert rescue(luna['path']) == dict(total=32,commands=['R1 C'])
    assert rescue(terra['path']) == dict(total=22,commands=['R2 C'])
    return dict(models=models, timeline=timeline, marks=marks,
                puzzle=dict(luna=luna, branches=luna_options,
                            lunaRescue=rescue(luna['path']), terraRescue=rescue(terra['path'])),
                source=SOURCE)


def render():
    return json.dumps(build(), ensure_ascii=False, separators=(',', ':')) + '\n'


if __name__ == '__main__':
    (ROOT / 'docs/v0.10-replay/data.json').write_text(render(), encoding='utf-8')
