"""Python mirror of pine/ApexCE_Universal15m.pine, used for offline evaluation.

It follows the Pine source section by section on CLOSED bars and uses only the
standard library. It is a re-implementation, not TradingView: it has not been
compared signal-for-signal with a live chart. Known assumptions:

  * Session flags are inferred from gaps between timestamps instead of an
    exchange calendar.
  * Higher-timeframe bars restart after every session break, lunch included. On
    continuous symbols they follow the UTC clock hour.
  * Moving averages use the seeding shown in the Pine v6 reference manual.
"""
import csv, math

NA = float("nan")
def isna(x): return x is None or (isinstance(x, float) and math.isnan(x))

# ───────────────────────────── Pine primitives ──────────────────────────────
def sma(s, n):
    o, run = [NA]*len(s), 0.0
    for i, v in enumerate(s):
        run += v
        if i >= n: run -= s[i-n]
        o[i] = run/n if i >= n-1 else NA
    return o

def ema(s, n):
    a, o, p = 2.0/(n+1), [NA]*len(s), None
    for i, v in enumerate(s):
        if isna(v): continue                # na source values are ignored
        p = v if p is None else a*v + (1-a)*p    # seeded with the first value
        o[i] = p
    return o

def rma(s, n):
    o, p = [NA]*len(s), None
    for i, v in enumerate(s):
        if i < n-1: continue
        if p is None: p = sum(s[:n])/n
        else:         p = (p*(n-1) + v)/n
        o[i] = p
    return o

def rsi(s, n):
    up = [0.0]+[max(s[i]-s[i-1], 0.0) for i in range(1, len(s))]
    dn = [0.0]+[max(s[i-1]-s[i], 0.0) for i in range(1, len(s))]
    u, d = rma(up, n), rma(dn, n)
    o = [NA]*len(s)
    for i in range(len(s)):
        if isna(u[i]) or isna(d[i]): continue
        o[i] = 100.0 if d[i] == 0 else 100 - 100/(1 + u[i]/d[i])
    return o

def macd(s, f, sl, sg):
    ef, es = ema(s, f), ema(s, sl)
    ln = [NA if (isna(ef[i]) or isna(es[i])) else ef[i]-es[i] for i in range(len(s))]
    sig = ema(ln, sg)
    hist = [NA if (isna(ln[i]) or isna(sig[i])) else ln[i]-sig[i] for i in range(len(s))]
    return ln, sig, hist

def highest(s, n, off=0):
    """ta.highest(s, n) shifted back by `off` bars. off=1 reproduces [1]."""
    o = [NA]*len(s)
    for i in range(len(s)):
        j = i-off
        if j < n-1: continue
        o[i] = max(s[j-n+1:j+1])
    return o

def lowest(s, n, off=0):
    o = [NA]*len(s)
    for i in range(len(s)):
        j = i-off
        if j < n-1: continue
        o[i] = min(s[j-n+1:j+1])
    return o

def eff_ratio(s, n):
    o = [NA]*len(s)
    for i in range(len(s)):
        if i < n: continue
        path = sum(abs(s[k]-s[k-1]) for k in range(i-n+1, i+1))
        o[i] = abs(s[i]-s[i-n])/path if path > 0 else 0.0
    return o

def c01(x): return max(0.0, min(1.0, x))
def ramp(x, lo, hi):
    if hi <= lo: return 1.0 if x >= hi else 0.0
    return c01((x-lo)/(hi-lo))

def pivots(h, l, n):
    """ta.pivothigh/low(n, n): reported at bar i, refers to bar i-n."""
    ph, pl = [NA]*len(h), [NA]*len(h)
    for i in range(2*n, len(h)):
        c = i-n
        w = range(i-2*n, i+1)
        if all(h[c] >= h[k] for k in w): ph[i] = h[c]
        if all(l[c] <= l[k] for k in w): pl[i] = l[c]
    return ph, pl

