import unittest
from research.engine import run, resolve, session_flags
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
