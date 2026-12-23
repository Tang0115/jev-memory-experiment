"""Would saved trails help later questions? Free check: HERB evidence marks and saved agent rows, no model calls.
python3 -m jevwalk.overlap"""
import collections, json, random, statistics as st
from . import config, data

qs = [q for q in data.questions("herb") if q["answerable"]]
C = data.herb_corpus(qs[0]["corpus_key"], "B").by_id
def place(r):  # a channel (all days), a document, a meeting or a pull request
    s = C[r]["session_id"]; return ":".join(s.split(":")[:2])
P, size_r, size_p = collections.defaultdict(list), collections.Counter(), collections.defaultdict(set)
for r in C.values(): size_r[r["product"]] += 1; size_p[r["product"]].add(place(r["id"]))
missing = 0
for q in qs:
    g = {r for r in q["gold_records"] if r in C}; missing += len(set(q["gold_records"])) - len(g)
    if g: P[q["corpus_key"]].append((q["qid"], q["type"], g, {place(r) for r in g}))
print("answerable", len(qs), "with evidence", sum(map(len, P.values())), "products", len(P), "evidence ids not in log", missing)
med = st.median; pct = lambda x: f"{100*x:.0f}%"
print("log per product: records", med(size_r.values()), "places", med(len(v) for v in size_p.values()),
      "| evidence per question: records", med(len(x[2]) for v in P.values() for x in v), "places", med(len(x[3]) for v in P.values() for x in v))
rng = random.Random(1); D = 40
best = collections.defaultdict(list)
for v in P.values():
    for x in v:
        for lvl in (2, 3):
            best[lvl].append(max((len(x[lvl] & y[lvl]) / len(x[lvl]) for y in v if y is not x), default=0))
print("best single other question, share of evidence covered: records mean", pct(st.mean(best[2])), "places mean", pct(st.mean(best[3])),
      "| fully covered:", pct(st.mean(b == 1 for b in best[2])), pct(st.mean(b == 1 for b in best[3])))
print("\nearlier questions | records covered | saved pile as share of product log | places covered | saved places share")
K = (1, 3, 5, 10, 20); out = {k: [[], [], [], []] for k in K}; bytype = collections.defaultdict(list); one = []
for d in range(D):
    for p, v in P.items():
        o = v[:]; rng.shuffle(o); u, w = set(), set()
        for i, x in enumerate(o):
            if i in out:
                for c, val in zip(out[i], (len(x[2] & u) / len(x[2]), len(u) / size_r[p], len(x[3] & w) / len(x[3]), len(w) / len(size_p[p]))): c.append(val)
                if i == 5: bytype[x[1]].append(len(x[3] & w) / len(x[3]))
            u |= x[2]; w |= x[3]
for k in K: print(k, *(pct(st.mean(c)) for c in out[k]), sep=" | ")
print("by type, places covered after 5:", {t: pct(st.mean(v)) for t, v in bytype.items()})
# What the agent really left behind: the sources it cited on questions it got right, large log
seen = {}
for l in open(config.RESULTS / "rows" / "herb_B_AG.jsonl"):
    r = json.loads(l)
    if r["answerable"]: seen[r["qid"]] = (r["verdict"], [x for x in r["record_ids"] if x in C])
G = {x[0]: x for v in P.values() for x in v}
right = {q: s for q, (vd, s) in seen.items() if vd == "correct"}
print("\nagent rows answerable", len(seen), "right", len(right), "right with sources", sum(map(bool, right.values())),
      "| evidence places it cited, right answers:", pct(st.mean(len({place(r) for r in s} & G[q][3]) / len(G[q][3]) for q, s in right.items() if q in G)))
cov, base = [], []
for q in seen:
    if q not in G: continue
    p = q.split(":")[0]; t = {place(r) for o, s in right.items() if o != q and o.split(":")[0] == p for r in s}
    if t: cov.append(len(t & G[q][3]) / len(G[q][3])); base.append(len(t))
print("another agent answer on the same product exists for", len(cov), "| places covered by the real trails", pct(st.mean(cov)), "| median places in trail", med(base),
      "| no help at all", pct(st.mean(c == 0 for c in cov)))
