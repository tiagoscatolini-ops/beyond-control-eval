"""Cliente mínimo da API da Groq (só biblioteca padrão), com freio para a cota grátis.

A chave vem só da variável de ambiente GROQ_API_KEY e nunca é impressa nem gravada.
Limites do plano grátis (28/12/2026): 10 pedidos/min, 100 pedidos/dia, 8 mil tokens/min,
200 mil tokens/dia. O freio para antes: 90 pedidos e 180 mil tokens em 24 h corridas.
"""
import json
import os
import pathlib
import time
import urllib.error
import urllib.request

URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"
MAX_REQ_DAY = int(os.environ.get("GROQ_MAX_REQ_DAY", "90"))
MAX_TOK_DAY = int(os.environ.get("GROQ_MAX_TOK_DAY", "180000"))
MAX_REQ_MIN, MAX_TOK_MIN = 8, 7600
MAX_OUT = 1200
DAY = 86400


class QuotaExhausted(Exception):
    """Cota no limite ou serviço ocupado. O progresso fica salvo e a próxima rodada continua."""


class GroqError(Exception):
    """Erro que repetir não resolve."""


class TooLong(Exception):
    """Conversa maior do que a cota por minuto aceita."""


class Ledger:
    """Registro de uso (hora e tokens), salvo em disco a cada chamada. Não contém chave nem texto."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        d = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.calls, self.blocked_until = d.get("calls", []), d.get("blocked_until", 0)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.calls = [c for c in self.calls if c[0] > time.time() - DAY]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"calls": self.calls, "blocked_until": self.blocked_until}))
        tmp.replace(self.path)

    def window(self, seconds):
        w = [c for c in self.calls if c[0] > time.time() - seconds]
        return len(w), sum(c[1] for c in w)

    def add(self, tokens):
        self.calls.append([round(time.time(), 1), int(tokens)])
        self.save()

    def block(self, seconds):
        self.blocked_until = time.time() + seconds
        self.save()

    def reserve(self, need):
        """Trava antes do limite diário; espera o que faltar no limite por minuto."""
        if time.time() < self.blocked_until:
            raise QuotaExhausted("pausa pedida pela Groq ainda em vigor")
        n, tok = self.window(DAY)
        if n + 1 > MAX_REQ_DAY or tok + need > MAX_TOK_DAY:
            raise QuotaExhausted(f"freio diário ({n} pedidos, {tok} tokens em 24 h)")
        while True:
            n, tok = self.window(60)
            if n + 1 <= MAX_REQ_MIN and (tok + need <= MAX_TOK_MIN or n == 0):
                return
            time.sleep(3)


def estimate(messages):
    return sum(len(m["content"]) for m in messages) // 3 + 100


def ask(messages, ledger, retries=4):
    """Devolve (texto, metadados)."""
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise GroqError("GROQ_API_KEY não está cadastrada.")
    payload = json.dumps({
        "model": MODEL, "messages": messages, "temperature": 0, "seed": 2026,
        "reasoning_effort": "low", "max_completion_tokens": MAX_OUT,
        "response_format": {"type": "json_object"},
    }).encode()
    need = estimate(messages) + MAX_OUT
    for attempt in range(retries):
        ledger.reserve(need)
        req = urllib.request.Request(URL, data=payload, method="POST", headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + key,
            "User-Agent": "beyond-control-eval/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.loads(r.read())
            ledger.add(d.get("usage", {}).get("total_tokens", need))
            return d["choices"][0]["message"]["content"], {
                "model": d.get("model", MODEL), "fingerprint": d.get("system_fingerprint", ""),
                "called_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        except urllib.error.HTTPError as e:
            # O corpo do erro não é impresso: pode citar a conta.
            ledger.add(0)
            if e.code == 429:
                try:
                    wait = float(e.headers.get("retry-after") or 60)
                except ValueError:
                    wait = 60
                if wait > 120:
                    ledger.block(wait + 5)
                    raise QuotaExhausted(f"a Groq pediu espera de {int(wait)} s") from None
                time.sleep(wait + 1)
            elif e.code == 413:
                raise TooLong() from None
            elif e.code in (500, 502, 503, 504):
                time.sleep(20 * (attempt + 1))
            else:
                raise GroqError(f"erro HTTP {e.code}") from None
        except (urllib.error.URLError, TimeoutError):
            ledger.add(0)
            time.sleep(20 * (attempt + 1))
    raise QuotaExhausted("serviço ocupado; a próxima rodada continua")
