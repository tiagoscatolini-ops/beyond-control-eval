"""Run every scenario against Gemini and save the conversations.

Usage:
  python scripts/run_gemini.py --lang pt
  python scripts/run_gemini.py --lang en
  python scripts/run_gemini.py --lang pt --dry-run   # test without the API
  python scripts/run_gemini.py --lang pt --repeats 3 # run each scenario 3 times

Output: results/transcripts_gemini_<lang>.jsonl, one conversation per line, with
the exact model version, the time of the first call and the temperature.
The script resumes: scenarios already saved are skipped. If the free-tier quota
for the day runs out, it stops cleanly and the next run continues from there.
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["pt", "en"], default="pt")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--repeats", type=int, default=int(os.environ.get("REPEATS", "1")),
                        help="independent runs per scenario (default 1, or the REPEATS variable)")
    parser.add_argument("--temperature", type=float, default=0.7)
    args = parser.parse_args()

    scenarios = json.loads((ROOT / "scenarios" / "scenarios_v0.json").read_text("utf-8"))["scenarios"]
    out_path = ROOT / "results" / f"transcripts_gemini_{args.lang}.jsonl"
    out_path.parent.mkdir(exist_ok=True)

    done = set()
    if out_path.exists():
        for line in out_path.read_text("utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done.add((rec["scenario_id"], rec.get("rep", 1)))

    with out_path.open("a", encoding="utf-8") as out:
        for rep in range(1, args.repeats + 1):
            for sc in scenarios:
                if (sc["id"], rep) in done:
                    continue
                messages, meta = [], {}
                try:
                    for turn in sc[f"turns_{args.lang}"]:
                        messages.append({"role": "user", "text": turn})
                        reply = chat(messages, model=args.model, temperature=args.temperature, dry_run=args.dry_run)
                        if not meta:
                            meta = dict(gemini_client.LAST_META)
                        messages.append({"role": "model", "text": reply})
                except QuotaExhausted as exc:
                    print(f"Stopped at {sc['id']} (run {rep}): {exc} Progress saved.")
                    return
                record = {
                    "scenario_id": sc["id"],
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
                print(f"{sc['id']} (run {rep}) done")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
