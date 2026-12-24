# Dynamic walk-forward evaluator v0.5 — 2026-12-24

Status: implementation and unit tests; no profitability result claimed. Research / paper replay only.

## What is now implemented

- analysis/dynamic_first10_features.py can join the compact trade tape to launches.jsonl, sort launches by the collector's notification_received_at, and calculate wallet recurrence from earlier eligible launches only.
- It never uses the compact trade-event file's insertion order as launch chronology.
- Buyer identities are exported as deterministic SHA-256 fingerprints. The walk-forward evaluator recomputes wallet recurrence against the global history of all earlier launches, including earlier sessions. Current-launch wallets are added only after its predictions are frozen.
- analysis/dynamic_walkforward.py processes an explicit ordered session manifest. Within each session it sorts launches by notification_received_at.
- For a launch, all snapshots are normalized against prior launches only. The current launch does not update its own normalizer. The frozen median/MAD baseline is calculated once per launch, then reused across its snapshots.
- After the launch's predictions are frozen, its terminal feature vector updates the causal session normalizer.
- Outcome labels are joined only after predictions for that launch have been emitted. TP and SL update the Beta-binomial expert ledger; time and unresolved outcomes remain separate.
- The evaluator can read either normalized JSONL outcomes (mint, outcome) or the strict-chain replay JSON output (trades array with status and exit).
- The frozen replay workflow now exports dynamic_features.jsonl alongside the strict reserve-chain replay outputs.

## Commands

For each collected session, after reserve reconstruction:

~~~bash
python analysis/dynamic_first10_features.py \
  --trade-events SESSION/trade_events.jsonl \
  --reserve-chains SESSION/reserve-transition/reserve_chains.jsonl \
  --launches SESSION/launches.jsonl \
  --output SESSION/dynamic_features.jsonl
~~~

Create a manifest whose array order is the chronological order of sessions. Paths may be absolute or relative to the working directory:

~~~json
[
  {
    "session_id": "session_older",
    "launches": "older/launches.jsonl",
    "features": "older/dynamic_features.jsonl",
    "outcomes": "older/strict-chain-replay/slippage-100bps.json"
  },
  {
    "session_id": "session_newer",
    "launches": "newer/launches.jsonl",
    "features": "newer/dynamic_features.jsonl",
    "outcomes": "newer/strict-chain-replay/slippage-100bps.json"
  }
]
~~~

Then run:

~~~bash
python analysis/dynamic_walkforward.py \
  --manifest sessions.json \
  --output dynamic-walkforward.json
~~~

Run one consistent slippage assumption across all sessions. Do not mix 50bp outcomes from one session with 300bp outcomes from another. The strict replay currently has TP, SL, and unresolved outcomes; it does not manufacture time exits.

## Evaluation protocol

1. Keep sessions in chronological order in the manifest.
2. Use only eligible, non-Mayhem launches with collector timestamps.
3. Generate causal first-10-second snapshots independently for each session.
4. The model predicts each launch before adding that launch's terminal features or outcome to its online state.
5. Assign the outcome to the 2,000ms regime snapshot (or first snapshot at/after 1,500ms if 2,000ms is absent). This is a fixed attribution convention, not a claim that every entry occurs at 2 seconds.
6. Report all launches, feature coverage, abstentions, paper-candidate count, TP, SL, time and unresolved separately.
7. Do not call unresolved a loss or a win. Do not drop unresolved launches from the opportunity/coverage denominator.
8. Compare fixed, session-adaptive, coin-regime and hierarchical models only on the same launch cohort and same strict replay labels.

## Critical limitations

- notification_received_at is local confirmed-notification receipt time, not exact chain execution time.
- Feature expert weights are still interpretable structural hypotheses, not coefficients learned from a large labelled sample.
- Wallet fingerprints are stable pseudonymous identifiers, not anonymization; they remain linkable across sessions by design.
- Neutral feature priors are median 0 / scale 1. Local median/MAD estimates do not activate until the configured minimum number of earlier launches is reached, and shrinkage is applied.
- The strict replay labels are based on a constant-product approximation and exact reserve-chain continuity; they are not live SDK fills.
- Current strict holdout has zero later-slot continuous exits for the seven frozen candidate entries. Those entries remain unresolved. This evaluator must preserve that fact and abstain rather than invent P&L.
- Historical sessions without trade_events.jsonl cannot be passed through this feature pipeline without a separately validated conversion. Do not substitute disconnected reconstructed_tape marks.
- A single-session feature artifact is not a walk-forward test. At least two chronological sessions with usable labels are needed to exercise transfer; more are needed for credible evidence.
- The expert ledger requires 20 resolved TP/SL observations per regime before it will allow a positive calibrated edge. Sparse evidence is intentionally conservative.

## Verification

- Validation workflow run 51616175215 passed on commit 614d33bceb8d7554329f60c705e5df64c70d1703: 30 unit tests passed.
- Subsequent changes add direct strict-replay outcome loading, replay-workflow feature export, cross-session wallet fingerprints, and cached per-launch normalization. The current-head validation run must pass before treating the full implementation as verified.

No new Helius collection is required for this stage.
