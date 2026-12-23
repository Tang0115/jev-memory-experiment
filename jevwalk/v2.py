"""Version 2, designed after reading version 1's results. Version 1 methods stay frozen.

What changed and why:
- LongMemEval: Jev rejected records that hold half an answer ("days between A and B"). V2 asks three
  smaller questions per record (answers it, mentions part of it, tells something personal that
  matters) and never hands the writer an empty page.
- HERB: answers sit in whole channels, not single messages. V2 finds channels by the product name in
  the question, follows one graph link (channels run by the same team, which reaches older versions
  under other codenames), lets Jev pick channels, then days, and passes whole channel-days on.
- V2's findings can be handed to the agent as a starting point (method AH).
Tuned on questions version 1 already used. Tested once on the unused "fresh" questions."""
import re
from concurrent.futures import ThreadPoolExecutor

from . import methods as m
from .jev import noul

# FROZEN 2026-12-22 before any fresh question was run. Do not change; make a version 3 instead.
CFG = {"lme": {"n0": 50, "floor": 0.5, "k": 14, "min": 5, "enough": 0.4},
       "herb": {"hits": 60, "team": 0.6, "max_channels": 260, "top_channels": 25, "ch_floor": 0.3,
                "max_days": 160, "floor": 0.5, "min": 8, "chars": 76000, "enough": 0.7,
                "relation": 0, "fill": 0.2}}

LME_Q = {
    "helps": "Does `records.r{i}` contain information that helps answer `question`?",
    "mentions": "Does `records.r{i}` mention any of the specific events, people, items or activities that `question` asks about, even if it does not answer `question` by itself?",
    "personal": "Does `records.r{i}` reveal something about the user's own life, tastes, belongings or plans that a helpful reply to `question` should take into account?",
}
CH_Q = "Is `channel` a place where the information that `question` asks for would be written down?"
DAY_Q = {
    "helps": "Does `session` contain information that helps answer `question`?",
    "part": "Is `session` one of the places someone would have to read to put together a complete answer to `question`?",
    "kind": "Is `session` about the same product, activity and kind of work that `question` asks about?",
}


def lme(c, cfg):
    cand, by = c.hybrid(cfg["n0"]), c.corpus.by_id

    def run(i):
        batch = cand[i:i + 10]
        recs = {f"r{j}": {"date": by[r]["timestamp"][:10], "ask": by[r]["ask"][:1500], "answer": by[r]["answer"][:1500]}
                for j, r in enumerate(batch)}
        qs = {f"r{j}_{k}": noul(v.replace("{i}", str(j))) for j in range(len(batch)) for k, v in LME_Q.items()}
        a = c.jev.ask({"question": c.q["question"], "question_date": (c.q["date"] or "")[:10], "records": recs}, qs, c.meter)
        return [(r, [a[f"r{j}_{k}"]["noul"] for k in LME_Q]) for j, r in enumerate(batch)]

    with ThreadPoolExecutor(8) as ex:
        ps = dict(x for b in ex.map(run, range(0, len(cand), 10)) for x in b)
    # rank by the average of the three; keep anything where one of them is a clear yes
    order = sorted(ps, key=lambda r: -sum(ps[r]))
    kept = [r for r in order if max(ps[r]) >= cfg["floor"]][:cfg["k"]]
    kept += [r for r in order if r not in kept][:max(0, cfg["min"] - len(kept))]
    read = [[r, round(max(p), 3)] for r, p in ps.items()]
    return kept, read, [{"ev": "judge", "judged": len(ps), "kept": len(kept)}]


def channel(name):
    return re.sub(r"\s+\d{4}-\d\d-\d\d$", "", name)


def channel_index(corpus):
    """channel -> its sessions in time order, and the people seen in it."""
    ch, team = {}, {}
    for sid, s in corpus.sessions.items():
        k = channel(s["name"])
        ch.setdefault(k, []).append(sid)
        t = team.setdefault(k, set())
        for x in s["records"]:
            r = corpus.by_id[x]
            t.update(r.get("people") or [])
            if r.get("author_id"):
                t.add(r["author_id"])
    for k in ch:
        ch[k].sort(key=lambda s: corpus.sessions[s]["ts"] or "")
    return ch, team


def text(corpus, sid, cap):
    recs = [corpus.by_id[x] for x in corpus.sessions[sid]["records"]]
    return "\n".join(f"{r['author']}: {r['ask']} {r['answer']}".strip() for r in recs)[:cap]


