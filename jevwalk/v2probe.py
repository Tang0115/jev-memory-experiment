"""Version 2 design probe: Jev only, no Claude. Scores candidate sessions/records on questions that
version 1 already used (dev + old test), against the benchmark's evidence marks.
python3 -m jevwalk.v2probe --bench herb|lme --n 60"""
import argparse
import random
import re
from concurrent.futures import ThreadPoolExecutor

from . import data
from .jev import Jev, Meter, noul
from .methods import Ctx
from .test4 import auroc

HERB_Q = {
    "helps": "Does `session` contain information that helps answer `question`?",
    "part": "Is `session` one of the places someone would have to read to put together a complete answer to `question`?",
    "kind": "Is `session` about the same product, activity and kind of work that `question` asks about?",
}
LME_Q = {
    "helps": "Does `records.r{i}` contain information that helps answer `question`?",
    "mentions": "Does `records.r{i}` mention any of the specific events, people, items or activities that `question` asks about, even if it does not answer `question` by itself?",
    "personal": "Does `records.r{i}` reveal something about the user's own life, tastes, belongings or plans that a helpful reply to `question` should take into account?",
}


def channel(name):
    return re.sub(r"\s+\d{4}-\d\d-\d\d$", "", name)


def sess_text(corpus, sid, cap=6000):
    recs = [corpus.by_id[x] for x in corpus.sessions[sid]["records"]]
    return "\n".join(f"{r['author']}: {r['ask']} {r['answer']}".strip() for r in recs)[:cap]


def herb(q, jev):
    corpus, gold = data.load_corpus(q, "A")
    gs = {corpus.by_id[x]["session_id"] for x in gold}
    c = Ctx(q, corpus, gold, jev, Meter())
    seeds = list(dict.fromkeys(corpus.by_id[r]["session_id"] for r in c.hybrid(120)))[:40]
    chans = {channel(corpus.sessions[s]["name"]) for s in gs}
    seeded = {channel(corpus.sessions[s]["name"]) for s in seeds}
    out = []
    for sid in corpus.sessions:
        if channel(corpus.sessions[sid]["name"]) not in seeded:
            continue
        a = jev.ask({"question": q["question"], "session": {"name": corpus.sessions[sid]["name"], "text": sess_text(corpus, sid)}},
                    {k: noul(v) for k, v in HERB_Q.items()}, c.meter)
        out.append((sid in gs, sid in seeds, {k: a[k]["noul"] for k in HERB_Q}))
    return {"qid": q["qid"], "type": q["type"], "gold": len(gs), "gold_in_seeds": len(gs & set(seeds)),
            "gold_in_channels": sum(channel(corpus.sessions[s]["name"]) in seeded for s in gs),
            "cands": len(out), "rows": out, "cost": c.meter.as_dict()["cost"], "chans": len(chans)}


def lme(q, jev, n0=40):
    corpus, gold = data.load_corpus(q, "S")
    c = Ctx(q, corpus, gold, jev, Meter())
    cand = c.hybrid(n0)
    out = []
    for i in range(0, len(cand), 10):
        batch = cand[i:i + 10]
        recs = {f"r{j}": {"date": corpus.by_id[r]["timestamp"][:10], "ask": corpus.by_id[r]["ask"][:1500],
                          "answer": corpus.by_id[r]["answer"][:1500]} for j, r in enumerate(batch)}
        qs = {f"r{j}_{k}": noul(v.replace("{i}", str(j))) for j in range(len(batch)) for k, v in LME_Q.items()}
        a = jev.ask({"question": q["question"], "question_date": q["date"][:10], "records": recs}, qs, c.meter)
        for j, r in enumerate(batch):
            out.append((r in gold, i + j, {k: a[f"r{j}_{k}"]["noul"] for k in LME_Q}))
    return {"qid": q["qid"], "type": q["type"], "gold": len(gold), "gold_in_cand": len(set(gold) & set(cand)),
            "rows": out, "cost": c.meter.as_dict()["cost"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--n", type=int, default=60)
    a = ap.parse_args()
    qs = [q for s in ("dev", "test") for q in data.split(a.bench, s) if q["answerable"]]
    random.Random(3).shuffle(qs)
    jev = Jev()
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda q: (herb if a.bench == "herb" else lme)(q, jev), qs[: a.n]))
    names = list(HERB_Q if a.bench == "herb" else LME_Q)
    g = sum(r["gold"] for r in res)
    print(a.bench, len(res), "questions; mean Jev $", round(sum(r["cost"] for r in res) / len(res), 5))
    for k in ("gold_in_seeds", "gold_in_channels", "gold_in_cand"):
        if k in res[0]:
            print(k, f"{sum(r[k] for r in res) / g:.0%}")
    combos = {k: (lambda p, k=k: p[k]) for k in names}
    combos["max of first two"] = lambda p: max(p[names[0]], p[names[1]])
    combos["max of all"] = lambda p: max(p.values())
    combos["mean of all"] = lambda p: sum(p.values()) / len(p)
    for nm, f in combos.items():
        lab, sc = zip(*[(y, f(p)) for r in res for y, _, p in r["rows"]])
        line = f"{nm:18s} AUROC {auroc(list(zip(sc, lab))):.3f}"
        for th in (0.3, 0.5, 0.7):
            keep = [y for y, s in zip(lab, sc) if s >= th]
            line += f" | >={th}: recall {sum(keep) / g:.0%} precision {sum(keep) / max(1, len(keep)):.0%} kept/q {len(keep) / len(res):.1f}"
        empty = sum(not any(f(p) >= 0.5 for _, _, p in r["rows"]) for r in res)
        print(line, "| no record kept:", empty)


if __name__ == "__main__":
    main()
