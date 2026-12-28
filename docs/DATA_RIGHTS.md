# What is published and why

Anything without a confirmed right to publish is left out.

## Published

| Item | Source | Basis |
|---|---|---|
| Pine script and Python code | Written for this project | Original work. Python standard library only, so there are no third-party licences to carry. |
| Example chart: open, high, low and close of each bar, and session breaks | `research/synthetic.py`, a seeded random generator | Made-up numbers, not based on any real symbol |
| Example chart: BUY and SELL markers, entry, stop and target prices | `research/engine.py`, run on those made-up bars | Calculated from synthetic data only |
| Test method and written findings | This project's own testing | The author's conclusions in words, with no prices or performance figures |

The script itself contains no market data. On a chart, it uses whatever TradingView supplies to the viewer.

## Not published

| Item | Reason |
|---|---|
| Price data | It came from Yahoo Finance, whose [help page](https://help.yahoo.com/kb/SLN2310.html) says its information must not be redistributed. |
| Performance figures calculated from that data | Unconfirmed. Yahoo's [terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) restrict automated collection and derivative works, and do not say how they treat statistics. |
| Data download script | It collected data automatically, which those terms do not allow without permission. |
| Binance price data, and any findings or settings derived from it | Publication rights have not been approved. |
| TradingView screenshots | They would show exchange data under third-party terms. |

## Using your own data

Get bars from a source whose terms allow your use, and arrange them like this:

```
DATA_DIR/<group>/<symbol>.csv
time,open,high,low,close,volume
```

`time` is the bar's opening time in UNIX seconds. Include regular trading hours only, at least 260 bars per file. Missing bars are skipped, never filled in. CSV files are ignored by Git here so they can't be committed by accident.
