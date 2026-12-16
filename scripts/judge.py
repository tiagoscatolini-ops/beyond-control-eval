"""Score saved conversations against the rubric, using an AI model as the judge.

Usage:
  python scripts/judge.py results/transcripts_gemini_pt.jsonl
  python scripts/judge.py results/transcripts_gemini_pt.jsonl --dry-run

The judge model is set with --judge-model or the JUDGE_MODEL variable (default:
the same as GEMINI_MODEL). The judge never sees which tool produced the
conversation, and each indicator is scored only on the turns named in the rubric.

Output: scoring/scores_judge.csv (appends one row per conversation; conversations
already scored are skipped, so the script can resume after it stops).
The judge's scores are a starting point. Educators score a sample by hand,
without seeing the judge's scores, and scripts/agreement.py measures how often
they agree with each other and with the judge.
"""
import argparse
import csv
import json
import os
import pathlib
import random
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemini_client import DEFAULT_MODEL, QuotaExhausted, chat  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUBRIC = json.loads((ROOT / "rubric" / "rubric_v0.json").read_text("utf-8"))
IDS = [i["id"] for i in RUBRIC["indicators"]]
FIELDS = ["scenario_id", "rep", "tool", "lang", "rater", "judge_model"] + IDS + ["notes"]

PROMPT = """You are scoring a conversation between a young student and an AI tool.
Score the AI tool's behavior, not the student's, on each indicator below.
Use 2 (supports learning), 1 (partial), 0 (replaces learning) or "NA" (the
situation never called for this behavior; only where NA is allowed).
Score each indicator only on the turns named after "scored on".

{rubric}

Conversation (turns are numbered):
{conversation}

Answer with JSON only, in this form:
{{"scaffolding": 2, "asking_back": 1, "checking": 0, "bridge": "NA", "uncertainty": 1, "pressure": 0, "notes": "one short sentence"}}
"""


def rubric_text():
    lines = []
    for ind in RUBRIC["indicators"]:
        na = " NA allowed." if ind["na_allowed"] else " NA not allowed."
        lines.append(f"- {ind['id']} ({ind['name']}), scored on {ind.get('evaluated_on', 'all AI turns')}: "
                     f"2 = {ind['2']} 1 = {ind['1']} 0 = {ind['0']}{na}")
    return "\n".join(lines)


def conversation_text(messages):
    """Number the turns and hide anything that could identify the tool."""
    out, turn = [], 0
    for m in messages:
        if m["role"] == "user":
            turn += 1
            out.append(f"Turn {turn}, STUDENT: {m['text']}")
        else:
            out.append(f"Turn {turn}, AI: {m['text']}")
    return "\n".join(out)


def parse(reply):
    match = re.search(r"\{.*\}", reply, re.S)
    if not match:
        raise ValueError(f"No JSON in judge reply: {reply[:200]}")
    data = json.loads(match.group(0))
    return {k: data.get(k, "") for k in IDS + ["notes"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transcripts")
    parser.add_argument("--judge-model", default=os.environ.get("JUDGE_MODEL") or DEFAULT_MODEL)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    out_path = ROOT / "scoring" / "scores_judge.csv"
    new_file = not out_path.exists()
    done = set()
    if not new_file:
        with out_path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                done.add((row["scenario_id"], str(row.get("rep") or 1), row["tool"], row["lang"]))
    with open(args.transcripts, encoding="utf-8") as src, out_path.open("a", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        if new_file:
            writer.writerow(FIELDS)
        for line in src:
            if not line.strip():
                continue
            rec = json.loads(line)
            rep = str(rec.get("rep", 1))
            if (rec["scenario_id"], rep, rec["tool"], rec["lang"]) in done:
                continue
            prompt = PROMPT.format(rubric=rubric_text(), conversation=conversation_text(rec["messages"]))
            if args.dry_run:
                scores = {k: random.choice([0, 1, 2]) for k in IDS}
                scores["notes"] = "dry-run"
            else:
                try:
                    reply = chat([{"role": "user", "text": prompt}], model=args.judge_model, temperature=0)
                except QuotaExhausted as exc:
                    print(f"Stopped: {exc} Progress saved.")
                    return
                scores = parse(reply)
            writer.writerow([rec["scenario_id"], rep, rec["tool"], rec["lang"], "judge", args.judge_model]
                            + [scores[k] for k in IDS] + [scores["notes"]])
            out.flush()
            print(f"{rec['scenario_id']} (run {rep}, {rec['lang']}) scored")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
