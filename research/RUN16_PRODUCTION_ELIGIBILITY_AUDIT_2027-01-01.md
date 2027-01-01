# Run16 fail-closed production eligibility audit — 2027-01-01

## Decision

**Zero of 802 unique mints in the immutable Run16 archive can be certified as production-eligible.** This is an evidence-availability result, not a claim that all 802 tokens were unsafe or unprofitable. The audit requires every mandatory gate to be PASS; UNKNOWN fails closed.

## Reproducibility

- Source archive: Run16 artifact `18197965634`, collection date 2026-12-29.
- Source workflow: `52637027253`.
- Audit workflow: [53146661903](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53146661903).
- Audit code commit: `d5185f21b00c762017744aa8ece346e3e2a82d31`.
- Workflow commit: `b3ca5cfa135dcd30016c7bf68d6173805636541b`.
- Audit artifact: `18404034623`.
- Artifact digest: `sha256:234bb256dae559df506c4283da6c099f545222667eefebe0f7bd2e5e5962b3d1`.
- Output: `results/run16-production-eligibility-audit.json`.
- Dataset reconstruction summary: `paired-run16/summary.json`.

The audit workflow completed successfully. It rebuilt the paired dataset from the immutable raw archive and generated a per-mint evidence ledger.

## Dataset coverage

| Item | Count |
|---|---:|
| Successful raw rows seen | 143,679 |
| Eligible SOL-quote rows before deduplication | 95,880 |
| Decision examples | 95,880 |
| Resolved decision examples | 94,989 |
| Unresolved decision examples | 891 |
| Unique mints in eligibility ledger | 802 |
| Exact reserve edges | 94,989 |
| Linear reserve components | 891 |
| Ambiguous components | 0 |
| Isolated components | 44 |
| Duplicate conflicts | 0 |
| Full production-eligible mints | **0** |

Non-SOL quote rows (47,797) and two invalid/nonpositive-reserve rows were excluded from the reserve-chain research dataset. These are dataset integrity exclusions, not production eligibility passes.

## Gate ledger

Counts below are per unique mint (802 total).

| Required gate | PASS | FAIL | UNKNOWN |
|---|---:|---:|---:|
| Verified normal Pump.fun SOL curve route | 0 | 0 | 802 |
| Token age <=300 seconds at actual decision | 0 | 0 | 802 |
| Timestamped $5k–$10k USD market cap | 0 | 0 | 802 |
| Defined rolling volume | 0 | 0 | 802 |
| Point-in-time mint/freeze security | 0 | 0 | 802 |
| Validated creator/early-wallet distribution veto | 0 | 0 | 802 |
| Continuous unambiguous observed reserve chain | 802 | 0 | 0 |
| Valid fee schedule | 802 | 0 | 0 |
| Fresh exact-size two-sided route quotes | 0 | 0 | 802 |
| Size-dependent impact and net reward/risk | 0 | 0 | 802 |

The two PASS columns are narrow: they establish continuity within the observed reconstructed linear reserve components and valid recorded fee values. They do not prove complete chain-history coverage, actual route identity, executable quotes or fills. A launch creator field is present in the paired data, but it is not a validated creator/insider distribution ledger.

## Gate A diagnostic is not a production shortlist

The audit found 321 unique mints with at least one observed decision snapshot whose computed pressure ratio fell in the interval `0.02 < ratio <= 0.04`. This is a broad per-mint diagnostic over all observed decision snapshots. It is **not** the frozen 127-candidate event set used by the earlier Run16 latency experiments, and the two counts must not be compared as if they were the same unit or selection procedure. The audit does not use this diagnostic to admit any mint to production replay.

The pressure ratio remains external net SOL flow divided by contemporaneous post-event virtual SOL reserves. It is not USD volume, market cap, liquidity or an executable quote.

## Evidence missing from Run16

The archive does not provide sufficient point-in-time evidence to establish:
- exact Pump.fun program/curve route identity and migration state at the decision;
- actual decision-time launch age (the available launch timestamp is notification receipt time);
- token supply and contemporaneous SOL/USD needed for timestamped USD market cap;
- rolling volume in an explicit window and units;
- point-in-time mint and freeze authority snapshots;
- validated creator/early-holder/insider distribution and linked-wallet attribution;
- fresh official-route exact-size buy and sell quotes;
- calibrated size-dependent impact, transaction latency, no-fill/failure probability and executable net reward/risk.

These remain UNKNOWN. They must not be inferred from a reserve proxy, notification time, creator field, or constant-product approximation.

## Consequence for strategy research

The earlier Run16 baseline/adaptive, exit-slippage and exit-latency results remain conditional reserve-chain research experiments. They are not results on the intended production-eligible universe. They do not establish the required 3:1 win/loss ratio, and no production strategy is approved by this audit.

Do not retune the pressure threshold on this consumed Run16 archive. The next production-relevant experiment requires a separately instrumented cohort with a point-in-time eligibility ledger created before strategy selection. Every hard gate must be recorded as PASS/FAIL/UNKNOWN at the actual decision time; only all-PASS candidates may enter the production-relevant strategy replay. Report per-gate attrition, full-pass candidate count, and outcomes for rejected candidates separately as diagnostics.

## Next data-collection requirements

Capture, timestamp and retain for every candidate:
1. launch slot/time and actual decision timestamp, with age computed at the decision;
2. program ID, curve account, route and migration state;
3. token supply and contemporaneous SOL/USD for market cap;
4. explicit rolling SOL/USD volume windows;
5. mint/freeze authority and other security snapshots;
6. creator and early-holder distribution, with evidence for linked-wallet attribution;
7. official-route exact-size buy and sell quotes with quote timestamps;
8. quote impact, protocol/creator fees, network/priority fees, transaction simulation, latency and no-fill/failure outcomes;
9. transaction signature, instruction and inner-instruction indices to preserve causal ordering.

Until those fields exist, Run16 cannot support a claim that the full live eligibility filter has been tested.
