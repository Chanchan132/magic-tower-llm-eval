"""Rebuild the RC6.2 profiles and route explorer from verified archive inputs.

A board stores the decision graph, not an approximation of combat in JS. Nodes
are emitted children first. Two states can share a node only if every legal
action has the same continuation. Count paths, even when two edges meet.
"""
from functools import cache
from hashlib import sha256
import json

from magic_tower_eval import records
from magic_tower_eval.rc1 import engine as rc1
from magic_tower_eval.rc2 import engine as rc2
from magic_tower_eval.rc3 import engine as rc3
from magic_tower_eval.rc4 import engine as rc4
from magic_tower_eval.rc5 import engine as black, oracle
from magic_tower_eval.rc6.game import Session


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def array(rows):
    return "[\n" + ",\n".join(map(compact, rows)) + "\n]\n"


def board(rc, row):
    seed, case = row["seed"], row["case"]
    if rc >= 5:
        return black.generate(seed, row["barrier"]), case
    if rc == 4:
        tower = rc4.get(seed, case[0], row["layout"])
    elif rc == 3:
        tower = rc3.get(case)
    elif rc == 2:
        tower = rc2.get(case)
    else:
        tower = rc1.get(seed, case)
    return tower, None


def terminal(status, state):
    return {"dead": "D", "win": "W", "locked": "L"}[status] + str(state[0])


def count(wins, ref):
    return wins[ref] if isinstance(ref, int) else int(ref.startswith("W"))


def graph(t, side):
    slots = black.SLOTS if side else tuple(map(str, rc1.FLOORS))
    nodes, menus, wins = {}, {}, []

    @cache
    def visit(i, state):
        if side:
            if not state.hp:
                return terminal("dead", state)
            if i == len(slots):
                end, result = black.finish(t, state, side)
                return terminal(result, end)
            slot = slots[i]
            moves = black.options(state, slot) or ("",)
            children = [visit(i + 1, black.apply(t, state, slot, m) if m else state) for m in moves]
        else:
            moves = tuple(rc1.LETTERS)
            children = []
            for move in moves:
                new, result, _ = rc1.advance(t, state, i, move)
                children.append(visit(i + 1, new) if result == "play" else terminal(result, new))
        node = (menus.setdefault(moves, len(menus)), *children)
        if node not in nodes:
            nodes[node] = len(nodes)
            wins.append(sum(count(wins, ref) for ref in children))
        return nodes[node]

    root = visit(0, t.start)
    visit.cache_clear()
    expected = oracle.audit(t).sides[side].wins if side else len(rc1.winners(t))
    if wins[root] != expected:
        raise ValueError("Decision graph and independent winning route count disagree")
    data = dict(slots=slots, cut=black.CUT if side else rc1.CUT, root=root,
                menus=list(menus), nodes=list(nodes), choices=t.choices)
    return data, wins


def follow(data, moves):
    ref = data["root"]
    for move in moves:
        menu, *children = data["nodes"][ref]
        ref = children[data["menus"][menu].index(move)]
    return ref


def solutions(t, side, opening):
    """One winning witness per objective, using the other cost to break ties."""
    if not opening:
        return {}
    if side:
        routes = oracle.audit(t).sides[side].routes
        edits = routes[min(routes, key=lambda p: oracle.cost(opening, p))]
        replay = routes[min(routes, key=lambda p: oracle.cost(opening, p)[::-1])]
    else:
        edits = rc1.best_route(t, opening)
        replay = rc1.best_route(t, opening, "nearest")
    return dict(edits=list(edits), replay=list(replay))


def timeline(log, row, t, side, data, wins):
    frames, questions = [], []
    slots = data["slots"]
    inherited = row["track"] != "self"

    def add(path, slot, cmd, hp, invalid=False):
        left = None if invalid else count(wins, follow(data, path))
        frames.append((slot, cmd, hp, left))

    add([], "", "", t.start[0])
    if side:
        session = Session(t, side, budget=row["budget"] or 0, mode=row["condition"])
        game = session.game
        for event in log["records"]:
            slot = slots[len(game.path)]
            ok = session.submit(event["raw"])
            cmd = " ".join(event["raw"].upper().split()) if ok else "INVALID"
            if cmd.startswith("R"):
                slot = cmd.split()[0][1:]
            if cmd.startswith("ASK "):
                questions.append((slot, cmd, len(frames), bool(game.rewind)))
            add(game.path, slot, cmd, game.state.hp, game.status == "invalid")
        opening, path = game.original, game.path
    else:
        opening = (rc1.quartet(row["seed"])[0] if records.version_id(log) == 1
                   else row["scores"]["original_prefix"])
        path = opening if inherited else ""
        for i, move in enumerate(path):
            prefix = path[:i+1]
            add(prefix, slots[i], move, rc1.replay(t, prefix)[0][0])
        for event in log["events"]:
            cmd = " ".join(event["command"].upper().split()) if event["accepted"] else "INVALID"
            slot = slots[len(event["path"])-1] if event["accepted"] else slots[len(path)]
            path = event["path"]
            add(path, slot, cmd, event["after"][0], event["status"] == "invalid")
    paths = solutions(t, side, opening)
    for target in paths.values():
        if not follow(data, target).startswith("W"):
            raise ValueError("Non-winning reference repair")
    if row["outcome"] != "invalid":
        end = follow(data, path)
        if end != terminal(row["outcome"], [frames[-1][2]]):
            raise ValueError(f"Final status or HP mismatch for {row['model']}")
    return dict(frames=frames, opening=list(opening or ()), final=list(path), **paths), questions


def outputs(root, inputs):
    docs = root / "docs"
    generated, graphs, rows, traces = {}, {}, [], []
    for number, (entry, log) in enumerate(inputs, 1):
        row = entry.row
        s = row["scores"]
        rc = records.version_id(log)
        meta = dict(id=number, rc=rc, file=entry.source_file, line=entry.source_row,
                    tape=entry.replay_id)
        for name in ("model", "effort", "trial", "seed", "case", "track", "condition", "budget",
                     "outcome", "submissions", "invalid_inputs", "first_lost", "rewind", "delay",
                     "edits", "replay"):
            meta[name] = row[name]
        if row["outcome"]:
            t, side = board(rc, row)
            name = (f"black-{t.seed}-{side}" if side else
                    f"rc{rc}-{row['seed']}-{row['case'][0]}-{row['layout'] or 0}")
            if name not in graphs:
                data, wins = graph(t, side)
                body = compact(data) + "\n"
                generated[docs / "lab" / "boards" / f"{name}.json"] = body
                url = f"boards/{name}.json?v={sha256(body.encode()).hexdigest()[:12]}"
                graphs[name] = t, data, wins, url
            tower, data, wins, url = graphs[name]
            if tower != t:
                raise ValueError(f"Conflicting rules for board {name}")
            trace, asks = timeline(log, row, t, side, data, wins)
            traces.append(dict(id=number, board=url, **trace))
            forward = s.get("forward_of_27") if side else s["truth"]["forward_routes"]
            meta.update(forward=forward, hp=trace["frames"][-1][2],
                        minimum=s.get("minimum_edits") if side else s["truth"]["minimum_changes"],
                        optimal=s.get("optimal_win", s.get("optimal")), asks=asks or None)
        else:
            for key in ("valid", "detected", "localized", "resource", "plan_wins", "joint", "exact"):
                meta[key] = s.get(key)
        rows.append({key: value for key, value in meta.items() if value is not None})
    generated[docs / "profiles/data.json"] = array(rows)
    generated[docs / "lab/traces.json"] = array(traces)
    return generated
