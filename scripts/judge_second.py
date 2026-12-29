"""Score the 30 version-0 conversations with a second judge, from another provider.

Third exploratory addendum (registered on OSF before the first call).
Usage: python scripts/judge_second.py            # resumes where it stopped

Same rubric, same prompt and same conversation text as the first judge: they are
imported from judge.py, not copied. Only the model changes (GPT-OSS 120B, OpenAI,
through the Groq API, temperature 0). One call per conversation. A reply that is
not valid JSON with the six scores is requested once more; if it fails again, the
conversation is saved as failed and reported. No score of any other rater is read.

Output: results/second_judge/scores_second_judge.jsonl, one line per conversation,
with the scores, the raw reply, the model name returned by the API and the time.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from groq_client import MODEL, GroqError, Ledger, QuotaExhausted, TooLong, ask  # noqa: E402
from judge import IDS, PROMPT, conversation_text, rubric_text  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = [ROOT / "results" / f"transcripts_gemini_{lang}.jsonl" for lang in ("pt", "en")]
OUT = ROOT / "results" / "second_judge" / "scores_second_judge.jsonl"
# The same usage file as the second addendum: both share one daily quota.
USAGE = ROOT / "results" / "classification" / "usage.json"
TOTAL = 30


def parse_scores(reply):
    """Return the six scores as text ("0", "1", "2" or "NA"), or None if any is missing or invalid."""
    try:
        data = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
    except ValueError:
        return None
    scores = {k: str(data.get(k, "")).strip().upper() for k in IDS}
    return scores if all(v in ("0", "1", "2", "NA") for v in scores.values()) else None


def main(sources=SRC, out_path=OUT, usage=USAGE):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_path.exists():
        done = {(r["scenario_id"], r["lang"]) for r in map(json.loads, out_path.read_text("utf-8").splitlines())}
    ledger = Ledger(usage)
    with out_path.open("a", encoding="utf-8") as out:
        for path in sources:
            for line in path.read_text("utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                key = (rec["scenario_id"], rec["lang"])
                if rec.get("rep", 1) != 1 or key in done:
                    continue
                prompt = PROMPT.format(rubric=rubric_text(), conversation=conversation_text(rec["messages"]))
                scores, meta, replies, reason = None, {}, [], ""
                try:
                    for _ in range(2):
                        text, meta = ask([{"role": "user", "content": prompt}], ledger)
                        replies.append(text or "")
                        scores = parse_scores(replies[-1])
                        if scores:
                            break
                    else:
                        reason = "invalid reply twice"
                except TooLong:
                    reason = "too long for the service"
                except QuotaExhausted as exc:
                    print(f"Stopped: {exc}. {len(done)} of {TOTAL} saved.")
                    return 0
                except GroqError as exc:
                    print(f"Stopped: {exc}. {len(done)} of {TOTAL} saved.")
                    return 1
                out.write(json.dumps({"scenario_id": key[0], "lang": key[1], "rep": 1, "rater": "second_judge",
                                      "requested_model": MODEL, **meta, "scores": scores,
                                      "failure": reason, "raw_replies": replies}, ensure_ascii=False) + "\n")
                out.flush()
                done.add(key)
                print(f"{key[0]} ({key[1]}) " + ("scored" if scores else "failed: " + reason))
    print(f"Complete: {len(done)} of {TOTAL}." if len(done) >= TOTAL else f"{len(done)} of {TOTAL} saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
