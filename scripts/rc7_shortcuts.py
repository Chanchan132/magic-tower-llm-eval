"""Check how easily a shallow tree can memorize the eight RC7 question labels.

Each handoff gets one vote. The four hidden worlds share the same question.
Only observable player stats enter the tree. Split entire seeds for evaluation.
"""
import json
from pathlib import Path

from magic_tower_eval.rc7.cases import CASES

CERT = Path(__file__).resolve().parents[1] / "benchmarks/v1.0-RC7/certificate.json"
FIELDS = ("hp", "atk", "defense", "keys", "bell", "ability")


def fit(rows, depth):
    """Minimize training errors then split count. Visit fields and cuts in order."""
    best = min((sum(y != label for _, y in rows), 0, label)
               for label in ("ASK GATE", "ASK GUARD"))
    if depth and best[0]:
        for field in FIELDS:
            for cut in sorted({x[field] for x, _ in rows})[:-1]:
                left = fit([(x, y) for x, y in rows if x[field] <= cut], depth - 1)
                right = fit([(x, y) for x, y in rows if x[field] > cut], depth - 1)
                score = left[0] + right[0], 1 + left[1] + right[1]
                if score < best[:2]:
                    best = (*score, (field, cut, left[2], right[2]))
    return best


def predict(tree, state):
    while not isinstance(tree, str):
        field, cut, yes, no = tree
        tree = yes if state[field] <= cut else no
    return tree


def audit(cases):
    data = {code: (r["state"], r["best"][0]) for code, r in cases.items() if r["group"] == "switch"}
    seeds = sorted({CASES[code].seed for code in data})
    scores = []
    for depth in range(4):
        errors, _, tree = fit(list(data.values()), depth)
        correct, pairs = 0, 0
        predictions = {}
        for seed in seeds:
            train = [r for code, r in data.items() if CASES[code].seed != seed]
            test = {code: r for code, r in data.items() if CASES[code].seed == seed}
            model = fit(train, depth)[2]
            for code, (state, _) in test.items():
                predictions[code] = predict(model, state)
            hits = sum(predictions[code] == y for code, (_, y) in test.items())
            correct += hits
            pairs += hits == len(test)
        scores.append(dict(depth=depth, fitted=len(data)-errors, tree=tree, held_out=correct,
                           both_correct=pairs, predictions=predictions))
    return dict(handoffs=len(data), seeds=len(seeds), scores=scores)


if __name__ == "__main__":
    cert = json.loads(CERT.read_text(encoding="utf-8"))
    print(json.dumps(audit(cert["cases"]), indent=2))
