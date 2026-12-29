# Source-schema coverage and adapter design — Run 52569037290 — 2026-12-29

## Scope and evidence

This report inspects the already-generated paired artifacts from workflow run [52569037290](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52569037290). It does not recollect data, fit thresholds, replay a policy, or treat reserve marks as executable PnL.

| Archive cohort | Decision rows | Wallet-context rows | Wallet join |
|---|---:|---:|---:|
| Session5 | 10,363 | 10,363 | 100% |
| Run13 | 41,966 | 41,966 | 100% |
| **Total** | **52,329** | **52,329** | **100%** |

The counts below are computed from non-null values in the archived `decision_examples.jsonl` and `wallet_intelligence.jsonl` files. They are field-availability counts, not proof that a field is independently predictive or economically meaningful.

## 1. Market / event source coverage

All 12 fields in the current paired decision `features` object are non-null on every row in both cohorts:

| Raw source field | Session5 | Run13 | Interpretation |
|---|---:|---:|---|
| `external_buy_sol` | 10,363 | 41,966 | Cumulative external buy flow field |
| `external_sell_sol` | 10,363 | 41,966 | Cumulative external sell flow field |
| `external_net_sol` | 10,363 | 41,966 | Cumulative external net flow field |
| `unique_external_buyers` | 10,363 | 41,966 | Unique external buyer count |
| `top_buyer_share` | 10,363 | 41,966 | Top buyer concentration |
| `recent_5_event_external_net_sol` | 10,363 | 41,966 | Net flow in recent five-event window |
| `recent_5_event_external_buy_count` | 10,363 | 41,966 | Buy count in recent five-event window |
| `recent_5_event_external_sell_count` | 10,363 | 41,966 | Sell count in recent five-event window |
| `recent_5_event_external_count` | 10,363 | 41,966 | External event count in recent window |
| `launch_creator_net_sell_sol` | 10,363 | 41,966 | Creator-attributed net sell flow |
| `reserve_spot_price_change` | 10,363 | 41,966 | Reserve-derived spot price change for the observed transition |
| `chain_events_seen` | 10,363 | 41,966 | Number of chain events seen by this decision |

The source also has an exact reserve-state table, `pumpfun-chain-state-v1`, keyed by mint, chain component and chain position. It supplies `post_virtual_sol_reserves`, `post_virtual_token_reserves`, slot, signature, instruction coordinates and fee bps. This is sufficient to build a provenance-bound reserve snapshot when joined on the exact decision chain component and position.

### Safe adapter mappings to implement

- `recent_5_buy_count` <- `recent_5_event_external_buy_count`.
- `recent_5_sell_count` <- `recent_5_event_external_sell_count`.
- `top_buyer_share` <- source field of the same name.
- `quote_reserve_raw` <- exact joined `post_virtual_sol_reserves`, retaining lamport units and source state ID.
- `token_reserve_raw` <- exact joined `post_virtual_token_reserves`, retaining raw token units and source state ID.
- `normalized_external_net_sol_flow` may be derived only after the source semantic and unit contract is frozen: cumulative `external_net_sol` divided by the exact post-state virtual SOL reserve converted from lamports to SOL. Record numerator, denominator, reserve state ID and formula version; do not silently relabel the result as an observed raw field.

### Not available from the decision row alone

- USD market cap: requires a verified token supply basis, reserve/price basis, and point-in-time SOL/USD conversion source.
- USD volume since launch / rolling 30-second USD volume: require complete, correctly attributed event amounts and point-in-time conversion; the decision feature row alone is not sufficient.
- Price change over exactly 30 seconds: `reserve_spot_price_change` is a transition-level measure, not a 30-second window. Do not substitute it.
- Curve progress: requires the correct Pump program/version constants and a verified curve-state interpretation. Do not guess from reserve values.
- Exact event-time launch age: decision examples carry slot/chain coordinates; the causal microstructure diagnostics use local confirmed-notification receipt time. Receipt time is not a substitute for canonical launch/event time.

## 2. Wallet-context source coverage

