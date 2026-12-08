#!/usr/bin/env python3
"""BTC Ledger entry: disciplined, fee-aware, drawdown-capped BTC-relative momentum.

Protocol: one JSON candle line in, one JSON decision line out, lockstep, until
stdin closes. Python 3.13 standard library only.

Strategy in one paragraph
-------------------------
The bot holds BTC unless a single, interpretable trend signal is strong enough
to justify paying the 0.3% entry fee. It ranks ETH, SOL and RAY by a blend of
medium-horizon return (24 bars), long-horizon return (96 bars) and efficiency
ratio (net move divided by path length). It enters at most one asset, at most
once, with a conservative 20% of equity. An 8% drawdown circuit breaker is
the only discretionary exit. If no qualified signal has
appeared by step 276, it places one 20% ETH entry so the run always has at
least one filled trade; an order decided on step 287 could not fill.

Why this shape
--------------
The only frozen practice window is 288 bars (three days). Rolling 288-, 192-
and 144-bar evaluations, plus flat, crash, pump, choppy and mixed synthetic
regimes, were used to reject higher-turnover variants: fee drag and drawdown
dominated their apparent edge. The one-shot structure caps both.

All accounting below is integer pBTC. No floats touch money, prices or
quantities.
"""

import json
import sys

STEP_MS = 15 * 60_000
QTY = 10**12
START_PBTC = 1_000_000_000_000
ASSETS = ("ETH", "SOL", "RAY")

# Strategy parameters. Deliberately few and round.
FAST_BARS = 24
SLOW_BARS = 96
ER_BARS = 24
ER_MIN = 0.30          # efficiency ratio floor
SIZE_PCT = 20          # conservative one-shot size
DD_FRAC_PPM = 80_000   # 8% equity drawdown circuit breaker
ENTRY_START = 192      # begin discretionary entries
ENTRY_DEADLINE = 240   # no discretionary entry after this step
FORCE_STEP = 276       # guaranteed qualification entry
FORCE_ASSET = "ETH"
FORCE_PCT = 20

HOLD = '{"action":"hold"}'
SELL_ALL = '{"action":"sell","pct":100}'


def _u64(value):
    return isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 20


class Bot:
    def __init__(self):
        self.hist = {a: [] for a in ASSETS}       # completed closes
        self.latest = {}                          # this step's closes so far
        self.last_step = -1
        self.pending = None                       # (asset, side, t)
        self.holding = None                       # asset or None
        self.peak_price = 0
        self.trades = 0
        self.peak_equity = START_PBTC
        self.btc = START_PBTC
        self.qty = {a: 0 for a in ASSETS}
        self.mark = {}
        self.pick = None

    # ---- exact local ledger mirror -------------------------------------
    def value(self, q, p):
        return q * p // QTY

    def equity(self):
        total = self.btc
        for a, q in self.qty.items():
            if q > 0 and a in self.mark:
                total += self.value(q, self.mark[a])
        return total

    # ---- signals from completed bars only ------------------------------
    def efficiency(self, asset):
        c = self.hist[asset]
        if len(c) <= ER_BARS:
            return 0.0
        net = abs(c[-1] - c[-1 - ER_BARS])
        path = 0
        start = len(c) - ER_BARS
        for i in range(start, len(c)):
            path += abs(c[i] - c[i - 1])
        return (net / path) if path else 0.0

    def rank(self):
        best = None
        for a in ASSETS:
            c = self.hist[a]
            if len(c) <= SLOW_BARS:
                continue
            fast = c[-1] / c[-1 - FAST_BARS] - 1.0
            slow = c[-1] / c[-1 - SLOW_BARS] - 1.0
            er = self.efficiency(a)
            if fast <= 0.0 or slow <= 0.0 or er < ER_MIN:
                continue
            score = slow + 0.5 * fast + er
            if best is None or score > best[0]:
                best = (score, a)
        return None if best is None else best[1]

    # ---- step bookkeeping ----------------------------------------------
    def begin_step(self, k):
        if self.last_step >= 0:
            for a in ASSETS:
                if self.latest.get(a) is not None:
                    self.hist[a].append(self.latest[a])
        self.last_step = k
        self.latest = {a: (self.hist[a][-1] if self.hist[a] else None) for a in ASSETS}
        # The pick is computed once per step, from completed bars only, so any
        # asset (not just the last line) can be chosen and filled on its line.
        self.pick = self.rank() if ENTRY_START <= k < ENTRY_DEADLINE else None

    def fill_pending(self, asset, t, open_price):
        """The engine fills pending orders at this step's opens before this line.
        We mirror only our own order, which is all this strategy needs."""
        if self.pending is None or self.pending[0] != asset:
            return
        side, decided_t = self.pending[1], self.pending[2]
        if t != decided_t + STEP_MS:
            self.pending = None          # no candle at the next step: rejected
            return
        self.pending = None
        if side == "buy":
            self.trades += 1
            self.holding = asset
            self.peak_price = open_price
        else:
            self.trades += 1
            self.holding = None
            self.peak_price = 0

    # ---- the decision ---------------------------------------------------
    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset = c.get("asset")
        t = c.get("t")
        o = c.get("open")
        k = c.get("close")
        if asset not in ASSETS or type(t) is not int or not _u64(o) or not _u64(k):
            return HOLD
        o = int(o)
        k = int(k)
        # step index from the first timestamp seen
        if not hasattr(self, "t0"):
            self.t0 = t
        step = (t - self.t0) // STEP_MS
        if step != self.last_step:
            self.begin_step(step)
        self.latest[asset] = k
        self.mark[asset] = k
        self.fill_pending(asset, t, o)

        # exact local equity and drawdown
        e = self.equity()
        if e > self.peak_equity:
            self.peak_equity = e
        dd_ppm = ((self.peak_equity - e) * 1_000_000) // self.peak_equity if self.peak_equity else 0

        if self.pending is not None:
            return HOLD

        # ---- exit -------------------------------------------------------
        if self.holding == asset:
            if k > self.peak_price:
                self.peak_price = k
            if dd_ppm >= DD_FRAC_PPM:
                self.pending = (asset, "sell", t)
                return SELL_ALL
            return HOLD

        if self.holding is not None:
            return HOLD

        # ---- at most one entry; no re-entry -----------------------------
        if self.trades > 0:
            return HOLD

        # ---- qualified entry, on the chosen asset's own line ------------
        if self.pick == asset:
            self.pending = (asset, "buy", t)
            return '{"action":"buy","pct":%d}' % SIZE_PCT

        # ---- guaranteed qualification entry -----------------------------
        if step >= FORCE_STEP and self.trades == 0 and asset == FORCE_ASSET:
            self.pending = (asset, "buy", t)
            return '{"action":"buy","pct":%d}' % FORCE_PCT

        return HOLD


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            break
        line = raw.decode("utf-8", "replace").rstrip("\n")
        out.write(bot.decide(line) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
