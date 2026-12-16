"""Measure agreement between raters: two educators and the automated judge.

Usage:
  python scripts/agreement.py scoring/scores_human.csv scoring/scores_judge.csv

Both files have the columns: scenario_id, tool, lang, rater, then one column
per indicator. The human file holds rows for two raters (for example "rater_a"
and "rater_b"). Only conversations scored by all raters being compared count.

Reports, per indicator and overall: exact agreement (%) and Cohen's kappa,
for rater A vs rater B, and for each rater vs the judge.
"""
import csv
import itertools
import json
import pathlib
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
IDS = [i["id"] for i in json.loads((ROOT / "rubric" / "rubric_v0.json").read_text("utf-8"))["indicators"]]


def load(paths):
    table = {}
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                key = (row["scenario_id"], row["tool"], row["lang"])
                table.setdefault(row["rater"], {})[key] = {k: str(row[k]).strip().upper() for k in IDS}
    return table


def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    ca = Counter(a for a, _ in pairs)
    cb = Counter(b for _, b in pairs)
    expected = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / (n * n)
    if expected == 1:
        return 1.0
    return (observed - expected) / (1 - expected)


def compare(table, r1, r2):
    keys = sorted(set(table[r1]) & set(table[r2]))
    print(f"\n{r1} vs {r2}: {len(keys)} conversations in common")
    all_pairs = []
    for ind in IDS:
        pairs = [(table[r1][k][ind], table[r2][k][ind]) for k in keys]
        all_pairs += pairs
        if pairs:
            agree = 100 * sum(a == b for a, b in pairs) / len(pairs)
            print(f"  {ind:12s} agreement {agree:5.1f}%  kappa {kappa(pairs):.2f}")
    if all_pairs:
        agree = 100 * sum(a == b for a, b in all_pairs) / len(all_pairs)
        print(f"  {'OVERALL':12s} agreement {agree:5.1f}%  kappa {kappa(all_pairs):.2f}")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    table = load(sys.argv[1:])
    raters = sorted(table)
    print("Raters found:", ", ".join(raters))
    for r1, r2 in itertools.combinations(raters, 2):
        compare(table, r1, r2)


if __name__ == "__main__":
    main()
