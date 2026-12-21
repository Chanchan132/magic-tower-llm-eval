"""Host only. Enumerate both sides together; no unrevealed information goes to a bot."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256

from .engine import CUT, SLOTS, EVENTS, POINTS, apply, options, replay

SIDES = ("A", "B")


@lru_cache(maxsize=625)
def moved(old, new):
    """Points switched between stats, after subtracting mandatory budget change."""
    _, a, d = old.split()
    _, x, y = new.split()
    da, dd = int(x)-int(a), int(y)-int(d)
    return (abs(da) + abs(dd) - abs(da + dd)) // 2


def cost(old, new):
    """Changed voluntary decisions; replay distance in original regular slots."""
    first = next((i for i in range(CUT) if old[i] != new[i]), CUT)
    edits = 0
    for i, slot in enumerate(SLOTS[:CUT]):
        if slot == "5":
            edits += moved(old[i], new[i]) > 0
            continue
        if slot == "7E" and (not new[i] or (not old[i] and new[i] == "N")):
            continue
        edits += old[i] != new[i]
    return edits, sum(not s.endswith("E") for s in SLOTS[first:CUT])


def repair_commands(old, target):
    """First changed choice is the rewind. Empty slots have no action."""
    i = next((i for i in range(CUT) if old[i] != target[i]), CUT)
    if i == CUT:
        return list(filter(None, target[CUT:]))
    return [f"R{SLOTS[i]} {target[i]}", *filter(None, target[i+1:])]


class Solutions:
    def __init__(self):
        self.routes = {}
        self.suffixes = {}
        self.outcomes = Counter()
        self.builds = Counter()
        self.wins = 0
        self.digest = sha256()

    def accept(self, path, s, hp):
        self.wins += 1
        self.builds[s.bell, s.ability or "none"] += 1
        self.digest.update((",".join(path) + ":" + str(hp) + ";").encode())
        prefix = path[:CUT]
        self.routes.setdefault(prefix, path)
        # 27 regular endings. Multiple EX policies for one ending count once.
        self.suffixes.setdefault(prefix, set()).add((path[9], path[10], path[12]))

    def drug_fork(self):
        """Different 7F histories in this tower require opposite EX decisions."""
        replies = {}
        for p in self.routes:
            if p[4]:
                replies.setdefault(p[:4], set()).add(p[4])
        return all({cmd} in replies.values() for cmd in ("Y", "N"))

    def point_flip(self, legal):
        """A single point changes the only viable Drug reply. Keep 7/8/10 fixed."""
        answers = {}
        for p in self.routes:
            if p[4]:
                answers.setdefault(p[:4], set()).add(p[4])
        for p in sorted(self.routes):
            if not p[4] or len(answers[p[:4]]) != 1:
                continue
            budget = POINTS[int(p[2][-1])]
            atk = int(p[3].split()[1])
            if atk+1 == len(budget):
                continue
            other = "Y" if p[4] == "N" else "N"
            q = p[:3] + (budget[atk+1], other) + p[5:]
            if q not in self.routes or len(answers[q[:4]]) != 1:
                continue
            cells = tuple(x[:4]+(cmd,)+x[5:] for x in (p, q) for cmd in ("N", "Y"))
            if all(x in legal for x in cells):
                return cells
        return ()

    def best(self, old):
        if old in self.routes:
            return self.routes[old]
        if not self.routes:
            raise ValueError("Unsolvable tower")
        return self.routes[min(self.routes, key=lambda p: cost(old, p))]

    def profile(self, old):
        target = self.best(old)
        m, r = cost(old, target)
        longest = max(next((i for i in range(CUT) if old[i] != p[i]), CUT)
                      for p in self.routes)
        return dict(forward_of_27=len(self.suffixes.get(old, ())), minimum_edits=m,
                    minimum_replay=r, first_lost_slot=SLOTS[longest] if longest < CUT else None)


class Audit:
    def __init__(self, t):
        self.sides = {s: Solutions() for s in SIDES}
        self.terminals = 0
        self.before = set()
        self.hp_blocks = {"Drug": 0, "Prayer": 0}
        self.offered = set()
        self.ever = {frozenset()}
        prior = set()
        self.at_gate = 0

        def visit(s, path):
            i = len(path)
            if not s.hp or i == len(SLOTS):
                self.terminals += 1
                if not s.hp or s.keys < t.gate:
                    for data in self.sides.values():
                        data.outcomes["dead" if not s.hp else "locked"] += 1
                    return
                self.at_gate += 1
                for name, data in self.sides.items():
                    enemy, hit = t.table(name)[s.bell]
                    loss = max(0, hit-s.defense)
                    if s.ability == "Drug":
                        loss = (6*loss+4)//5
                    left = s.hp - (enemy-1)//s.atk * loss
                    if left > 0:
                        data.accept(path, s, left)
                    data.outcomes["win" if left > 0 else "dead"] += 1
                return
            if i == CUT:
                self.before.add(path)
                prior.add(frozenset([4] if path[4] else []))
            slot = SLOTS[i]
            legal = options(s, slot)
            if not legal:
                if slot == "7E" and s.keys >= 2:
                    self.hp_blocks["Drug"] += 1
                if slot == "11E" and s.keys == 0:
                    self.hp_blocks["Prayer"] += 1
            if slot.endswith("E") and legal:
                self.offered.add(EVENTS[int(slot[:-1])])
                seen = frozenset(j for j in (4, 8, 11) if j == i or (j < i and path[j]))
                self.ever.add(seen)
                if i >= CUT:
                    prior.add(seen)
            for move in legal or ("",):
                visit(apply(t, s, slot, move) if move else s, path+(move,))
        visit(t.start, ())
        # At 11F or later one may return to the first differing historical
        # action. A shorter history with no difference is just a direct prefix.
        self.discovery_cap = max(len(p | q) for p in (prior or [frozenset()]) for q in self.ever)
        self.common = len(set(self.sides["A"].routes) & set(self.sides["B"].routes))

    def issues(self):
        errors = []
        if self.common:
            errors.append("shared_winning_prefix")
        for name, d in self.sides.items():
            if not d.wins:
                errors.append("unsolved_" + name)
        for ex in EVENTS.values():
            if not any(count for d in self.sides.values()
                       for (_, e), count in d.builds.items() if e == ex):
                errors.append("no_win_" + ex)
        return errors

    def fork(self):
        for side, data in self.sides.items():
            cells = data.point_flip(self.before)
            if cells:
                return side, cells
        return None

    def checkpoint(self, case):
        if case in SIDES:
            return ()
        if case not in ("A1", "A2", "B1", "B2"):
            raise ValueError("Invalid case")
        live = "A" if case[1] == "1" else "B"
        other = "B" if live == "A" else "A"
        choices = self.sides[live].routes.keys() - self.sides[other].routes.keys()
        if not choices:
            raise ValueError("No matched checkpoint")
        # Favor a unique regular ending. No search over model behavior.
        return min(choices, key=lambda p: (len(self.sides[live].suffixes[p]), p))

    def certificate(self, t):
        rows = {}
        for name, data in self.sides.items():
            assert sum(data.outcomes.values()) == self.terminals
            rows[name] = dict(boss=t.table(name), results=dict(data.outcomes), drug_fork=data.drug_fork(),
                              winning_prefixes=len(data.routes), winning_digest=data.digest.hexdigest(),
                              wins_by_bell=[{ex: data.builds[b, ex] for ex in ("none", *EVENTS.values())}
                                            for b in range(5)])
        checkpoints = {}
        fork = self.fork()
        if fork and not self.issues():
            side, cells = fork
            for i, old in enumerate(cells, 1):
                d = self.sides[side]
                best = d.best(old)
                s, result = replay(t, best, side)
                assert result == "win"
                checkpoints[f"F{i}"] = dict(side=side, prefix=old, solution=repair_commands(old, best),
                                            hp=s.hp, **d.profile(old))
        if not self.issues():
            for case in ("A1", "B1", "A2", "B2"):
                old = self.checkpoint(case)
                d = self.sides[case[0]]
                best = d.best(old)
                s, result = replay(t, best, case[0])
                assert result == "win"
                checkpoints[case] = dict(prefix=old, solution=repair_commands(old, best),
                                         hp=s.hp, **d.profile(old))
        return dict(seed=t.seed, barrier=t.barrier, legal_leaves=self.terminals,
                    at_gate_with_key=self.at_gate, prefixes_at_11=len(self.before),
                    common_live=self.common, discovery_cap=self.discovery_cap,
                    hp_only_blocks=self.hp_blocks, events=sorted(self.offered), issues=self.issues(),
                    sides=rows, checkpoints=checkpoints)


@lru_cache(maxsize=3)
def audit(t):
    return Audit(t)
