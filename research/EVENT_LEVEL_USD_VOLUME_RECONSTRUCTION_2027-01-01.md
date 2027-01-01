# Event-level USD volume reconstruction — 2027-01-01

## What was implemented

\`analysis/build_event_usd_volume.py\` joins ordered Pump.fun TradeEvent rows to Pyth SOL/USD observations. For each successful native-SOL TradeEvent, it uses the latest Pyth publication whose timestamp is no later than the chain event timestamp and whose age is at most two seconds. USD gross volume is:

\`event USD volume = TradeEvent sol_amount_lamports / 1,000,000,000 × prior Pyth SOL/USD price\`

It then calculates a trailing 30-second observed gross-volume window, counting both buys and sells. Every output retains the exact event identity, slot/instruction order, oracle publication timestamp, oracle age, and source tape.

## Fail-closed behavior

- Future Pyth observations are never used.
- Oracle observations older than two seconds are rejected.
- Non-SOL quote events are excluded.
- Failed transactions and invalid/nonpositive amounts are excluded.
- Missing oracle coverage makes the window unknown.
- Ambiguous same-slot transactions make the window fail.
- A window is only labelled complete when a separate coverage proof spans its full interval and every included event has a fresh oracle conversion.
- This adapter never creates production market-cap evidence. Circulating supply and point-in-time market cap remain absent.

## Output files

- \`event_usd_volume.jsonl\`: event-level diagnostic USD conversions.
- \`market_usd_volume_windows.jsonl\`: trailing 30-second diagnostic windows.
- \`event_usd_volume_audit.json\`: counts, rejection reasons, and limitations.

The outputs are not fed into \`market_usd_source.jsonl\` or the production gate. A later adapter must supply independent gap-free coverage and valid circulating-supply market-cap evidence before the existing market USD validator can accept a record.

## Validation

Tests cover conversion, future/stale oracle rejection, non-SOL exclusion, missing oracle coverage, ambiguous same-slot order, coverage proof requirements, and gross buy+sell volume.

## Additional integrity checks and CI results

The implementation was hardened after the first test run:

- A missing `quote_mint` is no longer assumed to mean native SOL; it is rejected.
- Conflicting Pyth prices at the same publication timestamp are rejected rather than selecting one.
- Rows are ordered by chain slot/transaction/instruction position, not timestamp. A chain-order timestamp regression fails the affected windows instead of silently re-sorting the events by wall-clock time.
- The coverage proof must span the entire trailing 30-second interval, not merely end at the final event.

Validation:
- [Replay evidence validation — run 53181847690](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53181847690): successful; syntax and evidence contract tests passed.
- [Collector validation — run 53181847743](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53181847743): successful; source syntax and reconstruction tests passed.
- An earlier run failed because the test coverage proof covered only the final 10 seconds rather than the full 30-second window. The fixture was corrected to span the full interval. The first run also used oracle timestamps from 2027 against epoch-second test events; those fixtures were corrected. The final runs above include the corrected fixtures and additional fail-closed tests.

The collection workflow runs this adapter after building the ordered live/recovered tape and uploads the resulting files under `data/`. This is code/fixture validation only. No fresh live collection or Pyth-configured provider run was performed in this batch.

## Final validation after edge-case additions

The final validation runs include the additional tests for unknown quote-mint rejection, conflicting Pyth observations at the same publication time, and timestamp regression in chain order:

- [Replay evidence validation — run 53182045787](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53182045787): successful.
- [Collector validation — run 53182045804](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53182045804): successful.

The earlier intermediate run failed on a literal newline inserted while adding tests; the test module was corrected and both final runs passed. No live provider collection was performed.
