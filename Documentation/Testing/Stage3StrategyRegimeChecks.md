# Stage 3 native market-regime & multi-strategy structural engine — contract and evidence

**Status:** Source-level native intelligence baseline only; **uncalibrated structural rules, no profitability/win-rate claim, no order sender, and no live/demo entry permission**. Protected `EA/Experts/TickframeFoundation.mq5` is untouched (`INIT_FAILED`).

## Contract

1. **Non-authority and uncalibrated-baseline boundary**
   - `EA/Include/USTS/Intelligence/UstsRegimeEngine.mqh` (Engine 8) and `EA/Include/USTS/Strategies/UstsStrategyEngine.mqh` (Engine 7 + Section 11 hybrid order-type selection) consume verified `UstsS2FeatureReport`, `UstsS2MfReport`, and `UstsS2StrategyHealth` outputs using strictly checked integer arithmetic (zero floating-point).
   - Every report permanently enforces `entry_blocked = true`, `live_send_blocked = true`, and `uncalibrated_baseline = true`. Configuration parameters are explicit caller-supplied inputs, **not** calibrated production thresholds or historical backtest proof.

2. **Market-regime intelligence (`UstsRegimeEngine.mqh`)**
   - `UstsS2RegimeConfig` validates explicit positive integer boundaries: `1 <= range_efficiency_bps < trend_efficiency_bps <= 10000`, `1 <= quiet_range_per_bar < expansion_tr_per_bar <= USTS_S2_CHECKPOINT_LONG_MAX`.
   - Requires verified `mf.lower_known` (M1, M3, M5 known; H1 remains explicitly **optional**). Otherwise reports `USTS_S2_REGIME_WARMING (-1)` and `valid = false`.
   - Computes exact integer M5 efficiency in basis points (`0..10000`), average M5 bar range (`range_sum / samples`), average M5 true range (`true_range_sum / (samples - 1)`), M5 directional trend (`+1`/`-1`/`0`), micro 5s/10s directional agreement (`+1`/`-1`/`0`), and optional H1 bias.
   - Classification priority (deterministic, zero overlap):
     1. `USTS_S2_REGIME_EXPANSION (3)` if `avg_true_range_ticks >= expansion_tr_per_bar`,
     2. `USTS_S2_REGIME_QUIET (2)` if `avg_range_ticks <= quiet_range_per_bar`,
     3. `USTS_S2_REGIME_TREND (0)` if `efficiency_bps >= trend_efficiency_bps && trend_direction != 0`,
     4. `USTS_S2_REGIME_RANGE (1)` if `efficiency_bps <= range_efficiency_bps`,
     5. Otherwise `USTS_S2_REGIME_WARMING (-1)` (ambiguous transition zone — never forces a trade in an unclear regime).

3. **Multi-strategy structural baseline & hybrid order-type selection (`UstsStrategyEngine.mqh`)**
   - Evaluates four independent structural strategies aligned with `UstsS2StrategyHealth` (`0..3`):
     - `0`: Breakout Continuation (`TREND` or `EXPANSION`, M5+M3 alignment, M1 structural break in trend direction, 10s or combined micro agreement),
     - `1`: Trend Pullback (`TREND`, M5 trend with M1 pullback against/neutral while micro turns back into trend),
     - `2`: Range Reversion (`RANGE`, M5 containment, bid/ask on favourable side of M5 midpoint, micro reversal confirmation; not blocked by H1 directional conflict),
     - `3`: Momentum Expansion (`EXPANSION`, fast 1s+5s micro impulse alignment).
   - **Strategy-health enforcement:** Queries `UstsS2StrategyHealth::Inspect(s, instrument, regime)` for every strategy. Paused, unconfigured, or faulted strategies are skipped while healthy strategies remain eligible.
   - **Optional H1 context filter:** When `h1_known == true` and `h1_bias != 0`, directional trend/breakout/expansion setups opposing `h1_bias` are vetoed (`USTS_S2_STRAT_VETO_H1_CONFLICT`); when `h1_known == false`, H1 never blocks lower-timeframe evaluation.
   - **Conflict resolution:** If two eligible strategies simultaneously propose opposite directions (`+1` vs `-1`), the engine emits **no** candidate and sets `USTS_S2_STRAT_VETO_CONFLICT`.
   - **Selection & hybrid order type (Section 11):** Among agreeing eligible strategies, selects the highest integer reward-to-risk ratio via exact quotient/remainder cross-product (tie-break by lowest strategy index). Selects `MARKET`, `LIMIT`, or `STOP` based on strategy type, spread relative to ceiling, and momentum expansion.
   - **Hard structural & spread bounds:** Rejects invalid quotes (`bid <= 0 || ask < bid`), wide spread (`ask - bid > max_spread_ticks`), insufficient stop distance (`stop_distance_ticks < min_stop_ticks`), or non-positive expected gross move.

## Verified offline evidence

- Checker: `python3 EA/Tests/Stage2RecoveryOwner/check_strategy_regime.py` (registered in `EA/Tests/run_offline_checks.py`).
- Result: **47 checked; 0 failed**, **20/20 compiled/executed semantic mutations caught** (8 regime + 12 strategy), **5 stateless fresh-process repeats** under `-Werror` + UBSan.
- Boundary: Portable C++17 synthetic verification only — not MetaEditor compilation, not calibrated strategy profitability, and no order-sending path.
