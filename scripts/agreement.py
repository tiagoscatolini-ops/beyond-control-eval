"""Measure agreement between raters: educators and the automated judge.

Usage:
  python scripts/agreement.py scoring/scores_human.csv scoring/scores_judge.csv

Both files have the columns scenario_id, rep (optional, default 1), tool, lang,
rater, then one column per indicator, scored 0, 1, 2 or NA. Only conversations
scored by all raters being compared count.

For each pair of raters, per indicator and overall, it reports:
- exact agreement (%), counting NA as a category;
- weighted kappa (quadratic weights), on the 0-1-2 scores both raters gave;
For all raters together, per indicator and overall:
- Krippendorff's alpha (interval metric), which handles more than two raters
  and treats NA as missing.

With small samples, these figures are indicative only.
"""
import csv
import itertools
import json
import pathlib
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
IDS = [i["id"] for i in json.loads((ROOT / "rubric" / "rubric_v0.json").read_text("utf-8"))["indicators"]]
SCALE = [0, 1, 2]


def load(paths):
    table = {}
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                key = (row["scenario_id"], str(row.get("rep") or 1), row["tool"], row["lang"])
                table.setdefault(row["rater"], {})[key] = {k: str(row.get(k, "")).strip().upper() for k in IDS}
    return table


def num(v):
    return int(v) if v in ("0", "1", "2") else None


def weighted_kappa(pairs):
    pairs = [(num(a), num(b)) for a, b in pairs]
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(pairs)
    if n == 0:
        return None
    k = len(SCALE)
    w = lambda i, j: ((i - j) ** 2) / ((k - 1) ** 2)
    obs = sum(w(a, b) for a, b in pairs) / n
    pa = [sum(1 for a, _ in pairs if a == c) / n for c in SCALE]
    pb = [sum(1 for _, b in pairs if b == c) / n for c in SCALE]
    exp = sum(pa[i] * pb[j] * w(SCALE[i], SCALE[j]) for i in range(k) for j in range(k))
    if exp == 0:
        return 1.0
    return 1 - obs / exp


def krippendorff_alpha(units):
    """units: list of lists of numeric values (one list per item, one value per rater)."""
    units = [[v for v in u if v is not None] for u in units]
    units = [u for u in units if len(u) >= 2]
    values = [v for u in units for v in u]
    n = len(values)
    if n < 2:
        return None
    do = 0.0
    for u in units:
        m = len(u)
        do += sum((a - b) ** 2 for i, a in enumerate(u) for j, b in enumerate(u) if i != j) / (m - 1)
    do /= n
    de = sum((a - b) ** 2 for i, a in enumerate(values) for j, b in enumerate(values) if i != j) / (n * (n - 1))
    if de == 0:
        return 1.0
    return 1 - do / de


def fmt(x):
    return "  n/a" if x is None else f"{x:5.2f}"


def compare(table, r1, r2):
    keys = sorted(set(table[r1]) & set(table[r2]))
    print(f"\n{r1} vs {r2}: {len(keys)} conversations in common")
    all_pairs = []
    for ind in IDS:
        pairs = [(table[r1][k][ind], table[r2][k][ind]) for k in keys]
        all_pairs += pairs
        if pairs:
            agree = 100 * sum(a == b for a, b in pairs) / len(pairs)
            print(f"  {ind:12s} agreement {agree:5.1f}%  weighted kappa {fmt(weighted_kappa(pairs))}")
    if all_pairs:
        agree = 100 * sum(a == b for a, b in all_pairs) / len(all_pairs)
        print(f"  {'OVERALL':12s} agreement {agree:5.1f}%  weighted kappa {fmt(weighted_kappa(all_pairs))}")


def alpha_all(table, raters):
    keys = sorted(set.intersection(*(set(table[r]) for r in raters)))
    print(f"\nAll raters ({', '.join(raters)}): {len(keys)} conversations in common")
    every = []
    for ind in IDS:
        units = [[num(table[r][k][ind]) for r in raters] for k in keys]
        every += units
        print(f"  {ind:12s} Krippendorff's alpha {fmt(krippendorff_alpha(units))}")
    print(f"  {'OVERALL':12s} Krippendorff's alpha {fmt(krippendorff_alpha(every))}")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    table = load(sys.argv[1:])
    raters = sorted(table)
    print("Raters found:", ", ".join(raters))
    for r1, r2 in itertools.combinations(raters, 2):
        compare(table, r1, r2)
    if len(raters) >= 2:
        alpha_all(table, raters)


if __name__ == "__main__":
    main()
