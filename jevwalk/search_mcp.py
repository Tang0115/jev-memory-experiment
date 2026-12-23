"""A tiny MCP server (stdio, JSON-RPC) that gives the search agent two read-only tools over one
question's log: keyword search and read. Started by Claude Code via --mcp-config."""
import argparse
import json
import sys

from . import data, search

TOOLS = [
    {"name": "search", "description": "Keyword search over the log. Returns the best matching records: id, time, session, author and a snippet.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"},
                                                      "k": {"type": "integer", "description": "How many results, 1 to 20. Default 8."}},
                     "required": ["query"]}},
    {"name": "read", "description": "Return the full text of one record by its id.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench")
    ap.add_argument("--size")
    ap.add_argument("--qid")
    a = ap.parse_args()
    q = next(x for x in data.questions(a.bench) if x["qid"] == a.qid)
    corpus, _ = data.load_corpus(q, a.size)
    bm25 = search.BM25(corpus.records)

    def call(name, args):
        if name == "search":
            k = max(1, min(20, int(args.get("k") or 8)))
            lines = []
            for rid, _ in bm25.search(args.get("query", ""), k):
                r = corpus.by_id[rid]
                snip = " ".join((r["ask"] + " " + r["answer"]).split())[:220]
                lines.append(f"{rid} | {r['timestamp'][:16]} | {r['session_name']} | {r['author'] or 'unknown'} | {snip}")
            return "\n".join(lines) or "No results."
        if name == "read":
            r = corpus.by_id.get(args.get("id", ""))
            if not r:
                return "No record with that id."
            return (f"Record {r['id']}\ntime: {r['timestamp']}\nsession: {r['session_name']}\n"
                    f"author: {r['author'] or 'unknown'}\n\nASK:\n{r['ask'][:20000]}\n\nANSWER:\n{r['answer'][:20000]}")
        raise ValueError("unknown tool " + name)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        m = json.loads(line)
        if "id" not in m:
            continue  # notification
        method, res, err = m.get("method"), None, None
        if method == "initialize":
            res = {"protocolVersion": m.get("params", {}).get("protocolVersion", "2024-11-05"),
                   "capabilities": {"tools": {}}, "serverInfo": {"name": "jevwalk-log", "version": "1"}}
        elif method == "tools/list":
            res = {"tools": TOOLS}
        elif method == "tools/call":
            p = m.get("params", {})
            try:
                res = {"content": [{"type": "text", "text": call(p.get("name"), p.get("arguments") or {})}]}
            except Exception as e:
                res = {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}
        elif method == "ping":
            res = {}
        else:
            err = {"code": -32601, "message": "method not found"}
        out = {"jsonrpc": "2.0", "id": m["id"]}
        out.update({"error": err} if err else {"result": res})
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
