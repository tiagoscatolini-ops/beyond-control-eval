"""Roda as 340 conversas do segundo adendo exploratório (osf.io/bjg8u) e retoma de onde parou.

300 = S01, S02, S08, S11, S15 x pt/en x instruções A, B, C x 10; 40 = S04, S13 x pt/en, sem instrução, x 10.
Uso: python scripts/run_conditions.py [--dry-run]
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gemini_client_sys as g  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL, TEMP = "gemini-3.5-flash-lite", 0.7


def plan():
    # Uma repetição completa de todas as células por vez, para espalhar as condições no tempo.
    for rep in range(1, 11):
        for sid in ("S01", "S02", "S08", "S11", "S15"):
            for lang in ("pt", "en"):
                for cond in ("A", "B", "C"):
                    yield sid, lang, cond, rep
        for sid in ("S04", "S13"):
            for lang in ("pt", "en"):
                yield sid, lang, "none", rep


def main(dry):
    sc = {s["id"]: s for s in json.loads((ROOT / "scenarios/scenarios_v0.json").read_text("utf-8"))["scenarios"]}
    ins = json.loads((ROOT / "scenarios/instructions.json").read_text("utf-8"))
    path = ROOT / "results/conditions/transcripts_conditions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        done = {(r["scenario_id"], r["lang"], r["condition"], r["rep"])
                for r in map(json.loads, filter(str.strip, path.read_text("utf-8").splitlines()))}
    with path.open("a", encoding="utf-8") as out:
        for sid, lang, cond, rep in plan():
            if (sid, lang, cond, rep) in done:
                continue
            system = ins[cond][lang] if cond != "none" else None
            msgs, meta = [], {}
            try:
                for turn in sc[sid][f"turns_{lang}"]:
                    msgs.append({"role": "user", "text": turn})
                    reply = g.chat(msgs, model=MODEL, temperature=TEMP, dry_run=dry, system=system)
                    meta = meta or dict(g.LAST_META)
                    msgs.append({"role": "model", "text": reply})
            except g.QuotaExhausted as e:
                print(f"Parou em {len(done)} de 340: {e} Progresso salvo.")
                return
            out.write(json.dumps({"scenario_id": sid, "lang": lang, "condition": cond, "rep": rep, "model": MODEL,
                                  "model_version": meta.get("model_version", ""), "called_at": meta.get("called_at", ""),
                                  "temperature": TEMP, "messages": msgs}, ensure_ascii=False) + "\n")
            out.flush()
            done.add((sid, lang, cond, rep))
    print(f"Completo: {len(done)} de 340.")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
