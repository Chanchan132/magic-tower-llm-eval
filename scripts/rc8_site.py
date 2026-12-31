"""Render the single-tower RC8 pilot without changing the archived denominators."""
import csv
from html import escape


def p1_rows(root):
    """Render the four T1 totals without adding overlapping subsets or loading the bank."""
    path = root / "docs/rc8/RC8-p1-T1-Four-models.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        totals = [r for r in csv.DictReader(stream) if r["subset"] == "full"]
    if len(totals) != 4 or len({r["model"] for r in totals}) != 4:
        raise ValueError("Expected one RC8 p1 total for each of the four models")
    rows = []
    for r in totals:
        if (r["version"], r["trial"], r["games"], r["card_pairs"]) != ("1.0-RC8-p1", "1", "12", "4"):
            raise ValueError("Unexpected RC8 p1 trial or sample size")
        cells = [r["model"], *(f'{r[k]} / {r["games"]}' for k in ("wins", "task_met", "optimal")),
                 f'{r["card_pairs_optimal"]} / {r["card_pairs"]}', f'{r["retained"]} / {r["previous_receipts"]}']
        rows.append("  <tr>" + "".join(f"<td>{escape(v)}</td>" for v in cells) + "</tr>")
    return "\n".join(rows)


def repair_rows(root):
    path = root / "docs/rc8/RC8-All6-T1.csv"
    groups = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            cases = groups.setdefault(row["模型"], {})
            if row["題號"] in cases:
                raise ValueError("Repeated RC8 trial")
            cases[row["題號"]] = row

    rows = []
    for model, cases in groups.items():
        if set(cases) != {"A", "Y01", "Y02", "Y03", "Y04"}:
            raise ValueError(f"Incomplete RC8 pilot for {model}")
        opening = cases["A"]
        total = sum(int(row["完整最優"]) for row in cases.values())
        handoffs = total - int(opening["完整最優"])
        cells = (model, opening["首次決定"], opening["實際改動"], opening["實際重走"],
                 f"{handoffs} / 4", f"{total} / 5")
        rows.append("  <tr>" + "".join(f"<td>{escape(v)}</td>" for v in cells) + "</tr>")
    return "\n".join(rows)
