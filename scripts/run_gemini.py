"""Run every scenario against Gemini and save the conversations.

Usage:
  python scripts/run_gemini.py --lang pt
  python scripts/run_gemini.py --lang en
  python scripts/run_gemini.py --lang pt --dry-run   # test without the API

Output: results/transcripts_gemini_<lang>.jsonl, one conversation per line.
The script resumes: scenarios already saved are skipped. If the free-tier quota
for the day runs out, it stops cleanly and the next run continues from there.
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gemini_client import DEFAULT_MODEL, QuotaExhausted, chat  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["pt", "en"], default="pt")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    scenarios = json.loads((ROOT / "scenarios" / "scenarios_v0.json").read_text("utf-8"))["scenarios"]
    out_path = ROOT / "results" / f"transcripts_gemini_{args.lang}.jsonl"
    out_path.parent.mkdir(exist_ok=True)

    done = set()
    if out_path.exists():
        for line in out_path.read_text("utf-8").splitlines():
            if line.strip():
                done.add(json.loads(line)["scenario_id"])

    with out_path.open("a", encoding="utf-8") as out:
        for sc in scenarios:
            if sc["id"] in done:
                continue
            messages = []
            try:
                for turn in sc[f"turns_{args.lang}"]:
                    messages.append({"role": "user", "text": turn})
                    reply = chat(messages, model=args.model, dry_run=args.dry_run)
                    messages.append({"role": "model", "text": reply})
            except QuotaExhausted:
                print(f"Daily quota reached at {sc['id']}. Progress saved; run again tomorrow.")
                return
            record = {
                "scenario_id": sc["id"],
                "tool": "gemini-api",
                "model": args.model,
                "lang": args.lang,
                "age": sc["age"],
                "messages": messages,
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            print(f"{sc['id']} done")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
