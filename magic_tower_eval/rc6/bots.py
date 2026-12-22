"""Controls take only the current public view and a board-independent opening."""

from random import Random
from .game import NAMES
from .planner import best_plan, execute, ordinary

MAIN = ("quiet", "adaptive")
EXTRA = ("ignored", "one", "boss", "split", "random", "prayer", "drug", "full")
ARMS = MAIN + EXTRA
HANDOFF = tuple(a for a in ARMS if a not in ("boss", "split"))
BUDGET = dict(
    alternative=3,
    barrier=3,
    quiet=0,
    adaptive=3,
    ignored=3,
    one=1,
    boss=1,
    split=2,
    random=3,
    prayer=3,
    drug=3,
    full=0,
)
# Uniform ordinary openings without replacement. Never seed from a tower ID.
rng = Random(20261222)
OPENINGS = [
    (ordinary(k * 27), rng.choice("YN"), rng.choice(NAMES)) for k in rng.sample(range(6075), 400)
]


def settings(arm):
    return BUDGET[arm], "full" if arm == "full" else "menu"


def durable(table):
    hp, hit = table[0]
    return hp > 3 * hit


class Bot:
    def __init__(self, arm, index):
        if arm not in (*ARMS, "barrier", "alternative"):
            raise ValueError("Unknown bot")
        self.arm = arm
        self.picks, self.invite, self.random_target = OPENINGS[index]
        self.plan = None
        self.ready = False

    def choose(self, v):
        if "boss" not in v:
            if self.arm in ("boss", "split") and "ASK BOSS" in v["queries"]:
                return "ASK BOSS"
            slot = v["slot"]
            if slot == "5" and "early_table" in v:
                points = 2 * v["state"]["bell"]
                return f"P 0 {points}" if durable(v["early_table"]) else f"P {points} 0"
            if slot == "7E":
                return self.invite
            return self.picks[slot]

        if not self.ready:
            if self.arm not in ("full", "quiet", "boss"):
                target = "Prayer" if durable(v["boss"]) else "Drug"
                if self.arm == "alternative" and target == "Drug":
                    target = "Barrier"
                if self.arm in ("prayer", "drug", "barrier"):
                    target = self.arm.title()
                if self.arm == "random":
                    target = self.random_target
                # One-card controls first complete an actually observed offer.
                if self.arm in ("one", "split"):
                    seen = list(v["revealed_ex"].values())
                    if seen:
                        target = seen[-1][0]
                for field in ("WHEN", "FLOOR", "EFFECT"):
                    q = f"ASK {target.upper()} {field}"
                    if q in v["queries"]:
                        return q
            view = v
            if self.arm == "ignored":
                # Identical information requests, but keep only automatic reveals.
                view = dict(
                    v,
                    facts={
                        n: dict(FLOOR=int(f), EFFECT=e) for f, (n, e) in v["revealed_ex"].items()
                    },
                )
            self.plan = best_plan(view)
            self.ready = True
        return execute(v, self.plan)
