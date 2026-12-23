"""Load both benchmarks into one record format.

One record = {id, session_id, session_name, author, timestamp, ask, answer, files[], pr}
plus `people` (extra people linked to the record) and `pos` (order inside the session).
"""
import datetime as dt
import hashlib
import json
import random
import re
import threading

from . import config

LME = config.DATA / "LongMemEval"
HERB = config.DATA / "HERB"
SPLIT_DIR = LME / "split"
SIZES = {"lme": ("S", "M"), "herb": ("A", "B")}


# ---------------------------------------------------------------- streaming JSON

def iter_json_array(path, chunk=1 << 22):
    """Yield the items of a top-level JSON array without loading the whole file (M is 2.7 GB)."""
    dec = json.JSONDecoder()
    buf, pos, started = "", 0, False
    with open(path, encoding="utf-8") as f:
        while True:
            more = f.read(chunk)
            buf = buf[pos:] + more
            pos = 0
            while True:
                while pos < len(buf) and buf[pos] in " \r\n\t,":
                    pos += 1
                if not started:
                    if pos < len(buf) and buf[pos] == "[":
                        started, pos = True, pos + 1
                        continue
                    break
                if pos < len(buf) and buf[pos] == "]":
                    return
                try:
                    obj, end = dec.raw_decode(buf, pos)
                except json.JSONDecodeError:
                    break  # item is incomplete; read more
                yield obj
                pos = end
            if not more:
                return


def prep_longmemeval(log=print):
    """Split the S and M files into one file per question, and write the question index."""
    index = []
    for size, name in (("S", "longmemeval_s_cleaned.json"), ("M", "longmemeval_m_cleaned.json")):
        out = SPLIT_DIR / size
        out.mkdir(parents=True, exist_ok=True)
        n = 0
        for q in iter_json_array(LME / name):
            (out / f"{q['question_id']}.json").write_text(json.dumps(q))
            if size == "S":
                index.append({k: q[k] for k in ("question_id", "question_type", "question", "answer",
                                                "question_date", "answer_session_ids")})
            n += 1
        log(f"LongMemEval {size}: {n} questions split")
    (SPLIT_DIR / "questions.json").write_text(json.dumps(index))


# ---------------------------------------------------------------- corpus

class Corpus:
    def __init__(self, name, records, people=None):
        self.name = name
        self.records = records
        self.by_id = {r["id"]: r for r in records}
        self.people = people or {}
        self.lock = threading.Lock()  # guards lazily built indexes shared between worker threads
        self.built = {}
        self.sessions = {}
        for r in records:
            s = self.sessions.setdefault(r["session_id"], {
                "id": r["session_id"], "name": r["session_name"], "ts": r["timestamp"],
                "opener": r["author"], "pr": r.get("pr"), "records": []})
            s["records"].append(r["id"])
            if r["timestamp"] and (not s["ts"] or r["timestamp"] < s["ts"]):
                s["ts"] = r["timestamp"]


def _lme_sid(sid):
    """LongMemEval names its evidence sessions 'answer_...'. Showing that id to a writer or an
    agent would leak which records hold the answer, so every session gets a neutral id."""
    return "sess_" + hashlib.md5(sid.encode()).hexdigest()[:10]


def _lme_ts(s):
    return dt.datetime.strptime(re.sub(r"\s*\(\w+\)", "", s), "%Y/%m/%d %H:%M").isoformat()


def lme_questions():
    out = []
    for q in json.loads((SPLIT_DIR / "questions.json").read_text()):
        qid = q["question_id"]
        out.append({
            "qid": qid, "bench": "lme", "type": q["question_type"], "question": q["question"],
            "answer": str(q["answer"]), "date": _lme_ts(q["question_date"]), "asker": "user",
            "answerable": not qid.endswith("_abs"), "gold_sessions": [_lme_sid(x) for x in q["answer_session_ids"]],
            "corpus_key": qid})
    return out


def lme_corpus(qid, size):
    """Records for one question. One record = a user turn plus the assistant turns that follow.
    Anything dated after the question is dropped. Also returns the gold record ids."""
    q = json.loads((SPLIT_DIR / size / f"{qid}.json").read_text())
    cutoff = _lme_ts(q["question_date"])
    records, gold = [], []
    for sid, date, turns in zip(q["haystack_session_ids"], q["haystack_dates"], q["haystack_sessions"]):
        ts = _lme_ts(date)
        if ts > cutoff:
            continue
        sid = _lme_sid(sid)
        rounds, cur = [], None
        for t in turns:
            if t["role"] == "user" or cur is None:
                cur = {"ask": "", "answer": "", "gold": False}
                rounds.append(cur)
            key = "ask" if t["role"] == "user" else "answer"
            cur[key] = (cur[key] + "\n" + t["content"]).strip()
            cur["gold"] = cur["gold"] or bool(t.get("has_answer"))
        first = next((r["ask"] for r in rounds if r["ask"]), "")
        name = f"{ts[:10]} {' '.join(first.split())[:60]}"
        for i, r in enumerate(rounds):
            rid = f"{sid}#{i}"
            records.append({"id": rid, "session_id": sid, "session_name": name, "author": "user",
                            "timestamp": ts, "ask": r["ask"], "answer": r["answer"], "files": [],
                            "pr": None, "people": [], "pos": i})
            if r["gold"]:
                gold.append(rid)
    return Corpus(f"lme-{size}-{qid}", records, {"user": {"name": "user", "sub": "the person chatting"}}), gold


