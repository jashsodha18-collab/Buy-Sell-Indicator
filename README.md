# Apex Confluence Engine

A TradingView indicator in Pine Script v6 that combines trend, market structure, momentum, candle, higher-timeframe and volume readings into one closed-bar BUY / SELL signal, plus the Python code used to test it.

**The tests did not find a trading edge.** The signals work mechanically on many exchanges, but they did not predict which trades would win, and trading costs made the average result negative. Research and education only, not investment advice.

![Example signals on synthetic bars](docs/example-synthetic.svg)

*Synthetic data: made-up prices drawn by the Python version of the logic. Not a real market and not a TradingView screenshot.*

## What it does

- Scores six components from 0 to 100, then applies session, volatility, pullback and freshness rules before a signal is allowed.
- Gives each setup one entry, one stop-loss (SL) and one take-profit (TP1). The stop sits beyond recent highs or lows plus an ATR buffer, within a maximum distance. The chart and the alerts use the same levels.
- By default the stop is at most 3 ATR from entry, and TP1 is the same distance as the stop. ATR is the average size of a recent bar's move. The rule is the same on every symbol; on crypto the levels are also rounded to the symbol's price step.
- Reads trading hours from the symbol, including lunch breaks, instead of using a fixed clock.
- Sends alerts for BUY, SELL and session close. It is an indicator, not a strategy: it places no orders and connects to no broker.

The score is a selection rule, not a probability.

## Install in TradingView

1. Open [`pine/ApexCE_Universal15m.pine`](pine/ApexCE_Universal15m.pine) and copy the whole file.
2. In TradingView, open a chart, then **Pine Editor**.
3. Replace the placeholder code with the copied script.
4. Click **Add to chart**. TradingView asks you to sign in for this step.
5. Set the chart to 15 minutes. Allow at least 210 bars of history before the first signal.

The editor shows two `CW10026` warnings about how colour inputs line up in the settings window. They do not affect signals.

## Strategy Tester script

[`pine/ApexCE_Universal15m_STRATEGY_TEST.pine`](pine/ApexCE_Universal15m_STRATEGY_TEST.pine) is a **test script**, not a trading system. It has the same signals and levels as the indicator, with simulated orders, and connects to no broker. Install it the same way, as a separate script.

- **Costs:** 0.12% per order, an assumed 0.10% fee plus 0.02% for spread and slippage. Slippage is set to 0 so the cost is not counted twice.
- **Fills:** entry at the next bar's open, then one stop and one target.

The script's header explains the remaining assumptions. A backtest is a simulation, not evidence of future results.

## Sessions and timeframes

| | Support |
|---|---|
| Stocks, funds, indices, futures | Uses the symbol's regular session. By default there are no new entries in the last 4 bars, and open setups end at the session close. |
| Crypto and forex | Treated as continuous, with no session close. This includes exchange pairs such as BTCUSDT and perpetuals. On crypto, the stop and target are rounded to the symbol's price step. |
| Unusual hours | Override with the **Session model** input. |
| 15-minute charts | The only timeframe tested. |
| Other charts below 60 minutes | Should run, but untested. The dashboard shows a warning. |
| 60 minutes and above | Raise the **Higher timeframe** input above the chart timeframe first. Untested. |

## When a signal confirms

BUY and SELL markers, levels and alerts appear only when the bar closes. Higher-timeframe readings come from the last closed higher-timeframe bar, and swing points are used only after they are confirmed.

**The trade-off is speed.** On a 15-minute chart you can wait up to 15 minutes, and price may have moved by then. Signalling during the bar would be faster, but such a signal could disappear before the close. This script chooses signals that stay put. That makes them consistent, not accurate.

Two things are not limited to the bar close: the dashboard updates live, and the session-close marker and alert can fire when the final bar of the session opens.

## What the tests show

The logic was tested offline in Python on 15-minute bars: 20 symbols from seven stock markets plus Bitcoin and EUR/USD, over about 60 days in July to October 2026.

- **No trading edge.** Before costs, the average result could not be told apart from zero, overall or on any single market.
- **Costs made it negative.** Even small assumed trading costs pushed the overall average clearly below zero.
- **The score did not predict winners.** Higher scores were no more likely to win than lower ones.
- **Portable does not mean accurate.** Running correctly on another exchange says nothing about whether the signals are right there.
- **The sample is small.** One 60-day window cannot rule out a small effect in either direction.

**Two gaps to know about:**

- The Pine and Python versions have **not been compared signal by signal**, so the results above describe the Python version.
- Both Pine scripts compile in TradingView's editor. The author has also checked both by hand on a few 15-minute charts, including alert values and the session-close marker, and run the strategy script in the Strategy Tester. Its results are not included.

Later crypto test results are not included, because publication rights for that data have not been approved.

The figures are not published because the rights to publish statistics based on that price data are unconfirmed. Method and limits: [docs/RESULTS.md](docs/RESULTS.md).

## Run the tests

Python 3.9 or later, with no packages to install.

```bash
python -m unittest                   # about 45 seconds
python -m tools.check_pine           # text checks on the Pine files
python -m research.render_example    # redraw the example chart
python -m research.evaluate DATA_DIR --continuous crypto_fx
python -m research.backtest FILE.csv    # test script, crypto bars only
```

`evaluate` and `backtest` need your own bars, because the market data used here can't be redistributed. See [docs/DATA_RIGHTS.md](docs/DATA_RIGHTS.md).

## Credits

The efficiency ratio and adaptive moving average follow Perry J. Kaufman's published work. TradingView and Pine Script are trademarks of TradingView, Inc. This project is independent and not endorsed by TradingView.

## Licence

[MIT](LICENSE), © 2026 Jash Sodha.
