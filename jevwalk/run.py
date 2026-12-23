"""Run methods over questions. One JSON row per question and method, appended to
results/rows/<bench>_<size>_<method>.jsonl. Re-running skips rows that already exist.

  python -m jevwalk.run prep
  python -m jevwalk.run run --bench lme --size S --methods K8,HJ,GX --split test --limit 3 [--fake]
"""
import argparse
import datetime as dt
import json
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from . import agents, config, data, llm
from .jev import Jev, Meter
from .methods import METHODS, Ctx

AGENTS = ("AG", "AS")


def rows_dir(fake):
    d = config.RESULTS / ("rows-fake" if fake else "rows")
    d.mkdir(parents=True, exist_ok=True)
    return d


def usage(r):
    return {k: r.get(k, 0) for k in ("input", "output", "cache_read", "cache_write", "cost", "ms", "turns")}


def run_one(q, size, method, jev, fake):
    t0 = time.time()
    corpus, gold = data.load_corpus(q, size)
    meter = Meter()
    if method == "AH":  # the grep agent, started from version 2's findings (its Jev cost is included)
        res = METHODS["V2"](Ctx(q, corpus, gold, jev, meter, fake))
        w = agents.run(q, corpus, size, method, fake, start=res["record_ids"])
        res = dict(res, start_ids=res["record_ids"], record_ids=w["record_ids"])
    elif method in AGENTS:
        w = agents.run(q, corpus, size, method, fake)
        res = {"record_ids": w["record_ids"], "stop": "agent", "error": None, "read": [], "trace": []}
    elif method[:3] in ("GX:", "GS:", "V2:"):
        # dev-split tuning only, e.g. "GX:k=12,rounds=0"
        over = {k: float(v) if "." in v else int(v) for k, v in (kv.split("=") for kv in method[3:].split(","))}
        res = METHODS[method[:2]](Ctx(q, corpus, gold, jev, meter, fake), over)
        w = llm.write(q, corpus, res["record_ids"], fake)
    else:
        res = METHODS[method](Ctx(q, corpus, gold, jev, meter, fake))
        w = llm.write(q, corpus, res["record_ids"], fake, full=method == "FC")
    g = llm.grade(q, w["text"], fake)
    found = set(res["record_ids"])
    found_sessions = {corpus.by_id[r]["session_id"] for r in found if r in corpus.by_id}
    gold_sessions = q.get("gold_sessions") or sorted({corpus.by_id[r]["session_id"] for r in gold if r in corpus.by_id})
    return {
        "bench": q["bench"], "size": size, "method": method, "qid": q["qid"], "type": q["type"],
        "answerable": q["answerable"], "answer": w["text"], "verdict": g["verdict"], "grade_reason": g["reason"],
        "record_ids": res["record_ids"], "records_shown": w.get("records_shown"), "stop": res["stop"],
        "error": res["error"], "read": res["read"], "trace": res["trace"],
        "n_records_in_log": len(corpus.records), "gold_records": len(gold),
        "gold_records_found": len(found & set(gold)),
        "gold_sessions": len(gold_sessions), "gold_sessions_found": len(found_sessions & set(gold_sessions)),
        "jev": meter.as_dict(), "writer": usage(w), "grader": usage(g),
        "models": {"jev": jev.model if jev else None, "writer": w.get("model"), "grader": g.get("model")},
        "seconds": round(time.time() - t0, 2), "at": dt.datetime.now().isoformat(timespec="seconds"),
    }


def run(bench, size, methods, split, limit=None, fake=False, workers=4, qids=None):
    qs = data.split(bench, split)
    if qids:
        qs = [q for q in qs if q["qid"] in set(qids)]
    if limit:
        # take a spread over question types, not the first N (the files are grouped by type)
        by = {}
        for q in qs:
            by.setdefault(q["type"], []).append(q)
        spread = [q for i in range(max(map(len, by.values()))) for t in sorted(by) for q in by[t][i:i + 1]]
        qs = spread[:limit]
    jev = Jev(fake=fake)
    stop = threading.Event()
    lock = threading.Lock()
    summary = {}
    for method in methods:
        path = rows_dir(fake) / f"{bench}_{size}_{method.replace(':', '-').replace(',', '-').replace('=', '')}.jsonl"
        done = set()
        if path.exists():
            done = {json.loads(line)["qid"] for line in path.read_text().splitlines() if line.strip()}
        todo = [q for q in qs if q["qid"] not in done]
        errors = 0

        def work(q):
            nonlocal errors
            if stop.is_set():
                return
            try:
                row = run_one(q, size, method, jev, fake)
            except config.StopRun as e:
                stop.set()
                print(f"STOP: {e}", flush=True)
                return
            except Exception:
                with lock:
                    errors += 1
                    with open(rows_dir(fake) / "errors.log", "a") as f:
                        f.write(f"--- {bench} {size} {method} {q['qid']}\n{traceback.format_exc()}\n")
                return
            with lock, open(path, "a") as f:
                f.write(json.dumps(row) + "\n")

        # agents on a shared corpus prepare folders under a lock; a small pool is enough
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(work, todo))
        summary[method] = {"asked": len(qs), "already_done": len(done), "errors": errors}
        print(f"{bench} {size} {method}: {len(todo)} to do, {len(done)} already done, {errors} errors", flush=True)
        if stop.is_set():
            print("Run stopped on a quota, login or budget error. Fix it and re-run the same command to resume.")
            break
    return summary


def main():
    config.load_env()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prep")
    r = sub.add_parser("run")
    r.add_argument("--bench", required=True, choices=["lme", "herb"])
    r.add_argument("--size", required=True, choices=["S", "M", "A", "B"])
    r.add_argument("--methods", required=True)
    r.add_argument("--split", default="test", choices=["test", "dev", "agent", "fresh", "fresh_agent"])
    r.add_argument("--limit", type=int)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    if a.cmd == "prep":
        data.prep_longmemeval()
        print({b: {k: len(v) for k, v in d.items()} for b, d in data.make_splits().items()})
        return
    if a.size not in data.SIZES[a.bench]:
        ap.error(f"{a.bench} sizes are {data.SIZES[a.bench]}")
    run(a.bench, a.size, a.methods.split(","), a.split, a.limit, a.fake, a.workers)


if __name__ == "__main__":
    main()
