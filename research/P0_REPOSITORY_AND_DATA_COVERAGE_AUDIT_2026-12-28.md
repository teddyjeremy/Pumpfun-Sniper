# P0 repository and data-coverage audit — 2026-12-28

Status: offline audit of the current main tree and selected high-risk workflows/reports. No collection, RPC, backfill, replay, holdout access or live execution was started.

## 1. Repository inventory

Main tree snapshot: 374 paths returned by the recursive Git tree API.

| Area | Count | Notes |
|---|---:|---|
| Analysis scripts | 99 | Python and JavaScript research/replay/audit tools |
| Research documents/artifacts | 134 | Includes reports, protocols, logs and JSON target manifests |
| GitHub Actions workflows | 66 | Includes collection, backfill, analysis, replay and validation |
| Unit-test files | 59 | Broad coverage across current research scripts |
| Collector files | 5 | Parsed Streams, creator updates and transaction metadata |
| Strategy JSON configs | 2 | collection-filter-v0.2 and initial-10s-v1 |

These counts are path inventory counts, not a claim that every script or workflow has been read line-by-line. Feature-family groupings overlap: for example, wallet/creator analyses are also data-quality audits.

### Main code families already present

- Market/entry: dynamic first-10s features, regime experts, entry feature-family walk-forward, matched entry timing, sell pressure, buyer persistence, pullback/reclaim, volatility and launch-context studies.
- Wallet/creator/network: participant profiles, wallet history index, targeted wallet history, wallet relationship graph, funding-network trace, creator state timeline, creator concentration/inventory/selling, wallet PnL and sell behaviour.
- Exit/execution/portfolio: dynamic exit replay, adaptive exits, trigger/fill attribution, exit-gap risk, fee estimator, fixed-dollar curve replay, risk-budget sizing, portfolio exposure and abstention.
- Data integrity: archived metadata coverage, parsed-stream metadata coverage, launch completeness, reserve continuity/reconstruction, gap audits, creator identity checks and transaction-final-state handling.

Do not add another wallet-history builder, creator score, generic dynamic exit script or another copy of the existing first-10s threshold grid without a distinct hypothesis and a demonstrated gap.

## 2. Canonical data-coverage matrix

| Data family | Existing evidence | Coverage / known gap | What it can safely support |
|---|---|---|---|
| Launch identity | Launch records; declared creator/create payer separation; creator-role correction | Five-session feature rebuild reported declared launch creator on all 1,312 feature-bearing mints. Historical TradeEvent creator field has distinct semantics and must not replace immutable launch creator. | Point-in-time creator role features when sourced from the correct field. |
| TradeEvent core | Mint, user, signature, slot, instruction indexes, direction, amounts, reserves | S1–S5: 24,422 rows / 23,282 signatures; slot and instruction indexes present on all; transaction_index null on all. | Participant and reserve-path analysis; not exact transaction ordering from transaction_index. |
| Protocol/creator fees | Per-event fee basis points | Present on 100% of historical S1–S5 rows and Run13 first-10m rows. Combined fees vary; do not use one flat fee assumption. | Event-specific protocol + creator fee calculations. |
| Transaction/network fee | Historical compact TradeEvents lack transaction fee; raw transaction metadata exists only on a selected subset. Run13 compact TradeEvents include transaction_fee_lamports on all 25,755 first-10m rows. | S1–S5 raw transaction join: 7,761 / 23,282 unique signatures (33.33%). Run13 raw detail join: 7,241 / 25,607 (28.27%), but its compact TradeEvent fee field is populated on all rows. | Historical S1–S5 fee-aware replay must abstain or use explicitly labelled causal proxy where fee absent. Run13 supports per-event transaction fee observations on the compact tape. |
| Chain timestamp/order | Local receipt timestamp, slot, instruction indexes; exact reserve continuity | block_time and transaction_index absent in archived sessions. Receipt time is not execution time. Exact reserve chains order events only within each connected component. | Causal observation-time features and exact reserve-chain order within a component; not global same-slot order. |
| Reserve state | Virtual/real SOL and token reserve fields | Run13: 25,755 rows have complete reserve tuples; 205/281 mints have valid positive transitions; 185 have one connected component; 20 have fragmented components; 76 have no valid transitions. | Constant-product reserve proxy within a valid chain; no stitching of disconnected components. |
| Transaction-final state | Same-signature final TradeEvent handling in replay | Implemented and tested. Intermediate instructions in one signature must not be treated as separate executable fills. | Hypothetical executable states after collapsing each transaction to its final same-mint state. |
| Wallet/participant | TradeEvent users, repeated participation; wallet profile and graph tooling | Run12: 1,967 wallets, 10,444 unique TradeEvent signatures; 3,372 raw transactions joined to 3,312 signatures (31.7%). | Session behavioural profiles; not proof of profitable skill or absence of unobserved relationships. |
| Funding/transfer graph | Selected raw native/token transfers, fee payers and account keys | Selective raw transaction retention; Run12 raw subset includes 8,808 native-transfer and 4,402 token-transfer edges. Missing edge is not evidence of no relationship. | Direct observed transfer evidence with signature/time/provenance; co-arrival remains weak behavioural evidence. |
| Quote asset / migration | Newer collector captures quote mint/reserves and Pump.fun/PumpSwap-related metadata; older archives have missing quote fields | Historical zero-SOL quote-only events cannot safely be classified from old tape; current Parsed Streams profile is narrower and does not subscribe to PumpSwap pool events. | SOL-curve analysis for verified SOL reserve paths; do not infer quote mint or migrated-pool coverage from old fields. |
| Priority fee / compute / account costs | Transaction metadata parser and optional collector fields | Archived Parsed Streams compute units, block time, transaction index and pre/post balances were null. Priority-fee/rent/ATA costs are not fully represented by total transaction fee alone. | Explicitly model unknown/omitted costs as limitations; do not fabricate priority fee or account setup costs. |
| 30-minute outcomes | Run13 30-minute collection | No complete 30-minute post-launch window for each launch. Only 281 launches have complete first-10-minute windows. | First-10-minute analysis only. The 1.5x-within-30m screen cannot be confirmed from this archive. |