Wallet rows are present for all 52,329 decisions, with schema `pumpfun-wallet-asof-context-v1` and history basis `strictly_lower_slot_only`. The following non-null counts were observed:

| Wallet source field group | Session5 | Run13 |
|---|---:|---:|
| Identity / schema / status / slot / chain-position fields | 10,363 each | 41,966 each |
| External-wallet counts and prior-history wallet counts | 10,363 each | 41,966 each |
| `launch_creator_prior_launch_count` | 10,363 | 41,966 |
| `launch_creator_prior_launch_mints` | 10,363 | 41,966 |
| `launch_creator_prior_other_mint_trade_events` | 10,351 | 41,508 |
| `wallet_prior_history_coverage` and `wallet_prior_other_mint_history_coverage` | 10,214 each | 41,504 each |
| Prior-history means and multi-mint shares over indexed wallets | 10,214 each | 41,504 each |
| Prior-history means and behaviour shares over history wallets | 9,911 each | 40,694 each |

Important distinction: null history ratios/means are not zero and do not mean the wallet is new. Some rows have no eligible indexed wallet population or no prior history from which a ratio can be computed.

### Wallet fields that must not be invented

The current strict `wallet_snapshot_v1` contract asks for fields not present under those names in this source, including linked creator wallet count, graph cluster count, creator sell-pressure ratio, early-wallet concentration, known-sniper share, fresh-wallet share, repeat-wallet share, cross-mint history coverage and creator net sell SOL.

The source does contain useful, differently named raw evidence: creator prior-launch counts, indexed-wallet prior history, multi-other-mint participation, sell-heavy prior cross-mint activity, creator-role observations and top indexed wallet prior-other-mint volume share. These should be represented in a new versioned wallet contract with their exact semantics and denominators. They are not valid substitutes for graph links, sniper labels, fresh-wallet identity or creator inventory/sell pressure.

## 3. Causal microstructure coverage

The six causal features remain a separate joined source, matched by exact `decision_id`:

- `net_buy_depth`
- `buy_acceleration`
- `unique_buyer_rate`
- `effective_buyers`
- `price_impact`
- `sell_depth`

From the paired audit, complete six-feature vectors were available for 37,568 / 41,966 Run13 decisions and 9,061 / 10,363 Session5 decisions. The remainder must stay incomplete/unknown. The microstructure source uses strictly lower-slot baselines; its diagnostic receipt timestamp is not canonical event time.

## 4. Engineering conclusion and next implementation boundary

The current archives are not devoid of useful data. They contain full paired decision-to-wallet joins, 12 consistently populated market/flow source fields, exact reserve-state rows, and a substantial causal microstructure subset. The blocker is **contract mismatch and missing dimensions**, not an absence of all source context.

The repository already contains `analysis/integrated_archive_policy_adapter.py`, which performs provenance-carrying joins across decisions, wallet context, exact reserve states, trade events, launch records and causal microstructure. It maps recent-five counts, concentration, raw reserves, reserve-normalized flow and selected wallet-history fields while preserving unknowns and receipt-time limitations. Reuse and extend this adapter rather than creating a parallel implementation.

Next, extend that existing adapter with a versioned **wallet source contract** that preserves the actual as-of schema, denominators, history coverage, null reasons and strictly-lower-slot rule. Keep unsupported graph, sniper, fresh-wallet and creator-inventory features unknown. For market data, add only independently sourced USD, 30-second and canonical launch-time fields; do not promote receipt-time proxies.

Keep the current v1 validators strict. Do not rename the raw v1 source into the v1 typed contract. Once adapters are implemented, add fixture tests for exact chain joins, unit conversion, null propagation, duplicate/mismatched keys, and strict point-in-time boundaries. Only then build a deterministic replay input adapter. Any profitability claim still requires an untouched holdout and executable cost/quote evidence.

## Explicit non-claims

- No profitability or positive expectancy is established by this coverage audit.
- Reserve quote outcomes are not executable fills or net PnL.
- A wallet-history field being populated does not prove wallet skill, common ownership, bot/sniper identity or predictive value.
- No live trading, signing or real-money execution is authorized.
