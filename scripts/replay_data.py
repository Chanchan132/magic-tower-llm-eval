"""Build the portable replay data with the pinned RC6 prototype (see docs/replay/README.md)."""
import argparse
import copy
import csv
from collections import defaultdict
import json
from pathlib import Path
import sys

from scripts.rc5_study import MODELS, replay_ids

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / 'reports'
DEST = ROOT / 'docs' / 'replay' / 'tapes.js'
SEED = 4259


def check(ok, message):
    if not ok:
        raise ValueError(message)


def csv_rows(folder, name):
    with (folder / name).open(encoding='utf-8', newline='') as stream:
        yield from csv.DictReader(stream)


def index(row):
    return row['model'], row['condition'], row['tower']


def generate_data(engine):
    sys.path.insert(0, str(engine.resolve()))
    from magic_tower_eval.rc5.engine import SLOTS, FLOORS, generate, finish, options, apply
    from magic_tower_eval.rc5.study import grade
    from magic_tower_eval.rc6.game import Session
    from runpy import run_path
    Effect = run_path(str(STUDY / 'rc6-4259' / 'replay.py'))['Effect']
    tower = generate(SEED)
    viable = {s: defaultdict(list) for s in 'AB'}
    wins = {s: [] for s in 'AB'}

    def search(path, state):
        if not state.hp:
            return
        if len(path) == len(SLOTS):
            for side in 'AB':
                final, status = finish(tower, state, side)
                if status == 'win':
                    for i in range(len(path)+1):
                        viable[side][path[:i]].append(len(wins[side]))
                    wins[side].append([path, final.hp])
            return
        slot = SLOTS[len(path)]
        for cmd in options(state, slot) or ('',):
            search(path + (cmd,), apply(tower, state, slot, cmd) if cmd else state)

    search((), tower.start)
    check([len(wins[s]) for s in 'AB'] == [100, 103], 'Wrong engine or seed')
    branches, cached = [], {}

    def alternatives(g):
        # Snapshot before submission. ASK history can never alter ordinary move legality.
        key = (g.side, tuple(g.path), bool(g.rewind), bool(g.original))
        if key not in cached:
            rows = []
            for move in g.legal():
                alt = copy.deepcopy(g)
                check(alt.submit(move), move)
                choices = viable[g.side].get(tuple(alt.path), [])
                rows.append([move, len(choices), choices[0] if choices else None,
                             len(alt.path), *alt.state, alt.status])
            cached[key] = len(branches)
            branches.append(rows)
        return cached[key]

    ids = replay_ids(ROOT)
    runs = [None] * len(ids)
    for version in (5, 6):
        folder = STUDY / f'rc{version}-4259'
        cases = {index(r): r for r in csv_rows(folder, 'cases.csv')}
        traces = defaultdict(list)
        for r in csv_rows(folder, 'traces.csv'):
            traces[index(r)].append(r)
        for run in json.loads((folder / 'runs.json').read_text(encoding='utf-8')):
            key = index(run)
            model, cond, side = key
            case = cases.pop(key)
            trace = traces.pop(key)
            check(len(trace) == len(run['commands']), key)
            cls = Effect if cond == 'Effect' else Session
            session = cls(tower, side, 3 if version == 6 else 0, 'menu' if version == 6 else cond.lower())
            g = session.game
            frames = []
            for i, (raw, row) in enumerate(zip(run['commands'], trace), 1):
                slot = SLOTS[len(g.path)]
                check([str(i), slot, raw] == [row.get('turn', row.get('step')),
                      row.get('slot_before', row.get('slot')), row['command']], (key, i))
                branch = alternatives(g)
                accepted = session.submit(raw)
                check(accepted == (raw != 'INVALID'), (key, i))
                if version == 6:
                    check(accepted == bool(int(row['accepted'])), (key, i))
                values = {k.lower(): v for k, v in row.items()}
                if version == 5:
                    values['defense'] = values['def']
                check([str(x) for x in g.state] == [values[f] for f in g.state._fields]
                      and row['status'] == g.status, (key, i, 'state'))
                routes = None if g.status == 'invalid' else len(viable[side].get(tuple(g.path), []))
                if version == 5:
                    check(row['remaining_routes_after'] == ('' if routes is None else str(routes)), (key, i))
                frames.append([slot, raw, *g.state, g.status, routes, branch])
            score = grade(g, side)
            for field in ('optimal', 'direct', 'hp', 'result', 'invalid'):
                check(str(score[field]) == case[field], (key, field))
            runs[ids[model, side, cond]] = dict(
                model=MODELS[model], effort=run['effort'], cond=cond, side=side,
                optimal=score['optimal'], direct=score['direct'],
                costs=[score.get(k) for k in ('edits', 'minimum_edits', 'replay', 'minimum_replay')],
                frames=frames,
            )
        check(not cases and not traces, 'Unmatched evidence')
    check(len(runs) == 60 and all(runs) and sum(len(r['frames']) for r in runs) == 1109, 'Incomplete replay set')
    return dict(seed=SEED, start=tower.start, rooms=dict(zip(FLOORS, tower.choices)),
                fights=dict(zip([3, 6, 9, 13], tower.enemies)), bosses=dict(zip('AB', tower.bosses)),
                wins=wins, branches=branches, runs=runs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engine', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = generate_data(args.engine)
    body = '// Rebuild with scripts/replay_data.py from the public 4259 logs.\nwindow.TOWER_TAPES='
    body += json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
    if args.write:
        DEST.write_text(body, encoding='utf-8', newline='\n')
    check(body == DEST.read_text(encoding='utf-8'), 'Stale tapes.js')
    print(f"Verified 60 runs, 1109 submissions and {len(data['branches'])} different decision states.")
