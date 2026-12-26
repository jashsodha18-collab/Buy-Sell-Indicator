"""Checks on the Pine source text. They do not compile or run Pine."""
import pathlib, re, unittest
from research.engine import P0
from tools.check_pine import check

SRC = (pathlib.Path(__file__).resolve().parent.parent/"pine"/"ApexCE_Universal15m.pine").read_text(encoding="utf-8")
CODE = "\n".join(l for l in SRC.split("\n") if not l.lstrip().startswith("//"))


class PineSource(unittest.TestCase):
    def test_static_checks(self): self.assertEqual(check(SRC), [])
    def test_version_on_first_line(self): self.assertTrue(SRC.startswith("//@version=6\n"))

    def test_signals_require_a_closed_bar(self):
        self.assertRegex(CODE, r"confirmed = barstate\.isconfirmed")
        self.assertRegex(CODE, r"buySignal\s*= buyRaw\s+and confirmed")
        self.assertRegex(CODE, r"sellSignal\s*= sellRaw and confirmed")

    def test_htf_uses_only_closed_bars(self):
        self.assertEqual(CODE.count("request.security("), 1)
        self.assertIn("[e1[1], e2[1], rr[1], close[1]]", CODE)
        self.assertIn("f_htfBundle(), lookahead = barmerge.lookahead_on", CODE)

    def test_chart_shows_one_target_and_one_stop(self):
        drawn = re.findall(r'^    f_lvl\((\w+),.*?"(\w+)"', CODE, re.M)
        self.assertEqual(drawn, [("close", "ENTRY"), ("st_", "SL"), ("t1", "TP1")])
        self.assertIn(f"array.size(lnArr) > maxSetups * {len(drawn)}\n", CODE)
        self.assertIn(f"array.size(lbArr) > maxSetups * {len(drawn)+1}\n", CODE)

    def test_alert_still_lists_every_level(self):
        for name in ("Entry", "SL", "TP1", "TP2", "TP3", "TP4"): self.assertIn(f'"\\n{name}: "', CODE)

    def test_crypto_pairs_and_perpetuals_are_continuous(self):
        """Regression: exchange crypto is typed "spot" or "swap", not "crypto"."""
        types = lambda n: set(re.findall(r'syminfo\.type == "(\w+)"', re.search(rf"^{n}\s*=(.*)", CODE, re.M)[1]))
        self.assertEqual(types("isCrypto"), {"crypto", "spot", "swap"})
        self.assertEqual(types("isCont"), {"forex"})
        self.assertRegex(CODE, r'isCont\s*= isCrypto or ')

    def test_only_crypto_levels_are_rounded(self):
        self.assertRegex(CODE, r"isCrypto \? math\.round_to_mintick\(.*\) : entry \+ move\n")
        self.assertEqual(len(re.findall(r"\bisCrypto\b", CODE)), 3)     # defined, isCont, f_px
        self.assertEqual(CODE.count("f_px(entry, "), 7)      # definition + SL x2 + TP x4

    def test_indicator_only(self): self.assertNotRegex(CODE, r"\bstrategy\s*[.(]")

    def test_mirror_defaults_match_pine_inputs(self):
        found = {m[0]: m[1] for m in re.findall(r"^(\w+)\s*= input\.\w+\((true|false|[\d.]+)", CODE, re.M)}
        names = [k for k in P0 if k in found]
        self.assertGreater(len(names), 40)
        for k in names:
            want = {"true": True, "false": False}.get(found[k])
            self.assertEqual(P0[k], float(found[k]) if want is None else want, k)
        rr = lambda p: tuple(float(found[p+str(i)]) for i in range(1, 5))
        self.assertEqual((P0["rrR"], P0["rrT"]), (rr("rrR"), rr("rrT")))

    def test_mirror_uses_balanced_preset(self):
        for k in ("scoreThr", "coolBars", "pivLen", "rvolMin", "minEdge", "gateCdl", "gateMom"):
            m = re.search(rf'^{k}\s*=.*?preset == "Balanced" \? ([\d.]+)', CODE, re.M)
            self.assertEqual(P0[k], float(m[1]), k)


if __name__ == "__main__": unittest.main()
