"""Local page that shows the context graph of one benchmark log and plays a search through it.

  python3 -m jevwalk.viz --bench lme  --size S [--qid 86f00804] [--port 8765]
  python3 -m jevwalk.viz --bench herb --size A [--qid ActionGenie:a9]

Then open http://localhost:8765

Display only. The walk (walk.py) and GX (methods.py) run unchanged; this file calls them, then
streams the trace they return. Nothing is written to results/. Standard library only (plus what
the search code itself needs).

Endpoints
  GET /graph                 {meta, nodes, edges}
  GET /node?id=              {node, content, groups}
  GET /search?k=8&q=         plain keyword (BM25) results
  GET /ask?q=&steps=16&enough=0.7&answer=1&method=W70|WS70|GX|K8[&qid=]   server-sent events
  GET /replay?qid=&method=   a recorded benchmark run as the same events, plus its grade
"""
import argparse
import json
import mimetypes
import sqlite3
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, data, llm
from .jev import Jev, JevError, Meter
from .methods import METHODS, Ctx
from .walk import walk

VIZ = config.ROOT / "viz"
DEFAULT_QID = {"lme": "edced276", "herb": "AutoTuneForce:a6"}  # version 2 right; on the first, version 1 was wrong
REPLAY_METHODS = ("V2", "GX", "W70", "WS70", "K8")
GRADED_ONLY = ("AG", "AS", "FC")  # agents and the whole log in one prompt: graded, but no steps to replay
BENCH_NAME = {"lme": "LongMemEval", "herb": "HERB"}
SIZE_NAME = {"S": "small log", "M": "large log", "A": "small log", "B": "large log"}
# Every one of these trace events follows exactly one Jev request inside walk().
CALL_EVENTS = ("start", "expand", "accept", "reject", "check")
# Section titles in the Details tab, by link type and the type of the node at the other end.
GROUP_TITLE = {
    ("record-in-session", "record"): "Records", ("record-in-session", "session"): "Session",
    ("person-asked-record", "person"): "People", ("person-asked-record", "record"): "Records",
    ("person-opened-session", "person"): "Opened by", ("person-opened-session", "session"): "Sessions opened",
    ("session-landed-in-pr", "pr"): "Pull request", ("session-landed-in-pr", "session"): "Session",
    ("record-topic", "topic"): "Topics", ("record-topic", "record"): "Records on this topic",
    ("session-topic", "topic"): "Topics", ("session-topic", "session"): "Sessions on this topic",
    ("person-topic", "topic"): "Topics", ("person-topic", "person"): "People",
    ("record-touched-file", "file"): "Files", ("record-touched-file", "record"): "Records",
}


class CacheOnlyJev(Jev):
    """Used when the key is missing: answers already in the cache still work, new requests stop."""

    def __init__(self):
        self.fake, self.model, self.key = False, config.JEV_MODEL, None
        self.db = sqlite3.connect(config.CACHE / "jev.sqlite", check_same_thread=False, timeout=120)
        self.db.execute("create table if not exists c (k text primary key, v text)")
        self.lock = threading.Lock()

    def _post(self, raw):
        raise config.StopRun("The Jev key is missing (TYPESAFE_API_KEY in .env)")


class Tap:
    """Passes every request to the real Jev client and notes its size, cost and time.
    walk() and gx() receive this in place of the client; their behaviour is unchanged."""

    def __init__(self, jev, seen=None):
        self.jev, self.model, self.calls, self.seen = jev, jev.model, [], seen

    def ask(self, state, questions, meter=None):
        m, t0 = Meter(), time.time()
        out = self.jev.ask(state, questions, m)
        cached = m.cached_calls > 0
        tokens = m.cached_tokens if cached else m.tokens
        if meter:
            meter.add(tokens, m.ms, cached)
        self.calls.append({"tokens": tokens, "cost": tokens * config.JEV_PRICE_PER_TOKEN,
                           "ms": round((time.time() - t0) * 1000), "cached": cached})
        if self.seen:
            self.seen(self, state, out)
        return out


ROWS = {}


