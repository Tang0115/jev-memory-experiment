"""Test 4: how much context does Jev need to judge a record well? Jev only, no Claude.

For each question: the records known to hold the answer, plus hard negatives (top search hits that
are not evidence) and random negatives. Jev is asked "does this record help answer the question?"
under different views of the record. We then measure how well each view separates evidence from
the rest.

  python3 -m jevwalk.test4 --bench lme --size S --split dev [--limit N] [--fake]
"""
import argparse
import hashlib
import json
import random
from concurrent.futures import ThreadPoolExecutor

from . import config, data, search
from .jev import Jev, Meter, noul

VIEWS = ["label", "c300", "c1500", "c6000", "chunks", "batch12"]


def view_state(r, view):
    head = {"session": r["session_name"], "author": r["author"], "date": r["timestamp"][:10]}
    if view == "label":
        return dict(head, start=" ".join((r["ask"] or r["answer"]).split())[:90])
    n = int(view[1:])
    return dict(head, ask=r["ask"][: max(150, n // 4)], answer=r["answer"][:n])


def chunks(r, size=1200):
    text = (r["ask"] + "\n" + r["answer"]).strip()
    return [text[i:i + size] for i in range(0, max(len(text), 1), size)][:12]


def judge(jev, q, r, view, meter):
    ins = f"This record contains information that helps answer the question: {q['question']}"
    if view == "chunks":
        head = {"session": r["session_name"], "author": r["author"], "date": r["timestamp"][:10]}
        ps = [jev.ask(dict(head, text=c), {"helps": noul(ins)}, meter)["helps"]["noul"] for c in chunks(r)]
        return max(ps)
    return jev.ask(view_state(r, view), {"helps": noul(ins)}, meter)["helps"]["noul"]


def judge_batch(jev, q, recs, meter):
    state = {"question": q["question"], "question_date": q.get("date") or "unknown",
             "records": {f"r{i}": {"session": r["session_name"], "author": r["author"], "date": r["timestamp"][:10],
                                   "ask": r["ask"][:1500], "answer": r["answer"][:3000]} for i, r in enumerate(recs)}}
    qs = {f"r{i}": noul(f"Does `records.r{i}` contain information that helps answer `question`?") for i in range(len(recs))}
    a = jev.ask(state, qs, meter)
    return [a[f"r{i}"]["noul"] for i in range(len(recs))]


def auroc(pairs):
    pos = [p for p, y in pairs if y]
    neg = [p for p, y in pairs if not y]
    if not pos or not neg:
        return None
    wins = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg)
    return wins / (len(pos) * len(neg))


def one(q, size, jev, fake):
    corpus, gold = data.load_corpus(q, size)
    gold = [g for g in gold if g in corpus.by_id][:15]
    if not gold:
        return None
    rng = random.Random(int(hashlib.md5(q["qid"].encode()).hexdigest()[:8], 16))
    bm25, dense = search.BM25(corpus.records), search.Dense(corpus, fake)
    hard = [rid for rid, _ in search.hybrid(bm25, dense, q["question"], 40) if rid not in gold][:10]
    rest = [r["id"] for r in corpus.records if r["id"] not in gold and r["id"] not in hard]
    easy = rng.sample(rest, min(10, len(rest)))
    items = [(rid, True, "gold") for rid in gold] + [(rid, False, "hard") for rid in hard] + [(rid, False, "easy") for rid in easy]
    rng.shuffle(items)
    out = {"qid": q["qid"], "type": q["type"], "p": {}, "tokens": {},
           "items": [{"id": rid, "gold": y, "kind": k,
                      "chars": len(corpus.by_id[rid]["ask"]) + len(corpus.by_id[rid]["answer"])} for rid, y, k in items]}
    # follow-up views added after the first run (2026-12-22):
    # single_q = one record per request but with the batch wording, to separate wording from batching;
    # session  = judge the record's whole session (up to 6,000 characters); truth = session holds evidence.
    m = Meter()
    out["p"]["single_q"] = [judge_batch(jev, q, [corpus.by_id[rid]], m)[0] for rid, _, _ in items]
    out["tokens"]["single_q"] = m.as_dict()["tokens"]
    gold_s = {corpus.by_id[g]["session_id"] for g in gold}
    sids = sorted({corpus.by_id[rid]["session_id"] for rid, _, _ in items})
    m = Meter()
    sp = []
    for sid in sids:
        recs = [corpus.by_id[x] for x in corpus.sessions[sid]["records"]]
        text = "\n".join(f"{r['author']}: {r['ask']} {r['answer']}".strip() for r in recs)[:6000]
        a = jev.ask({"question": q["question"], "session": {"name": corpus.sessions[sid]["name"], "text": text}},
                    {"helps": noul("Does `session` contain information that helps answer `question`?")}, m)
        sp.append(a["helps"]["noul"])
    out["sessions"] = [{"id": sid, "gold": sid in gold_s, "p": p} for sid, p in zip(sids, sp)]
    out["tokens"]["session"] = m.as_dict()["tokens"]
    for view in VIEWS:
        m = Meter()
        if view == "batch12":
            ps = []
            for i in range(0, len(items), 12):
                ps += judge_batch(jev, q, [corpus.by_id[rid] for rid, _, _ in items[i:i + 12]], m)
        else:
            ps = [judge(jev, q, corpus.by_id[rid], view, m) for rid, _, _ in items]
        out["p"][view] = ps
        out["tokens"][view] = m.as_dict()["tokens"]
    return out


def summarise(rows):
    lines = ["| View | Records judged | AUROC | Evidence kept at 0.5 | Non-evidence kept at 0.5 | Hard negatives kept at 0.5 | Jev tokens per record |",
             "|---|---|---|---|---|---|---|"]
    for view in VIEWS + ["single_q"]:
        pairs, hard, tok, n = [], [], 0, 0
        for r in rows:
            for it, p in zip(r["items"], r["p"][view]):
                pairs.append((p, it["gold"]))
                if it["kind"] == "hard":
                    hard.append(p)
            tok += r["tokens"][view]
            n += len(r["items"])
        pos = [p for p, y in pairs if y]
        neg = [p for p, y in pairs if not y]
        a = auroc(pairs)
        lines.append(f"| {view} | {n} | {a:.3f} | {sum(p >= 0.5 for p in pos) / max(1, len(pos)):.0%} | "
                     f"{sum(p >= 0.5 for p in neg) / max(1, len(neg)):.0%} | "
                     f"{sum(p >= 0.5 for p in hard) / max(1, len(hard)):.0%} | {tok / max(1, n):,.0f} |")
    sp = [(x["p"], x["gold"]) for r in rows for x in r.get("sessions", [])]
    if sp:
        pos = [p for p, y in sp if y]
        neg = [p for p, y in sp if not y]
        lines += ["", f"Whole-session view: {len(sp)} sessions judged, AUROC {auroc(sp):.3f}, evidence sessions kept at 0.5: "
                  f"{sum(p >= 0.5 for p in pos) / max(1, len(pos)):.0%}, other sessions kept at 0.5: "
                  f"{sum(p >= 0.5 for p in neg) / max(1, len(neg)):.0%}, Jev tokens per session: "
                  f"{sum(r['tokens']['session'] for r in rows) / len(sp):,.0f}."]
    return lines


def main():
    config.load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--size", required=True)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    qs = [q for q in data.split(a.bench, a.split) if q["answerable"]][: a.limit]
    jev = Jev(fake=a.fake)
    with ThreadPoolExecutor(4) as ex:
        rows = [r for r in ex.map(lambda q: one(q, a.size, jev, a.fake), qs) if r]
    tag = f"test4{'-fake' if a.fake else ''}_{a.bench}_{a.size}_{a.split}"
    (config.RESULTS / f"{tag}.json").write_text(json.dumps(rows))
    text = "\n".join([
        f"# Test 4: how much context Jev needs ({a.bench} {a.size}, {a.split} split, {len(rows)} questions)", "",
        "Views: label = date, session and the first 90 characters; c300 / c1500 / c6000 = that many characters of the "
        "answer (plus a quarter as much of the ask); chunks = the record cut into 1,200-character pieces, best piece "
        "counts; batch12 = 12 records in one request, one question each.", ""] + summarise(rows)) + "\n"
    (config.RESULTS / f"{tag}.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
