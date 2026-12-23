"""Retrieval methods. Each takes a Ctx and returns
{record_ids, stop, error, read: [[record_id, jev_probability]], trace}."""
from concurrent.futures import ThreadPoolExecutor

from . import graph as graph_mod
from . import search
from .jev import noul
from .walk import walk

# Improved search (GX) settings. Tune on the dev split only, then freeze.
GX = {"lme": {"n0": 40, "k": 8, "rounds": 2, "window": 3, "max_expand": 40},
      "herb": {"n0": 60, "k": 40, "rounds": 2, "window": 8, "max_expand": 120}}


class Ctx:
    """Everything a method may use for one question. Indexes are built once per corpus."""

    def __init__(self, q, corpus, gold, jev, meter, fake=False):
        self.q, self.corpus, self.gold, self.jev, self.meter, self.fake = q, corpus, gold, jev, meter, fake

    def _once(self, key, make):
        with self.corpus.lock:
            if key not in self.corpus.built:
                self.corpus.built[key] = make()
            return self.corpus.built[key]

    @property
    def bm25(self):
        return self._once("bm25", lambda: search.BM25(self.corpus.records))

    @property
    def dense(self):
        return self._once("dense", lambda: search.Dense(self.corpus, self.fake))

    @property
    def graph(self):
        # topic links cost Jev tokens once per record; they are index cost, not question cost
        # no topic links on LongMemEval M (about 2,450 records in each of 240 separate logs)
        topics = not self.corpus.name.startswith("lme-M-")
        return self._once("graph", lambda: graph_mod.build(self.corpus, self.q["bench"], self.jev, with_topics=topics))

    def hybrid(self, k):
        return [rid for rid, _ in search.hybrid(self.bm25, self.dense, self.q["question"], k)]


def out(ids, stop="fixed", read=None, trace=None, error=None):
    return {"record_ids": list(ids), "stop": stop, "error": error, "read": read or [], "trace": trace or []}


# ---------------------------------------------------------------- Jev judgments

def judge_one(c, rid):
    """The original wording: one record per request."""
    r = c.corpus.by_id[rid]
    a = c.jev.ask({"session": r["session_name"], "author": r["author"], "date": r["timestamp"][:10],
                   "ask": r["ask"][:1500], "answer": r["answer"][:6000]},
                  {"helps": noul(f"This record contains information that helps answer the question: {c.q['question']}")},
                  c.meter)
    return a["helps"]["noul"]


def judge_many(c, rids, max_records=12, max_chars=14000, ask_chars=1500, ans_chars=3000, workers=8):
    """Batched judgment: several records in the state, one yes/no question per record."""
    batches, cur, size = [], [], 0
    for rid in rids:
        r = c.corpus.by_id[rid]
        n = min(len(r["ask"]), ask_chars) + min(len(r["answer"]), ans_chars) + 120
        if cur and (len(cur) >= max_records or size + n > max_chars):
            batches.append(cur)
            cur, size = [], 0
        cur.append(rid)
        size += n
    if cur:
        batches.append(cur)

    def run(batch):
        recs = {}
        for i, rid in enumerate(batch):
            r = c.corpus.by_id[rid]
            recs[f"r{i}"] = {"session": r["session_name"], "author": r["author"], "date": r["timestamp"][:10],
                             "ask": r["ask"][:ask_chars], "answer": r["answer"][:ans_chars]}
        state = {"question": c.q["question"], "question_date": c.q.get("date") or "unknown", "records": recs}
        qs = {f"r{i}": noul(f"Does `records.r{i}` contain information that helps answer `question`?")
              for i in range(len(batch))}
        a = c.jev.ask(state, qs, c.meter)
        return [(rid, a[f"r{i}"]["noul"]) for i, rid in enumerate(batch)]

    with ThreadPoolExecutor(workers) as ex:
        return dict(x for b in ex.map(run, batches) for x in b)


def best(scores, k, floor=0.5):
    keep = sorted(((p, rid) for rid, p in scores.items() if p >= floor), key=lambda x: (-x[0], x[1]))[:k]
    return [rid for _, rid in keep]


# ---------------------------------------------------------------- methods

def nc(c):
    return out([])


def oracle(c):
    """Perfect context. LongMemEval: every record of the evidence sessions (as in the benchmark's
    oracle file). HERB: the cited records."""
    if c.q["bench"] == "lme":
        want = set(c.q["gold_sessions"])
        return out([r["id"] for r in c.corpus.records if r["session_id"] in want])
    return out([rid for rid in c.q["gold_records"] if rid in c.corpus.by_id])


def fc(c):
    return out([r["id"] for r in c.corpus.records])


def k8(c):
    return out([rid for rid, _ in c.bm25.search(c.q["question"], 8)])


def kj(c):
    """BM25 top 24, filtered by Jev at 0.5, best 8 kept."""
    hits = [rid for rid, _ in c.bm25.search(c.q["question"], 24)]
    with ThreadPoolExecutor(8) as ex:
        scores = dict(zip(hits, ex.map(lambda rid: judge_one(c, rid), hits)))
    return out(best(scores, 8), read=[[r, p] for r, p in scores.items()])


def h8(c):
    return out(c.hybrid(8))


def hj(c):
    """Hybrid top 40, Jev judges each, best 8."""
    scores = judge_many(c, c.hybrid(40))
    return out(best(scores, 8), read=[[r, p] for r, p in scores.items()])


def js(c):
    """Jev reads everything: every record is judged, no search and no graph."""
    k = GX[c.q["bench"]]["k"]
    scores = judge_many(c, [r["id"] for r in c.corpus.records], max_records=24, max_chars=16000)
    return out(best(scores, k), read=[[r, p] for r, p in scores.items() if p >= 0.2])


