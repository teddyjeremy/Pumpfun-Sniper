# Dynamic regime experts v0.3 — 2026-12-23

## Purpose

v0.2 established causal session normalization, a probabilistic regime gate,
mixture utility and shrinkage. v0.3 adds interpretable regime experts and a
strict outcome ledger. This is infrastructure for testing dynamic policies,
not a profitable strategy or live-trading recommendation.

## Regime experts

The six initial hypotheses are coordinated accumulation, organic expansion,
whale impulse, second wave, exhaustion and distribution. Their transparent
linear scores use causal robust z-features. Scores are logits, not calibrated
probabilities or hand-picked entry thresholds. Softmax converts them to a
relative regime mixture. Missing features contribute zero and reduce coverage;
low coverage forces an unknown state.

The coefficient signs encode hypotheses only. They must be evaluated and
eventually fitted using chronological training sessions, with coefficients
frozen before each holdout. Do not interpret the largest logit as evidence of
a profitable trade.

## Outcome learning

Each expert has a Beta-binomial TP/SL ledger. TP and SL update resolved evidence.
Time exits and unresolved paths are counted separately and do not change the
TP/SL posterior. Before the minimum resolved sample is reached, the expert is
uncalibrated: its estimated mean is capped at zero and uncertainty is inflated.
This deliberately favors abstention over a fabricated edge.

The mixture policy computes probability-weighted utility and subtracts an
uncertainty penalty. A paper candidate is emitted only when the regime is known
and the lower-confidence utility exceeds the configured hurdle. The hurdle,
TP/SL payoffs and costs must be derived from the replay protocol and sensitivity
runs, not chosen to maximize the same holdout.

## Critical validation sequence

1. Build causal feature snapshots only from events available at each timestamp.
2. Normalize using past-only rolling median/MAD plus prior-session shrinkage.
3. Generate regime probabilities and feature coverage at each snapshot.
4. Use outcome ledger estimates trained only on earlier completed sessions.
5. Evaluate next session chronologically; preserve all unresolved and time exits.
6. Compare fixed baseline, session-only, regime-only and hierarchical models.
7. Report expectancy after fees/slippage, median, tail loss, coverage, unresolved
   fraction, per-session results, calibration and regime transition rates.
8. Keep exact reserve-chain execution eligibility as a separate gate. A market
   regime probability cannot repair an unquoteable or disconnected price path.

## Known limitations

- Coefficients are transparent priors, not learned from the available samples.
- TP/SL probabilities are not yet calibrated; the ledger needs a chronological
  training/evaluation harness and enough independent resolved outcomes.
- The current labels are only TP/SL; future work should model competing risks
  (TP, SL, time exit, creator dump, migration/sellability failure) and gap risk.
- No exact SDK quote, live execution, signing or wallet interaction is implemented.
- All work remains research and paper simulation only.
