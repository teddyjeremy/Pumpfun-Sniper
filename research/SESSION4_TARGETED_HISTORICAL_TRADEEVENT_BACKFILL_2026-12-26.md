# Session 4 targeted historical TradeEvent backfill — 2026-12-26

## Why the backfill was run

The strict reserve-chain replay had unresolved session-4 entries even though later raw TradeEvent rows existed for their mints. Helius Parsed Events Scan was used to retrieve finalized historical Pump.fun transactions by mint and slot range. Only decoded Pump.fun `TradeEvent` instructions were appended; the original raw tape was preserved.

The Helius Scan API supports mint-address history scans, slot bounds, parsed transactions, pagination, and scan-credit reporting. Its documentation states that each scan request costs 10 credits plus one credit per history page scanned, with up to 10,000 transactions per request. The implementation now reserves the documented maximum 20 credits before issuing a request and stores resume cursors.

## Pilot 1 — broad-gap target (technical proof, not a portfolio position)

The first pilot selected the mint with the largest later raw-event count:
- Mint: `5suWwwJpE1B5TxXj1UyvituMpFrLrB16XQsH8Hespump`
- Entry slot: 485720854
- Parsed Events Scan returned 900 TradeEvent rows across 9 pages.
- 728 new unique TradeEvent rows were appended; 172 exact duplicates were identified.
- The recovered reserve component contained 900 events and was linear (one root, one sink, no branch/cycle).
- Its replayed adaptive-trailing-v2 position resolved at +53.70% net after a +80.38% peak.

**Important:** this mint was not one of the three positions actually admitted by the portfolio cap. Its positive single-trade result is only a technical recovery demonstration, not a portfolio result or evidence of strategy edge.

**Credit-limit bug:** this first script version spent 129 credits despite a configured 120-credit cap because it checked the budget only before each request and did not reserve the maximum possible cost of the next request. This was corrected. The script now reserves 20 credits before each request and records per-page credits, scan progress, pagination token, and a resume signature. Do not reuse the first run's credit accounting as a valid cap.

## Pilot 2 — first actual open portfolio position

The target selection was corrected to prioritize positions that the portfolio replay actually opened and left unresolved, rather than ranking all disconnected mints by raw event count.

- Mint: `D6fMEdyFjM242KKDkopPTCKhrcJtCyZsbpPkqYvgpump`
- Entry slot: 485720427
- Before backfill: 2 continuous post-entry states; status unresolved because no exit trigger was observed.
- Historical scan: 2,585 transactions scanned, 35 matched transactions, 33 decoded TradeEvent rows.
- 17 new unique TradeEvents appended; 16 duplicate rows enriched with missing metadata.
- Helius credits charged: **14**, below the 120-credit hard cap.
- Pagination completed at the end of the requested session slot range.
- The reconstructed component now contains 32 post-entry states, with an exact reserve-continuous successor at the same slot as the entry. The successor is accepted based on exact reserve-state continuity, not receipt-time ordering.

### Replayed exit

At the portfolio risk-budget stake (illustrative $1,000 equity, 0.10% total portfolio stress budget, three concurrent slots, 100% stake-loss assumption):
- Stake: approximately $0.333.
- Hard-loss trigger became observable at approximately **-69.91% net**.
- Next eligible successor-state exit: approximately **-69.44% net**.
- Dollar loss: approximately **-$0.231**.
- The position never reached the +4% peak needed to activate the adaptive trailing component; it hit the hard-loss path after a severe reserve move.

At the fixed $1 comparison stake, the same entry resolved around -67.95% net. Differences are due to stake-dependent fees and execution impact.

This is a concrete example of why a nominal -8% stop is not a maximum-loss guarantee: the loss was already far beyond the boundary when a reliable decision state became observable.

### Portfolio effect

After this backfill, the three-position portfolio replay:
- Resolved 1 position (the recovered D6f position).
- Retained 3 unresolved positions.
- Abstained on 69 candidates due to the concurrent-position cap.
- Released the D6f slot only after its actual successor-state exit, then admitted the next eligible candidate.

The newly admitted position is unresolved, so the portfolio remains at three open positions. No missing or unresolved position is treated as flat or closed.

## What remains

The two other originally opened positions are still unresolved:
- `DkfzrKAFKfeJqW9kC7yct1p25YXdDR4yM44QLLCizMMf`
- `SqBriKB6b6wECw7iRoPa3hfPw6jCtkk2smUctuxpump`

A second bounded workflow now prioritizes the earliest unresolved position using the previous backfill artifact, preserves the already recovered D6f rows, and will recompute the portfolio after recovery. The new position admitted after D6f's exit will be handled in a later pass if still unresolved.

No rule is promoted from one backfilled mint. The sixth session remains untouched.

## Reproduction

- First broad-gap pilot: [run 51973310085](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51973310085), artifact 17921324932.
- First actual portfolio-position backfill: [run 51974351618](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51974351618), artifact 17922192902.
- Backfill implementation: `analysis/helius_parsed_events_backfill.py`.
- Exact reserve-gap audit: `analysis/post_entry_chain_gap_audit.py`.
- Helius API reference: https://www.helius.dev/docs/api-reference/parsed-events/scan


### Sixth session-4 backfill pass

- Backfill targeted `3mQ4gdbN...`, recovered 42 new unique TradeEvents for 21 Helius credits, and completed the requested slot window.
- The recovered position exited via hard-loss cap at -11.04% net.
- The earlier broad-gap technical backfill for `5suWwwJp...` was merged into the same tape; its portfolio-sized replay resolved near breakeven at -0.06% (the separate $1 fixed-stake technical pilot had a different +53.70% result due to stake-dependent fees/impact and must not be conflated).
- Session-4 portfolio now has 7 resolved, 3 unresolved/open, and 63 abstentions. Resolved mean is -17.01%; five hard-loss exits and two adaptive-trailing exits.
- Remaining open positions: `8MVJ7JMV...` (trigger observed but no successor fill), `3hoWyNoP...` (no post-entry state), and `HSvYMW6S...` (no exit trigger observed). The next bounded recovery targets 8MVJ.
- A scan charged 21 credits at the 10,000-transaction budget despite the previous 20-credit request reserve. The per-request reserve is now 25 credits; total run caps remain 120.
