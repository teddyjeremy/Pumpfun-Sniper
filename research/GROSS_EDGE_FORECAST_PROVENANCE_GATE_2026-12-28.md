# Gross-edge forecast provenance gate — 2026-12-28

## Finding

The canonical entry adapter previously accepted a bare numeric `entry_utility_lcb` and described it as a separately versioned upstream estimate, but it did not validate any version, calibration state, timestamp, unit, or lineage. It also accepted any non-empty regime string. This allowed a malformed or exploratory number to satisfy the entry contract if the other fields were populated.

## Change

The adapter now requires a `pumpfun-gross-edge-forecast-v1` envelope when using explicit utility inputs. The envelope must include:
- non-empty method ID and version;
- validation ID and validation protocol;
- `calibration_status = validated`;
- `unit = stake_bps`;
- positive integer holdout-mint support;
- an as-of timestamp no later than the current snapshot;
- a finite forecast value exactly matching `utility_inputs.expected_gross_edge_bps`.

A bare `entry_utility_lcb` scalar is rejected. The canonical entry contract now accepts only the six regime labels emitted by the current regime expert module; unknown labels abstain.

## Interpretation and limits

This is a provenance/schema gate, not a gross-edge model and not proof that a forecast is truly calibrated. A producer must still substantiate its validation ID, holdout protocol, calibration and chronology. Synthetic fixture metadata in unit tests checks the contract only; it is not a real validated forecast.

No calibrated gross-edge predictor is currently established in the historical strategy pipeline. Existing Run13 and Session5 replays do not contain the required validated forecast envelope, and no historical candidate should be promoted to an entry on the strength of the exploratory continuation model or legacy regime ledger. The correct current outcome remains abstention until a separately researched and chronologically validated forecast exists.

## Validation scope

Tests cover missing provenance, exploratory calibration status, future timestamps, value mismatch, raw scalar rejection, unknown regime labels, and the valid schema path. Passing these tests establishes fail-closed contract behavior only. It does not establish profitability, execution quality, security, sellability, or portfolio-level feasibility.

No new RPC collection, archive backfill, live signing, trading, or deployment is performed by this change. Session 6 remains sealed.
