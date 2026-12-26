# Cumulative session-loss budget experiment — 2026-12-26

## Question

Does a cumulative session loss budget prevent repeated entries from reusing a full concurrent risk allowance after earlier positions close at a loss?

Two sizing modes were compared on the same entry candidates and exit policy:
- `risk_budget`: reserves stress risk for concurrently open positions; when a position exits, its slot is reusable at the same risk size, regardless of losses already realized.
- `session_risk_budget`: subtracts realized losses and active open-position stress reserves from one cumulative session budget. Realized profits do not replenish the budget. New stakes shrink as available risk falls; if the remaining stake cannot be quoted, the candidate is abstained.

Both modes use event-specific fees, 100 bps adverse slippage per side, 100% stake-loss stress, three maximum concurrent positions and a $1,000 illustrative account. Session-4 figures use the recovered session-4 artifact through the seventh targeted backfill (8 resolved, 3 unresolved in the input cohort); session 5 uses its archived original data.

## Results at 100% stress loss

### Session 5

| Budget | Mode | Resolved | Unresolved | Abstained | Mean resolved net | Realized loss + open reserve | Budget used |
|---:|---|---:|---:|---:|---:|---:|---:|
| $1.00 (0.1%) | Concurrent | 43 | 3 | 8 | -8.29% | $2.831 | 2.83× |
| $1.00 (0.1%) | Cumulative | 53 | 1 | 0 | -11.32% | $0.924 | 0.92× |
| $2.50 (0.25%) | Concurrent | 44 | 3 | 7 | -7.23% | $6.739 | 2.70× |
| $2.50 (0.25%) | Cumulative | 50 | 2 | 2 | -7.61% | $2.313 | 0.93× |
| $5.00 (0.5%) | Concurrent | 44 | 3 | 7 | -6.64% | $13.327 | 2.67× |
| $5.00 (0.5%) | Cumulative | 48 | 2 | 4 | -7.62% | $4.616 | 0.92× |

### Recovered session 4

| Budget | Mode | Resolved | Unresolved | Abstained | Mean resolved net | Realized loss + open reserve | Budget used |
|---:|---|---:|---:|---:|---:|---:|---:|
| $1.00 (0.1%) | Concurrent | 8 | 3 | 62 | -15.71% | $1.452 | 1.45× |
| $1.00 (0.1%) | Cumulative | 9 | 3 | 61 | -15.46% | $0.729 | 0.73× |
| $2.50 (0.25%) | Concurrent | 8 | 3 | 62 | -14.27% | $3.576 | 1.43× |
| $2.50 (0.25%) | Cumulative | 8 | 3 | 62 | -14.34% | $1.790 | 0.72× |
| $5.00 (0.5%) | Concurrent | 8 | 3 | 62 | -7.35% | $7.118 | 1.42× |
| $5.00 (0.5%) | Cumulative | 8 | 3 | 62 | -14.20% | $3.577 | 0.72× |

## Interpretation

1. **The concurrent-only budget does not cap cumulative session losses.** Every tested concurrent configuration exceeded its nominal risk budget once realized losses were added to the remaining open stress reserve.
2. **The cumulative mode stayed within budget in all six session/budget comparisons.** Realized losses plus terminal open-position reserves were 0.72–0.93× the stated budget.
3. **This is risk control, not an entry edge.** The mean resolved returns remain negative in both modes. The cumulative mode changes stake sizes and entry counts; it does not make the underlying opportunities profitable.
4. **Profits do not replenish the budget.** This is deliberately conservative. Only a future, separately tested rule should decide whether realized profits can replenish any session risk.
5. **The 100% stake-loss stress assumption was not breached by any resolved position in these scenarios.** That does not guarantee future losses cannot exceed stake because reserve jumps, fees and execution uncertainty remain.
6. **Very small positions need a viability floor.** In session 5's 0.1% cumulative mode, the smallest stake was about $0.0237. At $58/SOL, the modeled round-trip fixed network fee alone is about $0.00058, roughly 2.45% of that stake. A dynamic minimum-stake rule based on fixed-cost share should be tested before using the mode.

## Decision

- Keep `session_risk_budget` as the preferred risk-control research candidate over concurrent-only `risk_budget`.
- Do not promote a trading strategy: both modes still have negative resolved expectancy.
- Add a dynamic minimum viable stake based on round-trip fixed network-cost share, then rerun 0.5%, 1% and 2% cost-share thresholds.
- Add a separate cumulative daily/session drawdown breaker if sessions can continue across collection windows.
- Preserve unresolved positions and full stress reserves; do not count them as closed.

## Reproduction

- Audit code: `analysis/risk_budget_sizing_audit.py`.
- Sizing implementation: `analysis/dynamic-exit-replay.py`.
- Audit workflow: [run 51979150300](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979150300), artifact 17924535915.
- Recovered session-4 risk comparison: [run 51977929034](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51977929034).
- Archived session-4/5 risk grids: [session 4 run 51977928999](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51977928999), [session 5 run 51977929012](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51977929012).

No live trading is enabled. Session 6 remains untouched for independent confirmation.
