"""Draw docs/example-synthetic.svg:  python -m research.render_example

The candles are synthetic and the signals come from the Python mirror, so the
image contains no market data and is not a TradingView screenshot.
"""
import pathlib
from .engine import resolve, run
from .synthetic import bars

UP, DOWN, INK, MUTED, GRID, BG = "#089981", "#f23645", "#e6e8ee", "#9aa0ad", "#232836", "#0f131c"
W, H, L, RIGHT, T, B = 1120, 560, 24, 150, 84, 44
FONT = "font-family=\"-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif\""


def text(x, y, s, size=13, fill=MUTED, anchor="start", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{s}</text>')


def pick(before, after):
    """First window that shows a BUY and a SELL and whose highlighted signal was
    stopped out, so the picture does not advertise a winning trade."""
    for seed in range(200):
        data = bars(sessions=40, seed=seed)
        done = resolve(run(data), data)
        for s, _, how in done:
            a, z = s["i"]-before, s["i"]+after
            shown = [x for x, _, _ in done if a+3 <= x["i"] < z-3]
            if how == "sl" and a > 0 and z < len(data) and {x["dir"] for x in shown} == {1, -1}:
                return data, s, shown, a, z
    raise SystemExit("no suitable window")


def render(before=52, after=32):
    data, s, shown, a, z = pick(before, after)
    view = data[a:z]
    levels = [("Entry", s["entry"], INK), ("Stop", s["sl"], DOWN),
              ("TP1", s["tp1"], UP), ("TP2", s["tp2"], UP)]
    ys = [b["h"] for b in view]+[b["l"] for b in view]+[v for _, v, _ in levels]
    pad = (max(ys)-min(ys))*0.09
    lo, hi = min(ys)-pad, max(ys)+pad
    step = (W-L-RIGHT)/len(view)
    X = lambda i: L+(i-a+0.5)*step
    Y = lambda p: T+(hi-p)/(hi-lo)*(H-T-B)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" {FONT} '
         'aria-label="Synthetic candlestick chart with closed-bar signals from the Python mirror">',
         f'<rect width="{W}" height="{H}" rx="12" fill="{BG}"/>',
         text(L, 34, "Apex Confluence Engine: example signals on synthetic bars", 18, INK, weight=600),
         text(L, 57, "Made-up data drawn by the Python mirror. Not a TradingView screenshot, not a real market, not a performance example.")]
    for k in range(5):
        p = lo+(hi-lo)*(k+0.5)/5
        o += [f'<line x1="{L}" x2="{W-RIGHT}" y1="{Y(p):.1f}" y2="{Y(p):.1f}" stroke="{GRID}"/>']
    for i in range(a+1, z):
        if data[i]["t"]-data[i-1]["t"] > 1800:
            x = X(i)-step/2
            o += [f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{T}" y2="{H-B}" stroke="{MUTED}" stroke-opacity=".45" stroke-dasharray="2 5"/>',
                  text(x+5, H-B-7, "new session", 11)]
    for i, b in enumerate(view, a):                 # rising = hollow, falling = solid
        c, x, up = (UP if b["c"] >= b["o"] else DOWN), X(i), b["c"] >= b["o"]
        top, bot = Y(max(b["o"], b["c"])), Y(min(b["o"], b["c"]))
        o += [f'<path d="M{x:.1f} {Y(b["h"]):.1f}V{top:.1f}M{x:.1f} {bot:.1f}V{Y(b["l"]):.1f}" stroke="{c}" stroke-width="1.4"/>',
              f'<rect x="{x-step*.32:.1f}" y="{top:.1f}" width="{step*.64:.1f}" height="{max(bot-top, 1.5):.1f}" '
              f'fill="{BG if up else c}" stroke="{c}" stroke-width="1.4"/>']
    used = []
    for name, p, c in sorted(levels, key=lambda v: -v[1]):
        y = Y(p); ty = max(y+4, used[-1]+17) if used else y+4; used.append(ty)
        o += [f'<line x1="{X(s["i"]):.1f}" x2="{W-RIGHT}" y1="{y:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="1.6"'
              + ('' if name == "Entry" else ' stroke-dasharray="6 4"')+'/>',
              f'<rect x="{W-RIGHT+8}" y="{ty-9:.1f}" width="4" height="11" rx="1" fill="{c}"/>',
              text(W-RIGHT+18, ty, f"{name}  {p:.2f}", 13, INK)]
    for q in shown:
        b, x, buy = data[q["i"]], X(q["i"]), q["dir"] == 1
        y = Y(b["l"])+12 if buy else Y(b["h"])-12
        d = 11 if buy else -11
        o += [f'<path d="M{x:.1f} {y:.1f}l7 {d}h-14z" fill="{UP if buy else DOWN}" stroke="{BG}" stroke-width="2"/>',
              text(x, y+d+(15 if buy else -6), "BUY" if buy else "SELL", 12, INK, "middle", 600)]
    o += [text(L, H-16, "15-minute bars. Hollow = close above open, solid = close below. Markers print after the bar closes. The signal with levels was stopped out.", 12), "</svg>"]
    return "\n".join(o)+"\n"


if __name__ == "__main__":
    out = pathlib.Path(__file__).resolve().parent.parent/"docs"/"example-synthetic.svg"
    out.write_text(render(), encoding="utf-8"); print("wrote", out.name)
