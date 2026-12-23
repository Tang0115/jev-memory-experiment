"""Sanity bars from METHOD.md. Run OR and NC first, then this.

  python3 -m jevwalk.run run --bench lme --size S --methods OR,NC --limit 30
  python3 -m jevwalk.sanity --bench lme --size S

S0: perfect context correct on at least 80% of answerable questions.
S1: no context correct on at most 15% of answerable questions.
S2: the grader accepts at most 1 of 10 deliberately mismatched answers.
"""
import argparse
import json

from . import config, data, llm
from .report import load


def main():
    config.load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--size", required=True)
    a = ap.parse_args()
    rows = load()
    o = [r for r in rows.get((a.bench, a.size, "OR"), {}).values() if r["answerable"]]
    n = [r for r in rows.get((a.bench, a.size, "NC"), {}).values() if r["answerable"]]
    s0 = sum(r["verdict"] == "correct" for r in o) / max(1, len(o))
    s1 = sum(r["verdict"] == "correct" for r in n) / max(1, len(n))
    qs = {q["qid"]: q for q in data.questions(a.bench)}
    o.sort(key=lambda r: r["qid"])
    accepted, detail = 0, []
    for i in range(min(10, len(o))):
        q, other = qs[o[i]["qid"]], o[(i + len(o) // 2) % len(o)]
        g = llm.grade(q, other["answer"])
        accepted += g["verdict"] == "correct"
        detail.append({"question": q["qid"], "reply_from": other["qid"], "verdict": g["verdict"]})
    out = {"bench": a.bench, "size": a.size,
           "S0_perfect_context_correct": round(s0, 3), "S0_n": len(o), "S0_pass": s0 >= 0.8,
           "S1_no_context_correct": round(s1, 3), "S1_n": len(n), "S1_pass": s1 <= 0.15,
           "S2_mismatched_accepted": accepted, "S2_n": len(detail), "S2_pass": accepted <= 1, "S2_detail": detail,
           "OR_verdicts": {v: sum(r["verdict"] == v for r in o) for v in ("correct", "partial", "wrong", "unparsed")}}
    (config.RESULTS / f"sanity_{a.bench}_{a.size}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "S2_detail"}, indent=1))


if __name__ == "__main__":
    main()
