"""Host-only p1 data. No private examples ship in the evaluator."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from pkgutil import get_data

from ..rc1.protocol import digest, strict_json
from .cases import Handoff

VERSION = "1.0-RC7-p1"


@dataclass(frozen=True)
class Bank:
    key: str
    cases: dict
    values: dict
    version: str = VERSION


def read(folder, name):
    return strict_json((Path(folder) / (name + ".json")).read_text(encoding="utf8"))


def frozen(folder):
    protocol = read(folder, "plan")
    data = read(folder, "bank")
    freeze = read(folder, "freeze")
    if (data["version"] != VERSION or protocol["version"] != VERSION or
            data["plan"] != digest(protocol) or
            freeze != dict(bank=digest(data), plan=digest(protocol))):
        raise ValueError("RC7 bank or plan differs from freeze")
    cases = {c: Handoff(**dict(v, opening=tuple(v["opening"])))
             for c, v in sorted(data["cases"].items())}
    n = protocol["towers"]
    if n != 24 or list(cases) != [f"B{i:03}" for i in range(1, 4*n+1)]:
        raise ValueError("Wrong RC7 p1 design")
    return protocol, freeze, cases


def load(folder):
    protocol, freeze, cases = frozen(folder)
    for name in ("rc1/engine", "rc5/engine", "rc5/game", "rc5/oracle",
                 "rc7/analysis", "rc7/cases", "rc7/game"):
        path = name + ".py"
        source = get_data("magic_tower_eval", path)
        if sha256(source.replace(b"\r\n", b"\n")).hexdigest() != protocol["code"]["magic_tower_eval/"+path]:
            raise ValueError("Evaluator differs from the frozen protocol")
    values = read(folder, "keys")
    audit = read(folder, "audit")
    if (audit["bank"] != freeze["bank"] or audit["plan"] != freeze["plan"] or
            audit["keys"] != digest(values) or values.keys() != cases.keys() or
            audit["passed"] is not True or audit["replays"] != 24 * len(cases) or
            protocol["stop_percent"] != 90 or
            set(audit["shortcuts"]) != {"ASK GATE", "ASK GUARD", "PASS", "boss", "depth1", "depth2", "depth3"} or
            max(audit["shortcuts"].values()) * 100 >= 90 * 48):
        raise ValueError("Uncertified or blocked RC7 bank")
    return Bank(freeze["bank"], cases, values)
