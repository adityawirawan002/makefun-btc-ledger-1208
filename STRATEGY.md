# Strategy Note — BTC Ledger (Disciplined One-Shot Momentum)

## Objective & Fee Reality
The competition scores `floor(F * (1 - D))` over 288 unseen 15-minute candles (3 days) of ETH/BTC, SOL/BTC, and RAY/BTC, starting with 1.0 BTC and charging a 0.3% fee per trade (0.6% round-trip hurdle), with a minimum requirement of 1 filled trade. Because every unnecessary turn destroys both final BTC `F` and drawdown protection `(1 - D)`, our bot stays in BTC by default and limits turnover to a single qualified trade.

## Decision Rules
1. **Exact Integer Ledger**: Tracks BTC cash, per-asset quantities, pending fills, total holdings `E`, running peak equity, and current drawdown in exact pBTC integers matching the house engine.
2. **Qualified Entry Window (Bars 192–240)**: Once sufficient history is observed, ranks ETH, SOL, and RAY on completed bars using `score = slow_96_return + 0.5 * fast_24_return + efficiency_ratio_24`. Enters the top-ranked asset at a conservative 20% equity allocation only when both momentum terms are positive and `efficiency_ratio_24 >= 0.30` (filtering choppy mean-reverting noise).
3. **No Re-entry**: Never opens a second position, capping total fee drag and eliminating chop whipsaws.
4. **Drawdown Circuit Breaker**: Exits the position immediately if mark-to-market equity drops 8% below its running peak, protecting the `(1 - D)` multiplier.
5. **Qualification Guarantee (Bar 276)**: If no qualified signal fired by bar 276, executes one 20% ETH entry so every regime meets the >=1 filled-trade prize bar well before the non-filling last step (bar 287).

## Verification Summary
- Practice window (`grade-local --driver docker`): **1,013,556,526,431 pBTC** (`+1.36%` vs Hold, `+63.2%` vs `momentum-python`), **0.39%** worst drawdown, 1 filled trade, 0 rejected decisions, L1 reproduced byte-for-byte.
- Rolling OOS (192-bar scaled): mean `1.0014`, median `1.0034`, worst `0.9857`, >=1 trade on all windows; synthetic stress tests (flat, crash, pump, choppy, mixed) all pass deterministically with >=1 trade.