# ───────────────────────────────── data ─────────────────────────────────────
def load_csv(path):
    """Read closed bars from a CSV with the header
    time,open,high,low,close,volume (time = UNIX seconds, UTC, bar open)."""
    out = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if any(r[k] in ("", None) for k in ("open", "high", "low", "close")):
                continue                    # a missing bar is skipped, not filled
            out.append(dict(t=int(float(r["time"])), o=float(r["open"]), h=float(r["high"]),
                            l=float(r["low"]), c=float(r["close"]),
                            v=float(r.get("volume") or 0)))
    return out

# ───────────────────────────── session models ───────────────────────────────
def session_flags(bars, mode, tf_min=15):
    """Returns (useSess, inSess[], newBreak[], newDay[]).

    "session"     newBreak is the first bar after any gap (overnight or lunch),
                  newDay is the first bar of a new local calendar day.
    "continuous"  24-hour symbol: neither flag ever fires.
    Every bar supplied is assumed to be a regular-hours bar.
    """
    n = len(bars)
    if mode == "continuous":
        return False, [True]*n, [False]*n, [False]*n
    inS = [True]*n
    nb = [True]+[(bars[i]["t"]-bars[i-1]["t"]) > tf_min*60*2 for i in range(1, n)]
    off = tz_of(bars)
    nd = [True]+[False]*(n-1)
    for i in range(1, n):
        nd[i] = ((bars[i]["t"]+off)//86400) != ((bars[i-1]["t"]+off)//86400)
    return True, inS, nb, nd


def tz_of(bars):
    """Pick a UTC offset under which no session crosses midnight, by minimising
    the number of date changes. Several offsets can tie; any of them works."""
    best, bestn = 0, None
    for h in range(-12, 15):
        off = h*3600
        cnt = sum(1 for i in range(1, len(bars))
                  if ((bars[i]["t"]+off)//86400) != ((bars[i-1]["t"]+off)//86400))
        if bestn is None or cnt < bestn:
            best, bestn = off, cnt
    return best

# ───────────────────────────── parameters ───────────────────────────────────
P0 = dict(
    # preset: Balanced
    scoreThr=64, coolBars=8, pivLen=6, rvolMin=1.15,
    minEdge=10.0, gateCdl=0.45, gateMom=0.40,
    # weights
    wTrend=20, wStruct=20, wMom=18, wCandle=17, wHtf=15, wVol=10,
    # trend
    fastLen=21, slowLen=50, baseLen=200, slopeLen=5, slopeRef=0.45, erLen=14,
    # htf
    htfBars=4, htfFastL=21, htfSlowL=50, htfRsiL=14, allowCtr=True,
    # momentum
    rsiLen=14, rsiSlopeL=3, macdF=12, macdS=26, macdSig=9,
    dispLen=5, dispRef=1.0, rsiHot=78.0, rsiCold=22.0,
    # volatility
    atrLen=14, volRegLen=100, chaosMult=1.90, hardChaos=2.60,
    quietMult=0.72, erMin=0.22,
    # quality (ships OFF)
    useQual=False, qualErMin=0.30, qualVolMx=1.00,
    # candle
    bodyMin=0.50, dispAtr=0.55, wickMult=1.40, pullAtr=0.80, pullLook=12,
    # volume / liquidity
    volLen=20, sweepLen=20, useVeto=True, chochWin=20,
    # risk
    swingLook=10, slBuf=0.25, minRiskAtr=0.60, maxRiskAtr=3.00,
    rrR=(1.0, 1.5, 2.0, 3.0), rrT=(1.0, 2.0, 3.0, 4.0),
    # session (FIX-N inputs)
    skipOpenBars=0, cutoffBars=4, flatAtEnd=True,
)

def on_tick(entry, move, tick):
    """Pine's f_px: snap a level to the price grid, at least one tick from entry."""
    if not tick: return entry+move
    n = max(1, math.floor(abs(move)/tick+0.5))
    places = max(0, round(-math.log10(tick))+2)
    return round(round((entry+math.copysign(n*tick, move))/tick)*tick, places)


def htf_buckets(bars, useSess, newB, size, tf_min=15):
    """Hourly bucket of each bar. Session symbols count from the session's first
    bar; continuous symbols use the clock, so a history that starts at :15 or has
    a missing bar cannot shift every later hour."""
    if not useSess: return [b["t"]//(size*tf_min*60) for b in bars]
    out, base = [], 0
    for i in range(len(bars)):
        if newB[i]: base = i
        out.append((i-base)//size)
    return out


# ───────────────────────────────── engine ───────────────────────────────────
def run(bars, P=None, sess="session", tick=None):
    """tick: price increment. Pass it for crypto only, as the Pine script rounds
    stop and target to the tick on crypto and nowhere else."""
    p = dict(P0); p.update(P or {})
    n = len(bars)
    if n < 260: return []
    O = [b["o"] for b in bars]; H = [b["h"] for b in bars]
    L = [b["l"] for b in bars]; C = [b["c"] for b in bars]
    V = [b["v"] for b in bars]

    useSess, inS, newB, newD = session_flags(bars, sess)

    # ── SECTION 4  session-aware true range (FIX-A) ──
    tr = [NA]*n
    for i in range(n):
        if i == 0 or newB[i]: tr[i] = H[i]-L[i]   # FIX-O: any gap
        else: tr[i] = max(H[i]-L[i], abs(H[i]-C[i-1]), abs(L[i]-C[i-1]))
    atr = rma(tr, p["atrLen"])
    atrMean = sma([0.0 if isna(x) else x for x in atr], p["volRegLen"])
    er = eff_ratio(C, p["erLen"])

    # ── SECTION 3  session geometry in bar counts ──
    barsInSess, prevSessLen, maxSessLen = [0]*n, [NA]*n, [NA]*n
    cnt, prev, mx = 0, NA, NA
    for i in range(n):
        if useSess:
            if newD[i]:                 # FIX-O: once per day
                if i > 0:
                    prev = cnt
                    mx = cnt if isna(mx) else max(mx, cnt)
                cnt = 1
            else: cnt += 1
        else: cnt += 1
        barsInSess[i], prevSessLen[i], maxSessLen[i] = cnt, prev, mx
    # FIX-O: roundClock -- a session spanning ~the whole day has no close.
    barsPerDay = 1440.0/15
    roundClock = [(not isna(maxSessLen[i])) and maxSessLen[i] >= barsPerDay*0.98
                  for i in range(n)]

    # ── SECTION 5  structure ──
    ph, pl = pivots(H, L, p["pivLen"])
    curLo, curHi = lowest(L, p["swingLook"]), highest(H, p["swingLook"])
    swHiRef = highest(H, p["sweepLen"], off=1)
    swLoRef = lowest(L, p["sweepLen"], off=1)

    # ── SECTION 6  trend ──
    eF, eS, eB = ema(C, p["fastLen"]), ema(C, p["slowLen"]), ema(C, p["baseLen"])
    kF, kS = 2.0/3.0, 2.0/31.0
    kama = [NA]*n; k = None
    for i in range(n):
        if k is None or isna(er[i]): k = C[i]   # seed until er is available
        else: k += (er[i]*(kF-kS)+kS)**2*(C[i]-k)
        kama[i] = k

    # ── SECTION 7  HTF, 60m, bucketed to the SESSION (FIX-B) ──
    # TradingView aligns HTF bars to the exchange session, so the first bar of
    # the session opens a fresh 60m bucket. Bucket index must therefore be
    # session-relative, not wall-clock.
    bid = htf_buckets(bars, useSess, newB, p["htfBars"])
    hC, last = [], {}
    for i in range(n):
        key = (base_of(bid, newB, i, useSess), bid[i])
        last[key] = i
    # ordered HTF closes: one per (session, bucket) in bar order
    seen, order = set(), []
    for i in range(n):
        key = (base_of(bid, newB, i, useSess), bid[i])
        if key not in seen: seen.add(key); order.append(key)
    hC = [C[last[k]] for k in order]
    hIdx = {k: j for j, k in enumerate(order)}
    hF, hS_, hR = ema(hC, p["htfFastL"]), ema(hC, p["htfSlowL"]), rsi(hC, p["htfRsiL"])

    # ── SECTION 8-11  per-bar series ──
    rsiV = rsi(C, p["rsiLen"])
    mL, mS, mH = macd(C, p["macdF"], p["macdS"], p["macdSig"])
    volSma = sma(V, p["volLen"])
    recHi = highest(H, p["pullLook"], off=1)
    recLo = lowest(L, p["pullLook"], off=1)

    warmup = max(max(p["baseLen"], p["volRegLen"]), max(p["slowLen"], p["macdS"]))+10

    # latched state
    sh1 = sh2 = sl1 = sl2 = actPH = actPL = NA
    structBias, chochUp, chochDn, lastBos = 0, NA, NA, NA
    longArmed = shortArmed = True
    lastSig = NA
    actDir, actSL, actTP1 = 0, NA, NA
    barsToday = 0
    out = []

    for i in range(n):
        # structure latches
        if not isna(ph[i]): sh2, sh1, actPH = sh1, ph[i], ph[i]
        if not isna(pl[i]): sl2, sl1, actPL = sl1, pl[i], pl[i]
        rawUp = (not isna(actPH)) and C[i] > actPH
        rawDn = (not isna(actPL)) and C[i] < actPL
        both = rawUp and rawDn
        bosUp = (C[i] > O[i]) if both else rawUp
        bosDn = (C[i] < O[i]) if both else rawDn
        if bosUp:
            if structBias == -1: chochUp = i
            structBias, actPH, lastBos = 1, NA, i
        if bosDn:
            if structBias == 1: chochDn = i
            structBias, actPL, lastBos = -1, NA, i
        cuF = (not isna(chochUp)) and (i-chochUp) <= p["chochWin"]
        cdF = (not isna(chochDn)) and (i-chochDn) <= p["chochWin"]
        bosFresh = (not isna(lastBos)) and (i-lastBos) <= p["chochWin"]
        structEff = structBias if bosFresh else 0

        barsToday = 0 if (useSess and newB[i]) else barsToday+1  # FIX-O

        a = atr[i]
        if isna(a) or a <= 0 or i <= warmup:
            out.append(None); continue

        vr = a/atrMean[i] if (not isna(atrMean[i]) and atrMean[i] > 0) else 1.0
        e = er[i]

        volPen = 0.0
        if vr > p["chaosMult"]: volPen += 12.0
        if e < p["erMin"]:      volPen += 10.0
        if vr < p["quietMult"]: volPen += 6.0
        volBlock = vr > p["hardChaos"] or (vr < p["quietMult"] and e < p["erMin"]*0.7)

        # trend
        slopeN = (eF[i]-eF[i-p["slopeLen"]])/a
        sepN = (eF[i]-eS[i])/a
        tB = c01((0.25 if C[i] > kama[i] else 0) + (0.25 if eF[i] > eS[i] else 0)
                 + ramp(slopeN, 0.0, p["slopeRef"])*0.25
                 + (0.15 if C[i] > eB[i] else 0) + (0.10 if sepN > 0.15 else 0))
        tR = c01((0.25 if C[i] < kama[i] else 0) + (0.25 if eF[i] < eS[i] else 0)
                 + ramp(-slopeN, 0.0, p["slopeRef"])*0.25
                 + (0.15 if C[i] < eB[i] else 0) + (0.10 if sepN < -0.15 else 0))

        # HTF: previous CLOSED bucket  (the [1] + lookahead_on idiom)
        key = (base_of(bid, newB, i, useSess), bid[i])
        j = hIdx[key]-1
        if j < 0 or isna(hF[j]) or isna(hS_[j]) or isna(hR[j]):
            out.append(None); continue
        hc = hC[j]
        hB = (0.40 if hc > hF[j] else 0)+(0.35 if hF[j] > hS_[j] else 0)+(0.25 if hR[j] > 50 else 0)
        hBr = (0.40 if hc < hF[j] else 0)+(0.35 if hF[j] < hS_[j] else 0)+(0.25 if hR[j] < 50 else 0)

        # momentum
        rs, rsl = rsiV[i], rsiV[i]-rsiV[i-p["rsiSlopeL"]]
        hacc = mH[i]-mH[i-1]
        dispBack = min(p["dispLen"], max(barsToday, 1))
        rocN = (C[i]-C[i-dispBack])/a
        mB = c01((0.20 if rs > 50 else 0.10 if rs > 45 else 0) + (0.20 if rsl > 0 else 0)
                 + (0.20 if hacc > 0 else 0) + (0.15 if mL[i] > mS[i] else 0)
                 + ramp(rocN, 0.0, p["dispRef"])*0.25) * (0.60 if rs > p["rsiHot"] else 1.0)
        mR = c01((0.20 if rs < 50 else 0.10 if rs < 55 else 0) + (0.20 if rsl < 0 else 0)
                 + (0.20 if hacc < 0 else 0) + (0.15 if mL[i] < mS[i] else 0)
                 + ramp(-rocN, 0.0, p["dispRef"])*0.25) * (0.60 if rs < p["rsiCold"] else 1.0)

        # candle
        rng, bod = H[i]-L[i], abs(C[i]-O[i])
        bodyR = bod/rng if rng > 0 else 0.0
        uw, dw = H[i]-max(C[i], O[i]), min(C[i], O[i])-L[i]
        cl = (C[i]-L[i])/rng if rng > 0 else 0.5
        isBull, isBear = C[i] > O[i], C[i] < O[i]
        hasD = bod > a*p["dispAtr"]
        bEng = isBull and C[i-1] < O[i-1] and C[i] >= O[i-1] and O[i] <= C[i-1]
        rEng = isBear and C[i-1] > O[i-1] and C[i] <= O[i-1] and O[i] >= C[i-1]
        bRej = dw > bod*p["wickMult"] and dw > uw*1.5 and cl > 0.55
        rRej = uw > bod*p["wickMult"] and uw > dw*1.5 and cl < 0.45
        sBull_c = isBull and bodyR > p["bodyMin"] and hasD
        sBear_c = isBear and bodyR > p["bodyMin"] and hasD
        cB = c01((0.35 if sBull_c else 0.15 if (isBull and bodyR > p["bodyMin"]*0.7) else 0)
                 + (0.30 if (bEng or bRej) else 0) + (0.20 if (hasD and isBull) else 0)
                 + ramp(cl, 0.55, 0.85)*0.15)
        cR = c01((0.35 if sBear_c else 0.15 if (isBear and bodyR > p["bodyMin"]*0.7) else 0)
                 + (0.30 if (rEng or rRej) else 0) + (0.20 if (hasD and isBear) else 0)
                 + ramp(1.0-cl, 0.55, 0.85)*0.15)
        dipDone = (recHi[i]-L[i]) > a*p["pullAtr"] if not isna(recHi[i]) else False
        popDone = (H[i]-recLo[i]) > a*p["pullAtr"] if not isna(recLo[i]) else False

        # volume, graceful degradation
        vAvail = not isna(volSma[i]) and volSma[i] > 0
        vB = vR = 0.0
        if vAvail:
            rv = V[i]/volSma[i]
            bse = ramp(rv, 0.80, max(p["rvolMin"], 0.85))
            vB, vR = bse*(1.0 if isBull else 0.65), bse*(1.0 if isBear else 0.65)

        # sweeps
        bSw = (not isna(swLoRef[i])) and L[i] < swLoRef[i] and C[i] > swLoRef[i] and C[i] > O[i]
        rSw = (not isna(swHiRef[i])) and H[i] > swHiRef[i] and C[i] < swHiRef[i] and C[i] < O[i]

        hh = (not isna(sh1)) and (not isna(sh2)) and sh1 > sh2
        hl = (not isna(sl1)) and (not isna(sl2)) and sl1 > sl2
        lh = (not isna(sh1)) and (not isna(sh2)) and sh1 < sh2
        ll = (not isna(sl1)) and (not isna(sl2)) and sl1 < sl2
        sB = c01((0.45 if structEff == 1 else 0.15 if structEff == 0 else 0)
                 + (0.25 if (hh and hl) else 0.12 if (hh or hl) else 0)
                 + (0.20 if cuF else 0) + (0.10 if bSw else 0))
        sR = c01((0.45 if structEff == -1 else 0.15 if structEff == 0 else 0)
                 + (0.25 if (lh and ll) else 0.12 if (lh or ll) else 0)
                 + (0.20 if cdF else 0) + (0.10 if rSw else 0))

        wS = p["wTrend"]+p["wStruct"]+p["wMom"]+p["wCandle"]+p["wHtf"]+(p["wVol"] if vAvail else 0)
        braw = (p["wTrend"]*tB + p["wStruct"]*sB + p["wMom"]*mB + p["wCandle"]*cB
                + p["wHtf"]*hB + (p["wVol"]*vB if vAvail else 0))
        rraw = (p["wTrend"]*tR + p["wStruct"]*sR + p["wMom"]*mR + p["wCandle"]*cR
                + p["wHtf"]*hBr + (p["wVol"]*vR if vAvail else 0))
        bullScore = max(0.0, 100.0*braw/wS - volPen)
        bearScore = max(0.0, 100.0*rraw/wS - volPen)

        # session gates
        bl = NA if isna(prevSessLen[i]) else prevSessLen[i]-barsInSess[i]
        late = (useSess and not roundClock[i] and p["cutoffBars"] > 0
                and (not isna(bl)) and bl < p["cutoffBars"])
        early = useSess and not roundClock[i] and barsInSess[i] <= p["skipOpenBars"]
        inSess = (not useSess) or inS[i]
        entryOK = inSess and not late and not early
        atSqOff = (useSess and p["flatAtEnd"] and not roundClock[i]
                   and ((i+1 >= n or newD[i+1])
                        or ((not isna(maxSessLen[i])) and barsInSess[i] >= maxSessLen[i])))

        qualOK = (not p["useQual"]) or (e >= p["qualErMin"] and vr <= p["qualVolMx"])
        baseOK = entryOK and not atSqOff and qualOK and not volBlock and bosFresh
        ctrB = (not (hBr >= 0.70)) or (p["allowCtr"] and cuF)
        ctrS = (not (hB >= 0.70)) or (p["allowCtr"] and cdF)

        buyRaw = (baseOK and not (p["useVeto"] and rSw) and dipDone and ctrB
                  and bullScore >= p["scoreThr"] and bullScore >= bearScore+p["minEdge"]
                  and cB >= p["gateCdl"] and mB >= p["gateMom"])
        sellRaw = (baseOK and not (p["useVeto"] and bSw) and popDone and ctrS
                   and bearScore >= p["scoreThr"] and bearScore >= bullScore+p["minEdge"]
                   and cR >= p["gateCdl"] and mR >= p["gateMom"])

        # state machine
        slHit = tp1Hit = False
        if actDir == 1:
            slHit, tp1Hit = L[i] <= actSL, H[i] >= actTP1
        elif actDir == -1:
            slHit, tp1Hit = H[i] >= actSL, L[i] <= actTP1
        sqOff = actDir != 0 and atSqOff
        if slHit or tp1Hit or sqOff: actDir = 0
        if (C[i] < kama[i] and rs < 50) or structBias == -1 or slHit or tp1Hit or sqOff:
            longArmed = True
        if (C[i] > kama[i] and rs > 50) or structBias == 1 or slHit or tp1Hit or sqOff:
            shortArmed = True
        coolOk = isna(lastSig) or (i-lastSig) >= p["coolBars"]
        buyS, sellS = buyRaw and coolOk and longArmed, sellRaw and coolOk and shortArmed
        if buyS and sellS:
            buyS, sellS = bullScore > bearScore, bearScore > bullScore

        rec = None
        if buyS or sellS:
            d = 1 if buyS else -1
            trendStrong = e > 0.35 and abs(slopeN) > p["slopeRef"]
            rr = p["rrT"] if trendStrong else p["rrR"]
            ent = C[i]
            if d == 1:
                ref = L[i] if isna(curLo[i]) else curLo[i]
                raw = min(ref, L[i]) - a*p["slBuf"]
                risk = max(a*p["minRiskAtr"], min(a*p["maxRiskAtr"], ent-raw))
                stop = on_tick(ent, -risk, tick)
            else:
                ref = H[i] if isna(curHi[i]) else curHi[i]
                raw = max(ref, H[i]) + a*p["slBuf"]
                risk = max(a*p["minRiskAtr"], min(a*p["maxRiskAtr"], raw-ent))
                stop = on_tick(ent, risk, tick)
            tp = [on_tick(ent, d*risk*x, tick) for x in rr]
            if tick: risk = abs(ent-stop)
            rec = dict(i=i, t=bars[i]["t"], dir=d, entry=ent, sl=stop, risk=risk,
                       tp1=tp[0], tp2=tp[1], tp3=tp[2], tp4=tp[3],
                       score=bullScore if d == 1 else bearScore,
                       tB=tB if d == 1 else tR, sB=sB if d == 1 else sR,
                       mB=mB if d == 1 else mR, cB=cB if d == 1 else cR,
                       hB=hB if d == 1 else hBr, vB=vB if d == 1 else vR,
                       vr=vr, er=e, riskAtr=risk/a, trend=trendStrong,
                       bos=i-lastBos if not isna(lastBos) else -1,
                       slot=barsInSess[i], sessLen=prevSessLen[i])
            actDir, actSL, actTP1 = d, stop, rec["tp1"]
            lastSig = i
            longArmed, shortArmed = d == -1, d == 1
        out.append(rec)
    return [r for r in out if r]


def base_of(bid, newB, i, useSess):
    """Session identity for bucket keys: index of the session's first bar."""
    if not useSess: return 0
    j = i
    while j > 0 and not newB[j]: j -= 1
    return j


def resolve(sigs, bars, hold=26, sess="session"):
    """Outcome of each signal: +RR1 if TP1 first, -1 if SL first, else mark to
    market at the horizon or at session close, whichever is first. Simultaneous
    touch counts as the loss. The time cap is an evaluation choice; the Pine
    script itself has no bar limit.

    Returns [(signal, R, exit)], exit being "tp1", "sl" or "time"."""
    useSess, _, _, newD = session_flags(bars, sess)
    rows = []
    for s in sigs:
        i, d = s["i"], s["dir"]
        R, how = None, "time"
        last = min(i+hold, len(bars)-1)
        for k in range(i+1, last+1):
            if useSess and newD[k]:
                last = k-1; break
            hi, lo = bars[k]["h"], bars[k]["l"]
            if (lo <= s["sl"]) if d == 1 else (hi >= s["sl"]):
                R, how = -1.0, "sl"; break
            if (hi >= s["tp1"]) if d == 1 else (lo <= s["tp1"]):
                R, how = d*(s["tp1"]-s["entry"])/s["risk"], "tp1"; break
        if R is None:
            R = d*(bars[last]["c"]-s["entry"])/s["risk"]
        rows.append((s, R, how))
    return rows
