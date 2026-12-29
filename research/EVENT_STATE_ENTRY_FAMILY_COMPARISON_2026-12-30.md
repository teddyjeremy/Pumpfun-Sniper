# Event-state entry-family comparison — 2026-12-30

**Status:** exploratory descriptive replay; no entry or exit rule promoted  
**Inputs:** existing paired Session 5 and Run 13 archives; no new collection or RPC calls  
**Purpose:** compare three observable market/flow states on the same reserve-chain outcome basis, without fitting thresholds.

## Question

Do the existing paired archives show a more promising immediate or short continuation profile for (a) positive-flow buy-dominant states, (b) positive-flow states containing external sells, or (c) positive-flow states after a negative reserve-spot move?

This is a diagnostic comparison of observable states. It is not a comparison of fully implemented executable entry families, and it does not establish that any family has positive expected executable PnL.

## Frozen descriptive definitions used for this probe

A decision state is eligible only when its recent-five external event window contains exactly five events and the required fields are numeric.

- **Buy-dominant positive flow (impulse proxy):** recent-five external net SOL flow > 0 and recent-five external buy count > sell count.
- **Sell-present positive flow (absorption proxy):** recent-five external net SOL flow > 0 and recent-five external sell count >= 1.
- **Negative-spot / positive-flow (pullback proxy):** recent-five external net SOL flow > 0 and reserve spot price change since the start of the exact reserve component < 0.

Important naming restriction: the second definition does not prove that sells were absorbed, and the third does not prove a pullback was reclaimed. These are measurable proxies only. The source archive does not provide the full temporal price/volume context needed to prove either mechanism.

For each family, the earliest qualifying state per mint was selected. A mint can appear in more than one family; family cohorts are not mutually exclusive. No threshold was tuned to outcomes.

## Outcome construction

For each selected entry state, the archive's fee-adjusted entry token quote is marked against the exact reserve state at +1, +2, +3, +5 and +10 later reserve-chain positions in the same linear component. The future state's recorded combined protocol + creator fee is applied to the constant-product sell quote. Returns are reported in basis points relative to the archived stake.

These are **fee-adjusted reserve-quote marks**, not executable fills or realized PnL. They exclude network and priority fees, transaction failure, latency, adverse selection, additional slippage, sellability uncertainty and portfolio occupancy. A +k horizon means k later observed reserve-chain states, not seconds or a prescribed exit.

Terminal/missing later states remain unresolved at that horizon. No unresolved state is treated as a loss.

## Results

### Session 5 — earlier sample

| Family | Selected mints | +1 n / mean / median / positive | +3 n / mean / median / positive | +5 n / mean / median / positive | +10 n / mean / median / positive |
|---|---:|---|---|---|---|
| Buy-dominant positive flow | 72 | 69 / -162 / -250 / 23.2% | 64 / +105 / -139 / 40.6% | 61 / +230 / -94 / 44.3% | 55 / +128 / -190 / 41.8% |
| Sell-present positive flow | 71 | 68 / -326 / -258 / 10.3% | 63 / -340 / -276 / 28.6% | 59 / -683 / -293 / 27.1% | 51 / -708 / -626 / 33.3% |
| Negative-spot / positive-flow | 6 | 6 / -312 / -238 / 0.0% | 6 / -211 / -142 / 33.3% | 6 / -77 / -75 / 50.0% | 6 / -44 / +174 / 66.7% |

### Run 13 — later descriptive replication

| Family | Selected mints | +1 n / mean / median / positive | +3 n / mean / median / positive | +5 n / mean / median / positive | +10 n / mean / median / positive |
|---|---:|---|---|---|---|
| Buy-dominant positive flow | 209 | 203 / -220 / -250 / 13.8% | 190 / +13 / -219 / 33.2% | 181 / +230 / -179 / 42.0% | 167 / +283 / -178 / 38.9% |
| Sell-present positive flow | 212 | 204 / -324 / -262 / 8.3% | 192 / -358 / -291 / 21.4% | 182 / -397 / -292 / 26.9% | 163 / -489 / -466 / 27.0% |
| Negative-spot / positive-flow | 20 | 20 / -119 / -241 / 20.0% | 20 / -26 / -224 / 25.0% | 20 / +106 / -162 / 30.0% | 20 / +271 / -124 / 35.0% |

All values are bps; means/medians rounded to nearest bps. The +1/+3/+5/+10 counts are resolved quote marks at that exact horizon, not numbers of profitable trades.

## Interpretation

1. **Buy-dominant positive flow is the least adverse of these three proxies at later observed states**, with positive mean at +5 and +10 in both sessions. However, the median remains negative in both sessions at both horizons, and the positive rate remains below 45%. The positive means are therefore not evidence of a broadly profitable entry family; right-tail outcomes materially influence the mean.
2. **Sell-present positive flow is consistently weaker** than buy-dominant positive flow in both sessions. A positive net-flow total that includes sells is not, by itself, evidence of successful absorption.
3. **Negative-spot / positive-flow is too small to assess** (6 earlier-sample mints and 20 later-sample mints). Its medians remain negative at every reported horizon in Run 13. The observed positive mean at +10 is not sufficient to establish a reclaim edge.
4. All three cohorts have negative median reserve-quote returns at +1. Immediate successor marks are generally adverse even after protocol/creator fees.
5. Family overlap means these are not independent competing strategies. No causal claim can be made that one feature caused the later path.
6. Run 13 is a later descriptive replication, not an untouched holdout: the archive has already been inspected in prior research. Session 5 and Run 13 do not establish generalization to unseen launches or future market regimes.

## Decision

- **Do not promote any family or threshold.**
- Do not call the sell-present cohort “absorption” or the negative-spot cohort “reclaim” without a stronger event-sequence definition and price-response evidence.
- Keep buy-dominant positive flow as a research candidate only. The median and downside remain adverse; the mean alone is not a sufficient selection criterion.
- The next valid test must compare full entry-to-exit paths with point-in-time wallet context and realistic, source-backed execution costs, while reporting all candidate, abstention, unresolved and resolved counts. It must also separate the overlapping cohorts or use a predeclared matched design.
- Do not use this reserve-mark probe to populate the integrated strategy's provider registries. It does not satisfy the executable quote, sellability, security, portfolio or net-utility evidence gates.

## Reproduction notes

The probe used the existing `decision_examples.jsonl` and `chain_states.jsonl` files from the paired Session 5 and Run 13 archives. It joined exact `as_of_chain_component_id` and `as_of_chain_position`, selected the first qualifying state per mint/family, and evaluated only later positions in the same component. The recorded entry token quote and stake were reused; each future state's recorded fee schedule was applied to the reserve sell quote. No local receipt-time sorting, future features, new RPC requests, or Session 6 data were used.

The numeric results are descriptive outputs from the archived files. The analysis does not modify the canonical integrated policy, approve a provider, authorize entries, or enable live execution.
