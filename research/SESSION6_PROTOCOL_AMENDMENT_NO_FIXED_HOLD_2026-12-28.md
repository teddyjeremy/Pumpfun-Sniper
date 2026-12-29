# Session 6 protocol amendment — remove fixed holding-time exit

Date: 2026-12-28
Supersedes: the exit-deadline clauses in `SESSION6_FEATURE_FAMILY_CONFIRMATION_PROTOCOL_2026-12-27.md`
Status: proposed pre-access amendment; Session 6 remains sealed and has not been opened.

## Reason

The original v1.0 protocol includes a hard 60,000ms maximum hold and a time-based exit. The user has explicitly ruled out fixed holding-time exits, including 60 seconds. No Session 6 data has been accessed to make this amendment.

## Changes to v1.0

Keep the frozen candidate universe, feature families, prior-only normalization, entry definition, fee assumptions and statistical tests unchanged unless a separate documented amendment is approved.

Replace the exit section as follows:

1. Remove `--max-hold-ms 60000` and all 60-second time-exit logic.
2. Do not exit solely because a fixed number of milliseconds or slots has elapsed.
3. Evaluate the existing +8% net TP and -5% net SL thresholds only when a new valid executable final-transaction state is observed. These are outcome-label triggers for this feature-family comparison, not an approved live exit strategy.
4. If neither trigger occurs, continue observing valid executable states for as long as the archived session provides a continuous, eligible successor chain. No timer is introduced.
5. If the observable chain ends without a trigger, classify the position as unresolved/censored. Do not realize the last mark, infer a fill, or convert the unresolved position into a win or loss.
6. Keep disconnected reserve components excluded. Never bridge a gap by receipt timestamp or carry a stale mark forward.
7. Record entry-to-trigger elapsed time and entry-to-fill elapsed time only when the source timestamps support those measurements. They are realized observations, not targets or deadlines.
8. Record trigger-to-fill delay and net return at the next eligible executable successor. If no successor exists, the result remains unresolved.

## Interpretation safeguards

- The +8%/-5% thresholds remain a deliberately simple fixed-price benchmark for comparing feature-family associations. They are not the desired final dynamic exit policy.
- This amendment only removes the prohibited fixed holding-time exit. It does not validate the thresholds or make the Session 6 feature-family study a strategy profitability test.
- Resolved-only statistics remain selected; every candidate, abstention, entered-unresolved and resolved position must be reported.
- If unresolved coverage makes the result inconclusive, report it as inconclusive. Do not add a time exit to improve coverage.
- The eventual trading policy requires a separate frozen dynamic exit specification comparing executable exit-now value against conservative continuation value at every valid event, with thesis invalidation and emergency risk controls.

## Holdout protection

Do not access, download, inspect, replay or summarize Session 6 until:
- this amendment is reviewed and frozen;
- the corrected S1–S5 development replay and all prerequisite tests are complete;
- all entry, fee, slippage, chain-continuity and unresolved-outcome rules are frozen;
- the exact workflow and artifact inputs are confirmed not to trigger new collection or alter the holdout.

No new collection, RPC backfill, wallet signing or live trading is authorized.