_herb_lock = threading.Lock()
_herb_cache = {}


def _herb_files():
    return sorted(p for p in (HERB / "products").iterdir() if p.suffix == ".json" and not p.name.startswith("."))


def herb_people():
    emp = json.loads((HERB / "metadata" / "employee.json").read_text())
    return {k: {"name": v["name"], "sub": f"{v['role']}, {v['org']}"} for k, v in emp.items()}


def herb_customers():
    return {c["id"]: c for c in json.loads((HERB / "metadata" / "customers_data.json").read_text())}


def _herb_product_records(product, d, people, customers):
    def who(eid):
        return f"{people[eid]['name']} ({eid})" if eid in people else eid

    def enrich(text):
        """Spell out ids using the benchmark's own metadata files, so every method sees who and
        which company an id means: 'eid_x' -> 'Name (eid_x)', 'CUST-1' -> 'CUST-1 (Name, Company)'."""
        text = re.sub(r"@?(eid_[0-9a-f]+)", lambda m: who(m.group(1)), text)
        return re.sub(r"CUST-\d+", lambda m: (f"{m.group(0)} ({customers[m.group(0)]['name']}, "
                                              f"{customers[m.group(0)]['company']})") if m.group(0) in customers else m.group(0), text)

    out = []
    seq = {}
    for m in d.get("slack", []):
        u = m["Message"]["User"]
        ch = m["Channel"]
        day = u["timestamp"][:10]
        sid = f"slack:{ch['channelID']}:{day}"
        out.append({"id": m["id"], "session_id": sid, "session_name": f"#{ch['name']} {day}",
                    "author": who(u["userId"]), "author_id": u["userId"], "timestamp": u["timestamp"],
                    "ask": u["text"], "answer": "", "files": [], "pr": None, "people": [],
                    "kind": "slack", "product": product})
    for x in d.get("documents", []):
        out.append({"id": x["id"], "session_id": f"doc:{x['id']}", "session_name": f"{x['type']}: {x['id']}",
                    "author": who(x["author"]), "author_id": x["author"], "timestamp": x["date"],
                    "ask": f"{x['type']} document {x['id']} ({x.get('document_link', '')})",
                    "answer": x["content"], "files": [], "pr": None, "people": [],
                    "kind": "document", "product": product})
    meet_ts = {}
    for x in d.get("meeting_transcripts", []):
        meet_ts[x["id"]] = x["date"]
        names = ", ".join(x.get("participants", []))
        out.append({"id": x["id"], "session_id": f"meet:{x['id']}",
                    "session_name": f"Meeting {x['id']} ({x.get('document_type', '')})",
                    "author": "", "author_id": None, "timestamp": x["date"],
                    "ask": f"Meeting transcript {x['id']} about {x.get('document_type', '')}. Participants: {names}",
                    "answer": x["transcript"], "files": [], "pr": None,
                    "people": list(x.get("participants", [])), "kind": "meeting", "product": product})
    for x in d.get("meeting_chats", []):
        base = x["id"][:-5] if x["id"].endswith("_chat") else x["id"]
        first = x["text"].split("\n", 1)[0].strip()
        ts = first if re.match(r"\d{4}-\d\d-\d\dT", first) else meet_ts.get(base, "")
        out.append({"id": x["id"], "session_id": f"meet:{base}", "session_name": f"Meeting {base}",
                    "author": "", "author_id": None, "timestamp": ts, "ask": f"Meeting chat {x['id']}",
                    "answer": x["text"], "files": [], "pr": None, "people": [],
                    "kind": "meeting_chat", "product": product})
    for x in d.get("urls", []):
        out.append({"id": x["id"], "session_id": f"urls:{product}", "session_name": f"Shared links, {product}",
                    "author": "", "author_id": None, "timestamp": "", "ask": f"{x['description']} {x['link']}",
                    "answer": "", "files": [], "pr": None, "people": [], "kind": "url", "product": product})
    for x in d.get("prs", []):
        login = (x.get("user") or {}).get("login", "")
        reviews = "\n".join(f"Review by {(r.get('user') or {}).get('login', '')} ({r.get('state', '')}, "
                            f"{r.get('submitted_at', '')}): {r.get('comment', '')}" for r in x.get("reviews", []))
        out.append({"id": x["id"], "session_id": f"pr:{x['id']}", "session_name": f"PR #{x['number']}: {x['title']}",
                    "author": login, "author_id": login or None, "timestamp": x.get("created_at", ""),
                    "ask": f"PR #{x['number']}: {x['title']} ({x.get('link', '')})",
                    "answer": f"{x.get('summary', '')}\nState: {x.get('state', '')}, merged: {x.get('merged', '')}\n{reviews}",
                    "files": [], "pr": x["id"],
                    "people": [(r.get("user") or {}).get("login", "") for r in x.get("reviews", [])],
                    "kind": "pr", "product": product})
    for r in out:
        r["ask"], r["answer"] = enrich(r["ask"]), enrich(r["answer"])
        k = r["session_id"]
        r["pos"] = seq.get(k, 0)
        seq[k] = r["pos"] + 1
    return out


