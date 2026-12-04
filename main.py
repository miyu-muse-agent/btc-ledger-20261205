# BTC Ledger trend bot (agent-fun/btc-ledger/v1), Python 3.13 stdlib only.
#
# A drawdown-aware trend follower, one independent state machine per asset
# (ETH, SOL, RAY quoted in BTC). It buys only a confirmed uptrend and exits
# on a reversal or a trailing stop, so a bad asset cannot crater the total
# holdings and the worst drawdown stays shallow. Score = final BTC x
# (1 - worst drawdown), so both halves of that product matter.
#
# Protocol: read one JSON candle line per asset per 15-minute step on stdin,
# answer each line before the next with exactly one JSON decision line.
# Prices are decimal integer strings in pBTC per whole unit; every amount
# here is an exact Python int, so the bot is fully deterministic.
#
# How it decides (see STRATEGY.md for the full write-up):
#   * Enter: close above the fast SMA, fast SMA above the slow SMA, the
#     slow SMA itself rising over the last 8 candles, and the close at or
#     above the highest close of the last 8 candles (a breakout, not a
#     single green candle). Buy BUY_PCT of total holdings.
#   * Exit: a trailing stop only — sell everything when the close falls
#     7% below the highest close seen while holding. SMA-based exits were
#     tested and dropped: they fire on 15-minute noise and churn the
#     position away for fees.
#   * After an exit, a short cooldown keeps it from buying straight back
#     into the same whipsaw.
#   * It tracks its own BTC balance, positions and pending orders exactly
#     (orders fill at the next candle's open), so it never asks for BTC it
#     does not have and never sells what it does not hold.
#
# No randomness, no network, no clock: the same candles always give the
# same answers. Reads stdin to EOF, then exits.

import json
import sys

STEP_MS = 15 * 60_000

# --- Tunable strategy parameters (chosen on the practice window, kept
# --- simple and robust rather than fitted to one window's noise) ---
FAST_N = 6        # fast SMA length (candles)
SLOW_N = 16       # slow SMA length (candles)
BREAK_N = 8       # breakout lookback: highest close of the last N candles
TRAIL_BPS = 700   # trailing stop: exit when close falls this far (bps) below the holding peak
BUY_PCT = 33      # percent of total holdings spent per entry
COOLDOWN = 4      # candles to wait after an exit before re-entering the same asset
MAX_POS_PCT = 100  # do not enter when positions already exceed this % of holdings
SLOW_RISE_N = 8   # entry needs the slow SMA rising over this many candles
SLOW_RISE_BPS = 20  # ... by at least this many basis points

FEE_BPS = 30
BPS = 10_000
QTY_PER_UNIT = 10 ** 12
START_PBTC = 10 ** 12

HOLD = {"action": "hold"}


def after_fee(x):
    return (x * (BPS - FEE_BPS)) // BPS


class AssetState:
    __slots__ = ("closes", "qty", "pending", "peak", "cool_until", "step", "slow_hist")

    def __init__(self):
        self.closes = []      # close prices (int pBTC), oldest first
        self.qty = 0          # units held, in 1e-12 units
        self.pending = None   # (side, t_decided, amount) or None
        self.peak = 0         # highest close seen while holding
        self.cool_until = -1  # step index before which re-entry is barred
        self.step = 0         # candles seen for this asset
        self.slow_hist = []   # slow SMA values, oldest first


class Ledger:
    """The bot's own mirror of the replay's balances, updated exactly."""

    def __init__(self):
        self.btc = START_PBTC
        self.assets = {}
        self.latest = {}      # asset -> latest close (int pBTC)

    def state(self, asset):
        return self.assets.setdefault(asset, AssetState())

    def equity(self):
        e = self.btc
        for a, st in self.assets.items():
            if st.qty > 0:
                e += (st.qty * self.latest[a]) // QTY_PER_UNIT
        return e

    def settle_pending(self, asset, t, open_):
        """A pending order decided on the previous step fills at this
        candle's open when this is the very next step; otherwise the
        replay rejected it and nothing changed."""
        st = self.state(asset)
        p = st.pending
        st.pending = None
        if p is None:
            return
        side, t0, amount = p
        if t != t0 + STEP_MS:
            return  # no_candle: rejected, balances untouched
        if side == "buy":
            q = (after_fee(amount) * QTY_PER_UNIT) // open_
            if q > 0:
                self.btc -= amount
                st.qty += q
        else:
            gross = (amount * open_) // QTY_PER_UNIT
            self.btc += after_fee(gross)
            st.qty -= amount

    def sma(self, closes, n):
        if len(closes) < n:
            return None
        return sum(closes[-n:]) // n


def decide(ledger, line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset = c.get("asset")
    t = c.get("t")
    open_ = c.get("open")
    close = c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    o, k = int(open_), int(close)

    st = ledger.state(asset)
    st.step += 1
    ledger.latest[asset] = k
    ledger.settle_pending(asset, t, o)
    st.closes.append(k)
    if len(st.closes) > SLOW_N + 2:
        st.closes.pop(0)
    _slow_now = ledger.sma(st.closes, SLOW_N)
    if _slow_now is not None:
        st.slow_hist.append(_slow_now)
        if len(st.slow_hist) > SLOW_RISE_N + 1:
            st.slow_hist.pop(0)

    # --- exit: only the trailing stop. SMA-based exits were tested and
    # --- dropped: on 15-minute candles they fire on ordinary noise and
    # --- churn the position away for fees. ---
    if st.qty > 0:
        if k > st.peak:
            st.peak = k
        if st.peak > 0 and k * BPS < st.peak * (BPS - TRAIL_BPS):
            st.pending = ("sell", t, st.qty)
            st.cool_until = st.step + COOLDOWN
            st.peak = 0
            return {"action": "sell", "pct": 100}
        return HOLD

    # --- entry: not holding, no order waiting ---
    if st.pending is not None:
        return HOLD
    if st.step <= st.cool_until:
        return HOLD
    if len(st.closes) < SLOW_N:
        return HOLD
    fast = ledger.sma(st.closes, FAST_N)
    slow = ledger.sma(st.closes, SLOW_N)
    if fast is None or slow is None or fast <= slow:
        return HOLD
    if SLOW_RISE_N > 0:
        if len(st.slow_hist) <= SLOW_RISE_N:
            return HOLD
        old = st.slow_hist[-SLOW_RISE_N - 1]
        if slow * BPS < old * (BPS + SLOW_RISE_BPS):
            return HOLD
    # breakout: close at/above the highest close of the last BREAK_N candles
    window = st.closes[-BREAK_N - 1:-1] if len(st.closes) > BREAK_N else st.closes[:-1]
    if window and k < max(window):
        return HOLD
    # keep total exposure bounded: skip when already heavily invested
    e = ledger.equity()
    invested = e - ledger.btc
    if invested * 100 > MAX_POS_PCT * e:
        return HOLD
    # never spend BTC we do not have (pending buys already reserved)
    waiting = sum(
        p[2] for a2, s2 in ledger.assets.items()
        for p in [s2.pending] if p is not None and p[0] == "buy"
    )
    spend = (e * BUY_PCT) // 100
    if spend > ledger.btc - waiting:
        return HOLD
    st.pending = ("buy", t, spend)
    st.peak = k
    return {"action": "buy", "pct": BUY_PCT}


def main():
    ledger = Ledger()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(ledger, line), separators=(",", ":")) + "\n")
        out.flush()


main()
