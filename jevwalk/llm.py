"""Claude calls through headless Claude Code (`claude -p`) on a subscription plan: writer and grader.

--safe-mode keeps your own plugins, hooks and CLAUDE.md out of every call, so they cannot
change an answer or a grade. A usage-limit or login error raises StopRun; models never change.
"""
import hashlib
import json
import re
import subprocess
import time

from . import config

WRITER_PROMPT = {
    "herb": "Answer the question using only the context records from a software team's project journal. "
            "Name people, sessions and dates. If the context does not answer it, say what is missing. Be brief.",
    "lme": "Answer the question using only the context records from a person's chat history with an assistant. "
           "Name people, sessions and dates. If the context does not answer it, say what is missing. Be brief.",
}
GRADER_PROMPT = """You grade one reply against a reference answer. You see only the question, the reference and the reply.

correct = the reply has the key facts of the reference and contradicts nothing
partial = the reply has some key facts and contradicts nothing
wrong = the reply misses or contradicts the key facts, or answers something else

If the reference says the log has no answer, only a reply that says the information is missing is correct.
Reply with one JSON object and nothing else: {"verdict": "correct" | "partial" | "wrong", "reason": "<one short sentence>"}"""

STOP_WORDS = ("usage limit", "rate limit", "limit reached", "not logged in", "please run /login",
              "invalid api key", "credit balance", "authentication", "overloaded_error")


def claude(prompt, model, system, tools="", cwd=None, extra=(), timeout=1800, fake=None, safe=True):
    """One headless call. Returns {text, input, output, cache_read, cache_write, cost, ms, turns}."""
    if fake is not None:
        return {"text": fake, "input": len(prompt) // 4, "output": len(fake) // 4, "cache_read": 0,
                "cache_write": 0, "cost": 0.0, "ms": 0, "turns": 1, "model": model + "-fake"}
    # --safe-mode also switches MCP servers off, so the search agent (which needs one) passes
    # safe=False and uses --restricted with no setting sources instead.
    cmd = ["claude", "-p", *(["--safe-mode"] if safe else []), "--model", model, "--system-prompt", system, "--tools", tools,
           "--strict-mcp-config", "--no-session-persistence", "--output-format", "json", *extra]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=cwd, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"claude timed out after {timeout}s")
    raw = p.stdout.strip()
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        msg = (raw or p.stderr)[-600:]
        if any(w in msg.lower() for w in STOP_WORDS):
            raise config.StopRun("Claude stopped: " + msg)
        raise RuntimeError("claude returned no JSON: " + msg)
    text = d.get("result") or ""
    if d.get("is_error"):
        if any(w in text.lower() for w in STOP_WORDS):
            raise config.StopRun("Claude stopped: " + text[:600])
        raise RuntimeError("claude error: " + text[:600])
    u = d.get("usage") or {}
    return {"text": text, "input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0),
            "cache_read": u.get("cache_read_input_tokens", 0), "cache_write": u.get("cache_creation_input_tokens", 0),
            "cost": d.get("total_cost_usd", 0.0), "ms": d.get("duration_ms", round((time.time() - t0) * 1000)),
            "turns": d.get("num_turns", 1), "model": model}


def format_records(corpus, rids, cap=80000):
    """Context for the writer: ask 1,500 characters, answer 6,000, 80 files; 80,000 in total.
    cap=None is used only for the full-context method."""
    parts, total = [], 0
    for rid in rids:
        r = corpus.by_id[rid]
        s = (f"[record {r['id']}] {r['timestamp'][:16]} | session: {r['session_name']} | author: {r['author'] or 'unknown'}\n"
             f"ASK: {r['ask'][:1500]}\nANSWER: {r['answer'][:6000]}\n")
        if r["files"]:
            s += "FILES: " + ", ".join(r["files"][:80]) + "\n"
        if cap and total + len(s) > cap:
            break
        parts.append(s)
        total += len(s)
    return "\n".join(parts), len(parts)


def write(q, corpus, rids, fake=False, full=False):
    ctx, n = format_records(corpus, rids, None if full else 80000)
    prompt = (f"Question: {q['question']}\nQuestion date: {q.get('date') or 'not given'}\n\n"
              f"Context records ({n}):\n{ctx if ctx else '(none)'}")
    r = claude(prompt, config.WRITER_MODEL, WRITER_PROMPT[q["bench"]],
               fake=f"FAKE ANSWER from {n} records" if fake else None)
    r["records_shown"] = n
    return r


def grade(q, reply, fake=False):
    prompt = f"Question: {q['question']}\n\nReference answer: {q['answer']}\n\nReply to grade: {reply}"
    canned = None
    if fake:
        h = int(hashlib.md5((q["qid"] + reply).encode()).hexdigest()[:4], 16) % 3
        canned = json.dumps({"verdict": ("correct", "partial", "wrong")[h], "reason": "fake grade"})
    r = claude(prompt, config.GRADER_MODEL, GRADER_PROMPT, fake=canned)
    m = re.search(r"\{.*\}", r["text"], re.S)
    try:
        d = json.loads(m.group(0))
        r["verdict"], r["reason"] = d["verdict"], d.get("reason", "")
    except Exception:
        low = r["text"].lower()
        r["verdict"] = next((v for v in ("correct", "partial", "wrong") if v in low), "unparsed")
        r["reason"] = r["text"][:200]
    if r["verdict"] not in ("correct", "partial", "wrong"):
        r["verdict"] = "unparsed"
    return r
