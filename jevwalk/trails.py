"""Saved trails: does an agent get cheaper when it can start from notes left by earlier searches?
HERB large log, 10 products x 12 unused answerable questions, asked in a fixed order per product.
  COLD  the file-search agent, starting fresh each time
  TRAIL the same agent, which also leaves a short note, and sees the notes and opened files of the
        earlier questions on the same product (right or wrong: nothing from the grader is used)
python3 -m jevwalk.trails pilot | run | report"""
import collections, datetime as dt, json, random, re, statistics as st, subprocess, sys, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor
from . import agents, config, data, llm

OUT = config.RESULTS / "trails"
SYSTEM = ("You answer questions about past work recorded in this folder: one Markdown file per record in records/, plus INDEX.tsv "
          "(time, session, author, file, start of the ask). You have read-only file tools. " + agents.AGENT_RULES.format(source="those files"))
NOTE = (" After the SOURCES line, add one more line: TRAIL: at most 80 words for a colleague who gets a related question later. Say which channels, "
        "documents or meetings held the answer, and any renamed products or codenames you worked out. Only what you saw in the files.")
lock, stop = threading.Lock(), threading.Event()


def questions():
    p = OUT / "questions.json"
    if not p.exists():
        used = {q for v in json.loads((config.RESULTS / "splits.json").read_text())["herb"].values() for q in v}
        by = collections.defaultdict(list)
        for q in data.questions("herb"):
            if q["answerable"] and q["qid"] not in used: by[q["corpus_key"]].append(q["qid"])
        rng = random.Random(config.SEED + 3)
        OUT.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({k: rng.sample(sorted(by[k]), 12) for k in sorted(rng.sample(sorted(k for k in by if len(by[k]) >= 12), 10))}, indent=1))
    return json.loads(p.read_text())


def call(prompt, system, cwd):
    """One agent run with every tool call logged."""
    cmd = ["claude", "-p", "--safe-mode", "--model", config.AGENT_MODEL, "--system-prompt", system, "--tools", "Read,Grep,Glob", "--strict-mcp-config",
           "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--restricted", "--permission-prompts", "none"]
    p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=cwd, timeout=1800)
    ev = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
    d = next((e for e in reversed(ev) if e.get("type") == "result"), None)
    if d is None or d.get("is_error"):
        msg = str((d or {}).get("result") or p.stderr or p.stdout)[-600:]
        if any(w in msg.lower() for w in llm.STOP_WORDS): raise config.StopRun(msg)
        raise RuntimeError(msg)
    read, hits, tools = [], [], collections.Counter()
    for e in ev:
        for b in ((e.get("message") or {}).get("content") or []) if e.get("type") in ("assistant", "user") else []:
            if not isinstance(b, dict): continue
            if b.get("type") == "tool_use":
                tools[b["name"]] += 1
                m = re.search(r"records/(\d{5})\.md", str(b["input"].get("file_path", "")))
                if b["name"] == "Read" and m: read.append(int(m[1]))
            elif b.get("type") == "tool_result":
                f = {int(x) for x in re.findall(r"records/(\d{5})\.md", json.dumps(b.get("content")))}
                if 0 < len(f) <= 15: hits += sorted(f)  # a narrow search result counts as looked at
    u = d.get("usage") or {}
    return {"text": d.get("result") or "", "read": list(dict.fromkeys(read)), "hits": list(dict.fromkeys(hits)), "tools": dict(tools),
            "usage": {"input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0), "cache_read": u.get("cache_read_input_tokens", 0),
                      "cache_write": u.get("cache_creation_input_tokens", 0), "cost": d.get("total_cost_usd", 0.0), "ms": d.get("duration_ms", 0), "turns": d.get("num_turns", 1)}}


def cited(text, corpus, ix):
    """Files named on the SOURCES line, as record ids, file names, plain five-digit numbers or ranges."""
    m = re.search(r"SOURCES:?\W*(.*)", text, re.S)
    if not m: return []
    out = [ix[x] for x in agents.sources(text, corpus)]
    for a, b in re.findall(r"(?<![\w-])(\d{5})(?:\.md)?(?:\s*(?:-|–|to)\s*(\d{5}))?(?![\w])", m[1]):
        a, b = int(a), int(b or a)
        if a <= b < len(corpus.records) and b - a <= 40: out += range(a, b + 1)
    return list(dict.fromkeys(out))


