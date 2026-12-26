import unittest
from research.engine import htf_buckets, on_tick, resolve, run, session_flags
from research.evaluate import auc
from research.synthetic import bars

LUNCH = ((9*60, 10), (12*60+30, 12))


def key(s): return s["i"], s["dir"], round(s["entry"], 9), round(s["sl"], 9), round(s["tp4"], 9), round(s["score"], 9)


class ClosedBarBehaviour(unittest.TestCase):
    def check_prefixes(self, data, mode):
        """Signals computed with only the bars known so far must equal the ones
        computed later with more bars: nothing is added, moved or withdrawn."""
        full = [key(s) for s in run(data, sess=mode)]
        self.assertGreater(len(full), 5)
        # Every cut point, so some fall inside an unfinished higher-timeframe bar.
        for cut in range(300, len(data)):
            part = [key(s) for s in run(data[:cut], sess=mode)]
            # The final bar is skipped: without a calendar the mirror cannot tell
            # whether it ends the session.
            self.assertEqual([k for k in part if k[0] < cut-1], [k for k in full if k[0] < cut-1])

    def test_session_symbol(self): self.check_prefixes(bars(40, 3), "session")
    def test_lunch_break(self): self.check_prefixes(bars(45, 4, LUNCH), "session")
    def test_continuous(self): self.check_prefixes(bars(12, 5, continuous=True), "continuous")


class SessionModel(unittest.TestCase):
    def test_lunch_is_a_break_but_not_a_new_day(self):
        _, _, brk, day = session_flags(bars(20, 1, LUNCH), "session")
        self.assertEqual((sum(brk), sum(day)), (40, 20))

    def test_no_entry_in_last_four_bars(self):
        for layout, n in ((((9*60, 26),), 26), (LUNCH, 22)):
            for seed in range(4):
                for s in run(bars(40, seed, layout)): self.assertLessEqual(s["slot"], n-4)

    def test_continuous_symbol_has_no_sessions(self):
        _, _, brk, day = session_flags(bars(5, 1, continuous=True), "continuous")
        self.assertFalse(any(brk) or any(day))


class Crypto(unittest.TestCase):
    def test_hourly_buckets_follow_the_clock(self):
        """Regression: buckets were counted from the first bar supplied."""
        d = bars(3, 1, continuous=True)
        for part in (d[1:], d[3:], d[:50]+d[51:]):      # late start, missing bar
            b = htf_buckets(part, False, None, 4)
            self.assertEqual(b, [x["t"]//3600 for x in part])
        d_long = bars(14, 6, continuous=True)
        a = {s["t"] for s in run(d_long, sess="continuous")}
        self.assertTrue(a)
        keep = d_long[600]["t"]
        late = {s["t"] for s in run(d_long[4:], sess="continuous")}
        self.assertEqual({t for t in a if t > keep}, {t for t in late if t > keep})

    def test_levels_sit_on_the_tick(self):
        """Regression: the label was rounded but the hit test was not."""
        for tick, px in ((0.01, 100.0), (1e-5, 0.09), (1e-8, 8e-6)):
            d = [dict(b, **{k: round(b[k]*px/100/tick)*tick for k in "ohlc"})
                 for b in bars(14, 6, continuous=True)]
            sigs = run(d, sess="continuous", tick=tick)
            self.assertGreater(len(sigs), 3)
            for s in sigs:
                for k in ("sl", "tp1", "tp2", "tp3", "tp4"):
                    n = (s[k]-s["entry"])/tick
                    self.assertAlmostEqual(n, round(n), places=3)
                    self.assertGreaterEqual(abs(round(n)), 1)
                self.assertLess((s["sl"]-s["entry"])*(s["tp1"]-s["entry"]), 0)

    def test_touching_the_displayed_price_counts(self):
        self.assertEqual(on_tick(8.00e-6, 3.4e-8, 1e-8), 8.03e-6)
        self.assertEqual(on_tick(100.1, -0.2, 0.01), 99.9)
        self.assertEqual(on_tick(8.00e-6, -1e-10, 1e-8), 7.99e-6)   # never zero ticks

    def test_no_rounding_without_a_tick(self):
        self.assertEqual(on_tick(100.0, 0.123456, None), 100.0+0.123456)


class Symmetry(unittest.TestCase):
    def test_mirrored_prices_give_mirrored_signals(self):
        for seed in range(3):
            d = bars(40, seed)
            flip = [dict(t=b["t"], o=300-b["o"], h=300-b["l"], l=300-b["h"], c=300-b["c"], v=b["v"]) for b in d]
            self.assertEqual([(s["i"], s["dir"]) for s in run(d)], [(s["i"], -s["dir"]) for s in run(flip)])


class Evaluation(unittest.TestCase):
    def one(self, h, l):
        d = [dict(t=k*900, o=10, h=10, l=10, c=10, v=0) for k in range(4)]
        d[2].update(h=h, l=l)
        return resolve([dict(i=1, dir=1, entry=10, sl=9, tp1=11, risk=1)], d, sess="continuous")[0][1:]

    def test_outcomes(self):
        self.assertEqual(self.one(11, 10), (1.0, "tp1"))
        self.assertEqual(self.one(10, 9), (-1.0, "sl"))
        self.assertEqual(self.one(11, 9), (-1.0, "sl"))     # both touched: loss
        self.assertEqual(self.one(10, 10), (0.0, "time"))

    def test_auc(self):
        self.assertEqual((auc([2, 3], [0, 1]), auc([0, 1], [2, 3]), auc([1], [1])), (1.0, 0.0, 0.5))


if __name__ == "__main__": unittest.main()
