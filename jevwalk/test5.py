"""Test 5: how can Jev know the collected context is enough?

For each dev question we build contexts whose coverage we control (all the evidence, half of it,
none of it, evidence mixed with look-alike records). The truth for "was it enough?" is whether
the writer, given that context, is graded correct. Four checks are then compared:

  single   the original single question: "the collected context contains enough information ..."
  twopart  GX's two questions: is the needed information stated / is something needed missing
  facts    Sonnet lists the facts the question needs (without seeing the context); Jev checks each
  claim    check the written answer instead: is it supported by the context, and does it commit

  python3 -m jevwalk.test5 --bench lme --size S --split dev [--limit N] [--fake]
"""
import argparse
import hashlib
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor

from . import config, data, llm, search
from .jev import Jev, Meter, noul

CHECKS = ["single", "twopart", "facts", "claim"]
FACTS_PROMPT = ("List the separate pieces of information someone must find in a log to answer the question. "
                "Write each as a short noun phrase describing what is needed, not a guess at its value. "
                "At most 4. Reply with a JSON list of strings and nothing else.")


def ctx_state(corpus, rids, cap=16):
    return [{"date": corpus.by_id[r]["timestamp"][:10], "author": corpus.by_id[r]["author"],
             "ask": corpus.by_id[r]["ask"][:600], "answer": corpus.by_id[r]["answer"][:1800]} for r in rids[:cap]]


def needed_facts(q, fake):
    r = llm.claude(f"Question: {q['question']}", config.WRITER_MODEL, FACTS_PROMPT,
                   fake=json.dumps(["the fact asked for"]) if fake else None)
    try:
        facts = json.loads(re.search(r"\[.*\]", r["text"], re.S).group(0))
        return [str(f) for f in facts][:4] or [q["question"]]
    except Exception:
        return [q["question"]]


def contexts(q, corpus, gold, fake, k):
    rng = random.Random(int(hashlib.md5(q["qid"].encode()).hexdigest()[:8], 16))
    bm25, dense = search.BM25(corpus.records), search.Dense(corpus, fake)
    hits = [rid for rid, _ in search.hybrid(bm25, dense, q["question"], 60)]
    if q["bench"] == "lme":   # the benchmark's own notion of evidence is the whole session
        want = set(q["gold_sessions"])
        gold = [r["id"] for r in corpus.records if r["session_id"] in want]
    gold = [g for g in gold if g in corpus.by_id]
    look = [h for h in hits if h not in set(gold)][:k]
    out = {"lookalikes": look}
    if gold and q["answerable"]:
        out["all_evidence"] = gold[:k * 3]
        half = gold[: max(1, len(gold) // 2)] if len(gold) > 1 else []
        if half:
            out["half_evidence"] = half[:k * 3]
        mixed = gold[:k * 2] + look[: max(2, k // 2)]
        rng.shuffle(mixed)
        out["evidence_plus_lookalikes"] = mixed
    return out


def one(q, size, jev, fake):
    corpus, gold = data.load_corpus(q, size)
    k = 8 if q["bench"] == "lme" else 20
    facts = needed_facts(q, fake)
    rows = []
    for name, rids in contexts(q, corpus, gold, fake, k).items():
        w = llm.write(q, corpus, rids, fake)
        g = llm.grade(q, w["text"], fake)
        m = Meter()
        st = ctx_state(corpus, rids)
        a = jev.ask({"question": q["question"], "records": st},
                    {"enough": noul("The collected context contains enough information to fully answer the question.")}, m)
        b = jev.ask({"question": q["question"], "context": st}, {
            "stated": noul("Does `context` state the specific information that `question` asks for?"),
            "missing": noul("Is some information that is needed to answer `question` absent from `context`?")}, m)
        c = jev.ask({"question": q["question"], "context": st},
                    {f"f{i}": noul(f"Does `context` state this: {f}?") for i, f in enumerate(facts)}, m)
        d = jev.ask({"question": q["question"], "answer": w["text"][:3000], "context": st}, {
            "supported": noul("Is every factual claim in `answer` stated in `context`?"),
            "commits": noul("Does `answer` give a definite answer to `question`?"),
            "declines": noul("Does `answer` say that the needed information is missing or not available?")}, m)
        fs = [c[f"f{i}"]["noul"] for i in range(len(facts))]
        rows.append({
            "qid": q["qid"], "type": q["type"], "answerable": q["answerable"], "context": name, "n_records": len(rids),
            "verdict": g["verdict"], "answer": w["text"][:600], "facts": facts,
            "scores": {"single": a["enough"]["noul"],
                       "twopart": min(b["stated"]["noul"], 1 - b["missing"]["noul"]),
                       "facts": min(fs),
                       "claim": min(d["supported"]["noul"], d["commits"]["noul"], 1 - d["declines"]["noul"])},
            "raw": {"stated": b["stated"]["noul"], "missing": b["missing"]["noul"], "facts": fs,
                    "supported": d["supported"]["noul"], "commits": d["commits"]["noul"], "declines": d["declines"]["noul"]},
            "jev_tokens": m.as_dict()["tokens"]})
    return rows


def auroc(pairs):
    pos = [p for p, y in pairs if y]
    neg = [p for p, y in pairs if not y]
    if not pos or not neg:
        return float("nan")
    return sum((x > y) + 0.5 * (x == y) for x in pos for y in neg) / (len(pos) * len(neg))


def summarise(rows):
    n = len(rows)
    right = sum(r["verdict"] == "correct" for r in rows)
    lines = [f"{n} contexts; the writer was graded correct on {right} ({right / max(1, n):.0%}). "
             "'Right when it says enough' = share of those contexts where the writer was correct.", "",
             "| Check | AUROC | Says enough at 0.5 | Right when enough, 0.5 | Says enough at 0.7 | Right when enough, 0.7 | Says enough at 0.9 | Right when enough, 0.9 |",
             "|---|---|---|---|---|---|---|---|"]
    for c in CHECKS:
        pairs = [(r["scores"][c], r["verdict"] == "correct") for r in rows]
        cells = [c, f"{auroc(pairs):.3f}"]
        for t in (0.5, 0.7, 0.9):
            yes = [y for p, y in pairs if p >= t]
            cells += [f"{len(yes) / max(1, n):.0%} ({len(yes)})", f"{sum(yes) / len(yes):.0%}" if yes else "n/a"]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "Writer correct by context kind:", "", "| Context | n | Writer correct |", "|---|---|---|"]
    for name in sorted({r["context"] for r in rows}):
        rs = [r for r in rows if r["context"] == name]
        lines.append(f"| {name} | {len(rs)} | {sum(r['verdict'] == 'correct' for r in rs) / len(rs):.0%} |")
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
    qs = data.split(a.bench, a.split)[: a.limit]
    jev = Jev(fake=a.fake)
    with ThreadPoolExecutor(4) as ex:
        rows = [r for rs in ex.map(lambda q: one(q, a.size, jev, a.fake), qs) for r in rs]
    tag = f"test5{'-fake' if a.fake else ''}_{a.bench}_{a.size}_{a.split}"
    (config.RESULTS / f"{tag}.json").write_text(json.dumps(rows))
    text = "\n".join([f"# Test 5: how Jev can know it has enough ({a.bench} {a.size}, {a.split} split, {len(qs)} questions)", ""]
                     + summarise(rows)) + "\n"
    (config.RESULTS / f"{tag}.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
