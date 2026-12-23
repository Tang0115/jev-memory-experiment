"""The original walk. Do not tune this file: it is the unchanged baseline.

start_mode="all" is the original start step (every person, topic and session in ONE choice).
start_mode="shortlist" is the WS variant: the same walk, but the start step offers only topics,
the sessions of the top keyword hits and the people on those hits, so it fits Jev's option limit.
"""
from .jev import JevError, choice, noul

MAX_NEIGHBOURS = 200


def describe(g, nid):
    n = g.nodes[nid]
    t = n["type"]
    if t == "person":
        return f"Person: {n['label']} ({n['sub']})"
    if t == "topic":
        return f"Topic: {n['label']}: {n['sub']}"
    if t == "session":
        return f"Session: {n['label']} [{n['sub']}]"
    if t == "record":
        return f"Record {n['ts'][:10]} by {n['sub']}: {n['label']}"
    if t == "pr":
        return f"Pull request: {n['label']}"
    return f"File: {n['label']}"


def pick(jev, state, instructions, options, g, meter):
    """One Jev choice over the options. Returns [(node, probability)] best first."""
    crit = {f"n{i}": describe(g, nid) for i, nid in enumerate(options)}
    a = jev.ask(state, {"pick": choice(instructions, crit)}, meter)
    probs = a["pick"]["probabilities"]
    return sorted(((nid, probs.get(f"n{i}", 0.0)) for i, nid in enumerate(options)), key=lambda x: -x[1])


