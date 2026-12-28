# Test method, findings and limits

**Finding:** no trading edge.

Figures are left out on purpose. The price data came from Yahoo Finance, and the right to publish statistics calculated from it is unconfirmed. See [DATA_RIGHTS.md](DATA_RIGHTS.md). You can produce the same tables from your own data with `python -m research.evaluate`.

## How it was tested

- The Pine logic was re-implemented in Python ([`research/engine.py`](../research/engine.py)) with the script's default settings.
- The sample was 20 hand-picked, liquid symbols: stocks from India, the United States, London, Germany, Tokyo, Hong Kong and Australia, one Indian index, Bitcoin and EUR/USD.
- It covered about 60 days of 15-minute bars, from July to October 2026.
- Entry is the close of the signal bar. The trade ends at the first target, the stop, the session close, or after 26 bars.
- If one bar touches both the stop and the target, it counts as a loss.
- 95% intervals resample whole days, because signals on the same day are related.

## What was found

- **Before costs:** the average result could not be told apart from zero, overall or on any single market.
- **Markets not used for tuning:** the same was true for the 14 stocks outside India, which were not used to choose any signal setting.
- **After costs:** assumed round-trip costs from 0.02% to 0.20% all pushed the overall average clearly below zero. Costs matter this much because the stops are tight.
- **Score:** it did not separate winners from losers better than random numbers did. A deliberately informative number did, which confirms the check works.
- **Earlier India-only study:** an earlier version of the script also failed to cover itemised Indian costs, and so did the best of 36 filter settings. That filter is still in the script, switched off by default. The code and data for that study were lost, so it can't be reproduced.

## Corrections

- **Hourly trend on 24-hour symbols:** the Python version grouped hourly bars by counting from the first bar supplied, so a missing or late-starting bar shifted every later hour. This affected Bitcoin and EUR/USD in the sample above. The Pine script was not affected.
- **Crypto session type:** the Pine script did not recognise TradingView's `spot` and `swap` symbol types as 24-hour markets. This is fixed.
- **Crypto price steps:** the Pine script compared prices with unrounded stop and target levels while showing rounded ones. On crypto it now uses the rounded levels for both. Other symbols are unchanged.
- **One target:** TP2 to TP4 have been removed from the settings and the alert messages, so the alerts now match the chart on every symbol.

## What was verified

| Check | Status |
|---|---|
| Pine v6 compilation | TradingView's Pine Editor reported 0 errors and 2 cosmetic warnings for each script on 28 December 2026. |
| BUY and SELL wait for the bar to close | Confirmed in the source; an automated test fails if the condition is removed. |
| No use of future bars | Tested on the Python version, on synthetic bars, by cutting the data at every bar from 300 onward. Earlier signals never changed. |
| Settings match between Pine and Python | Automated test. |
| Crypto levels are on the correct side of entry and on the price step | Automated test on synthetic bars. |
| Behaviour on TradingView charts | Checked by hand by the author on a few 15-minute charts: plotted levels, alert values and the session-close marker. The strategy script was also run in the Strategy Tester; its results are not included. |
| Strategy script matches the indicator | An automated test compares the inputs, signals and levels in both files. |

## Not verified

- **Pine and Python signals have not been compared one by one.** They can differ in moving-average warm-up, higher-timeframe alignment around lunch breaks, and price data.
- Session lengths were inferred from timestamps, so TradingView's bar count may differ.
- Only the default settings on 15-minute bars were tested.
- `research.evaluate` does not apply crypto price-step rounding. Use `research.backtest` for crypto.

## Other limits

- One 60-day window covers few market conditions.
- Entry at the exact closing price is optimistic.
- Shorting is assumed to be always possible and free.
- If a session's final bar never trades, the session-close exit relies on a learned bar count and may not trigger.