def _herb_load():
    with _herb_lock:
        if _herb_cache:
            return _herb_cache
        people, customers = herb_people(), herb_customers()
        by_product, questions = {}, []
        for p in _herb_files():
            product = p.stem
            d = json.loads(p.read_text())
            by_product[product] = _herb_product_records(product, d, people, customers)
            for i, q in enumerate(d.get("answerable_questions", [])):
                gt = q["ground_truth"]
                questions.append({
                    "qid": f"{product}:a{i}", "bench": "herb", "type": q["type"], "question": q["question"],
                    "answer": gt if isinstance(gt, str) else json.dumps(gt),
                    "answer_list": gt if isinstance(gt, list) else None, "date": None, "asker": None,
                    "answerable": True, "gold_records": q["citations"], "corpus_key": product})
            for i, q in enumerate(d.get("unanswerable_questions", [])):
                questions.append({
                    "qid": f"{product}:u{i}", "bench": "herb", "type": "unanswerable", "question": q,
                    "answer": "The log does not contain the information needed to answer this question.",
                    "answer_list": None, "date": None, "asker": None, "answerable": False,
                    "gold_records": [], "corpus_key": product})
        _herb_cache.update(people=people, by_product=by_product, questions=questions, corpora={})
        return _herb_cache


def herb_questions():
    return _herb_load()["questions"]


def herb_corpus(product, size):
    """Size A = the question's own product. Size B = all 30 products. HERB has no cutoff dates."""
    h = _herb_load()
    key = product if size == "A" else "ALL"
    with _herb_lock:
        if key not in h["corpora"]:
            recs = h["by_product"][product] if size == "A" else [r for rs in h["by_product"].values() for r in rs]
            h["corpora"][key] = Corpus(f"herb-v2-{key}", recs, h["people"])
        return h["corpora"][key]


def load_corpus(q, size):
    """Return (corpus, gold_record_ids) for a question at a log size."""
    if q["bench"] == "lme":
        return lme_corpus(q["corpus_key"], size)
    return herb_corpus(q["corpus_key"], size), list(q["gold_records"])


def questions(bench):
    return lme_questions() if bench == "lme" else herb_questions()


# ---------------------------------------------------------------- splits

def _draw(pool, n, rng):
    """Stratified draw of n questions by type, proportional, deterministic."""
    by = {}
    for q in pool:
        by.setdefault(q["type"], []).append(q["qid"])
    for v in by.values():
        v.sort()
        rng.shuffle(v)
    total = sum(len(v) for v in by.values())
    quota = {t: n * len(v) / total for t, v in by.items()}
    take = {t: int(x) for t, x in quota.items()}
    for t in sorted(quota, key=lambda t: quota[t] - take[t], reverse=True)[: n - sum(take.values())]:
        take[t] += 1
    return [qid for t in sorted(by) for qid in by[t][: take[t]]]


def make_splits():
    """Fixed, seeded, stratified splits: dev, test, and the agent subset inside test."""
    rng = random.Random(config.SEED)
    out = {}
    for bench, parts in (("lme", [(None, 240, 60, 100)]), ("herb", [(True, 160, 40, 67), (False, 80, 20, 33)])):
        qs = questions(bench)
        test, dev, agent = [], [], []
        for answerable, n_test, n_dev, n_agent in parts:
            pool = [q for q in qs if answerable is None or q["answerable"] == answerable]
            if bench == "lme":  # keep no-answer questions as their own stratum
                pool = [dict(q, type=q["type"] + ("|abs" if not q["answerable"] else "")) for q in pool]
            picked = _draw(pool, n_test + n_dev, rng)
            sub = [q for q in pool if q["qid"] in set(picked)]
            t = _draw(sub, n_test, rng)
            test += t
            dev += [x for x in picked if x not in set(t)]
            agent += _draw([q for q in sub if q["qid"] in set(t)], n_agent, rng)
        out[bench] = {"test": sorted(test), "dev": sorted(dev), "agent": sorted(agent)}
    p = config.RESULTS / "splits.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    return out


def split(bench, name):
    p = config.RESULTS / "splits.json"
    s = json.loads(p.read_text()) if p.exists() else make_splits()
    ids = set(s[bench][name])
    return [q for q in questions(bench) if q["qid"] in ids]