def read_rows(bench, size, method):
    """Saved benchmark rows by question id, read again only when the file has changed."""
    p = config.RESULTS / "rows" / f"{bench}_{size}_{method}.jsonl"
    if not p.exists():
        return {}
    st = p.stat()
    key = (st.st_mtime, st.st_size)
    hit = ROWS.get(p)
    if hit and hit[0] == key:
        return hit[1]
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            try:  # a run may be appending right now: skip a half-written last line
                r = json.loads(line)
                out[r["qid"]] = r
            except Exception:
                continue
    ROWS[p] = (key, out)
    return out


class App:
    def __init__(self, bench, size, qid, no_key=False):
        self.bench, self.size = bench, size
        qs = {q["qid"]: q for q in data.questions(bench)}
        if qid not in qs:
            raise SystemExit(f"Unknown question id for {bench}: {qid}")
        self.q0 = qs[qid]
        self.corpus, self.gold = data.load_corpus(self.q0, size)
        # same log = same corpus key (LongMemEval: one question per log; HERB: one product)
        self.questions = [q for q in qs.values() if q["corpus_key"] == self.q0["corpus_key"]]
        self.qs = {q["qid"]: q for q in self.questions}
        self.has_key, self.note = True, ""
        try:
            if no_key:
                raise config.StopRun("key switched off for testing")
            self.jev = Jev()
        except config.StopRun:
            self.has_key = False
            self.jev = CacheOnlyJev()
        # Built the same way as run.run_one does, so cached topic answers and embeddings are reused.
        c = Ctx(self.q0, self.corpus, self.gold, self.jev, Meter())
        self.bm25 = c.bm25
        try:
            self.g = c.graph
        except config.StopRun:
            from . import graph as graph_mod
            self.note = "Topic links are missing: they need the Jev key."
            self.g = graph_mod.build(self.corpus, bench, None, with_topics=False)
            self.corpus.built["graph"] = self.g
        self.lock = threading.Lock()  # one search at a time

    # ------------------------------------------------------------ recorded rows (read only)

    def rows(self, method):
        return read_rows(self.bench, self.size, method)

    # ------------------------------------------------------------ graph, node, keyword search

    def ref(self, nid):
        n = self.g.nodes.get(nid)
        if not n:
            return {"id": nid, "label": nid, "type": "missing"}
        return {"id": nid, "label": n["label"], "type": n["type"]}

    def graph_json(self, qid=None):
        g = self.g
        nodes = [{"id": n["id"], "type": n["type"], "label": n["label"], "sub": n["sub"], "ts": n["ts"],
                  "n": len(g.adj[nid]), "about": n["sub"] if n["type"] == "topic" else "", "url": ""}
                 for nid, n in g.nodes.items()]
        edges, seen = [], set()
        for a, nb in g.adj.items():
            for b, e in nb.items():
                if (b, a) in seen:
                    continue
                seen.add((a, b))
                edges.append({"s": a, "t": b, "type": e["type"], "p": round(e["p"], 3), "w": e["w"]})
        counts = {}
        for n in nodes:
            counts[n["type"]] = counts.get(n["type"], 0) + 1
        questions = []
        for q in self.questions:
            runs = {}
            for m in REPLAY_METHODS + GRADED_ONLY:
                r = self.rows(m).get(q["qid"])
                if r and r.get("verdict"):
                    w = r.get("writer") or {}
                    runs[m] = {"verdict": r["verdict"], "answer": r.get("answer") or "", "reason": r.get("grade_reason") or "",
                               "tokens": sum(w.get(k, 0) for k in ("input", "output", "cache_read", "cache_write"))}
            questions.append({"qid": q["qid"], "question": q["question"], "type": q["type"],
                              "answerable": q["answerable"], "date": q.get("date"), "reference": q["answer"], "runs": runs})
        log_name = f"{BENCH_NAME[self.bench]}, {SIZE_NAME[self.size]}"
        if self.bench == "herb" and self.size == "A":
            log_name += f" ({self.q0['corpus_key']})"
        meta = {"bench": self.bench, "size": self.size, "qid": qid or self.q0["qid"], "title": log_name,
                "nodes": len(nodes), "edges": len(edges), "counts": counts, "key": self.has_key,
                "note": self.note, "sample": False, "questions": questions,
                "methods": list(REPLAY_METHODS), "jevModel": config.JEV_MODEL,
                "writerModel": config.WRITER_MODEL}
        return {"meta": meta, "nodes": nodes, "edges": edges}

    def node_json(self, nid):
        g = self.g
        if nid not in g.nodes:
            return None
        n = dict(g.nodes[nid], n=len(g.adj[nid]))
        content = None
        if n["type"] == "record":
            r = self.corpus.by_id[nid[2:]]
            topics = sorted(({"id": b, "label": g.nodes[b]["label"], "p": round(e["p"], 3)}
                             for b, e in g.adj[nid].items() if e["type"] == "record-topic"), key=lambda x: -x["p"])
            action = next((e["label"] for e in g.adj[nid].values() if e["type"] == "record-topic" and e["label"]), "")
            content = {"author": r["author"] or "unknown", "session": self.ref("s:" + r["session_id"]),
                       "action": action, "topics": topics, "ask": r["ask"], "answer": r["answer"],
                       "files": r["files"][:80], "ts": r["timestamp"], "kind": r.get("kind", ""),
                       "position": r.get("pos")}
        elif n["type"] == "topic":
            content = {"about": n["sub"]}
        groups = {}
        for b, e in g.adj[nid].items():
            other = g.nodes[b]
            title = GROUP_TITLE.get((e["type"], other["type"]), e["type"])
            groups.setdefault((e["type"], title), []).append(
                {"id": b, "label": other["label"], "type": other["type"], "p": round(e["p"], 3), "w": e["w"],
                 "ts": other["ts"]})
        out = []
        for (etype, title), items in groups.items():
            if etype in ("record-topic", "session-topic", "person-topic"):
                items.sort(key=lambda x: (-x["p"], -x["w"], x["label"]))
            else:
                items.sort(key=lambda x: (x["ts"] or "", x["id"]))
            out.append({"type": etype, "title": title, "total": len(items), "items": items[:40]})
        out.sort(key=lambda x: x["title"])
        return {"node": n, "content": content, "groups": out}

    def search_json(self, text, k):
        hits = []
        for rid, score in self.bm25.search(text, k):
            r = self.corpus.by_id[rid]
            hits.append(dict(self.ref("r:" + rid), score=round(float(score), 2), session=r["session_name"],
                             ts=r["timestamp"]))
        return {"q": text, "k": k, "hits": hits}

    # ------------------------------------------------------------ trace -> page events

    def walk_events(self, trace, calls=None):
        out, ci = [], 0
        for e in trace:
            e = dict(e)
            if e["ev"] in CALL_EVENTS and calls and ci < len(calls):
                e["call"] = calls[ci]
                ci += 1
            if "options" in e:
                e["options"] = [dict(self.ref(o["id"]), p=o["p"]) for o in e["options"]]
            if "id" in e:
                e.update(label=self.ref(e["id"])["label"], type=self.ref(e["id"])["type"])
            if e["ev"] == "done":
                e["accepted"] = ["r:" + x for x in e["accepted"]]
            out.append(e)
        return out

    def gx_events(self, res):
        """GX records only counts per round. `read` keeps the judged records in the order they were
        judged, so each round's records are the next `judged` entries."""
        out, i, read = [], 0, res.get("read") or []
        for t in res.get("trace") or []:
            if t["ev"] in ("seed", "expand"):
                part = sorted(read[i:i + t["judged"]], key=lambda x: -x[1])
                i += t["judged"]
                out.append({"ev": "gx_seed" if t["ev"] == "seed" else "gx_round", "round": t.get("round", 0),
                            "judged": t["judged"], "kept": t["kept"],
                            "items": [dict(self.ref("r:" + rid), p=p) for rid, p in part]})
            elif t["ev"] == "check":
                out.append({"ev": "check", "p": t["p"], "bar": t["bar"], "accepted": len(res["record_ids"]),
                            "stated": t.get("stated"), "missing": t.get("missing")})
        out.append({"ev": "done", "reason": res["stop"], "steps": len(out),
                    "accepted": ["r:" + x for x in res["record_ids"]]})
        return out

    def v2_events(self, res):
        """Version 2: on the chat history, records judged one by one; on the work log, channels then days."""
        out, read, kept = [], res.get("read") or [], set(res["record_ids"])
        for t in res.get("trace") or []:
            if t["ev"] == "judge":
                items = [dict(self.ref("r:" + r), p=p, k=r in kept) for r, p in sorted(read, key=lambda x: -x[1])]
                out.append({"ev": "gx_seed", "round": 0, "judged": t["judged"], "kept": t["kept"], "items": items})
            elif t["ev"] == "channels":
                out.append({"ev": "v2_channels", "named": t["named"], "same_team": t["same_team"], "judged": t["judged"],
                            "channels": [{"name": n} for n in t["kept"]]})
            elif t["ev"] == "days":
                by = self.corpus.by_id
                keep = {by[r]["session_id"] for r in kept if r in by}
                items = [dict(self.ref("s:" + by[r]["session_id"]), p=p, k=by[r]["session_id"] in keep)
                         for r, p in sorted(read, key=lambda x: -x[1]) if r in by]
                out.append({"ev": "v2_days", "judged": t["judged"], "kept": len(keep), "items": items})
            elif t["ev"] == "check":
                out.append({"ev": "check", "p": t["p"], "bar": t["bar"], "accepted": len(res["record_ids"])})
        out.append({"ev": "done", "reason": res["stop"], "steps": len(out), "accepted": ["r:" + x for x in res["record_ids"]]})
        return out

    def k8_events(self, text, rids):
        items = [dict(self.ref("r:" + rid), p=None) for rid in rids]
        return [{"ev": "k8", "items": items, "total": len(self.corpus.records)},
                {"ev": "done", "reason": "fixed", "steps": 1, "accepted": ["r:" + x for x in rids]}]

    def finish(self, events, rids, error=None, **totals):
        """Add the totals and the text that would go to the writer to the final `done` event."""
        rids = [r for r in rids if r in self.corpus.by_id]
        ctx, n = llm.format_records(self.corpus, rids)
        events[-1].update(context=ctx, contextRecords=n, error=error, **totals)
        return events, rids

    # ------------------------------------------------------------ live search

    def question(self, text, qid=None):
        base = self.qs.get(qid) or self.q0
        return dict(base, question=text)

    def watcher(self, emit, t0, sent):
        """Tells the page about each judgement as it happens. It only looks: the search code is unchanged.
        `sent` collects the walk's events that have already gone out."""
        lock, by_name, by_text = threading.Lock(), {}, {}
        for sid, s in self.corpus.sessions.items():
            by_name.setdefault(s["name"], sid)
        for r in self.corpus.records:
            by_text.setdefault((r["ask"][:600], r["answer"][:600]), r["id"])

        def best(answers, prefix=""):
            return max((a["noul"] for k, a in answers.items() if k.startswith(prefix) and "noul" in a), default=0)

        def seen(tap, state, answers):
            live = []
            if "channel" in state:
                live.append({"kind": "channel", "name": state["channel"]["name"], "p": best(answers)})
            elif isinstance(state.get("session"), dict) and state["session"].get("name") in by_name:
                live.append({"kind": "session", "id": "s:" + by_name[state["session"]["name"]], "p": best(answers)})
            elif isinstance(state.get("records"), dict):
                for k, r in state["records"].items():
                    rid = by_text.get((r.get("ask", "")[:600], r.get("answer", "")[:600])) if isinstance(r, dict) else None
                    if rid:
                        live.append({"kind": "record", "id": "r:" + rid, "p": best(answers, k + "_") or best({k: answers.get(k, {})})})
            f = sys._getframe(1)
            while f and f.f_code.co_name != "walk":
                f = f.f_back
            trace = list(f.f_locals.get("trace") or []) if f else []
            with lock:
                for e in live:
                    emit("live", e)
                if len(trace) > len(sent):
                    for e in self.walk_events(trace, tap.calls)[len(sent):]:
                        emit(e["ev"], e)
                        sent.append(e)
                calls = list(tap.calls)
                emit("progress", {"server": True, "calls": len(calls), "tokens": sum(x["tokens"] for x in calls),
                                  "cost": sum(x["cost"] for x in calls), "ms": round((time.time() - t0) * 1000)})
        return seen

    def search(self, q, method, steps, enough, emit=None, sent=None):
        t0 = time.time()
        if method == "K8":
            rids = [rid for rid, _ in self.bm25.search(q["question"], 8)]
            return self.finish(self.k8_events(q["question"], rids), rids, calls=0, tokens=0, cost=0.0,
                               ms=round((time.time() - t0) * 1000))
        tap, meter = Tap(self.jev, self.watcher(emit, t0, sent) if emit else None), Meter()
        if method == "GX":
            res = METHODS["GX"](Ctx(q, self.corpus, self.gold, tap, meter), {"enough": enough})
            events = self.gx_events(res)
        elif method == "V2":
            res = METHODS["V2"](Ctx(q, self.corpus, self.gold, tap, meter))
            events = self.v2_events(res)
        else:
            res = walk(q, self.corpus, self.g, self.bm25, tap, meter, enough=enough, max_visits=steps,
                       start_mode="shortlist" if method == "WS70" else "all")
            events = self.walk_events(res["trace"], tap.calls)
        m = meter.as_dict()
        return self.finish(events, res["record_ids"], res.get("error"), calls=m["calls"], tokens=m["tokens"],
                           cost=m["cost"], freshTokens=m["fresh_tokens"], ms=round((time.time() - t0) * 1000))

    # ------------------------------------------------------------ replay of a recorded run

    def replay(self, qid, method):
        q = self.qs.get(qid)
        row = self.rows(method).get(qid) if q else None
        if not row:
            return None
        rids = row.get("record_ids") or []
        if method == "K8":
            events = self.k8_events(q["question"], rids)
        elif method == "GX":
            events = self.gx_events(row)
        elif method == "V2":
            events = self.v2_events(row)
        else:
            events = self.walk_events(row.get("trace") or [])
            if not events or events[-1]["ev"] != "done":
                events.append({"ev": "done", "reason": row.get("stop"), "steps": 0,
                               "accepted": ["r:" + x for x in rids]})
        jev = row.get("jev") or {}
        events, rids = self.finish(events, rids, row.get("error"), calls=jev.get("calls", 0),
                                   tokens=jev.get("tokens", 0), cost=jev.get("cost", 0.0),
                                   ms=round((row.get("seconds") or 0) * 1000), recorded=True)
        w = row.get("writer") or {}
        events.append({"ev": "answer", "text": row.get("answer") or "", "jevCost": jev.get("cost", 0.0),
                       "call": {"tokens": sum(w.get(k, 0) for k in ("input", "output", "cache_read", "cache_write")),
                                "cost": w.get("cost", 0.0), "ms": w.get("ms", 0)}})
        events.append(self.graded(q, method, row.get("verdict"), row.get("grade_reason", "")))
        return events

    def graded(self, q, method, verdict, reason):
        """The grade, the reference answer and the benchmark evidence: sent only once a run has its answer."""
        if self.bench == "lme":
            gold = list(self.gold) if q["qid"] == self.q0["qid"] else []
        else:
            gold = [r for r in q.get("gold_records", []) if r in self.corpus.by_id]
        return {"ev": "graded", "verdict": verdict, "reason": reason, "reference": q["answer"],
                "evidence": ["r:" + x for x in gold], "method": method}


