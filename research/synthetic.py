"""Seeded, made-up 15-minute bars. No market data is used or imitated."""
import random

DAY = 86400
START = 1_704_067_200           # an arbitrary Monday, 00:00 UTC


def bars(sessions=40, seed=1, layout=((9*60, 26),), price=100.0, continuous=False):
    """layout: ((start_minute, bar_count), ...); two entries make a lunch break."""
    if continuous: layout = ((0, 96),)
    rng, out, px, vol, drift, day = random.Random(seed), [], price, 0.0015, 0.0, 0
    for _ in range(sessions):
        if not continuous:
            while (START//DAY + day) % 7 in (2, 3): day += 1    # skip weekends
        for start, count in layout:
            if not continuous: px *= 1 + rng.gauss(0, 0.004)    # gap
            for k in range(count):
                vol = max(0.0006, min(0.004, vol*(1 + rng.gauss(0, 0.08))))
                if rng.random() < 0.04: drift = rng.gauss(0, 0.0007)
                o = px
                path = [o]
                for _ in range(6): path.append(path[-1]*(1 + drift/6 + rng.gauss(0, vol/2.4)))
                px = path[-1]
                out.append(dict(t=START + day*DAY + start*60 + k*900, o=o, h=max(path),
                                l=min(path), c=px, v=round(1000*(1 + abs(rng.gauss(0, 1)))*vol/0.0015)))
        day += 1
    return out
