# Strategy

A drawdown-aware trend follower, one independent state machine per asset
(ETH, SOL, RAY, each quoted in BTC). It buys only a confirmed uptrend,
rides it with a trailing stop, and otherwise stays in BTC. The score is
`final BTC x (1 - worst drawdown)`, so a trade has to earn more than the
drawdown it risks — that shapes every rule below.

## Entry

On each asset's candle, enter (buy 33% of total holdings) only when all
of these hold:

1. **Trend:** the close is above the 6-candle SMA, and the 6-candle SMA is
   above the 16-candle SMA.
2. **Momentum:** the 16-candle SMA is itself rising — at least 0.20% higher
   than it was 8 candles ago. A bounce inside a falling market does not
   qualify.
3. **Breakout:** the close is at or above the highest close of the last
   8 candles. One green candle is not a trend.
4. **Room:** positions are not already more than 100% of total holdings,
   and the BTC balance (less buys still waiting to fill) covers the spend.
5. **Cooldown:** at least 4 candles have passed since this asset's last
   exit.

No entry fires before 16 candles exist (the slow SMA needs its window).

## Exit

**Trailing stop only.** Sell 100% of the position when the close falls
7% below the highest close seen while holding. That is the whole exit.

SMA-based exits (close below the fast SMA, fast SMA below slow SMA) were
built, tested on the practice window, and removed: on 15-minute candles
they fire on ordinary noise, churn the position away, and pay the 0.3%
fee both ways. A 3% trailing stop had the same problem; 5% and 7% behaved
the same on the practice window, and 7% was kept because it lets a real
trend breathe while still capping any one position's loss near 7%.

## Sizing and drawdown control

- Each entry spends 33% of total holdings (BTC balance + positions at
  latest close), so the three assets together put at most ~99% to work
  and no single asset can crater the portfolio.
- The trailing stop bounds the loss on any position to about 7% plus fees,
  which bounds the portfolio's worst drawdown even if all three assets
  reverse together.
- In a falling market the entry rules mostly keep the bot out entirely,
  so it simply keeps its 1 BTC.

## Bookkeeping

The bot mirrors the replay's balances exactly, in integer pBTC: BTC
balance, quantity held per asset, and pending orders. An order decided on
a candle fills at the next candle's open, so when a line arrives the bot
first settles any pending order for that asset (buy: BTC falls by the
spend, quantity rises by the fee-adjusted spend at the open; sell: BTC
rises by the fee-adjusted proceeds at the open). A pending order whose
asset has no candle at the next step is dropped, as the replay rejects
it. This is why the bot never asks for BTC it does not have and never
sells what it does not hold: 0 rejected decisions on the practice window.

## What it does not do

- No randomness, no clock, no network, no floats for money: every price
  is an exact integer (pBTC strings parsed with `int()`), ratios only
  ever compared by integer cross-multiplication. The same candles always
  give the same answers.
- No martingale, no averaging down, no leverage, no second entry into an
  asset it already holds.

## Tuning and robustness

Parameters were tuned on the practice window (Dec 1 00:15Z – Dec 4 00:00Z)
with a small grid, then checked for robustness rather than fitted to one
window:

- Full practice window: score **1.0560 BTC** (final 1.0826 BTC, worst
  drawdown 2.46%, 3 trades — one per asset, 0 rejected).
- House momentum baseline on the same window: score 0.6209 BTC
  (final 0.7880 BTC, drawdown 21.20%, 440 trades).
- First half / second half / middle third of the practice window:
  0.980 / 1.048 / 0.982.
- Time-reversed practice window (a synthetic ~9% downtrend): 0.967,
  drawdown 2.30% — the entry filter keeps it mostly out and the trailing
  stop caps what gets in.

The chosen parameters sit on a broad plateau (neighbouring values score
within ~0.005), not a sharp peak, which is what makes them worth trusting
on the unseen final window (Dec 11–14). The main risk is a flat, choppy
final window: the bot would trade little and finish near 1.0 BTC.
