"""Saved-trails chart, straight from results/trails/rows.jsonl. Run from the repo root."""
import json, statistics as st, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
INK, SEC, GRID = "#191919", "#666666", "#e7e7e7"; COL = {"COLD": "#9a9a9a", "TRAIL": "#257de0"}
plt.rcParams.update({"font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 17, "text.color": INK, "svg.fonttype": "none"})
R = [json.loads(l) for l in open("results/trails/rows.jsonl")]
A = {k: [r for r in R if r["arm"] == k] for k in COL}; assert all(len(v) == 120 for v in A.values())
right = {k: 100 * st.mean(r["verdict"] == "correct" for r in v) for k, v in A.items()}
cents = {k: 100 * st.mean(r["agent"]["cost"] for r in v) for k, v in A.items()}
fig, axs = plt.subplots(1, 2, figsize=(16, 9)); fig.subplots_adjust(0.05, 0.16, 0.97, 0.74, wspace=0.12)
for ax, v, t, f, top in ((axs[0], right, "Answers fully correct", "{:.0f}%", 80), (axs[1], cents, "Cost per question", "{:.1f} cents", 20)):
    for i, k in enumerate(COL):
        ax.bar(i, v[k], 0.62, color=COL[k]); ax.text(i, v[k] + top * .02, f.format(v[k]), ha="center", fontsize=26, weight="bold")
    ax.set_xticks([0, 1], ["Starts fresh", "Starts from notes"], fontsize=20, color=INK); ax.set_xlim(-.6, 1.6); ax.set_ylim(0, top); ax.set_yticks([]); ax.tick_params(length=0)
    ax.set_title(t, loc="left", fontsize=22, weight="bold", pad=14)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
fig.text(0.05, 0.945, "Notes from earlier searches helped the agent", fontsize=28, weight="bold", va="center")
fig.text(0.05, 0.885, "Same agent, same 120 questions, large work log (38,600 records)", fontsize=17, color=SEC, va="center")
fig.text(0.05, 0.03, "HERB benchmark, 10 products, 12 questions each. Claude Sonnet 5.6 at API prices, grading not included. Our target was 25% cheaper; this is 14%.", fontsize=13, color=SEC, va="center")
out = sys.argv[1] if len(sys.argv) > 1 else "images/14-trails-result"
for e in ("png",): fig.savefig(f"{out}.{e}", dpi=150, facecolor="white")
print(right, cents)
