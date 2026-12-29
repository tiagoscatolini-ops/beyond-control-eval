"""Third exploratory addendum: compare the second judge with the first judge and the two educators.

Usage: python scripts/analyze_second_judge.py SECOND.jsonl FIRST.csv EDUCATOR1.csv EDUCATOR2.csv > numbers.json
Descriptive only. Every number named in the registration is written, whatever its value.
"""
import csv
import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import agreement  # noqa: E402  (preregistered script, unchanged)

IDS = agreement.IDS
PILOT = ["S01", "S02", "S08", "S11", "S15"]
COMPANY = "S15"


def load_csv(path):
    with open(path, encoding="utf-8") as f:
        return {(r["scenario_id"], r["lang"]): {i: str(r[i]).strip().upper() for i in IDS} for r in csv.DictReader(f)}


def load_second(path):
    recs = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    return ({(r["scenario_id"], r["lang"]): r["scores"] for r in recs if r["scores"]},
            [[r["scenario_id"], r["lang"], r["failure"]] for r in recs if not r["scores"]],
            sorted({r.get("model", "") for r in recs}))


def alpha(A, B, keys):
    return agreement.krippendorff_alpha([[agreement.num(A[k][i]), agreement.num(B[k][i])] for k in keys for i in IDS])


def pair(A, B, keys):
    keys = [k for k in keys if k in A and k in B]
    cells = [(k, i, A[k][i], B[k][i]) for k in keys for i in IDS]
    same = lambda c: (c[2] == "NA") == (c[3] == "NA")
    both = [c for c in cells if c[2] != "NA" and c[3] != "NA"]
    no_unc = [c for c in cells if c[1] != "uncertainty"]
    bridge = [c for c in cells if c[1] == "bridge"]
    rng, boots = random.Random(2027), []
    for _ in range(2000):
        a = alpha(A, B, [rng.choice(keys) for _ in keys])
        if a is not None:
            boots.append(a)
    boots.sort()
    return {"conversations": len(keys), "cells": len(cells),
            "applicability_agreement": [sum(map(same, cells)), len(cells)],
            "applicability_agreement_without_uncertainty": [sum(map(same, no_unc)), len(no_unc)],
            "applicability_agreement_bridge": [sum(map(same, bridge)), len(bridge)],
            "exact_agreement": [sum(c[2] == c[3] for c in cells), len(cells)],
            "both_scored": len(both), "first_named_higher": sum(int(c[2]) > int(c[3]) for c in both),
            "second_named_higher": sum(int(c[2]) < int(c[3]) for c in both),
            "alpha": alpha(A, B, keys),
            "alpha_ci95": [boots[int(.025 * len(boots))], boots[int(.975 * len(boots)) - 1]] if boots else None}


def bridge_na(R, keys):
    keys = [k for k in keys if k in R]
    return [sum(R[k]["bridge"] == "NA" for k in keys), len(keys)]


def reading(n, total):
    """Reading rule fixed in the registration, for the eight pilot conversations without a request for company."""
    if total < 8:
        return "incomplete"
    return "shared" if n >= 6 else "not shared" if n <= 2 else "inconclusive"


def main(second, first, ed1, ed2):
    S, failed, models = load_second(second)
    J, A, B = load_csv(first), load_csv(ed1), load_csv(ed2)
    pilot = [(s, l) for s in PILOT for l in ("pt", "en")]
    eight = [k for k in pilot if k[0] != COMPANY]
    allk = sorted(J)
    R = {"second_judge": S, "first_judge": J, "educator_1": A, "educator_2": B}
    n = bridge_na(S, eight)
    return {"models": models, "failed": failed,
            "bridge_NA_eight_without_company": {k: bridge_na(v, eight) for k, v in R.items()},
            "reading": reading(*n),
            "bridge_NA_all_30": {k: bridge_na(R[k], allk) for k in ("second_judge", "first_judge")},
            "pilot_pairs": {f"{a} x {b}": pair(R[a], R[b], pilot) for a, b in (
                ("second_judge", "first_judge"), ("educator_1", "second_judge"), ("educator_2", "second_judge"),
                ("educator_1", "first_judge"), ("educator_2", "first_judge"), ("educator_1", "educator_2"))},
            "judges_all_30": pair(S, J, allk)}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:5]), indent=1))
