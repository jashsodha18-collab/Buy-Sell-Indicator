import unittest
from research.backtest import COST, net, simulate, stats


def flat(n, px=100.0): return [dict(t=k*900, o=px, h=px, l=px, c=px, v=0) for k in range(n)]
def buy(i, sl=99.0, tp=101.0): return dict(i=i, dir=1, sl=sl, tp1=tp)


class Fills(unittest.TestCase):
    def one(self, bar, sig=None):
        d = flat(5); d[2].update(bar)
        return simulate(d, [sig or buy(0)])[0]

    def test_entry_is_the_next_open(self):
        d = flat(4); d[1].update(o=100.4, h=100.4); d[2].update(h=101)
        t = simulate(d, [buy(0)])[0][0]
        self.assertEqual((t["i"], t["entry"], t["out"], t["why"]), (1, 100.4, 101.0, "tp1"))

    def test_both_touched_is_the_stop(self):
        t = self.one(dict(h=102, l=98))[0]
        self.assertEqual((t["why"], t["out"], t["both"]), ("sl", 99.0, True))

    def test_gap_through_the_stop_fills_at_the_open(self):
        self.assertEqual(self.one(dict(o=97, h=97, l=96, c=96))[0]["out"], 97)

    def test_repeat_signal_is_ignored_and_opposite_reverses(self):
        d = flat(8); d[4].update(o=100.5, h=100.5)
        trades, left = simulate(d, [buy(0), buy(1, 98, 103), dict(i=3, dir=-1, sl=102, tp1=98)])
        self.assertEqual([(t["i"], t["x"], t["out"], t["why"]) for t in trades], [(1, 4, 100.5, "reverse")])
        self.assertEqual((left["dir"], left["i"]), (-1, 4))

    def test_cost_is_charged_once_per_side(self):
        t = dict(dir=1, entry=100.0, out=100.0, i=0, x=1, why="sl")
        self.assertAlmostEqual(COST, 0.0012)
        self.assertAlmostEqual(net(t), -0.0024)
        s = stats(flat(3), [t])
        self.assertAlmostEqual(s["ret"], -0.0024)
        self.assertAlmostEqual(s["dd"], 0.0024)


if __name__ == "__main__": unittest.main()
