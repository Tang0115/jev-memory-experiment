"""Results tables from the saved rows. Every number here is measured from the rows.

  python -m jevwalk.report [--fake]
"""
import argparse
import json
import math

from . import config

ORDER = ["NC", "OR", "FC", "K8", "KJ", "H8", "HJ", "JS", "W70", "W90", "WS70", "GX", "GS", "V2", "AH", "AG", "AS"]


def load(fake=False, split="test"):
    """Rows for one split only (test by default), so dev-split tuning rows never enter a result."""
    d = config.RESULTS / ("rows-fake" if fake else "rows")
    sp = json.loads((config.RESULTS / "splits.json").read_text())
    keep = {b: set(v[split]) for b, v in sp.items()} if split != "all" else None
    rows = {}
    for p in sorted(d.glob("*.jsonl")):
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if keep is None or r["qid"] in keep[r["bench"]]:
                    rows.setdefault((r["bench"], r["size"], r["method"]), {})[r["qid"]] = r
    return rows


def mcnemar(a, b):
    """Exact two-sided McNemar test on paired right/wrong. Returns (a only, b only, p)."""
    x = sum(1 for q in a if q in b and a[q] and not b[q])
    y = sum(1 for q in a if q in b and b[q] and not a[q])
    n = x + y
    if n == 0:
        return x, y, 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(x, y) + 1)) / 2 ** n
    return x, y, min(1.0, 2 * tail)


def correct(rows):
    return {q: r["verdict"] == "correct" for q, r in rows.items()}


def claude_tokens(r):
    return sum(r[k]["input"] + r[k]["output"] + r[k]["cache_read"] + r[k]["cache_write"] for k in ("writer",))


def first(cheap, agent):
    """Cheap-first: the cheap method's answer when it stopped on 'enough', else the agent's answer,
    charged for both. Only questions present in both sets."""
    out = {}
    for q, c in cheap.items():
        if q not in agent:
            continue
        a = agent[q]
        if c["stop"] == "enough":
            out[q] = {"verdict": c["verdict"], "tokens": claude_tokens(c), "cost": c["writer"]["cost"] + c["jev"]["cost"],
                      "jev_cost": c["jev"]["cost"], "used": "cheap"}
        else:
            out[q] = {"verdict": a["verdict"], "tokens": claude_tokens(c) + claude_tokens(a),
                      "cost": c["writer"]["cost"] + c["jev"]["cost"] + a["writer"]["cost"],
                      "jev_cost": c["jev"]["cost"], "used": "agent"}
    return out


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "n/a"