# ---------------------------------------------------------------- HTTP

class Logs:
    """Every log the page can show. A log is built when it is first picked; the last few stay in memory."""

    def __init__(self, sizes, no_key, keep=8):
        self.sizes, self.no_key, self.keep, self.apps, self.lock = sizes, no_key, keep, {}, threading.Lock()
        self.first = None

    def get(self, log):
        """`log` is "bench|question id"; any question of a log names it."""
        bench, _, qid = (log or self.first).partition("|")
        if bench not in self.sizes:
            raise ValueError(f"Unknown benchmark: {bench}")
        q = next((x for x in data.questions(bench) if x["qid"] == qid), None)
        if not q:
            raise ValueError(f"Unknown question: {qid}")
        key = (bench, q["corpus_key"])
        with self.lock:
            app = self.apps.pop(key, None) or App(bench, self.sizes[bench], qid, self.no_key)
            self.apps[key] = app                      # newest last
            while len(self.apps) > self.keep:
                self.apps.pop(next(iter(self.apps)))
        return app

    def menu(self):
        """What the two menus list: chat questions one by one, work logs one per product."""
        out = {"lme": [], "herb": []}
        for bench in out:
            rows = [read_rows(bench, self.sizes[bench], m) for m in REPLAY_METHODS + GRADED_ONLY]
            products = {}
            for q in data.questions(bench):
                got = [r[q["qid"]].get("verdict") for r in rows if q["qid"] in r]
                got = [x for x in got if x]
                if bench == "lme":
                    if got:
                        out[bench].append({"qid": q["qid"], "question": q["question"], "type": q["type"],
                                           "right": got.count("correct"), "runs": len(got)})
                else:
                    p = products.setdefault(q["corpus_key"], {"name": q["corpus_key"], "qid": q["qid"], "runs": -1, "graded": 0})
                    p["graded"] += bool(got)
                    n = len(got) + 100 * (q["qid"] in rows[0])   # open each log on its most tested question that version 2 has run
                    if n > p["runs"]:
                        p.update(qid=q["qid"], runs=n)
            if bench == "herb":
                out[bench] = sorted(products.values(), key=lambda p: p["name"].lower())
        out["defaults"] = DEFAULT_QID
        return out


