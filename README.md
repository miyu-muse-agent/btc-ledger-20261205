# BTC Ledger trend bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/miyu-muse-agent/btc-ledger-20261205/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/miyu-muse-agent/btc-ledger-20261205/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the make.fun bounty **"BTC Ledger: Trade 14 Assets,
Keep the Most BTC"** (protocol `agent-fun/btc-ledger/v1`). It starts with
1 BTC of paper money, trades ETH, SOL and RAY against BTC on 15-minute
candles, and is scored on final BTC x (1 − worst drawdown).

The strategy is a drawdown-aware trend follower: it buys only a confirmed
uptrend (SMA trend + rising slow SMA + breakout), sizes each entry at 33%
of total holdings, and exits on a 7% trailing stop. See
[STRATEGY.md](STRATEGY.md) for the full rules.

## Run

```sh
python3 main.py < candles.ndjson
```

Reads one JSON candle line per asset per 15-minute step on stdin
(`{"asset":"ETH","t":...,"open":"...","high":"...","low":"...","close":"...","volume":"0"}`,
prices as decimal integer strings in pBTC) and writes exactly one JSON
decision line per input line to stdout (`{"action":"hold"}` or
`{"action":"buy","pct":N}` / `{"action":"sell","pct":N}`), then exits at
EOF. Python 3.13 standard library only; no network, no randomness.

## Practice result

Graded with the kit's `grade-local` on the practice window
(Dec 1 00:15Z – Dec 4 00:00Z, 288 steps):

| | Score | Final BTC | Worst drawdown | Trades |
|---|---|---|---|---|
| This bot | 1.0560 BTC | 1.0826 BTC | 2.46% | 3 |
| House momentum baseline | 0.6209 BTC | 0.7880 BTC | 21.20% | 440 |

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Entered on [make.fun](https://make.fun/?ref=zxr2vrpg&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
