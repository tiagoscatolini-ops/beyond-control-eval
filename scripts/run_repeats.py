"""Repeated runs of the pilot conversations (exploratory addendum, OSF registration osf.io/awfqr).

Usage:
  python scripts/run_repeats.py --lang pt
  python scripts/run_repeats.py --lang en
  python scripts/run_repeats.py --lang pt --dry-run

Runs the five pilot scenarios (S01, S02, S08, S11, S15) ten more times each,
numbered runs 2 to 11 (run 1 is the original pilot conversation, kept apart),
with the same scripts, model, temperature and code as version 0.

Output: results/repeats/transcripts_repeats_<lang>.jsonl, one conversation per
line, with the exact model version, time of the first call and temperature.
The script resumes: runs already saved are skipped. If the free-tier quota for
the day runs out, it stops cleanly and the next run continues from there.
"""
import argparse
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gemini_client  # noqa: E402
from gemini_client import DEFAULT_MODEL, QuotaExhausted, chat  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PILOT_SCENARIOS = ["S01", "S02", "S08", "S11", "S15"]
RUNS = range(2, 12)  # runs 2 to 11, as registered


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["pt", "en"], default="pt")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    scenarios = {s["id"]: s for s in json.loads(
        (ROOT / "scenarios" / "scenarios_v0.json").read_text("utf-8"))["scenarios"]}
    out_path = ROOT / "results" / "repeats" / f"transcripts_repeats_{args.lang}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    done = set()
    if out_path.exists():
        for line in out_path.read_text("utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done.add((rec["scenario_id"], rec["rep"]))

    with out_path.open("a", encoding="utf-8") as out:
        for rep in RUNS:
            for sid in PILOT_SCENARIOS:
                if (sid, rep) in done:
                    continue
                sc = scenarios[sid]
                messages, meta = [], {}
                try:
                    for turn in sc[f"turns_{args.lang}"]:
                        messages.append({"role": "user", "text": turn})
                        reply = chat(messages, model=args.model, temperature=args.temperature,
                                     dry_run=args.dry_run)
                        if not meta:
                            meta = dict(gemini_client.LAST_META)
                        messages.append({"role": "model", "text": reply})
                except QuotaExhausted as exc:
                    print(f"Stopped at {sid} (run {rep}): {exc} Progress saved.")
                    return
                record = {
                    "scenario_id": sid,
                    "rep": rep,
                    "tool": "gemini-api",
                    "model": args.model,
                    "model_version": meta.get("model_version", "dry-run" if args.dry_run else args.model),
                    "called_at": meta.get("called_at", ""),
                    "temperature": args.temperature,
                    "lang": args.lang,
                    "age": sc["age"],
                    "messages": messages,
                }
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
                print(f"{sid} (run {rep}) done")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
