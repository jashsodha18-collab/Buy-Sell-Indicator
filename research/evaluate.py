"""Evaluate the mirror on your own bars.

    python -m research.evaluate DATA_DIR [--continuous GROUP ...]

DATA_DIR holds one folder per group (exchange or asset class), each with one CSV
per symbol: DATA_DIR/<group>/<symbol>.csv. No market data ships with this repo.

Results are in R: profit or loss divided by the distance to the stop. Crypto price
steps are not applied here; use research.backtest for crypto.
"""
import argparse, pathlib, random, statistics as st
from collections import defaultdict
from .engine import load_csv, run, resolve

COSTS_BPS = (2, 5, 10, 20)      # assumed round-trip cost, % of price x 100


def auc(pos, neg):
    """Chance that a random winner outscores a random loser (0.5 = no information)."""
    if not pos or not neg: return float("nan")
    a = sorted([(x, 1) for x in pos] + [(x, 0) for x in neg])
    ranks, i = 0.0, 0
    while i < len(a):
        j = i
        while j < len(a) and a[j][0] == a[i][0]: j += 1
        ranks += sum(a[k][1] for k in range(i, j))*(i+1+j)/2
        i = j
    return (ranks - len(pos)*(len(pos)+1)/2)/(len(pos)*len(neg))


def day_bootstrap(rows, value, n=4000, seed=7):
    """95% interval for the mean, resampling whole UTC days. Signals on the same
    day are correlated across symbols, so resampling single trades is too narrow."""
    days = defaultdict(list)
    for r in rows: days[r["sig"]["t"]//86400].append(value(r))
    blocks = [(sum(v), len(v)) for v in days.values()]
    rng, means = random.Random(seed), []
    for _ in range(n):
        pick = rng.choices(blocks, k=len(blocks))
        means.append(sum(p[0] for p in pick)/sum(p[1] for p in pick))
    means.sort()
    return means[int(0.025*n)], means[int(0.975*n)]


def cost_r(r, bps): return bps/1e4*r["sig"]["entry"]/r["sig"]["risk"]


def collect(root, continuous=()):
    rows = []
    for g in sorted(p for p in pathlib.Path(root).iterdir() if p.is_dir()):
        mode = "continuous" if g.name in continuous else "session"
        for f in sorted(g.glob("*.csv")):
            bars = load_csv(f)
            for sig, R, how in resolve(run(bars, sess=mode), bars, sess=mode):
                rows.append(dict(group=g.name, sym=f.stem, sig=sig, R=R, exit=how))
    return rows


def report(name, rows):
    R = [r["R"] for r in rows]
    lo, hi = day_bootstrap(rows, lambda r: r["R"])
    pc = lambda k: 100*sum(r["exit"] == k for r in rows)/len(rows)
    print(f"{name:<22}{len(R):>5}  {st.fmean(R):+.3f} [{lo:+.3f}, {hi:+.3f}]"
          f"  win {100*sum(x > 0 for x in R)/len(R):4.1f}%"
          f"  tp1 {pc('tp1'):4.1f}%  sl {pc('sl'):4.1f}%  time {pc('time'):4.1f}%")


def deep(name, rows):
    rng = random.Random(11)
    win, loss = [r for r in rows if r["R"] > 0], [r for r in rows if r["R"] <= 0]
    s = lambda rs: [r["sig"]["score"] for r in rs]
    print(f"\n{name}: AUC of score vs outcome {auc(s(win), s(loss)):.3f}"
          f" | random control {auc([rng.random() for _ in win], [rng.random() for _ in loss]):.3f}"
          f" | informative control {auc([1+rng.gauss(0, .5) for _ in win], [rng.gauss(0, .5) for _ in loss]):.3f}")
    for bps in COSTS_BPS:
        net = lambda r: r["R"]-cost_r(r, bps)
        lo, hi = day_bootstrap(rows, net)
        print(f"  {bps:>2} bps round trip: {st.fmean(map(net, rows)):+.3f}R [{lo:+.3f}, {hi:+.3f}]")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("data"); a.add_argument("--continuous", nargs="*", default=[])
    o = a.parse_args()
    rows = collect(o.data, o.continuous)
    if not rows: raise SystemExit("No signals: check the folder layout and that files have 260+ bars.")
    print("group                     n  mean gross R [95% interval]")
    for g in sorted({r["group"] for r in rows}): report(g, [r for r in rows if r["group"] == g])
    report("ALL", rows)
    deep("ALL", rows)
    eq = [r for r in rows if r["group"] not in o.continuous]
    if eq and len(eq) != len(rows): deep("Session symbols only", eq)


if __name__ == "__main__": main()
