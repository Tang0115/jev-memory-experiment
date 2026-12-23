"""Charts and benchmark-results.csv, straight from results/rows. Run from the repo root."""
import csv, json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = pathlib.Path("results"); OUT = R; V = pathlib.Path("images")
SP = json.loads((R / "splits.json").read_text())
INK, SEC, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COL = {"AG": "#257de0", "V2": "#f47230", "GX": "#00b894"}
NAME = {"AG": "Agent reads the log", "V2": "Version 2", "GX": "Version 1, improved"}
plt.rcParams.update({"font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 17, "text.color": INK,
                     "axes.edgecolor": AXIS, "xtick.color": SEC, "ytick.color": SEC, "svg.fonttype": "none"})

def rows(b, z, m, split):
    p = R / "rows" / f"{b}_{z}_{m}.jsonl"
    if not p.exists(): return []
    ids = set(SP[b][split])
    return [r for r in map(json.loads, p.open()) if r["qid"] in ids]
tok = lambda r: sum(r["writer"][k] for k in ("input", "output", "cache_read", "cache_write"))
share = lambda rs: 100 * sum(r["verdict"] == "correct" for r in rs) / len(rs)

with (OUT / "benchmark-results.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow("benchmark log question_set method n correct partial wrong n_answerable correct_answerable claude_tokens_per_q claude_api_usd_per_q jev_usd_per_q".split())
    for b in ("lme", "herb"):
        for z in ("SM" if b == "lme" else "AB"):
            for s in ("test", "agent", "fresh", "fresh_agent"):
                for m in "NC OR FC K8 KJ H8 HJ JS W70 W90 WS70 GX GS V2 AH AG AS".split():
                    rs = rows(b, z, m, s)
                    if not rs or len(rs) < len(SP[b][s]): continue   # complete sets only
                    a = [r for r in rs if r["answerable"]]; n = len(rs); v = [r["verdict"] for r in rs]
                    w.writerow([{"lme": "LongMemEval", "herb": "HERB"}[b], z, s, m, n, v.count("correct"), v.count("partial"), v.count("wrong"),
                                len(a), sum(r["verdict"] == "correct" for r in a), round(sum(map(tok, rs)) / n),
                                round(sum(r["writer"]["cost"] for r in rs) / n, 4), round(sum(r["jev"]["cost"] for r in rs) / n, 5)])

def finish(fig, name, title, sub, foot):
    fig.text(0.05, 0.945, title, fontsize=28, weight="bold", va="center")
    fig.text(0.05, 0.885, sub, fontsize=17, color=SEC, va="center")
    fig.text(0.05, 0.03, foot, fontsize=13, color=SEC, va="center")
    fig.savefig(V / f"{name}.png", dpi=150, facecolor="white")
    plt.close(fig)

def bars(ax, groups, series, colors, names):
    w = 0.8 / len(series)
    for i, s in enumerate(series):
        xs = [g + (i - (len(series) - 1) / 2) * w for g in range(len(groups))]
        ax.bar(xs, series[s], w * 0.93, color=colors[s], label=names[s])
        for x, y in zip(xs, series[s]): ax.text(x, y + 1.5, f"{y:.0f}%", ha="center", fontsize=17)
    ax.set_xticks(range(len(groups)), groups, color=INK, fontsize=17); ax.set_ylim(0, 105)
    ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    if len(series) > 1: ax.legend(loc="lower left", bbox_to_anchor=(-0.01, 1.0), ncol=len(series), frameon=False)

# 1. answerable questions, four logs
logs = [("lme", "S", "Chat history\nsmall"), ("lme", "M", "Chat history\n10x bigger"), ("herb", "A", "Work log\nsmall"), ("herb", "B", "Work log\n30x bigger")]
A = {m: [share([r for r in rows(b, z, m, "fresh_agent") if r["answerable"]]) for b, z, _ in logs] for m in ("GX", "V2", "AG")}
ns = [sum(r["answerable"] for r in rows(b, z, "AG", "fresh_agent")) for b, z, _ in logs]
fig, ax = plt.subplots(figsize=(16, 9)); fig.subplots_adjust(0.07, 0.17, 0.97, 0.78)
bars(ax, [f"{l} (n={n})" for (_, _, l), n in zip(logs, ns)], A, COL, NAME)
finish(fig, "01-accuracy-four-logs", "The agent still won. Version 2 closed part of the gap.",
       "Share of answerable questions graded fully correct", "Questions no method was tuned on. Benchmarks: LongMemEval and HERB. Writer: Claude Sonnet 5.6. Grader: Claude Opus 5.6.")

# 2. the walk failed
W = [share(rows("lme", "S", m, "test")) for m in ("W70", "K8")]
fig, ax = plt.subplots(figsize=(16, 9)); fig.subplots_adjust(0.07, 0.15, 0.97, 0.82)
bars(ax, ["Tiny model walks the graph", "Plain keyword search"], {"x": W}, {"x": COL["AG"]}, {"x": ""}); ax.set_xlim(-0.9, 1.9)
finish(fig, "02-walk-vs-keyword", "My clever idea lost to keyword search",
       "Share graded fully correct, small chat history, 240 questions", "Exact paired test, p < 0.001. LongMemEval small log, the only log where the original walk could start properly.")

# 3. accuracy against tokens, large logs
fig, axs = plt.subplots(1, 2, figsize=(16, 9)); fig.subplots_adjust(0.08, 0.17, 0.97, 0.75, wspace=0.2)
for ax, (b, z, l), top in zip(axs, [("lme", "M", "Large chat history"), ("herb", "B", "Large work log")], (40000, 200000)):
    for m in ("GX", "V2", "AG"):
        rs = rows(b, z, m, "fresh_agent"); a = [r for r in rs if r["answerable"]]
        x, y = sum(map(tok, a)) / len(a), share(a)
        ax.scatter(x, y, s=320, color=COL[m], edgecolor="white", linewidth=2, zorder=3)
        right = x < top * .6
        ax.annotate(f"{NAME[m]}\n{y:.0f}%, {x:,.0f} tokens", (x, y), xytext=(16 if right else -16, {"V2": -4, "GX": -20}.get(m, 0)), textcoords="offset points",
                    ha="left" if right else "right", va="center", fontsize=16)
    ax.set_title(f"{l} (n={len(a)})", loc="left", fontsize=20, weight="bold"); ax.set_xlim(0, top); ax.set_ylim(0, 100)
    ax.set_xticks([0, top / 2, top], ["0", f"{top/2:,.0f}", f"{top:,.0f}"]); ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("Claude tokens per question", color=SEC); ax.grid(color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
finish(fig, "03-accuracy-vs-tokens", "Fewer tokens, fewer right answers",
       "Answerable questions only. Up is better, left is cheaper. The two panels use different token scales.",
       "Tokens include cheap cached re-reads, which make up most of the agent's total, so the dollar gap is smaller than the token gap.")
print("answerable shares", {m: [round(x) for x in v] for m, v in A.items()}, ns, "walk", W)
