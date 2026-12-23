"""Keyword search (BM25), embedding search and their fusion."""
import hashlib
import json
import math
import os
import re
import threading
import urllib.request

import numpy as np

from . import config

STOP = set("""a an and are as at be been but by can could did do does for from had has have he her
him his how i if in into is it its me my no not of on or our she so than that the their them then
there these they this to was we were what when where which who whom why will with would you
your about also am any all some just more most other such only own same s t don should now""".split())
# numpy's matrix product can spin forever when called from several threads at once (seen 2026-12-22)
NP_LOCK = threading.Lock()
TOKEN = re.compile(r"[a-z0-9_]+")


def tokens(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 1]


def record_tokens(r):
    # ask counted twice, first 6,000 characters of answer, and session name
    return tokens(r["ask"]) * 2 + tokens(r["answer"][:6000]) + tokens(r["session_name"])


class BM25:
    def __init__(self, records, k1=1.2, b=0.75):
        self.ids = [r["id"] for r in records]
        self.k1, self.b = k1, b
        self.post = {}
        self.len = np.zeros(len(records))
        for i, r in enumerate(records):
            tf = {}
            for t in record_tokens(r):
                tf[t] = tf.get(t, 0) + 1
            self.len[i] = sum(tf.values())
            for t, n in tf.items():
                self.post.setdefault(t, []).append((i, n))
        self.avg = float(self.len.mean()) if len(records) else 1.0
        self.n = len(records)

    def search(self, query, k=8):
        score = {}
        for t in set(tokens(query)):
            pl = self.post.get(t)
            if not pl:
                continue
            idf = math.log(1 + (self.n - len(pl) + 0.5) / (len(pl) + 0.5))
            for i, tf in pl:
                d = tf + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg)
                score[i] = score.get(i, 0.0) + idf * tf * (self.k1 + 1) / d
        top = sorted(score.items(), key=lambda x: (-x[1], x[0]))[:k]
        return [(self.ids[i], s) for i, s in top]


# ---------------------------------------------------------------- embeddings

def _fake_vec(text, dim=256):
    """Dry-run stand-in: hashed bag of words. No model call."""
    v = np.zeros(dim, dtype=np.float32)
    for t in tokens(text):
        h = int(hashlib.md5(t.encode()).hexdigest()[:8], 16)
        v[h % dim] += 1.0 if (h >> 9) & 1 else -1.0
    return v


def _ollama(texts):
    body = json.dumps({"model": config.EMBED_MODEL, "input": texts, "truncate": True}).encode()
    req = urllib.request.Request(config.OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    return np.array(json.load(urllib.request.urlopen(req, timeout=600))["embeddings"], dtype=np.float32)


def embed(texts, kind, fake=False):
    if fake:
        return np.stack([_fake_vec(t) for t in texts]) if texts else np.zeros((0, 256), np.float32)
    prefix = "search_query: " if kind == "query" else "search_document: "
    out = []
    for i in range(0, len(texts), 64):
        out.append(_ollama([prefix + t for t in texts[i:i + 64]]))
    return np.concatenate(out) if out else np.zeros((0, 768), np.float32)


def record_text(r):
    return f"{r['session_name']}\n{r['ask'][:1500]}\n{r['answer'][:2500]}"


class Dense:
    """Embeddings for a corpus, cached in the data folder (one .npy per corpus)."""

    def __init__(self, corpus, fake=False):
        self.ids = [r["id"] for r in corpus.records]
        self.fake = fake
        d = config.CACHE / ("emb-fake" if fake else f"emb-{config.EMBED_MODEL}")
        d.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha1((corpus.name + str(len(self.ids))).encode()).hexdigest()[:16]
        path = d / f"{key}.npy"
        if path.exists():
            self.m = np.load(path)
        else:
            self.m = embed([record_text(r) for r in corpus.records], "doc", fake)
            self.m /= np.linalg.norm(self.m, axis=1, keepdims=True) + 1e-9
            tmp = path.with_name(f"tmp-{os.getpid()}-{threading.get_ident()}-{path.name}")
            np.save(tmp, self.m)
            os.replace(tmp, path)  # atomic: another process may be looking for this file

    def search(self, query, k=8):
        if not self.ids:
            return []
        q = embed([query], "query", self.fake)[0]
        with NP_LOCK:
            s = self.m @ (q / (np.linalg.norm(q) + 1e-9))
            top = np.argsort(-s)[:k]
        return [(self.ids[i], float(s[i])) for i in top]


def hybrid(bm25, dense, query, k=8, depth=100, c=60):
    """Reciprocal rank fusion of keyword and embedding results."""
    score = {}
    for hits in (bm25.search(query, depth), dense.search(query, depth)):
        for rank, (rid, _) in enumerate(hits):
            score[rid] = score.get(rid, 0.0) + 1.0 / (c + rank + 1)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:k]
