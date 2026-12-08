# Tickframe · BTCUSD, ETHUSD and weekends

**Decision D-021:** Add Bitcoin/USD (`BTCUSD`) and Ether/USD (`ETHUSD`) to the EA target. That is **ten instruments: seven FX pairs, gold, and two crypto CFDs**. It is not permission to trade all ten at once or to connect an EA to the demo. The compiled eight-symbol mapper and the v0.8 replay stay unchanged.

## What the broker publishes

Exness lists both CFD contracts on Standard MT5. A CFD tracks the price without giving ownership of the coins. Weekend sessions are advertised, with interruptions for maintenance and availability subject to the account and broker entity. Neither exact symbol name nor weekend entry permission has been checked on the existing Standard MT5 demo. [1](https://get.exness.help/hc/en-us/articles/17854191888540-Cryptocurrencies) [2](https://www.exness.com/crypto/)

| Canonical instrument | Published Standard contract | Published order minimum | Exact demo name, size grid and sessions |
| --- | ---: | ---: | --- |
| BTCUSD | 1 BTC per lot | 0.01 lot | Unverified |
| ETHUSD | 1 ETH per lot | 0.1 lot | Unverified; the published note says a platform may display 0.01 but reject it |

Source: [1](https://get.exness.help/hc/en-us/articles/17854191888540-Cryptocurrencies). Neither a displayed minimum nor a published pip size proves the volume step, tick size, tick value, or what the server will accept. Do not guess an `m` suffix or substitute Cent symbols. The broker's [margin rollout notice](https://get.exness.help/hc/en-us/articles/30743728061724-Leverage-increases-for-selected-instruments) describes a switch to dynamic margin for both contracts; the actual account calculation and higher-margin conditions need to be checked, not hard-coded. Public spread averages exclude weekends, and Friday overnight swaps may apply. [2](https://www.exness.com/crypto/)

At $10 equity the existing ceilings are **$1 modeled loss per new position, $4 aggregate modeled risk, and $7 projected used margin**. As an illustration using the published sizes, 0.01 BTC of exposure loses $1 on a $100/BTC adverse move; 0.1 ETH loses $1 on a $10/ETH move, before any additional costs. Those are **not recommended stop distances** or measured demo results. If the smallest valid order with a proper stop and stressed costs fails any cap, the result is **no trade**. More sessions do not establish positive returns. [1](https://get.exness.help/hc/en-us/articles/17854191888540-Cryptocurrencies)

## Next build — simulated inputs first

1. **Ten-symbol exact mapping — host checks and reported HP compile passed.** [v0.2](OfflineSymbolMappingV2Checks.md) requires all ten exact, unique bindings in one synthetic fixture and currency scope. It passed BTC/ETH successes, missing and duplicate names, mismatched metadata, and refusal of `BTCUSDT` and `ETHBTC`. No eight-symbol fallback; v0.1 remains unchanged. The v0.2 source compiled on the HP with `0 errors, 0 warnings` as reported; neither artifact is authorized for execution.
2. **Weekend and restart scenarios — first [offline fixture](OfflineWeekendEligibilityChecks.md) passed.** Its 20 fictional Friday-to-Monday cases distinguish open, closed, close-only, quote-only and maintenance states using assigned session and clock evidence. Separate assertions veto unknown or unverified sessions. Only the user-selected symbol can pass the new-entry session gate. Fresh quotes alone do not establish tradability. The first fixture checks maintenance, stale quotes on reopening, absent calendar health, unverified midnight, and missing reconciliation or manual arming. Actual boundary handling and persisted recovery are still pending. Market reopening must not reset the daily drawdown or profit latch. A closed FX symbol without exposure need not prevent an otherwise-eligible crypto session; unresolved account exposure still vetoes entries.
3. **Minimum size and costs — initial cutoff cases passed.** Synthetic loss, aggregate risk and projected margin at the exact minimum were checked below, at and above the $10-equity limits. Next test partial-close minimums, correlated BTC/ETH exposure, and stressed spreads, slippage and funding where applicable. Separate weekend and weekday test results. No advertised figures are executable defaults.

The HP compile-only task is complete. The first session and minimum-size fixtures ran in Arena, not on the HP. Neither mapping nor compilation proves account/session feasibility, native runtime behavior, or Stage 1 completion. Leave both versions’ `.ex5` files unused, keep Algo Trading off, and do not open an order path, collect broker ticks, or push source for this change.
