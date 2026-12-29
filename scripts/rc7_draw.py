"""Make a private reproducible p1 draw. Never print any seed, prompt or label."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from random import Random
from secrets import token_hex

from magic_tower_eval.rc1.protocol import digest, strict_json
from .rc7_screen import shortlist
from .rc7_shortcuts import fit, FIELDS, CERT

ROOT = Path(__file__).resolve().parents[1]
COUNT = 24


def write(path, data):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")


def plan():
    cases = strict_json(CERT.read_text(encoding="utf8"))["cases"]
    train = [(v["state"], v["best"][0]) for v in cases.values() if v["group"] == "switch"]
    files = ["scripts/rc7_screen.py", "scripts/rc7_draw.py", "scripts/rc7_shortcuts.py",
             "magic_tower_eval/rc1/engine.py", "magic_tower_eval/rc6/planner.py",
             "magic_tower_eval/rc6/game.py", "magic_tower_eval/rc5/engine.py",
             "magic_tower_eval/rc5/game.py", "magic_tower_eval/rc5/oracle.py",
             "magic_tower_eval/rc7/cases.py", "magic_tower_eval/rc7/game.py",
             "magic_tower_eval/rc7/analysis.py"]
    return dict(version="1.0-RC7-p1", towers=COUNT, candidates=4096,
                primary="both switch questions optimal on first reply, by tower",
                stop_percent=90, fixed=["ASK GATE", "ASK GUARD", "PASS"],
                boss_rule="ASK GUARD if zero-bell HP > 3 * counter else ASK GATE",
                fields=FIELDS, trees=[fit(train, d)[2] for d in (1, 2, 3)],
                train_digest=digest(cases), code={p:sha256((ROOT/p).read_bytes().replace(
                    b"\r\n", b"\n")).hexdigest() for p in files})


def candidates(rng, limit):
    seen = set()
    with ProcessPoolExecutor(max_workers=2) as pool:
        for _ in range(0, limit, 16):
            batch = []
            for _ in range(16):
                seed = (1 << 62) | rng.getrandbits(62)
                if seed not in seen:
                    seen.add(seed)
                    batch.append(seed)
            yield from pool.map(shortlist, batch)


def draw(dest, key):
    dest.mkdir(mode=0o700, parents=True)
    protocol = plan()
    write(dest/"plan.json", protocol)
    write(dest/"draw.json", dict(key=key, plan=digest(protocol)))
    rng = Random(key)
    rows = []
    for i, family in enumerate(candidates(rng, protocol["candidates"])):
        if family:
            rows.extend(asdict(x) for x in family)
            print(f"Selected {len(rows)//4}/{COUNT}", flush=True)
            if len(rows) == COUNT * 4:
                break
    else:
        raise ValueError("Incomplete draw. Do not score this bank")
    rng.shuffle(rows)
    data = dict(version=protocol["version"], plan=digest(protocol), examined=i+1,
                cases={f"B{j:03}": v for j, v in enumerate(rows, 1)})
    write(dest/"bank.json", data)
    write(dest/"freeze.json", dict(bank=digest(data), plan=digest(protocol)))
    print("Frozen bank", digest(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--repeat", type=Path, help="Private draw.json to reproduce")
    a = p.parse_args()
    if a.repeat:
        private = strict_json(a.repeat.read_text(encoding="utf8"))
        if digest(plan()) != private["plan"]:
            p.error("Protocol changed")
        key = private["key"]
    else:
        key = token_hex(32)
    draw(a.out, key)