def walk(q, corpus, g, bm25, jev, meter, enough=0.7, max_visits=16, start_mode="all"):
    qtext = q["question"]
    state = {"question": qtext, "asked_by": q.get("asker") or "unknown", "date": q.get("date") or "unknown"}
    trace, read, kept = [], [], []

    def result(stop, error=None, visits=0):
        trace.append({"ev": "done", "reason": stop, "steps": visits, "accepted": list(kept)})
        return {"record_ids": list(kept), "stop": stop, "error": error, "read": read, "trace": trace,
                "visits": visits}

    # 1. Start
    hits = ["r:" + rid for rid, _ in bm25.search(qtext, 8)]
    if start_mode == "all":
        options = [n for n, v in g.nodes.items() if v["type"] in ("person", "topic", "session")]
    else:
        options = [n for n, v in g.nodes.items() if v["type"] == "topic"]
        for rid, _ in bm25.search(qtext, 30):
            s = "s:" + corpus.by_id[rid]["session_id"]
            if s not in options:
                options.append(s)
        for h in hits:
            options += [n for n in g.adj[h] if g.nodes[n]["type"] == "person" and n not in options]
    options += [h for h in hits if h not in options]
    if not options:
        return result("exhausted", "nothing to start from")
    try:
        ranked = pick(jev, state, "Which of these is the best place to start looking for the answer to `question`?",
                      options, g, meter)
    except JevError as e:
        return result("start_overflow", f"{len(options)} start options: {e}")
    top = ranked[0][1] or 1e-9
    chosen = [(n, p) for n, p in ranked[:2] if p >= 0.5 * top]
    used = {n for n, _ in chosen}
    spare = [n for n, _ in ranked[len(chosen):len(chosen) + 6]] + [h for h in hits if h not in used]
    trace.append({"ev": "start", "options": [{"id": n, "p": p} for n, p in ranked[:12]],
                  "chosen": [n for n, _ in chosen], "keywordHits": hits, "total": len(options)})

    queue = {n: p / top for n, p in chosen}   # node -> priority
    parent = {n: None for n, _ in chosen}
    visited, rejected_run, backtracks, visits = set(), 0, 0, 0

    def path_people_topics(n):
        out = []
        while n is not None:
            if g.nodes[n]["type"] in ("person", "topic"):
                out.append(n)
            n = parent.get(n)
        return out

    while visits < max_visits:
        waiting = [(p, n) for n, p in queue.items() if n not in visited]
        # 5. Backtrack when the queue is empty or after 4 rejections in a row, at most 3 times
        node = None
        if (not waiting or rejected_run >= 4) and backtracks < 3:
            nxt = next((n for n in spare if n not in visited), None)
            if nxt is not None:
                backtracks += 1
                trace.append({"ev": "backtrack", "id": nxt, "why": "queue empty" if not waiting else "4 rejections in a row",
                              "n": backtracks, "of": 3})
                rejected_run = 0
                node, prio = nxt, 1.0
                parent.setdefault(nxt, None)
        if node is None:
            if not waiting:
                return result("exhausted", visits=visits)
            prio, node = max(waiting, key=lambda x: x[0])
        # 2. Visit the highest-priority node. Never revisit.
        visited.add(node)
        visits += 1
        is_record = g.nodes[node]["type"] == "record"
        if is_record:
            # 3. Does this record help?
            r = corpus.by_id[node[2:]]
            a = jev.ask({"session": r["session_name"], "author": r["author"], "date": r["timestamp"][:10],
                         "ask": r["ask"][:1500], "answer": r["answer"][:6000]},
                        {"helps": noul(f"This record contains information that helps answer the question: {qtext}")},
                        meter)
            p = a["helps"]["noul"]
            read.append([r["id"], p])
            if p < 0.5:
                rejected_run += 1
                trace.append({"ev": "reject", "id": node, "from": parent.get(node), "p": p, "step": visits})
                continue
            rejected_run = 0
            kept.append(r["id"])
            trace.append({"ev": "accept", "id": node, "from": parent.get(node), "p": p, "step": visits})
            ctx = [{"ask": corpus.by_id[k]["ask"][:600], "answer": corpus.by_id[k]["answer"][:1800],
                    "files": corpus.by_id[k]["files"][:20]} for k in kept]
            a = jev.ask({"question": qtext, "records": ctx},
                        {"enough": noul("The collected context contains enough information to fully answer the question.")},
                        meter)
            pe = a["enough"]["noul"]
            trace.append({"ev": "check", "p": pe, "bar": enough, "accepted": len(kept)})
            if pe >= enough:
                return result("enough", visits=visits)
        # 4. Expand: Jev picks among unvisited neighbours
        nbrs = [n for n in g.adj[node] if n not in visited]
        if g.nodes[node]["type"] not in ("record", "session"):
            nbrs = [n for n in nbrs if g.nodes[n]["type"] != "file"]
        must = path_people_topics(node)
        recs = [n for n in nbrs if g.nodes[n]["type"] == "record"]
        good = [n for n in recs if all(m in g.adj[n] for m in must)] if must else recs
        if good:
            nbrs = [n for n in nbrs if g.nodes[n]["type"] != "record"] + good
        if len(nbrs) > MAX_NEIGHBOURS:
            other = sorted((n for n in nbrs if g.nodes[n]["type"] != "record"), key=lambda n: -g.degree(n))[:60]
            newest = sorted((n for n in nbrs if g.nodes[n]["type"] == "record"),
                            key=lambda n: g.nodes[n]["ts"], reverse=True)[:MAX_NEIGHBOURS - len(other)]
            nbrs = other + newest
        if not nbrs:
            continue
        ranked = pick(jev, state, "Which of these is most likely to lead to the answer to `question`?", nbrs, g, meter)
        best = ranked[0][1] or 1e-9
        picked = [(n, p) for n, p in ranked[:5] if p >= 0.2 * best]
        for n, p in picked:
            pr = prio * (p / best) * (0.6 if is_record else 1.0)
            if pr > queue.get(n, -1):
                queue[n] = pr
                parent[n] = node
        trace.append({"ev": "expand", "id": node, "options": [{"id": n, "p": p} for n, p in ranked[:12]],
                      "picked": [n for n, _ in picked], "total": len(nbrs)})
    return result("visit_limit", visits=visits)