### Run13 cohort facts that must remain in every denominator

- 1,149 launches detected; 699 Mayhem excluded; 450 non-Mayhem.
- 281 non-Mayhem launches have nominally complete first-10-minute windows; 169 launched too late.
- Among the 281: 27 v0.2 filter passes, 215 failures, 39 without a decision.
- 246 had TradeEvents; 35 had none.
- 205 mints have valid positive reserve transitions; 76 do not.
- 185 mints have one connected reserve component; 20 have multiple disconnected components.
- Six reconnect gaps total 6.681 seconds.
- The v0.2 filter is a collection-retention cohort label, not a security or profitability label.

## 2A. Security-state evidence gap

The Run13 launch record includes the mint address, bonding-curve addresses, creator roles, create-instruction name and account keys (including a mint-authority account address). It does **not** itself establish the current on-chain mint-authority state, freeze-authority state, metadata/update authority, Token-2022 extensions, transfer restrictions, or a verified LP-lock state after migration.

Therefore the current historical launch archive cannot certify a token as "secure" from the presence of a bonding-curve account or mint-authority account key alone. Those are identity/account references, not a complete authority-state proof. The collector's current Pump.fun Parsed Streams profile also does not subscribe to PumpSwap pool activity, so it cannot independently certify post-migration pool liquidity/lock status from this tape.

For the user's security-first pipeline, these checks must be separate fail-closed evidence sources with:
- exact account/program and mint identity;
- observed slot/block context and fetch timestamp;
- decoded authority/extension state and decoder version;
- freshness/expiry rules;
- explicit verified / failed / unknown / stale status;
- a direct liquidity/lock proof for migrated pools, where applicable.

No such new state fetch was performed for this audit. Do not label Run13 tokens safe or unsafe based only on these historical records.

### Direct verification against the downloaded Run13 artifact

I downloaded the existing Run13 workflow artifact (run 52148521337 / artifact 17992577467) and checked its actual JSONL rows locally. No new RPC or collection was used.

For the 25,755 TradeEvent rows assigned to the 281 complete first-ten-minute launch windows:
- `trade_instruction_name`, `quote_mint`, virtual/real quote reserves, virtual/real SOL and token reserves, transaction fee lamports/payer, and protocol/creator fee basis points are populated on 100% of rows.
- `block_time`, `transaction_index`, and compute units are populated on 0% of rows.
- Transaction fee lamports and fee payer are consistent within each repeated signature in the inspected first-ten-minute rows (no conflicting transaction-fee values).
- 25,056 rows use the system-program SOL quote sentinel.
- The other 699 rows span 29 distinct quote mints. All 699 have `sol_amount=0` and `virtual_sol_reserves=0`, with `multi_hop_swap` observed among their instruction variants. These rows are not valid SOL bonding-curve reserve transitions and must remain outside the SOL-curve replay unless the quote asset and its valuation path are explicitly supported.
- The launch record contains account keys and a mint-authority account address, but no decoded mint/freeze authority state, metadata authority state, or LP-lock proof fields.

The 25,607 figure in the launch audit is a sum of per-mint unique signature counts; the same Solana signature can appear against more than one mint, so it is not the global unique-signature count.

## 3. Workflow safety review (selected high-risk workflows)

Fourteen workflow files were inspected directly, including collection, holdout, wallet backfill, creator backfill, dynamic walk-forward, replay and validation workflows.

