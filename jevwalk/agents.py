"""The two agent baselines.

AG, the grep agent: Sonnet with read-only file tools in a folder holding one Markdown file per
record plus INDEX.tsv. A fresh folder per method and question, outside the project.
AS, the search agent: Sonnet with two tools only, keyword search and read, served by search_mcp.py.
"""
import json
import re
import shutil
import subprocess
import sys

from . import config, llm

AGENT_RULES = ("Answer only from {source}. Name people, sessions and dates. If {source} do not answer the "
               "question, say what is missing. Be brief. End with one line: SOURCES: <record ids you used, comma-separated>.")


def ensure_runs():
    config.RUNS.mkdir(parents=True, exist_ok=True)


def safe(s):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", s)


def write_folder(corpus, dest):
    rec = dest / "records"
    rec.mkdir(parents=True)
    index = ["time\tsession\tauthor\tfile\tstart of ask"]
    for i, r in enumerate(corpus.records):
        name = f"{i:05d}.md"
        body = (f"# Record {r['id']}\n- time: {r['timestamp']}\n- session: {r['session_name']}\n"
                f"- author: {r['author'] or 'unknown'}\n")
        if r["files"]:
            body += "- files: " + ", ".join(r["files"]) + "\n"
        body += f"\n## Ask\n{r['ask']}\n\n## Answer\n{r['answer']}\n"
        (rec / name).write_text(body)
        index.append("\t".join([r["timestamp"], r["session_name"], r["author"] or "", "records/" + name,
                                " ".join(r["ask"].split())[:100]]))
    (dest / "INDEX.tsv").write_text("\n".join(index) + "\n")


def prepare(q, corpus, size, method):
    """Unique folder per method and question. Corpora shared by many questions (HERB) are written
    once as a master copy and cloned, which is instant on APFS."""
    ensure_runs()
    dest = config.RUNS / q["bench"] / size / method / safe(q["qid"])
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if q["bench"] == "herb":
        master = config.RUNS / "_master" / safe(corpus.name)
        with corpus.lock:
            if not master.exists():
                tmp = master.with_name(master.name + ".tmp")
                if tmp.exists():
                    shutil.rmtree(tmp)
                write_folder(corpus, tmp)
                tmp.rename(master)
        if subprocess.run(["cp", "-cR", str(master), str(dest)], capture_output=True).returncode != 0:
            shutil.copytree(master, dest)
    else:
        write_folder(corpus, dest)
    return dest


def who(q):
    return (f"Asked by: {q.get('asker') or 'unknown'}. Asked from session: not recorded. "
            f"Asked on: {q.get('date') or 'date not recorded'}.")


def sources(text, corpus):
    m = re.search(r"SOURCES:\s*(.*)", text)
    if not m:
        return []
    out = []
    for x in (s.strip(" `[].") for s in m.group(1).split(",")):
        f = re.fullmatch(r"(?:records/)?(\d{5})\.md", x)  # the agent sometimes cites the file, not the id
        if f and int(f.group(1)) < len(corpus.records):
            x = corpus.records[int(f.group(1))]["id"]
        if x in corpus.by_id and x not in out:
            out.append(x)
    return out


def hint(corpus, rids, limit=60):
    """Version 2 hand-off: the files Jev picked, best first, as a starting point for the agent."""
    pos = {r["id"]: i for i, r in enumerate(corpus.records)}
    lines = [f"records/{pos[x]:05d}.md  ({corpus.by_id[x]['session_name'][:80]})" for x in rids[:limit]]
    return ("\n\nA quick automatic search picked these files as the most likely places, best first. The list may be "
            "incomplete or wrong. Start with them, then search further only if something is missing.\n" + "\n".join(lines))


def run(q, corpus, size, method, fake=False, keep=False, start=()):
    canned = "FAKE AGENT ANSWER\nSOURCES: " + (corpus.records[0]["id"] if corpus.records else "") if fake else None
    prompt = f"Question: {q['question']}\n{who(q)}"
    if start:
        prompt += hint(corpus, start)
    if method in ("AG", "AH"):
        dest = prepare(q, corpus, size, method)
        system = ("You answer questions about past work recorded in this folder: one Markdown file per record in "
                  "records/, plus INDEX.tsv (time, session, author, file, start of the ask). You have read-only file "
                  "tools. " + AGENT_RULES.format(source="those files"))
        try:
            r = llm.claude(prompt, config.AGENT_MODEL, system, tools="Read,Grep,Glob", cwd=str(dest),
                           extra=("--restricted", "--permission-prompts", "none"), fake=canned)
        finally:
            if not keep:
                shutil.rmtree(dest, ignore_errors=True)
    else:  # AS
        mcp = {"mcpServers": {"log": {"command": sys.executable, "args": [
            "-m", "jevwalk.search_mcp", "--bench", q["bench"], "--size", size, "--qid", q["qid"]],
            "cwd": str(config.ROOT), "env": {"PYTHONPATH": str(config.ROOT)}}}}
        system = ("You answer questions about past work recorded in a log. You have two tools: search (keyword "
                  "search over the log) and read (the full text of one record). "
                  + AGENT_RULES.format(source="the log records"))
        r = llm.claude(prompt, config.AGENT_MODEL, system, tools="", cwd=str(config.ROOT),
                       extra=("--restricted", "--setting-sources", "", "--mcp-config", json.dumps(mcp),
                              "--allowedTools", "mcp__log__search,mcp__log__read", "--permission-prompts", "none"),
                       fake=canned, safe=False)
    r["record_ids"] = sources(r["text"], corpus)
    return r
