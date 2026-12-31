"""Host-only RC8 p1. Pin the board, openings and exact player-facing text."""
from collections import defaultdict
from dataclasses import asdict, dataclass
from hashlib import sha256
from types import MappingProxyType

from ..rc1.cli import read
from ..rc1.protocol import digest
from ..rc5.engine import CUT
from .analysis import frontier, solutions
from .cases import Case, Rules, TOWER
from .game import Session
from .study import reference, verify

VERSION = "1.0-RC8-p1"
REFERENCE_DIGEST = "7b6d46aafb81ebd2fc6e5cf9fd23355500f24a358ec7292dbc15caf3695e19ba"
FINGERPRINT = "eff3bbb19702406e374ac947f08b51f12bcfde2fcb0fadfcf229130a0261f81c"


@dataclass(frozen=True)
class Bank:
    cases: MappingProxyType
    core: tuple
    controls: tuple
    version: str = VERSION
    fingerprint: str = FINGERPRINT

    def order(self, trial, scope="full"):
        """One member per pair in each half. Never seed the order with player identity."""
        pairs = {"full": self.core + self.controls, "smoke": self.core + self.controls,
                 "core": self.core, "controls": self.controls}[scope]
        ordered = []
        for pair in pairs:
            key = digest((self.fingerprint, trial, pair))
            ordered.append((key, pair if int(key[-1], 16) % 2 else pair[::-1]))
        schedule = [pair[i] for i in (0, 1) for _, pair in sorted(ordered)]
        return schedule[:1] if scope == "smoke" else schedule

    def best(self, case):
        task = self.cases[case]
        return frontier(task.opening, task.card, task.rules).optimal

    def audit(self):
        checks = {}
        for case, task in self.cases.items():
            log = reference(case, self)
            score = verify(log, self)
            if (score["invalid"] or not score["optimal"] or len(self.best(case)) != 1
                    or (task.opening in solutions(task.rules).routes) != self.is_control(case)):
                raise ValueError("RC8 p1 reference mismatch")
            checks[case] = log["checksum"]
        if digest(checks) != REFERENCE_DIGEST:
            raise ValueError("RC8 p1 reference digest mismatch")
        return dict(status="OK", version=self.version, bank=self.fingerprint, cases=len(checks),
                    core_pairs=len(self.core), controls=2*len(self.controls),
                    reference_digest=digest(checks))

    def is_control(self, case):
        return any(case in pair for pair in self.controls)


def load(path):
    data = read(path)
    if digest(data) != FINGERPRINT or data["version"] != VERSION:
        raise ValueError("Expected the frozen RC8 p1 bank. Check bank.json")
    if data["board_hash"] != digest(asdict(TOWER)):
        raise ValueError("Wrong RC8 board")
    cases = {}
    histories = defaultdict(list)
    for case, row in sorted(data["cases"].items()):
        side = row["side"]
        rules = Rules(side, *data["thresholds"][side])
        task = Case(row["card"], tuple(row["prefix"]), rules)
        cases[case] = task
        histories[rules, task.opening].append(case)
    core, controls = [], defaultdict(list)
    for (rules, _), group in histories.items():
        if len(group) == 1:
            controls[rules.side].extend(group)
        elif len(group) == 2 and {cases[c].card for c in group} == {"preserve", "economy"}:
            core.append(tuple(group))
        else:
            raise ValueError("Invalid RC8 p1 pairing")
    if len(core) != 4 or sorted(map(len, controls.values())) != [2, 2]:
        raise ValueError("Incomplete RC8 p1 bank")
    bank = Bank(MappingProxyType(cases), tuple(core), tuple(map(tuple, controls.values())))
    for case, task in cases.items():
        session = Session(case, bank)
        if (len(task.opening) != CUT or session.phase != "commit" or session.available()
                or sha256(session.prompt().encode()).hexdigest() != data["cases"][case]["prompt_sha256"]):
            raise ValueError("RC8 p1 starting prompt mismatch")
    return bank
