"""Checks on the Pine source text. They do not compile or run Pine."""
import pathlib, re, unittest
from research.engine import P0
from tools.check_pine import check

SRC = (pathlib.Path(__file__).resolve().parent.parent/"pine"/"ApexCE_Universal15m.pine").read_text(encoding="utf-8")
TEST = (pathlib.Path(__file__).resolve().parent.parent/"pine"/"ApexCE_Universal15m_STRATEGY_TEST.pine").read_text(encoding="utf-8")
code = lambda s: "\n".join(l for l in s.split("\n") if not l.lstrip().startswith("//"))
CODE = code(SRC)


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

    def test_alert_lists_the_plotted_levels_only(self):
        msg = re.search(r"    msg  = .*?\n    alert\(", CODE, re.S)[0]
        self.assertEqual(re.findall(r'"\\n(Entry|SL|TP\d): "\s*\+ str\.tostring\((\w+)', msg),
                         [("Entry", "actEntry"), ("SL", "actSL"), ("TP1", "actTP1")])
        for a in ("actEntry := close", "actSL    := st_", "actTP1   := t1\n"): self.assertIn(a, CODE)
        self.assertNotRegex(CODE, r"TP[234]")

    def test_crypto_pairs_and_perpetuals_are_continuous(self):
        """Regression: exchange crypto is typed "spot" or "swap", not "crypto"."""
        types = lambda n: set(re.findall(r'syminfo\.type == "(\w+)"', re.search(rf"^{n}\s*=(.*)", CODE, re.M)[1]))
        self.assertEqual(types("isCrypto"), {"crypto", "spot", "swap"})
        self.assertEqual(types("isCont"), {"forex"})
        self.assertRegex(CODE, r'isCont\s*= isCrypto or ')

    def test_only_crypto_levels_are_rounded(self):
        self.assertRegex(CODE, r"isCrypto \? math\.round_to_mintick\(.*\) : entry \+ move\n")
        self.assertEqual(CODE.count("f_px(entry, "), 4)      # definition + SL x2 + TP1

    def test_levels_use_one_rule_on_every_symbol(self):
        """Crypto differs only in rounding: isCrypto is defined, then used by isCont and f_px."""
        self.assertEqual(len(re.findall(r"\bisCrypto\b", CODE)), 3)

    def test_indicator_only(self): self.assertNotRegex(CODE, r"\bstrategy\s*[.(]")

    def test_mirror_defaults_match_pine_inputs(self):
        found = {m[0]: m[1] for m in re.findall(r"^(\w+)\s*= input\.\w+\((true|false|[\d.]+)", CODE, re.M)}
        names = [k for k in P0 if k in found]
        self.assertGreater(len(names), 40)
        for k in names:
            want = {"true": True, "false": False}.get(found[k])
            self.assertEqual(P0[k], float(found[k]) if want is None else want, k)
        for k in ("maxRiskAtr", "rrR1", "rrT1"): self.assertIn(k, names)

    def test_mirror_uses_balanced_preset(self):
        for k in ("scoreThr", "coolBars", "pivLen", "rvolMin", "minEdge", "gateCdl", "gateMom"):
            m = re.search(rf'^{k}\s*=.*?preset == "Balanced" \? ([\d.]+)', CODE, re.M)
            self.assertEqual(P0[k], float(m[1]), k)


class StrategyTestScript(unittest.TestCase):
    def test_static_checks(self): self.assertEqual(check(TEST), [])

    def test_same_inputs_signals_and_levels_as_the_indicator(self):
        """Only drawing may differ, plus one display setting for the dashboard."""
        one = re.sub(r"^fullDash .*\n", "", TEST, flags=re.M)
        for a, z in (("// SECTION 1 — INPUTS", "// SECTION 16 — COMMIT"), ("sigDir = buyFinal", "        longArmed  := true\n")):
            cut = lambda s: s[s.index(a):s.index(z, s.index(a))]
            self.assertEqual(cut(SRC), cut(one))

    def test_drawing_code_cannot_change_an_order(self):
        c = code(TEST[TEST.index("// SECTION 16C"):])
        self.assertEqual(set(re.findall(r"strategy\.\w+", c)), {"strategy.position_size", "strategy.position_avg_price"})
        self.assertEqual(set(re.findall(r"(\w+)\s*:=", c)), {"viewEnd"})
        self.assertNotIn("viewEnd", TEST[:TEST.index("// SECTION 16C")])

    def test_labelled_as_a_test(self):
        self.assertIn("STRATEGY TESTER SCRIPT, FOR TESTING ONLY", TEST)
        self.assertRegex(TEST, r'\nstrategy\("[^"]*STRATEGY TEST[^"]*"')

    def test_costs_are_charged_once(self):
        c = code(TEST)
        self.assertIn("commission_value = 0.12,", c)
        self.assertIn("slippage = 0,", c)

    def test_one_stop_and_one_target_per_trade(self):
        c = code(TEST)
        self.assertEqual((c.count("strategy.entry("), c.count("strategy.exit(")), (2, 2))
        self.assertEqual(c.count("stop = actSL, limit = actTP1"), 2)
        self.assertIn("pyramiding = 0", c)


if __name__ == "__main__": unittest.main()