def hint(corpus, past):
    if not past: return ""
    parts = []
    for r in past:
        by = collections.OrderedDict()
        for i in (r["cited"] + [x for x in r["read"] + r["hits"] if x not in r["cited"]])[:40]:
            by.setdefault(re.sub(r" \d{4}-\d\d-\d\d$", "", corpus.records[i]["session_name"])[:80], []).append(f"{i:05d}")
        parts.append(f"Earlier question: {r['question']}\nNote: {r['note'] or '(none)'}\nFiles looked at: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in by.items()))
    return ("\n\nNotes from earlier searches on related questions, oldest first. They may be incomplete, wrong or irrelevant. Use them as starting points and "
            "check the files before you rely on them. File numbers mean records/<number>.md.\n\n" + "\n\n".join(parts))


def one(arm, q, pos, corpus, past, folder, path):
    t0 = time.time()
    h = hint(corpus, past) if arm == "TRAIL" else ""
    r = call(f"Question: {q['question']}\n{agents.who(q)}{h}", SYSTEM + (NOTE if arm == "TRAIL" else ""), str(folder))
    m = re.search(r"\n?\W*TRAIL:\W*(.*)\Z", r["text"], re.S)
    note, text = (m[1].strip()[:900], r["text"][:m.start()].rstrip()) if arm == "TRAIL" and m else ("", r["text"])
    g = llm.grade(q, text)
    ix = {x["id"]: i for i, x in enumerate(corpus.records)} if not hasattr(corpus, "ix") else corpus.ix
    corpus.ix = ix
    row = {"arm": arm, "qid": q["qid"], "product": q["corpus_key"], "pos": pos, "type": q["type"], "question": q["question"], "answer": text, "note": note,
           "verdict": g["verdict"], "grade_reason": g["reason"], "cited": cited(text, corpus, ix), "read": r["read"], "hits": r["hits"],
           "tools": r["tools"], "trails_shown": len(past) if arm == "TRAIL" else 0, "hint_chars": len(h), "agent": r["usage"],
           "grader_cost": g["cost"], "seconds": round(time.time() - t0, 1), "at": dt.datetime.now().isoformat(timespec="seconds")}
    with lock, open(path, "a") as f: f.write(json.dumps(row) + "\n")
    print(f"{arm} {q['qid']} {row['verdict']} ${r['usage']['cost']:.3f} {row['seconds']:.0f}s", flush=True)
    return row


def go(sets, path, trail_workers, cold_workers):
    config.load_env()
    qs = {q["qid"]: q for q in data.questions("herb")}
    corpus = data.herb_corpus(next(iter(sets)), "B")
    folder = config.RUNS / "_master" / agents.safe(corpus.name)  # read-only tools, so every run shares one copy
    agents.ensure_runs()
    if not folder.exists(): agents.write_folder(corpus, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["arm"], r["qid"]): r for r in load(path)}

    def safe_one(arm, qid, pos, past):
        if (arm, qid) in done: return done[arm, qid]
        for k in range(3):
            if stop.is_set(): return None
            try: return one(arm, qs[qid], pos, corpus, past, folder, path)
            except config.StopRun as e: stop.set(); print("STOP:", e, flush=True)
            except Exception:
                with lock, open(path.with_suffix(".errors.log"), "a") as f: f.write(f"--- {arm} {qid} try {k}\n{traceback.format_exc()}\n")
                time.sleep(10)
        return None

    def chain(product):
        past = []
        for i, qid in enumerate(sets[product]):
            r = safe_one("TRAIL", qid, i, past)
            if r is None: print("CHAIN STOPPED", product, qid, flush=True); return  # re-run to resume in the same order
            past.append(r)

    with ThreadPoolExecutor(trail_workers) as a, ThreadPoolExecutor(cold_workers) as b:
        fs = [a.submit(chain, p) for p in sets]
        fs += [b.submit(safe_one, "COLD", sets[p][i], i, []) for i in range(max(map(len, sets.values()))) for p in sets if i < len(sets[p])]
        for f in fs: f.result()
    print("ENDED", len(load(path)), "rows", flush=True)