def table(rows):
    lines = []
    for bench, size in sorted({(b, s) for b, s, _ in rows}):
        lines += [f"\n### {bench} / log {size}\n",
                  "| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for m in sorted({m for b, s, m in rows if (b, s) == (bench, size)}, key=lambda m: ORDER.index(m) if m in ORDER else 99):
            rs = list(rows[(bench, size, m)].values())
            n = len(rs)
            v = lambda x: sum(1 for r in rs if r["verdict"] == x)
            ans = [r for r in rs if r["answerable"]]
            no = [r for r in rs if not r["answerable"]]
            gs = sum(r["gold_sessions"] for r in ans)
            en = [r for r in rs if r["stop"] == "enough"]
            lines.append("| " + " | ".join([
                m, str(n), pct(v("correct"), n), pct(v("partial"), n), pct(v("wrong"), n),
                pct(sum(r["verdict"] == "correct" for r in ans), len(ans)),
                pct(sum(r["verdict"] == "correct" for r in no), len(no)),
                pct(sum(r["gold_sessions_found"] for r in ans), gs),
                pct(len(en), n) if any(r["stop"] in ("enough", "not_enough", "visit_limit", "exhausted", "start_overflow") for r in rs) else "",
                pct(sum(r["verdict"] == "correct" for r in en), len(en)) if en else "",
                f"{sum(r['jev']['cost'] for r in rs) / n:.5f}",
                f"{sum(claude_tokens(r) for r in rs) / n:,.0f}",
                f"{sum(r['writer']['cost'] for r in rs) / n:.4f}",
                f"{sum(r['seconds'] for r in rs) / n:.1f}"]) + " |")
        stops = {}
        for m in ("W70", "W90", "WS70", "GX"):
            if (bench, size, m) in rows:
                c = {}
                for r in rows[(bench, size, m)].values():
                    c[r["stop"]] = c.get(r["stop"], 0) + 1
                stops[m] = c
        if stops:
            lines.append("\nStop reasons: " + "; ".join(f"{m}: {c}" for m, c in stops.items()))
    return lines


def tests(rows):
    lines = ["\n## Paired comparisons (exact McNemar, correct vs not)\n",
             "| Log | A | B | A right, B wrong | B right, A wrong | p |", "|---|---|---|---|---|---|"]
    pairs = [("W70", "K8"), ("W70", "KJ"), ("W90", "K8"), ("W90", "KJ"), ("GX", "HJ"), ("GX", "H8"),
             ("GX", "JS"), ("GX", "AG"), ("HJ", "AG"), ("WS70", "HJ"), ("AS", "AG"),
             ("K8", "W70"), ("HJ", "H8"), ("V2", "GX"), ("V2", "HJ"), ("V2", "AG"), ("AH", "AG")]
    for bench, size in sorted({(b, s) for b, s, _ in rows}):
        for a, b in pairs:
            if (bench, size, a) in rows and (bench, size, b) in rows:
                x, y, p = mcnemar(correct(rows[(bench, size, a)]), correct(rows[(bench, size, b)]))
                lines.append(f"| {bench} {size} | {a} | {b} | {x} | {y} | {p:.3f} |")
    lines += ["\n## Cheap-first against the grep agent\n",
              "| Log | Cheap method | n | Cheap-first correct | Agent correct | Used cheap answer | Tokens vs agent | $ vs agent |",
              "|---|---|---|---|---|---|---|---|"]
    for bench, size in sorted({(b, s) for b, s, _ in rows}):
        ag = rows.get((bench, size, "AG"))
        if not ag:
            continue
        for m in ("W70", "WS70", "GX", "V2"):
            if (bench, size, m) not in rows:
                continue
            f = first(rows[(bench, size, m)], ag)
            if not f:
                continue
            n = len(f)
            at = sum(claude_tokens(ag[q]) for q in f) or 1
            ac = sum(ag[q]["writer"]["cost"] for q in f) or 1e-9
            lines.append(f"| {bench} {size} | {m} | {n} | {pct(sum(x['verdict'] == 'correct' for x in f.values()), n)} | "
                         f"{pct(sum(ag[q]['verdict'] == 'correct' for q in f), n)} | "
                         f"{pct(sum(x['used'] == 'cheap' for x in f.values()), n)} | "
                         f"{pct(sum(x['tokens'] for x in f.values()), at)} | {pct(sum(x['cost'] for x in f.values()), ac)} |")
    return lines


def bars(rows):
    """The result bars B1 to B4 from METHOD.md, pass marks, on questions the compared methods share."""
    lines = ["\n## Bars (METHOD.md, pass marks)\n",
             "B1: cheap-first at most 5 points below the grep agent, both logs. B2: at most 50% of its tokens and dollars, large log. "
             "B3: right at least 85% of the time when it says enough, both logs. B4: evidence found drops at most 6 points, Jev cost rises at most 1.5x.\n",
             "| Benchmark | Method | B1 gap small / large | B1 | B2 tokens / $ large | B2 | B3 small / large | B3 | B4 evidence small / large, Jev cost | B4 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    ok = lambda x: "pass" if x else "MISS"
    for bench, (small, large) in (("lme", ("S", "M")), ("herb", ("A", "B"))):
        for m in ("W70", "GX", "V2"):
            need = [(bench, z, k) for z in (small, large) for k in (m, "AG")]
            if any(k not in rows for k in need):
                continue
            gap, right = {}, {}
            for z in (small, large):
                ag = rows[(bench, z, "AG")]
                f = first(rows[(bench, z, m)], ag)
                gap[z] = 100 * sum((f[q]["verdict"] == "correct") - (ag[q]["verdict"] == "correct") for q in f) / len(f)
                en = [r for r in rows[(bench, z, m)].values() if r["stop"] == "enough"]
                right[z] = (sum(r["verdict"] == "correct" for r in en), len(en))
            tok = 100 * sum(x["tokens"] for x in f.values()) / sum(claude_tokens(ag[q]) for q in f)
            usd = 100 * sum(x["cost"] for x in f.values()) / sum(ag[q]["writer"]["cost"] for q in f)
            a, b = rows[(bench, small, m)], rows[(bench, large, m)]
            both = [q for q in a if q in b]
            share = lambda d: 100 * sum(d[q]["gold_records_found"] or 0 for q in both) / max(1, sum(d[q]["gold_records"] or 0 for q in both))
            ratio = sum(b[q]["jev"]["cost"] for q in both) / max(1e-12, sum(a[q]["jev"]["cost"] for q in both))
            b3 = all(n and x / n >= 0.85 for x, n in right.values())
            lines.append(f"| {bench} | {m} | {gap[small]:+.0f} / {gap[large]:+.0f} | {ok(min(gap.values()) >= -5)} | {tok:.0f}% / {usd:.0f}% | "
                         f"{ok(tok <= 50 and usd <= 50)} | {' / '.join(f'{x} of {n}' for x, n in right.values())} | {ok(b3)} | "
                         f"{share(a):.0f}% / {share(b):.0f}%, {ratio:.2f}x (n={len(both)}) | {ok(share(a) - share(b) <= 6 and ratio <= 1.5)} |")
    return lines


def by_type(rows):
    lines = ["\n## Correct by question type\n"]
    for bench, size in sorted({(b, s) for b, s, _ in rows}):
        ms = [m for m in ORDER if (bench, size, m) in rows]
        types = sorted({r["type"] for m in ms for r in rows[(bench, size, m)].values()})
        lines += [f"\n### {bench} / log {size}\n", "| Type | " + " | ".join(ms) + " |", "|---" * (len(ms) + 1) + "|"]
        for t in types:
            cells = []
            for m in ms:
                rs = [r for r in rows[(bench, size, m)].values() if r["type"] == t]
                cells.append(f"{sum(r['verdict'] == 'correct' for r in rs)}/{len(rs)}")
            lines.append(f"| {t} | " + " | ".join(cells) + " |")
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--split", default="test", choices=["test", "dev", "agent", "fresh", "fresh_agent", "all"])
    a = ap.parse_args()
    rows = load(a.fake, a.split)
    head = [f"# Results, {a.split} split" + (" (DRY RUN: fake model replies, numbers mean nothing)" if a.fake else ""),
            "\nAll numbers are measured from the saved rows. Claude dollars are the API-price figure the CLI reports; "
            "the calls ran on a plan. Jev dollars are tokens at the standard price, counting cached answers as if fresh.",
            "\n## Per method"]
    text = "\n".join(head + table(rows) + tests(rows) + bars(rows) + by_type(rows)) + "\n"
    out = config.RESULTS / ("report-fake.md" if a.fake else "report.md" if a.split == "test" else f"report-{a.split}.md")
    out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
