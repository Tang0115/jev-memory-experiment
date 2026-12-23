"""Build the context graph: exact links from the data, topic links from Jev (cached)."""
import json
from concurrent.futures import ThreadPoolExecutor

from . import config
from .jev import Meter, choice, noul

ACTIONS = {"built": "made something new", "fixed": "repaired a problem", "shipped": "released or delivered work",
           "decided": "made or recorded a decision", "researched": "looked into or compared options",
           "discussed": "talked something over without a clear outcome"}


def topics(bench):
    return json.loads((config.ROOT / "topics" / f"{bench}.json").read_text())


class Graph:
    def __init__(self):
        self.nodes = {}   # id -> {type, label, sub, ts}
        self.adj = {}     # id -> {neighbour id -> {type, p, w, label}}

    def node(self, nid, type_, label, sub="", ts=""):
        if nid not in self.nodes:
            self.nodes[nid] = {"id": nid, "type": type_, "label": label, "sub": sub, "ts": ts}
            self.adj[nid] = {}

    def link(self, a, b, type_, p=1.0, w=1, label=""):
        e = self.adj[a].get(b)
        if e and e["type"] == type_:
            e["w"] += w
            return
        e = {"type": type_, "p": p, "w": w, "label": label}  # one shared object for both directions
        self.adj[a][b] = e
        self.adj[b][a] = e

    def degree(self, nid):
        return len(self.adj[nid])


def topic_answers(jev, bench, r, tlist, meter=None):
    """One Jev call per record: topic membership, 'is this real work', and the main action."""
    state = {"session": r["session_name"], "author": r["author"], "ask": r["ask"][:1500],
             "answer": r["answer"][:5000], "files": r["files"][:15]}
    qs = {f"t{i}": noul(f"Does this record work on the topic \"{t['name']}\": {t['desc']}?")
          for i, t in enumerate(tlist)}
    qs["real"] = noul("Is this record real, substantive content (not a greeting, filler or an automatic notice)?")
    qs["action"] = choice("What is the main action in this record?", ACTIONS)
    a = jev.ask(state, qs, meter)
    probs = a["action"]["probabilities"]
    return {"topics": {i: a[f"t{i}"]["noul"] for i in range(len(tlist))},
            "real": a["real"]["noul"], "action": max(probs, key=probs.get)}


def build(corpus, bench, jev=None, with_topics=True, meter=None, workers=8):
    """Nodes: people, sessions, records, files, PRs, topics.
    Exact links: person-asked-record, record-in-session, record-touched-file,
    person-opened-session, session-landed-in-PR. Jev links: record-topic at p >= 0.5
    (none if 'real' < 0.5), then person-topic and session-topic weighted by record count."""
    g = Graph()

    def person(pid):
        """People appear in the graph only if this log links them to something."""
        if not pid:
            return None
        p = corpus.people.get(pid, {"name": pid, "sub": ""})
        g.node("p:" + pid, "person", p["name"], p.get("sub", ""))
        return "p:" + pid

    def author(r):
        return person(r.get("author_id") or (r["author"] if r["author"] in corpus.people else None))

    for sid, s in corpus.sessions.items():
        g.node("s:" + sid, "session", s["name"], f"{len(s['records'])} records", s["ts"])
    for r in corpus.records:
        rn = "r:" + r["id"]
        g.node(rn, "record", " ".join((r["ask"] or r["answer"]).split())[:90], r["author"], r["timestamp"])
        g.link(rn, "s:" + r["session_id"], "record-in-session")
        for pn in [author(r)] + [person(x) for x in r.get("people", [])]:
            if pn:
                g.link(pn, rn, "person-asked-record")
        for f in r["files"]:
            g.node("f:" + f, "file", f)
            g.link(rn, "f:" + f, "record-touched-file")
        if r.get("pr"):
            g.node("pr:" + r["pr"], "pr", r["session_name"], "", r["timestamp"])
            g.link("s:" + r["session_id"], "pr:" + r["pr"], "session-landed-in-pr")
    for sid, s in corpus.sessions.items():
        pn = author(corpus.by_id[s["records"][0]])
        if pn:
            g.link(pn, "s:" + sid, "person-opened-session")
    if not with_topics:
        return g
    tlist = topics(bench)
    for i, t in enumerate(tlist):
        g.node(f"t:{i}", "topic", t["name"], t["desc"])
    with ThreadPoolExecutor(workers) as ex:
        answers = list(ex.map(lambda r: topic_answers(jev, bench, r, tlist, meter), corpus.records))
    for r, a in zip(corpus.records, answers):
        if a["real"] < 0.5:
            continue
        rn = "r:" + r["id"]
        for i, p in a["topics"].items():
            if p >= 0.5:
                g.link(rn, f"t:{i}", "record-topic", p=p, label=a["action"])
                g.link("s:" + r["session_id"], f"t:{i}", "session-topic")
                pn = author(r)
                if pn:
                    g.link(pn, f"t:{i}", "person-topic")
    return g
