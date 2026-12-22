# Repeated wallet cohort fingerprint audit — first 10 seconds (2026-12-22)

## Executive result

A three-wallet cohort showed unusually repeatable, near-simultaneous buying across nine completed launches in the Dec 21 session. Its behaviour is a strong **execution fingerprint**, but not proof of common ownership, and it is not a validated entry signal.

The cohort usually arrived after another synchronized buyer group. On the nine launches with a complete three-wallet buy batch, the first strictly later reserve-price mark through the end of the 10-second window was lower in all nine cases. This is a selected, in-sample descriptive result—not a tradable fade rule.

The same three addresses did not appear in the retained Dec 22 normal-mode TradeEvent sample. The exact cohort therefore has no independent-session replication.

No new Helius collection or wallet-history query was run.

## Data provenance and reconstruction correction

Artifacts recovered from GitHub Actions:

- Dec 21 replay artifact: `17475553911`.
- Dec 22 raw session artifact: `17535192245`, session `2026-12-22T09-41-15-315Z`.
- Artifact `17532273141`, generated later on Dec 22, is **not** a Dec 22 replay. Its `coin_windows_10s.jsonl` and `reconstructed_tape.jsonl` have identical SHA-256 hashes to the Dec 21 replay. Its own `replay_audit.json` also identifies the Dec 21 session directory.

The Dec 21 reconstructed tape contains 124,740 transaction-window rows and 20,283 decoded TradeEvent instructions. Of those instructions, 613 (3.02%) have `decoded.args.mint` different from the outer launch-window `mint`. This happens because one transaction can be matched to more than one launch window; its transaction-wide instruction list was copied into each matched window.

The three cohort wallets' own candidate trades all matched their decoded mint, but unrelated TradeEvents could contaminate a coin's price path if an analysis grouped only by the outer mint. All calculations in this report filter strictly on `decoded.args.mint === launch mint`.

Corrective commits:

- `1a1e668fb3de974d6122d937c1741bf1a552cc9b`: replay builder now attaches only mint-matching TradeEvents to each launch window and records the matched launch-mint set.
- `80e40aa0be2d09433a9d73e7a5498276192027d0`: wallet-relationship audit avoids attributing transaction-wide native transfers to an ambiguous mint window.

Earlier scripts that explicitly checked the decoded mint are not affected by this particular instruction-mixing issue. Transaction-wide native transfers still require special care when one transaction maps to multiple launches.

## Cohort identity and repeated behaviour

The cohort is:

- `2cuDdUkdHDNmTbst3VU78URXhscwRpev5yLLQxXuQ7Yo`
- `FaNaUysvKBbfoRAhu7P7R5wPfHe7PaCXs9xy5LgLj3gu`
- `6aZvwB4irPdz5z8HiiS6FbYSKZdUzV3n37S2ijuhUcwa`

The replay contains 10 candidate mints where all three addresses attempted a buy. Nine mints had successful buys from all three wallets. On the remaining mint, two buys succeeded and the third wallet's decoded buy transaction failed; it is not counted as a completed three-wallet buy batch.

For the nine completed batches:

- All 9/9 were in the same slot.
- All 9/9 had a receipt-time span of 10ms or less.
- Median receipt-time span: 2ms.
- First-buy ages ranged from 2,379ms to 8,232ms after launch.
- No sell by any of the three wallets was observed in these first-10-second windows.
- The median within-mint smallest/largest first-buy amount ratio was 0.886, comparing amounts in the same quote asset for each mint.

These are separate transaction signatures from separate signers, not one multi-wallet transaction. Same-slot membership does not establish transaction order.

### Repeated size template

Five of the nine completed batches were SOL-quoted. Their three-wallet aggregate first-buy amounts were:

| Mint | Aggregate first-buy amount |
|---|---:|
| `Bc54gP5Q` | 4.888888887 SOL |
| `4ymfZsVj` | 2.933333331 SOL |
| `4hGcdwr1` | 4.888888887 SOL |
| `3rBeAJjL` | 4.888888889 SOL |
| `3sVZn2X` | 4.888888888 SOL |

Four of five totals are effectively the same 4.88888889 SOL budget; the remaining total is 60% of that amount. Across these five SOL-quoted launches, pairwise correlations of each wallet's first-buy sizes were approximately 0.88–0.94.

The other four completed batches used non-SOL quote mints. Their `sol_amount` fields are zero because the quote asset is not native SOL; this is **not** a zero-value buy. Their `quote_amount` fields are the relevant raw amounts, but they must not be compared across different quote mints without token-decimal and price normalization.

This repeated sizing pattern is consistent with a shared execution template, common strategy parameters, or coordinated automation. It does not prove common ownership or funding.

### Repeated second buy