def load(path):
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def report(path):
    from .report import mcnemar
    R = load(path); A = {k: {r["qid"]: r for r in R if r["arm"] == k} for k in ("COLD", "TRAIL")}
    both = sorted(set(A["COLD"]) & set(A["TRAIL"])); ok = lambda r: r["verdict"] == "correct"; usd = lambda r: r["agent"]["cost"]
    tok = lambda r: sum(r["agent"][k] for k in ("input", "output", "cache_read", "cache_write"))
    print("pairs", len(both), "rows", {k: len(v) for k, v in A.items()})
    if not both: return
    def line(name, qs):
        c, t = [A["COLD"][q] for q in qs], [A["TRAIL"][q] for q in qs]
        print(f"| {name} | {len(qs)} | {100*st.mean(map(ok,c)):.0f}% | {100*st.mean(map(ok,t)):.0f}% | {st.mean(map(usd,c)):.4f} | {st.mean(map(usd,t)):.4f} | {sum(map(usd,t))/sum(map(usd,c))-1:+.0%} | {sum(map(tok,t))/sum(map(tok,c))-1:+.0%} | {st.mean(r['agent']['turns'] for r in c):.1f} | {st.mean(r['agent']['turns'] for r in t):.1f} |")
    print("| Questions | n | Right, cold | Right, trails | $ cold | $ trails | $ change | Token change | Turns cold | Turns trails |\n|---|---|---|---|---|---|---|---|---|---|")
    line("all", both)
    for a, b in ((0, 0), (1, 3), (4, 7), (8, 11)):
        s = [q for q in both if a <= A["TRAIL"][q]["pos"] <= b]
        if s: line(f"place {a+1} to {b+1}", s)
    for ty in sorted({A["COLD"][q]["type"] for q in both}): line(ty, [q for q in both if A["COLD"][q]["type"] == ty])
    x = mcnemar({q: ok(A["TRAIL"][q]) for q in both}, {q: ok(A["COLD"][q]) for q in both}); print("only trails right, only cold right, p:", x)
    P = collections.defaultdict(list); [P[A["COLD"][q]["product"]].append(q) for q in both]
    rng, ch, ac = random.Random(1), [], []
    for _ in range(10000):  # whole products are drawn, because questions in a chain depend on each other
        s = [q for p in rng.choices(sorted(P), k=len(P)) for q in P[p]]
        ch.append(sum(usd(A["TRAIL"][q]) for q in s) / sum(usd(A["COLD"][q]) for q in s) - 1); ac.append(st.mean(ok(A["TRAIL"][q]) - ok(A["COLD"][q]) for q in s))
    ch.sort(); ac.sort(); print(f"$ change 95% interval {ch[250]:+.0%} to {ch[9750]:+.0%}; accuracy change {100*ac[250]:+.0f} to {100*ac[9750]:+.0f} points")
    for k in A: print(k, "$ per right answer", round(sum(usd(A[k][q]) for q in both) / max(1, sum(ok(A[k][q]) for q in both)), 3), "median seconds", st.median(A[k][q]["seconds"] for q in both), "total $", round(sum(usd(r) + r["grader_cost"] for r in A[k].values()), 2), "unparsed", sum(r["verdict"] == "unparsed" for r in A[k].values()), "no note", sum(not r["note"] for r in A[k].values()))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "pilot":
        dev = collections.defaultdict(list)
        for q in data.split("herb", "dev"):
            if q["answerable"]: dev[q["corpus_key"]].append(q["qid"])
        p = max(sorted(dev), key=lambda k: len(dev[k])); go({p: dev[p][:3]}, OUT / "pilot.jsonl", 1, 3); report(OUT / "pilot.jsonl")
    elif cmd == "run": go(questions(), OUT / "rows.jsonl", 10, 5)
    else: report(OUT / (sys.argv[2] if len(sys.argv) > 2 else "rows.jsonl"))