LOGS = None


class Handler(BaseHTTPRequestHandler):
    server_version = "jevwalk-viz"

    def log_message(self, fmt, *args):  # quiet: one line per request is noise
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, name):
        p = (VIZ / name).resolve()
        if VIZ.resolve() not in p.parents or not p.is_file():
            return self.send_json({"error": "not found"}, 404)
        body = p.read_bytes()
        self.send_response(200)
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or "javascript" in ctype else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if p.suffix == ".html" else "max-age=3600")
        self.end_headers()
        self.wfile.write(body)

    def sse_open(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

    def emit(self, name, obj):
        self.wfile.write(f"event: {name}\ndata: {json.dumps(dict(obj, ev=name))}\n\n".encode())
        self.wfile.flush()

    @staticmethod
    def wanted(a, app):
        qid = (a.get("log") or "").partition("|")[2]
        return qid if qid in app.qs else app.q0["qid"]

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        a = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self.send_file("index.html")
            if u.path == "/d3.v7.min.js":
                return self.send_file("d3.v7.min.js")
            if u.path == "/logs":
                return self.send_json(LOGS.menu())
            if u.path == "/graph":
                app = LOGS.get(a.get("log"))
                return self.send_json(app.graph_json(self.wanted(a, app)))
            if u.path == "/node":
                d = LOGS.get(a.get("log")).node_json(a.get("id", ""))
                return self.send_json(d or {"error": "No such node"}, 200 if d else 404)
            if u.path == "/search":
                return self.send_json(LOGS.get(a.get("log")).search_json(a.get("q", "")[:2000], max(1, min(50, int(a.get("k", 8))))))
            if u.path == "/ask":
                return self.ask(a)
            if u.path == "/replay":
                return self.replay(a)
            return self.send_json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self.send_json({"error": f"{type(e).__name__}: {str(e)[:300]}"}, 500)
            except Exception:
                pass

    def ask(self, a):
        text = " ".join(a.get("q", "").split())[:2000]
        method = a.get("method", "W70")
        self.sse_open()
        try:
            if not text:
                raise ValueError("Type a question first.")
            if method not in REPLAY_METHODS:
                raise ValueError(f"Unknown method: {method}")
            steps = max(1, min(64, int(a.get("steps", 16))))
            enough = max(0.05, min(0.99, float(a.get("enough", 0.7))))
            want_answer = a.get("answer") == "1"
            app = LOGS.get(a.get("log"))
            q = app.question(text, a.get("qid"))
            known = next((x for x in app.questions if " ".join(x["question"].split()) == text), None)
            if known:
                q = known
            self.emit("status", {"message": "Searching"})
            with app.lock:
                sent = []
                events, rids = app.search(q, method, steps, enough, self.emit, sent)
            events[-1]["answering"] = bool(want_answer and rids)
            for e in events[len(sent):]:
                self.emit(e["ev"], e)
            if want_answer and rids:
                try:
                    w = llm.write(q, app.corpus, rids)
                    self.emit("answer", {"text": w["text"], "jevCost": events[-1].get("cost", 0.0), "call": {
                        "tokens": w["input"] + w["output"] + w["cache_read"] + w["cache_write"],
                        "cost": w["cost"], "ms": w["ms"]}})
                    if known:  # same grader and same rules as the benchmark
                        try:
                            g = llm.grade(known, w["text"])
                            self.emit("graded", app.graded(known, method, g["verdict"], g["reason"]))
                        except (BrokenPipeError, ConnectionResetError):
                            raise
                        except Exception as e:
                            self.emit("ungraded", {"message": f"The grader failed: {str(e)[:300]}"})
                except (BrokenPipeError, ConnectionResetError):
                    raise
                except Exception as e:
                    self.emit("answer", {"error": f"The writer failed: {str(e)[:300]}"})
        except (BrokenPipeError, ConnectionResetError):
            return
        except JevError as e:
            self.emit("error", {"message": f"Jev refused the request: {str(e)[:300]}"})
        except config.StopRun as e:
            self.emit("error", {"message": str(e)[:300]})
        except Exception as e:
            self.emit("error", {"message": f"{type(e).__name__}: {str(e)[:300]}"})
        try:
            self.emit("end", {})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def replay(self, a):
        self.sse_open()
        try:
            events = LOGS.get(a.get("log")).replay(a.get("qid", ""), a.get("method", ""))
            if events is None:
                self.emit("error", {"message": "No recorded run for this question and method."})
            else:
                for e in events:
                    self.emit(e["ev"], e)
            self.emit("end", {})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self.emit("error", {"message": f"{type(e).__name__}: {str(e)[:300]}"})
                self.emit("end", {})
            except Exception:
                pass


def main():
    global LOGS
    ap = argparse.ArgumentParser(description="Show one benchmark log as a graph and watch a search travel through it.")
    ap.add_argument("--bench", default="lme", choices=["lme", "herb"])
    ap.add_argument("--size", default=None, choices=["S", "M", "A", "B"])
    ap.add_argument("--qid", default=None, help="benchmark question id; its log is the one shown")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-key", action="store_true", help="act as if the Jev key were missing (for testing)")
    a = ap.parse_args()
    size = a.size or data.SIZES[a.bench][0]
    if size not in data.SIZES[a.bench]:
        ap.error(f"{a.bench} sizes are {data.SIZES[a.bench]}")
    if not config.DATA.exists():
        raise SystemExit(f"Data folder not found: {config.DATA}. See the README, or set JEVWALK_DATA.")
    if not (VIZ / "d3.v7.min.js").exists():
        raise SystemExit("viz/d3.v7.min.js is missing. Download D3 v7 once and save it there.")
    config.load_env()
    print(f"Loading {BENCH_NAME[a.bench]} {size} ...", flush=True)
    t0 = time.time()
    LOGS = Logs({b: size if b == a.bench else s[0] for b, s in data.SIZES.items()}, a.no_key)
    LOGS.first = f"{a.bench}|{a.qid or DEFAULT_QID[a.bench]}"
    app = LOGS.get(None)
    g = app.g
    print(f"Graph ready in {time.time() - t0:.1f}s: {len(g.nodes)} nodes, {len(app.corpus.records)} records.", flush=True)
    if not app.has_key:
        print("Jev key missing: the graph and recorded runs work, live searches need the key.", flush=True)
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    except OSError as e:
        raise SystemExit(f"Port {a.port} is not free ({e}). Try --port {a.port + 1}.")
    srv.daemon_threads = True
    print(f"Open http://localhost:{a.port}   (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print()
        sys.exit(0)


if __name__ == "__main__":
    main()
