"""Cost per right answer, 95% intervals and paired differences, from the saved rows.
Run from the repo root. Dollars: Claude at API price (writer or agent, no grader) plus Jev at $0.042/M tokens."""
import json, math, random
S = json.load(open("results/splits.json"))
rows = lambda b, s, m: {x["qid"]: x for x in map(json.loads, open(f"results/rows/{b}_{s}_{m}.jsonl"))}
def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / 2 / n) / d, z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d
    return f"{100*(c-h):.0f} to {100*(c+h):.0f}"
ok = lambda r: r["verdict"] == "correct"
usd = lambda r: r["writer"]["cost"] + r["jev"]["cost"]
LOGS = [("lme", "S", "Chat, small"), ("lme", "M", "Chat, large"), ("herb", "A", "Work, small"), ("herb", "B", "Work, large")]
NAME = {"GX": "Version 1, improved", "V2": "Version 2", "JS": "Jev reads everything", "AH": "Agent with version 2's list", "AG": "Agent"}
def boot(d, n=10000):
    rng = random.Random(1); L = len(d)
    v = sorted(sum(rng.choices(d, k=L)) / L * 100 for _ in range(n))
    return f"{v[int(.025*n)]:+.0f} to {v[int(.975*n)]:+.0f}"
print("| Log | Method | Right, answerable | 95% interval | Jev $/q | Claude $/q | Total $/q | $ per right answer, answerable | $ per right answer, all 100 |\n|---|---|---|---|---|---|---|---|---|")
D = {}
for b, s, t in LOGS:
    for m in NAME:
        try: R = rows(b, s, m)
        except FileNotFoundError: continue
        R = {q: R[q] for q in S[b]["fresh_agent"] if q in R}
        if len(R) < 100: continue
        D[b, s, m] = R
        a = [r for r in R.values() if r["answerable"]]; k = sum(map(ok, a)); al = list(R.values()); n = len(al)
        print(f"| {t} | {NAME[m]} | {k} of {len(a)} ({100*k/len(a):.0f}%) | {wilson(k,len(a))} | {sum(r['jev']['cost'] for r in al)/n:.4f} | {sum(r['writer']['cost'] for r in al)/n:.4f} | {sum(map(usd,al))/n:.4f} | {sum(map(usd,a))/k:.3f} | {sum(map(usd,al))/sum(map(ok,al)):.3f} |")
print("\n| Log | Difference (answerable) | Points | 95% interval |\n|---|---|---|---|")
for b, s, t in LOGS:
    for x, y in (("V2", "GX"), ("AG", "V2"), ("V2", "JS")):
        if (b, s, x) in D and (b, s, y) in D:
            d = [ok(D[b, s, x][q]) - ok(D[b, s, y][q]) for q in D[b, s, x] if D[b, s, x][q]["answerable"]]
            print(f"| {t} | {NAME[x]} minus {NAME[y]} | {100*sum(d)/len(d):+.0f} | {boot(d)} |")
print("\nCheap-first, large logs")
for b, s, t in LOGS:
    for m in ("GX", "V2"):
        A, M = D[b, s, "AG"], D[b, s, m]; toks = lambda r: sum(r["writer"][k] for k in ("input","output","cache_read","cache_write"))
        e = {q: M[q]["stop"] == "enough" for q in M}
        n = len(M); K = sum(ok(M[q] if e[q] else A[q]) for q in M)
        T = sum(toks(M[q]) + (0 if e[q] else toks(A[q])) for q in M) / sum(map(toks, A.values()))
        C = sum(usd(M[q]) + (0 if e[q] else usd(A[q])) for q in M) / sum(map(usd, A.values()))
        E = [q for q in M if e[q]]; r = sum(ok(M[q]) for q in E)
        print(f"| {t} | {NAME[m]} | right {K} ({wilson(K,n)}) vs agent {sum(map(ok,A.values()))} | tokens {T:.0%} | dollars {C:.0%} | enough right {r}/{len(E)} ({wilson(r,len(E))}) |")
print("\nWalk test")
for m in ("W70", "K8"):
    R = rows("lme", "S", m); R = [R[q] for q in S["lme"]["test"]]; k = sum(map(ok, R)); print(m, k, len(R), wilson(k, len(R)))