def _walk(enough, start_mode="all"):
    def run(c):
        return walk(c.q, c.corpus, c.graph, c.bm25, c.jev, c.meter, enough=enough, start_mode=start_mode)
    return run


def sufficiency(c, rids):
    """Two separate yes/no judgments instead of one 'enough' question:
    is the needed information stated, and is something needed still missing?"""
    ctx = [{"date": c.corpus.by_id[r]["timestamp"][:10], "ask": c.corpus.by_id[r]["ask"][:600],
            "answer": c.corpus.by_id[r]["answer"][:1800]} for r in rids[:16]]
    a = c.jev.ask({"question": c.q["question"], "context": ctx}, {
        "stated": noul("Does `context` state the specific information that `question` asks for?"),
        "missing": noul("Is some information that is needed to answer `question` absent from `context`?")},
        c.meter)
    return a["stated"]["noul"], a["missing"]["noul"]


def enough_single(c, rids):
    """The original 'enough' question. Test 5 (dev) found it as good as the alternatives."""
    ctx = [{"ask": c.corpus.by_id[r]["ask"][:600], "answer": c.corpus.by_id[r]["answer"][:1800],
            "files": c.corpus.by_id[r]["files"][:20]} for r in rids[:16]]
    a = c.jev.ask({"question": c.q["question"], "records": ctx},
                  {"enough": noul("The collected context contains enough information to fully answer the question.")},
                  c.meter)
    return a["enough"]["noul"]


def gx(c, over=None):
    """Improved graph search: search proposes, Jev judges real text, graph links pull in the
    neighbours of kept records, Jev judges again. Then the 'enough' check."""
    cfg = dict(GX[c.q["bench"]], **(over or {}))
    trace = []
    scores = judge_many(c, c.hybrid(cfg["n0"]))
    frontier = best(scores, len(scores))
    trace.append({"ev": "seed", "judged": len(scores), "kept": len(frontier)})
    for rnd in range(cfg["rounds"]):
        nb = []
        for rid in frontier:
            r = c.corpus.by_id[rid]
            sess = c.corpus.sessions[r["session_id"]]["records"]
            i = sess.index(rid)
            for x in sess[max(0, i - cfg["window"]): i + cfg["window"] + 1]:
                if x not in scores and x not in nb:
                    nb.append(x)
        nb = nb[: cfg["max_expand"]]
        if not nb:
            break
        new = judge_many(c, nb)
        scores.update(new)
        frontier = best(new, len(new))
        trace.append({"ev": "expand", "round": rnd + 1, "judged": len(new), "kept": len(frontier)})
        if not frontier:
            break
    kept = best(scores, cfg["k"])
    stop = "not_enough"
    if kept:
        pe = enough_single(c, kept)
        stated, missing = sufficiency(c, kept)  # logged for analysis only
        trace.append({"ev": "check", "p": pe, "bar": cfg.get("enough", 0.7), "stated": stated, "missing": missing})
        if pe >= cfg.get("enough", 0.7):
            stop = "enough"
    return out(kept, stop=stop, read=[[r, p] for r, p in scores.items()], trace=trace)


def gs(c, over=None):
    """Session-level variant of GX, built after Test 4 showed Jev judges whole conversations better
    than single messages on HERB. Search proposes records, their sessions are the candidates, Jev
    judges each whole session, and every record of the kept sessions goes to the writer."""
    cfg = dict({"n0": 120, "max_sessions": 40, "max_records": 80, "floor": 0.5, "enough": 0.7}, **(over or {}))
    sids = []
    for rid in c.hybrid(cfg["n0"]):
        sid = c.corpus.by_id[rid]["session_id"]
        if sid not in sids:
            sids.append(sid)
    sids = sids[: cfg["max_sessions"]]

    def judge(sid):
        recs = [c.corpus.by_id[x] for x in c.corpus.sessions[sid]["records"]]
        text = "\n".join(f"{r['author']}: {r['ask']} {r['answer']}".strip() for r in recs)[:6000]
        a = c.jev.ask({"question": c.q["question"], "session": {"name": c.corpus.sessions[sid]["name"], "text": text}},
                      {"helps": noul("Does `session` contain information that helps answer `question`?")}, c.meter)
        return a["helps"]["noul"]

    with ThreadPoolExecutor(8) as ex:
        ps = dict(zip(sids, ex.map(judge, sids)))
    keep = sorted((s for s in sids if ps[s] >= cfg["floor"]), key=lambda s: -ps[s])
    kept = []
    for sid in keep:
        recs = c.corpus.sessions[sid]["records"]
        if kept and len(kept) + len(recs) > cfg["max_records"]:
            continue
        kept += recs[: cfg["max_records"]]
    stop = "not_enough"
    trace = [{"ev": "sessions", "judged": len(sids), "kept": len(keep)}]
    if kept:
        pe = enough_single(c, kept)
        trace.append({"ev": "check", "p": pe, "bar": cfg["enough"]})
        if pe >= cfg["enough"]:
            stop = "enough"
    read = [[rid, ps[sid]] for sid in sids for rid in c.corpus.sessions[sid]["records"][:1]]
    return out(kept, stop=stop, read=read, trace=trace)


METHODS = {"GS": gs, "NC": nc, "OR": oracle, "FC": fc, "K8": k8, "KJ": kj, "H8": h8, "HJ": hj, "JS": js,
           "W70": _walk(0.7), "W90": _walk(0.9), "WS70": _walk(0.7, "shortlist"), "GX": gx}


def _v2(c, over=None):
    from . import v2  # version 2 lives in its own file; imported late because it uses this module
    return v2.v2(c, over)


METHODS["V2"] = _v2