def herb(c, cfg):
    corpus, sess = c.corpus, c.corpus.sessions
    ch, team = c._once("channels", lambda: channel_index(corpus))
    # 1. exact lookup: product-style names (two capitals, one word) that appear in channel names
    words = [w.lower() for w in re.findall(r"\b[A-Z][a-z]+[A-Z]\w*", c.q["question"])]
    named = [k for k in ch if any(w in k.lower() for w in words)]
    # 2. search
    hit = list(dict.fromkeys(channel(sess[corpus.by_id[r]["session_id"]]["name"]) for r in c.hybrid(cfg["hits"])))
    base = list(dict.fromkeys(named or hit))
    # 3. graph link: channels whose people are mostly the same team
    crew = set().union(*[team[k] for k in base if k.startswith("#")], set())
    near = sorted((k for k in ch if k not in set(base) and len(team[k]) > 1
                   and len(team[k] & crew) >= cfg["team"] * len(team[k])),
                  key=lambda k: (not k.startswith("#"), k.startswith("PR "), -len(team[k] & crew), k))
    cand = list(dict.fromkeys(base + hit[:15] + near))[:cfg["max_channels"]]
    product = ", ".join(w for w in re.findall(r"\b[A-Z][a-z]+[A-Z]\w*", c.q["question"]))

    def relation(k):
        if not cfg["relation"]:
            return "product name" if k in named else "same team or search"
        if k in named:
            return f"its name contains {product}"
        if k in near:
            return f"run by the same team as {product}; a different product name here usually means an earlier version of {product}"
        return "found by search; may belong to another product"

    def judge_channel(k):
        days = ch[k]
        pick = days if len(days) <= 3 else [days[0], days[len(days) // 2], days[-1]]
        a = c.jev.ask({"question": c.q["question"], "channel": {
            "name": k, "days": len(days), "relation": relation(k),
            "samples": [text(corpus, s, 700) for s in pick]}}, {"place": noul(CH_Q)}, c.meter)
        return a["place"]["noul"]

    def judge_day(sid):
        a = c.jev.ask({"question": c.q["question"], "session": {"name": sess[sid]["name"], "text": text(corpus, sid, 6000)}},
                      {k: noul(v) for k, v in DAY_Q.items()}, c.meter)
        return [a[k]["noul"] for k in DAY_Q]

    with ThreadPoolExecutor(8) as ex:
        cp = dict(zip(cand, ex.map(judge_channel, cand)))
        good = sorted((k for k in cand if cp[k] >= cfg["ch_floor"]), key=lambda k: -cp[k])[:cfg["top_channels"]]
        good = good or sorted(cand, key=lambda k: -cp[k])[:3]
        days = [s for k in good for s in ch[k]][:cfg["max_days"]]
        dp = dict(zip(days, ex.map(judge_day, days)))
    score = {s: (sum(dp[s]) / 3 + cp[channel(sess[s]["name"])]) / 2 for s in days}
    order = sorted(days, key=lambda s: -score[s])
    keep, size, kept = [], 0, []
    for i, s in enumerate(order):
        n = sum(min(len(corpus.by_id[x]["ask"]), 1500) + min(len(corpus.by_id[x]["answer"]), 6000) + 140 for x in sess[s]["records"])
        if (max(dp[s]) < cfg["floor"] and i >= cfg["min"]) or size + n > cfg["chars"]:
            continue
        keep.append(s)
        size += n
    # lists must be complete: when enough of a channel is kept, take its other days too, best channels first
    if cfg["fill"]:
        for k in good:
            mine = [s for s in ch[k] if s in dp]
            if mine and sum(s in keep for s in mine) >= cfg["fill"] * len(mine):
                for s in mine:
                    n = sum(min(len(corpus.by_id[x]["ask"]), 1500) + min(len(corpus.by_id[x]["answer"]), 6000) + 140 for x in sess[s]["records"])
                    if s not in keep and size + n <= cfg["chars"]:
                        keep.append(s)
                        size += n
    for s in keep:
        kept += sess[s]["records"]
    read = [[sess[s]["records"][0], round(score[s], 3)] for s in days]
    return kept, read, [{"ev": "channels", "named": len(named), "same_team": len(near), "judged": len(cand), "kept": good},
                        {"ev": "days", "judged": len(days), "kept": len(keep), "chars": size}]


def v2(c, over=None):
    cfg = dict(CFG[c.q["bench"]], **(over or {}))
    kept, read, trace = (lme if c.q["bench"] == "lme" else herb)(c, cfg)
    pe = m.enough_single(c, kept) if kept else 0.0
    trace.append({"ev": "check", "p": pe, "bar": cfg["enough"]})
    return m.out(kept, stop="enough" if pe >= cfg["enough"] else "not_enough", read=read, trace=trace)