Confirmed:
- `collect-data.yml` is workflow_dispatch-only and uses the Helius secret.
- `collect-frozen-holdout.yml` is workflow_dispatch-only and uses the Helius secret.
- `replay-dynamic-exits.yml` and `replay-frozen-holdout.yml` are workflow_dispatch-only.
- `dynamic-walkforward.yml` has both push and workflow_dispatch triggers.
- `validate.yml` runs on push and pull_request.
- Several targeted wallet history/funding backfills and Session 4 recovery workflows have push triggers scoped to specific workflow/script/manifest paths as well as workflow_dispatch. Examples inspected: targeted wallet history/funding backfill, Session 4 gap pilot, Session 4 open-position batch, and creator prior-sell-history ungated.
- The PR #46 change touches only a research markdown file, so it does not match the inspected collection/backfill workflow path filters.

Safety rule for subsequent work: before editing any shared analysis script, check every workflow whose path filters include that script. Do not assume a workflow is manual-only because it also has workflow_dispatch. Do not change collection/backfill scripts or workflow files without checking whether a push would start a Helius-backed job.

This is a targeted high-risk review, not a line-by-line audit of all 66 workflow files.

## 4. Existing results that close off duplicate research

Already investigated and not to be repeated under renamed scripts:
- first-500ms / first-2s early impulse and buyer breadth;
- first/second/third eligible buy and slot-wait entry timing;
- v0.2 filter, early surge, pullback/reclaim and post-sell recovery;
- sell pressure, absorption, flow reversal and large-sell shock;
- wallet recurrence, wallet PnL, wallet sell behaviour, sell lead-lag and co-arrival;
- creator prior selling, creator concentration, identity correction and creator-sell exit overlays;
- dynamic trailing/protective/flow/thesis exits, hard-loss attribution, exit trigger-to-fill and latency;
- 10s–5m late-entry window on Run13.

No strategy was promoted by those studies. Preserve all no-entry, rejected, incomplete and entered-unresolved cases.

## 5. Critical protocol conflict: Session 6 still contains a fixed 60-second exit

`research/SESSION6_FEATURE_FAMILY_CONFIRMATION_PROTOCOL_2026-12-27.md` is still sealed, but it specifies a fixed +8%/-5% TP/SL and a hard maximum hold of 60,000ms with a time exit. The user has since explicitly prohibited fixed holding-time exits, including 60 seconds.

Therefore:
- Do not execute Session 6 using protocol v1.0.
- Do not open or inspect Session 6 to resolve this conflict.
- Before any Session 6 access, publish and freeze a protocol amendment that removes the hard time exit and uses event/thesis-driven exit evaluation.
- If a position has no valid dynamic exit trigger/fill by the end of observable data, preserve it as unresolved/censored. Do not force a time exit or mark the last observation as realized PnL.
- Keep historical S1–S5 fixed-time experiments as historical baselines only; do not use their 60-second exit as the future live-policy design.

This is a pre-holdout protocol correction, not a result from Session 6.

## 6. Highest-value offline follow-up — completed

The matched Run13 v0.2-filter versus dynamic-exit audit is now implemented and reported in `research/RUN13_V02_FILTER_DYNAMIC_EXIT_MATCHED_AUDIT_2026-12-28.md`, using the existing Run13 collection and dynamic-exit artifacts only.

The diagnostic joined 90 all-screen v6 dynamic entries to the 27 pass / 215 fail / 39 undecided complete-window filter cohorts. Of 23 entries in the pass group, 20/22 resolved outcomes were non-positive; its +8.00% resolved mean was driven by one +307.66% outlier and fell to -6.27% when that trade was excluded. The fail group had 20 positive resolved outcomes among 59. This is descriptive single-session evidence, not independent confirmation, but it reinforces that v0.2 should remain a collection-retention label and not a mandatory entry gate.

The analysis has a reproducible join script and unit tests. The Validate collector PR workflow passed on the code/test commit (run 52270558051). The report was added afterward as documentation; no later run is associated with that documentation-only commit.

## 6A. Next work

1. Review/freeze the proposed Session 6 no-fixed-hold amendment before any holdout access. Session 6 remains sealed.
2. The versioned security-evidence schema and fail-closed validator are now drafted in `strategy/security-evidence-v1.schema.json` and `analysis/security_evidence_contract.py`. Review the contract and test it before integrating any account-state source.
3. Implement program-specific account decoders and freshness policies only after the schema is reviewed. Any RPC/Helius account-state collection needs a bounded scope, rate/credit budget, cache/resume plan and explicit approval before it is run.
4. After security evidence and execution semantics are defined, continue dynamic exit research with no fixed hold timer. Positions without a valid dynamic exit remain unresolved at observation end.

## 7. Explicit non-actions

This audit made no Helius/RPC calls, no new collection, no wallet-history backfill, no replay, no Session 6 access, no wallet signing and no live trades. No historical artifact was changed.
