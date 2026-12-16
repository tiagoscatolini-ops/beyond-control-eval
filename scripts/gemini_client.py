"""Minimal Gemini client using only the Python standard library.

Set GEMINI_API_KEY in your environment. Set GEMINI_MODEL to choose the model
(check the model names your key can use in Google AI Studio).
"""
import json
import os
import time
import urllib.error
import urllib.request

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
# Pause between calls, in seconds. The default (7 s) keeps under 10 requests
# per minute, which fits the free tier of the Gemini API.
PAUSE = float(os.environ.get("GEMINI_PAUSE", "7"))
QUOTA_FLAG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".quota_exhausted")


class QuotaExhausted(Exception):
    """The daily quota is used up or the service stays busy. Progress is kept; the next run continues."""


def chat(messages, model=None, temperature=0.7, dry_run=False, retries=6):
    """Send a conversation and return the model's reply as text.

    messages: list of {"role": "user" | "model", "text": str}

    Temporary errors (rate limit 429, server busy 500/502/503/504, network)
    are retried with growing waits. If they persist, QuotaExhausted is raised:
    the scripts then save their progress and stop, and the next run continues.
    """
    if dry_run:
        last = messages[-1]["text"]
        return f"[dry-run reply to: {last[:60]}]"

    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set.")

    body = {
        "contents": [
            {"role": m["role"], "parts": [{"text": m["text"]}]} for m in messages
        ],
        "generationConfig": {"temperature": temperature},
    }
    url = API_URL.format(model=model or DEFAULT_MODEL)
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    waits = [30, 60, 120, 180, 240]
    for attempt in range(retries):
        time.sleep(PAUSE)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except urllib.error.HTTPError as err:
            if err.code not in (429, 500, 502, 503, 504):
                raise SystemExit(f"Gemini call failed: {err} {err.read().decode('utf-8', 'ignore')[:300]}")
            reason = "Rate limit reached" if err.code == 429 else f"Server busy ({err.code})"
        except (urllib.error.URLError, TimeoutError, KeyError) as err:
            reason = f"Temporary error ({err})"
        if attempt < retries - 1:
            wait = waits[min(attempt, len(waits) - 1)]
            print(f"{reason}, waiting {wait} s...", flush=True)
            time.sleep(wait)
    open(QUOTA_FLAG, "w").close()
    raise QuotaExhausted(f"{reason}; stopping for now.")
