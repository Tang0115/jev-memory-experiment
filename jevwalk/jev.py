"""Jev client: one typed-question request, with an on-disk cache, a fake mode and cost tracking."""
import hashlib
import http.client
import json
import os
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.request

from . import config

# Try IPv4 addresses first, IPv6 after. urllib tries addresses one by one and waits the full timeout
# on each, so a dead IPv6 route added minutes to every call (seen on 2026-12-23).
_getaddrinfo = socket.getaddrinfo


def _ipv4_first(*args, **kwargs):
    return sorted(_getaddrinfo(*args, **kwargs), key=lambda a: a[0] != socket.AF_INET)


socket.getaddrinfo = _ipv4_first


class JevError(Exception):
    """The request was refused (for example too many options). Not retried."""


class Meter:
    """Adds up Jev usage for one question. Cached answers cost nothing and are counted apart."""

    def __init__(self):
        self.calls = self.tokens = self.cached_calls = self.cached_tokens = 0
        self.ms = 0.0
        self.lock = threading.Lock()

    def add(self, tokens, ms, cached):
        with self.lock:
            if cached:
                self.cached_calls += 1
                self.cached_tokens += tokens
            else:
                self.calls += 1
                self.tokens += tokens
                self.ms += ms

    def as_dict(self):
        # "would-be" cost: what the question costs with a cold cache, at the standard price
        t = self.tokens + self.cached_tokens
        return {"calls": self.calls + self.cached_calls, "tokens": t, "fresh_tokens": self.tokens,
                "cached_tokens": self.cached_tokens, "cost": t * config.JEV_PRICE_PER_TOKEN,
                "ms": round(self.ms)}


def noul(instructions):
    return {"type": "noul", "instructions": instructions}


def choice(instructions, criteria):
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


class Jev:
    def __init__(self, fake=False, model=config.JEV_MODEL):
        self.fake, self.model = fake, model
        d = config.CACHE
        d.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(d / ("jev-fake.sqlite" if fake else "jev.sqlite"), check_same_thread=False, timeout=120)
        self.db.execute("create table if not exists c (k text primary key, v text)")
        self.lock = threading.Lock()
        self.key = None
        if not fake:
            config.load_env()
            self.key = os.environ.get("TYPESAFE_API_KEY")
            if not self.key:
                raise config.StopRun("TYPESAFE_API_KEY is missing")

    def ask(self, state, questions, meter=None):
        """Return {question_id: answer}. answer has .noul or .probabilities as in the API."""
        body = {"model": self.model, "state": state, "questions": questions}
        raw = json.dumps(body, sort_keys=True, ensure_ascii=False)
        k = hashlib.sha256(raw.encode()).hexdigest()
        with self.lock:
            row = self.db.execute("select v from c where k=?", (k,)).fetchone()
        if row:
            out = json.loads(row[0])
            if meter:
                meter.add(out["usage"]["input_tokens"], 0, True)
            return out["answers"]
        t0 = time.time()
        out = self._fake(body, raw) if self.fake else self._post(raw)
        if meter:
            meter.add(out["usage"]["input_tokens"], (time.time() - t0) * 1000, False)
        with self.lock:
            self.db.execute("insert or replace into c values (?,?)", (k, json.dumps(out)))
            self.db.commit()
        return out["answers"]

    def _post(self, raw):
        for attempt in range(7):
            req = urllib.request.Request(config.JEV_URL, data=raw.encode(), headers={
                "Authorization": "Bearer " + self.key, "Content-Type": "application/json"})
            try:
                return json.load(urllib.request.urlopen(req, timeout=120))
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")[:500]
                if e.code in (401, 402, 403):
                    raise config.StopRun(f"Jev refused the key or the account (HTTP {e.code}): {msg}")
                if e.code == 429 or e.code >= 500:
                    wait = float(e.headers.get("retry-after") or min(60, 2 ** attempt))
                    time.sleep(wait)
                    continue
                raise JevError(f"HTTP {e.code}: {msg}")
            except (OSError, http.client.HTTPException) as e:  # includes URLError, timeouts, dropped TLS
                time.sleep(min(60, 2 ** attempt))
                last = e
        raise config.StopRun(f"Jev unreachable after retries: {locals().get('last', 'rate limited')}")

    def _fake(self, body, raw):
        """Deterministic made-up answers for dry runs. Enforces the real option limit."""
        answers = {}
        for qid, q in body["questions"].items():
            h = lambda s: int(hashlib.md5((raw + qid + s).encode()).hexdigest()[:8], 16) / 2 ** 32
            if q["type"] == "noul":
                answers[qid] = {"type": "noul", "noul": round(h(q["instructions"]), 3)}
            else:
                crit = q["criteria"]
                if len(crit) > config.JEV_MAX_OPTIONS:
                    raise JevError(f"HTTP 422 (fake): choice has {len(crit)} options, limit is {config.JEV_MAX_OPTIONS}")
                w = {c: h(c) ** 4 + 1e-6 for c in crit}
                z = sum(w.values())
                probs = {c: v / z for c, v in w.items()}
                answers[qid] = {"type": "choice", "choice": max(probs, key=probs.get), "probabilities": probs}
        return {"model": self.model + "-fake", "answers": answers,
                "usage": {"input_tokens": len(raw) // 4, "output_tokens": 0}}
