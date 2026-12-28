"""TEST SCRIPT, not a trading system. Backtests on your own 15-minute crypto bars.

    python -m research.backtest FILE.csv [FILE.csv ...] [--start YYYY-MM-DD] [--end YYYY-MM-DD]

Runs the indicator's signals with its default stop and target.

No market data and no results are included with this script.

Assumptions: entry at the next bar's open; a bar touching both exits counts as the
stop; a gap through an exit fills at the open; one position at a time, reversed by
an opposite signal; every fill costs COST (0.10% fee + 0.02% spread and slippage),
charged once. Results use the whole balance on each trade, compounded, and drawdown
is marked at every close. Holding costs for shorts are not included.
"""
import argparse, calendar, pathlib, statistics as st, time
from .engine import load_csv, run

COST = 0.0012       # per side


def simulate(bars, signals):
    """Returns (closed trades, open trade or None). Prices are before costs."""
    sig, trades, pos, pend = {s["i"]: s for s in signals}, [], None, None
    for i, b in enumerate(bars):
        if pend:
            if pos: trades.append(dict(pos, x=i, out=b["o"], why="reverse"))
            pos, pend = dict(i=i, t=b["t"], dir=pend["dir"], entry=b["o"], sl=pend["sl"], tp=pend["tp1"]), None
        if pos:
            d, sl, tp = pos["dir"], pos["sl"], pos["tp"]
            hit_sl = b["l"] <= sl if d == 1 else b["h"] >= sl
            hit_tp = b["h"] >= tp if d == 1 else b["l"] <= tp
            if hit_sl or hit_tp:
                worse, better = (min, max) if d == 1 else (max, min)
                px = worse(b["o"], sl) if hit_sl else better(b["o"], tp)
                trades.append(dict(pos, x=i, out=px, why="sl" if hit_sl else "tp1", both=hit_sl and hit_tp))
                pos = None
        s = sig.get(i)
        if s and not (pos and pos["dir"] == s["dir"]): pend = s
    return trades, pos


def net(t, cost=COST):
    r = t["out"]/t["entry"]
    return t["dir"]*(r-1) - cost*(1+r)


def stats(bars, trades, cost=COST):
    eq = peak = 1.0; dd = 0.0
    for t in trades:
        for j in range(t["i"], t["x"]):
            v = eq*(1 - cost + t["dir"]*(bars[j]["c"]/t["entry"]-1))
            peak = max(peak, v); dd = max(dd, 1-v/peak)
        eq = max(0.0, eq*(1+net(t, cost)))
        peak = max(peak, eq); dd = max(dd, 1-eq/peak)
    r = [net(t, cost) for t in trades]
    loss = -sum(x for x in r if x < 0)
    return dict(n=len(r), avg=st.fmean(r) if r else 0.0, ret=eq-1, dd=dd,
                pf=sum(x for x in r if x > 0)/loss if loss else float("inf"),
                tp=sum(t["why"] == "tp1" for t in trades)/len(r) if r else 0.0)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("files", nargs="+"); a.add_argument("--start", default="2000-01-01")
    a.add_argument("--end", default="2100-01-01"); a.add_argument("--tick", type=float, default=0.01)
    o = a.parse_args()
    day = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d"))
    for f in o.files:
        bars = [b for b in load_csv(f) if b["t"] < day(o.end)+86400]
        sigs = run(bars, sess="continuous", tick=o.tick)
        s = stats(bars, [t for t in simulate(bars, sigs)[0] if t["t"] >= day(o.start)])
        print(f"{pathlib.Path(f).stem:<12} trades {s['n']:>5}  avg net {100*s['avg']:+.3f}%  net return {100*s['ret']:+.1f}%"
              f"  profit factor {s['pf']:.2f}  max drawdown {100*s['dd']:.1f}%")


if __name__ == "__main__": main()