On mint `J8Zk7BD1`, all three wallets made another buy in a second synchronized round: receipt times were 8,948–8,949ms, with a 1ms span. The second-round amounts were each roughly 6% of the corresponding first buy. No strictly later price mark was available after this second round before the 10-second window ended.

## Position in the launch sequence

For eight of the nine completed batches, a different group of at least three external wallets had already formed an earlier same-slot, within-10ms buy cluster in that launch window. The candidate cohort was therefore usually not the first synchronized buyers; it arrived as a later wave. On one launch, the cohort itself was the earliest such cluster.

Its first-buy timing (roughly 2.4–8.2 seconds after launch) is late relative to the strict first-500ms entry window. This weakens the interpretation that it is discovering launches before the market.

## Price path after the cohort's first buy batch

For each of the nine completed batches:

1. Identify the latest receipt time among the cohort's three first buys.
2. Use the first valid reserve-ratio price mark with a strictly later receipt time as the post-signal reference.
3. Compare it with the last valid reserve-ratio mark within the first 10 seconds.

Results:

| Measure | Result |
|---|---:|
| Launches with a later mark | 9 |
| Mean post-reference to final-mark return | -19.68% |
| Median | -14.88% |
| Positive | 0/9 |
| Worst | -54.83% |
| Best | -4.46% |

For the five SOL-quoted launches, external sell volume after the first cohort batch exceeded external buy volume in all five. One creator sold approximately 10.395 SOL across two sells in one of those launches; the other four creators had no observed sell in the remaining first-10-second window. The cohort itself had no observed sells.

This does not show that the cohort caused the decline, that the cohort was dumping, or that its members were holding after 10 seconds. The result is a selected in-sample spot-mark path, not a fixed-$1 executable return. The first post-batch reference may already be after material price movement, and transaction ordering within a slot remains unknown.

## Independent-session and generic-pattern checks

The three exact addresses had zero appearances in the retained Dec 22 normal-mode compact TradeEvent sample (1,436 retained events). This means the specific cohort did not replicate in that sample; it does not prove the wallets were inactive elsewhere on Solana.

A separate generic test looked for the earliest cluster of at least three distinct external buyers, in separate signatures, in the same slot and within 10ms, at or after 2 seconds after launch. Entry reference was the first strictly later reserve-price mark; outcome was the last mark before 10 seconds.

| Session | Launches with usable post-cluster path | Mean | Median | Positive |
|---|---:|---:|---:|---:|
| Dec 21 | 109 | +1.62% | -3.24% | 36.7% |
| Dec 22 | 4 | +5.91% | +2.99% | 50.0% |

The Dec 22 sample is far too small for validation. The generic synchronized-triplet pattern did not show a robust positive result in Dec 21, and it is not promoted.

## Funding-history workflow correction

The previous candidate config used `window_end_exclusive = 2026-12-21T17:09:50Z`, which is before the first candidate launch at `17:09:50.781Z` and far before the final candidate launch at `17:38:42.405Z`. Its funding query would miss transfers immediately before later candidate launches. It also fetched a seven-day maximum window without actually producing separate 1-, 3- and 7-day per-launch summaries.

The candidate config and trace script have been corrected. The launch timestamps are local notification-receipt times, not exact chain execution times:

- All 10 candidate launch timestamps are now recorded.
- The requested history range starts seven days before the first candidate launch and ends after the last.
- Each candidate launch gets separate 1-, 3- and 7-day pre-launch transfer summaries.
- The query uses successful direct-address transactions with `tokenAccounts: "none"`, avoiding unrelated associated-token-account activity for this native-SOL funding question.
- Default pagination is capped at one 1,000-transaction page per wallet (maximum 3,000 transactions across the three wallets); truncation is explicitly reported. At Helius's published full-transaction rate, this is at most approximately 300 credits total (10 credits per 100 returned transactions, rounded up; 10-credit minimum per request). A truncated result cannot support a claim that no common funder exists.
- Same-second transfers are excluded from pre-launch attribution because block-time resolution cannot order them against the launch.

The workflow has **not** been run. It will require an explicit decision to spend Helius credits.

## Decision

1. Keep the cohort as a high-synchrony wallet fingerprint for research and risk context only.
2. Do not label the wallets insiders, commonly owned, or funded by the same person.
3. Do not copy their buys. The observed first-10-second post-batch price paths were negative, and the cohort did not appear in the retained next-session sample.
4. Do not turn the negative post-batch path into a fade strategy; this cohort was selected in-sample and the sample is only nine launches.
5. The next decisive evidence is a bounded, launch-specific pre-launch funding-history trace. Even a shared funder would need corroboration: exchange/service wallets and public funding infrastructure are not ownership proof.

**Status: diagnostic fingerprint only; zero approved strategies.**
