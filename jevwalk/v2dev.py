"""Search quality of a method against the benchmark's evidence marks. Jev only, no Claude.
python3 -m jevwalk.v2dev --bench herb --size B --n 24 [--methods GX,V2]"""
import argparse
import random
from concurrent.futures import ThreadPoolExecutor

from . import data
from .jev import Jev, Meter
from .methods import METHODS, Ctx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--size", required=True)
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--methods", default="V2")
    a = ap.parse_args()
    qs = [q for s in ("dev", "test") for q in data.split(a.bench, s) if q["answerable"]]
    random.Random(3).shuffle(qs)
    jev = Jev()

    def one(q, meth):
        corpus, gold = data.load_corpus(q, a.size)
        mt = Meter()
        over = {k: float(v) for k, v in (x.split("=") for x in meth[3:].split(","))} if ":" in meth else None
        r = METHODS[meth[:2]](Ctx(q, corpus, gold, jev, mt), *([over] if over else []))
        chars, k = 0, []
        for x in r["record_ids"]:  # what the writer would really see
            chars += len(corpus.by_id[x]["ask"][:1500]) + len(corpus.by_id[x]["answer"][:6000]) + 140
            if chars > 80000:
                break
            k.append(x)
        g = set(gold)
        return q["type"], len(g & set(k)) / max(1, len(g)), len(g & set(k)) / max(1, len(k)), chars, mt.as_dict()["cost"], r["stop"]

    for meth in a.methods.split(";"):
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda q: one(q, meth), qs[: a.n]))
        n = len(res)
        print(f"{a.bench} {a.size} {meth} n={n}: evidence recall {sum(r[1] for r in res)/n:.0%}, all found {sum(r[1] > .99 for r in res)/n:.0%}, "
              f"none found {sum(r[1] == 0 for r in res)/n:.0%}, precision {sum(r[2] for r in res)/n:.0%}, chars {sum(r[3] for r in res)/n:,.0f}, "
              f"Jev ${sum(r[4] for r in res)/n:.4f}, says enough {sum(r[5] == 'enough' for r in res)/n:.0%}", flush=True)
        for t in sorted({r[0] for r in res}):
            x = [r[1] for r in res if r[0] == t]
            print(f"   {t}: recall {sum(x)/len(x):.0%} (n={len(x)})")


if __name__ == "__main__":
    main()
