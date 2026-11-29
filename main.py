"""BTC 1-minute scalp bot for make.fun competition btc-race-4h-20261129-1500.

The bot trades CBBTC against USDC, long only, one bar at a time. It reads one
closed 1-minute bar per batch, and every order it sends fills at the open of
the next bar, so nothing it does reacts inside a minute. All decisions are
integer arithmetic on the closes it has seen; there is no randomness, no wall
clock and no network, so two runs on the same bars answer every batch the
same way.

How it trades
-------------
Two ways in, both sized small because a full-size round trip pays roughly
26 bps in fee, slippage and pool impact while a typical 1-minute move is only
a few bps:

* Trend entry: the close breaks above every close of the previous 20 bars.
  It buys $150. A breakout that keeps making new 20-bar highs is added to,
  $100 at a time, at least 5 bars apart, up to a $1,000 position.
* Dip entry: the close fell at least 25 bps over the last 5 bars, and the
  bar itself closed above its own open, so the bounce has already started.
  It buys $100, catching the bounce after a sharp short drop.

One way out, whichever comes first: the position is worth 30 bps under its
cost (stop), it has fallen 100 bps from the highest value it reached since
entry (trailing stop), or it has been held 240 bars. The exit sells the whole
position. A sell the replay refuses (for example the open moved past the
slippage cap) is simply sent again on the next bar while the reason holds.

Each order caps its slippage at 200 bps from the close it was decided on.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Lookback for a breakout: the close must beat every close before it.
LOOKBACK_BARS = 20
# Size of a trend entry, in USDC.
TREND_SIZE_USDC = 150
# Dip entry: the close fell this far over the last DIP_BARS bars.
DIP_BARS = 5
DIP_BPS = 25
DIP_SIZE_USDC = 100
# Pyramid adds: this far apart at least, this size, up to this position.
ADD_EVERY_BARS = 5
ADD_SIZE_USDC = 100
MAX_POSITION_USDC = 1000
# Exits, in basis points of cost / of the peak value since entry.
STOP_BPS = 30
TRAIL_BPS = 100
MAX_HOLD_BARS = 240
# Slippage cap on every order, in basis points from the decided close.
MAX_SLIPPAGE_BPS = 200

UNIT = 1_000_000  # quote units per USDC (quote_scale 6)
MIN_NOTIONAL = 100 * UNIT


def bps(amount, base):
    """amount as basis points of base, in integers (division floors)."""
    return amount * 10_000 // base if base > 0 else 0


class Trader:
    """The bot's memory: the closes it has seen and the position it holds."""

    def __init__(self):
        self.closes = []  # CBBTC closes, oldest first, as ints
        self.opens = []  # CBBTC opens, oldest first, as ints
        self.holding = False
        self.entry_index = -1  # index into closes of the fill that opened it
        self.peak_value = 0  # highest position value since entry, quote units
        self.last_add_index = -10**9  # index of the last buy it sent

    def note_fills(self, state, batch):
        """Fold this batch's fills into the position bookkeeping.

        A buy that filled opens (or adds to) the position; the bar it filled
        on is the entry bar for the hold limit. A sell that filled, or an
        empty position after any fill, closes the bookkeeping out.
        """
        index = len(self.closes) - 1
        for fill in batch.get("fills", []):
            if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
                continue
            if fill.get("side") == "buy":
                self.entry_index = index
        held = state.positions.get(SYMBOL)
        if held is not None and not self.holding:
            self.holding = True
            self.peak_value = state.value(SYMBOL, held.qty)
        elif held is None and self.holding:
            self.holding = False
            self.entry_index = -1
            self.peak_value = 0
            self.last_add_index = -10**9

    def decide(self, state):
        """The orders for this batch: at most one, or none."""
        close = state.close(SYMBOL)
        if close is None or state.warming_up:
            return []
        index = len(self.closes) - 1
        held = state.positions.get(SYMBOL)
        if held is not None:
            return self._held(state, held, index)
        return self._flat(state, index)

    def _held(self, state, held, index):
        value = state.value(SYMBOL, held.qty)
        if value > self.peak_value:
            self.peak_value = value
        cost = held.cost
        # Exit: stopped out, trailed off the peak, or held too long.
        under_cost = bps(value - cost, cost)
        off_peak = bps(self.peak_value - value, self.peak_value)
        if (
            under_cost <= -STOP_BPS
            or off_peak >= TRAIL_BPS
            or index - self.entry_index >= MAX_HOLD_BARS
        ):
            return [
                {
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": held.qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            ]
        # Add to a running trend: a fresh 20-bar high, spaced out, capped.
        if (
            len(self.closes) > LOOKBACK_BARS
            and self.closes[-1] > max(self.closes[-LOOKBACK_BARS - 1 : -1])
            and index - self.last_add_index >= ADD_EVERY_BARS
            and value < MAX_POSITION_USDC * UNIT
        ):
            room = MAX_POSITION_USDC * UNIT - value
            size = min(ADD_SIZE_USDC * UNIT, state.cash, room)
            if size >= MIN_NOTIONAL:
                self.last_add_index = index
                return [
                    {
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": size,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                ]
        return []

    def _flat(self, state, index):
        closes = self.closes
        # Trend entry: this close beats every close of the last 20 bars.
        if len(closes) > LOOKBACK_BARS and closes[-1] > max(
            closes[-LOOKBACK_BARS - 1 : -1]
        ):
            size = min(TREND_SIZE_USDC * UNIT, state.cash)
            if size >= MIN_NOTIONAL:
                self.last_add_index = index
                return [
                    {
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": size,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                ]
            return []
        # Dip entry: the close fell at least DIP_BPS over the last DIP_BARS,
        # and this bar already closed above its own open, so the bounce has
        # started rather than still falling.
        if len(closes) > DIP_BARS:
            then = closes[-DIP_BARS - 1]
            now = closes[-1]
            if (
                (now - then) * 10_000 <= -DIP_BPS * then
                and now > self.opens[-1]
            ):
                size = min(DIP_SIZE_USDC * UNIT, state.cash)
                if size >= MIN_NOTIONAL:
                    self.last_add_index = index
                    return [
                        {
                            "side": "buy",
                            "symbol": SYMBOL,
                            "notional_quote_units": size,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        }
                    ]
        return []


TRADER = Trader()


def on_batch(state, batch):
    """Answer one batch with the orders decided on its bar.

    The bar in this batch is recorded first, then its fills, then the
    decision is made on the close the batch carries. A batch with no bar
    for the symbol records nothing: the previous close must not be counted
    twice, and no decision is taken on a stale close.
    """
    fresh = any(b.get("symbol") == SYMBOL for b in batch.get("bars", []))
    if not fresh:
        return []
    bar = state.latest.get(SYMBOL)
    if bar is not None:
        TRADER.closes.append(int(bar["c"]))
        TRADER.opens.append(int(bar["o"]))
    TRADER.note_fills(state, batch)
    return TRADER.decide(state)


makefun_bars.run(on_batch)
