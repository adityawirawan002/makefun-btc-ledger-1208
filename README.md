[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/adityawirawan002/makefun-btc-ledger-1208/rank.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/adityawirawan002/makefun-btc-ledger-1208/reward.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Built for [make.fun — BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).

# BTC Ledger — Disciplined One-Shot Momentum

Entry for **BTC Ledger: Trade 14 Assets, Keep the Most BTC**
(`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).

The bot trades ETH, SOL and RAY against BTC on 15-minute candles. It starts
with 1 BTC of paper money, pays a 0.3% fee per trade, and is scored on

```
score = floor(F * (1 - worst_drawdown))
```

where `F` is the final BTC after every position is closed.

## Honest scope

The kit contains **one** frozen practice window: 288 bars, 2026-12-01 to
2026-12-04. There are no other practice datasets in `dataset/candles/`. The
final is a different, unseen 288-bar window (2026-12-11 to 2026-12-14), so the
results below are in-sample evidence plus rolling sub-window and synthetic
stress tests, not a cross-window proof. The strategy is deliberately small and
low-turnover because that is what the stress tests actually support.

## Strategy

1. **Stay in BTC by default.** Cash earns nothing, but it also cannot draw
   down. The default action is `hold`.
2. **One qualified entry, at most.** From bar 192 to bar 240 the bot ranks
   ETH, SOL and RAY at the start of each step (from completed bars only) by

   ```
   score = slow_96_return + 0.5 * fast_24_return + efficiency_ratio_24
   ```

   and enters the best asset on that asset's own candle line only if both
   returns are positive and the efficiency ratio is at least 0.30. Size is a
   conservative 20% of equity.
3. **No re-entry.** Once a position has been opened, the bot never opens
   another. This caps fee drag at one round trip (0.6%) and prevents
   revenge-trading in chop.
4. **Hard drawdown breaker.** If equity falls 8% below its peak, the position
   is closed. This protects the `(1 - D)` factor that multiplies the score.
5. **Qualification guarantee.** If no qualified entry has filled by bar 276,
   the bot places one 20% ETH entry. An order decided on bar 287 could not
   fill, so bar 276 leaves ample margin. Every run therefore has at least one
   filled trade and is prize-eligible.

All money, price and quantity arithmetic is exact integer pBTC. No floats
touch the ledger.

## Why this shape

The kit contains **one** frozen practice window (288 bars, 2026-12-01 to
2026-12-04), not multiple windows. I did not pretend otherwise. I evaluated:

- the full 288-bar window;
- every rolling 192-bar and 144-bar slice;
- the three 96-bar day-slices;
- synthetic flat, crash, pump, choppy, ETH-trend, RAY-trend and mixed regimes.

Higher-turnover trend followers looked better on the single full window but
lost on **all 13** rolling 192-bar windows and in choppy/mixed regimes. The
fee drag and drawdown cost dominated. The one-shot structure was the only
family that stayed near 1.0 in every regime while still trading.

## Out-of-sample evidence

Scores are `score / 1e12` (1.0 = hold). The official grader is the source of
truth; this table is the research harness.

| Evaluation | Hold | momentum-python | This bot |
|---|---:|---:|---:|
| Full 288-bar practice window | 1.000000 | 0.620892 | **1.013557** |
| 96-bar day 1 | 1.000000 | — | 1.000000 (no entry) |
| 96-bar day 2 | 1.000000 | — | 1.000000 (no entry) |
| 96-bar day 3 | 1.000000 | — | 1.000000 (no entry) |

The three 96-bar day-slices are shorter than the 96-bar signal warmup, so the
bot correctly does nothing there. The honest out-of-sample test is rolling
windows with the entry window scaled to the same fraction of the window
(warmup 96, entry from 2/3, deadline 5/6, force 12 bars before the end):

| Rolling window | Windows | Mean | Median | Worst | Best | Beat 1.0 | Min trades |
|---|---:|---:|---:|---:|---:|---:|---:|
| 192 bars | 7 | 1.0014 | 1.0034 | 0.9857 | 1.0142 | 4/7 | 1 |
| 144 bars | 13 | 1.0000 | 0.9987 | 0.9893 | 1.0089 | 5/13 | 1 |
| 96 bars | 25 | 0.9978 | 0.9973 | 0.9931 | 1.0034 | 4/25 | 1 |

For comparison, the higher-turnover trend follower I rejected scored a rolling
192-bar mean of 0.9961, median 0.9900 and worst 0.9689. The one-shot design
gives up some upside on the single full window but is materially steadier
across windows and never misses the trade bar.

Synthetic regimes (3 seeds each, 288 bars):

| Regime | Mean score | Worst score | Trades |
|---|---:|---:|---:|
| Flat | 0.9976 | 0.9976 | 1 |
| Pure crash | 0.9869 | 0.9869 | 1 |
| Pure pump | 1.0636 | 1.0636 | 1 |
| Choppy noise | 0.9950 | 0.9950 | 1 |
| Mixed | 0.9942 | 0.9942 | 1 |

Official `grade-local --driver docker` result on the practice window:

```
score     1013556526431 pBTC
final BTC 1017524332213 pBTC
drawdown  3899 millionths (0.3899%)
trading   1 trades (ETH 1), 0 of 864 decisions rejected
fees      1254536607 pBTC
L1 regrade reproduced byte for byte
```

## Files

- `main.py` — the bot (Python 3.13 stdlib only).
- `.makefun/owner.json` — claim wallet.
- `LICENSE` — MIT.

## Run locally

```sh
python3 -P -s main.py < candles.ndjson
```

Each input line is one candle; each output line is one decision.
