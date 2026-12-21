# Pumpfun-Sniper

A data collection and historical-replay research project for discovering which Pump.fun launches qualify for a **first-10-seconds sniper strategy**. The initial version collects on-chain evidence only; it does not connect a wallet, submit trades, or execute buys/sells.

## What the collector captures

The GitHub Actions workflow offers two collection modes. **Parsed Streams is the default and recommended mode**; Standard RPC remains available for comparison. Both modes subscribe to these mainnet programs:

- Pump.fun bonding curve: \`6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P\`
- PumpSwap: \`pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA\`

**Parsed mode** connects to `wss://beta.helius-rpc.com` and subscribes directly to full decoded transactions for both programs. It captures top-level and CPI instructions, named instruction/account data where Helius has an IDL, raw fallback instruction data otherwise, fee payer, fee, transaction status/error, native transfers, token transfers, account keys and slot. Failed transactions are included. It does not make one HTTP `getTransaction` request per notification, removing the bottleneck seen in the previous collector. Parsed Streams currently supports confirmed commitment only; its current notification schema returns `blockTime: null` and does not expose RPC pre/post token-balance arrays. Local receipt time is therefore an observation timestamp, not an execution timestamp. Helius's current quickstart documents Parsed Streams as available on all plans at 1 credit per delivered event; verify usage in your dashboard before long sessions.

**Standard mode** retains the earlier `logsSubscribe` + `getTransaction` collector. It records raw logs, fetches selected transactions, preserves the full RPC result and account balance changes, and opens account subscriptions for detected mint/bonding-curve accounts. Its bounded queue can fall behind at high volume, so it is retained for comparison rather than the default.

## Collection-window and shutdown behaviour

The requested duration is the **launch-cohort admission window**, not a hard process kill time. In Parsed mode, cohort eligibility is based on when the launch notification reaches this collector; confirmation latency means this differs from the chain execution time.

For a 30-minute run:

1. From startup until the 30-minute deadline, the collector admits observed launches into the eligible session cohort.
2. At the deadline, the cohort closes. The collector does not treat launches first observed afterward as eligible.
3. It keeps the program-level WebSocket open for a **10-second completion tail**. This is intended to preserve the final seconds of activity for launches seen just before the deadline.
4. At the end of the tail, it closes the WebSocket and drains every already-queued signature. RPC retries continue during this drain; queued work is not silently skipped just because shutdown began.
5. It writes final status, closes all JSONL streams, and lets GitHub Actions upload the artifact. Account-state updates already received are flushed with the other output streams.

The job can therefore finish later than 30 minutes. The extra time is deliberate. GitHub Actions has a 6-hour job timeout to leave room for queue drainage even for longer configured sessions.

**Important current limitation:** subscriptions are program-level, not mint-specific. During the 10-second completion tail, the collector still records raw Pump.fun/PumpSwap program notifications for all coins. It marks transactions observed in that tail and marks launch records first observed in the tail as ineligible for the session cohort. It does not yet filter tail notifications down to only the mints launched before the deadline. The collector now tracks account state for detected mints and bonding curves, but the program-level tail remains broad rather than strictly per-coin. Do not interpret the tail as a clean per-mint-only capture yet.

Launch identification is still based on transaction log patterns. Create-account extraction follows the current Pump.fun IDL order (mint at instruction account index 0, bonding curve at index 2, associated bonding curve at index 3); re-check this when the IDL changes. Raw instructions are preserved for validation.

## Reconstructing each coin's first 10 seconds

In Parsed mode, matching transactions arrive directly from Helius and are written without a per-signature HTTP fetch queue. The server-side program filter is intentionally broad: it retains all matching Pump.fun/PumpSwap transactions, including failed transactions, rather than applying strategy thresholds prematurely. Standard mode retains selective fetching and a bounded 5,000-signature queue; inspect its overflow counters carefully.

After downloading and extracting an artifact, optionally decode account snapshots first, then build each coin window. Run the decoder before the window builder if you want decoded reserve and token-account fields included in each window:

```bash
node analysis/decode-account-updates.mjs data/<session-directory>
node analysis/build-coin-windows.mjs data/<session-directory>
```

This writes `coin_windows_10s.jsonl`. Each record contains the launch mint, launch signature, exact 10-second observation bounds, transaction count, and matching transaction details. Unresolved launches are written as `coin_window_unresolved` records rather than silently discarded.

The decoder writes `decoded_account_updates.jsonl`. It decodes the documented bonding-curve reserve fields and the common SPL token-account amount field while retaining the original base64 account bytes. Reserve values remain raw integer strings to avoid JavaScript precision loss. Unknown layouts and unmapped accounts are retained as undecoded records rather than guessed.

For additional decoded instruction and transfer context, you can optionally run Helius Parsed Events after collection:

```bash
HELIUS_API_KEY=your_key node analysis/enrich-parsed-events.mjs data/<session-directory>
```

This writes `parsed_events.jsonl` in batches of up to 100 signatures. Helius documents a charge of 10 credits per request, so this enrichment is deliberately a separate, opt-in step rather than an automatic part of every 30-minute collection. The raw transaction file remains the primary evidence; parsed output is supplemental and can have parser gaps.

**Coverage boundary:** this reconstruction captures transactions whose account keys include the mint and that were observed by the program-level Pump.fun/PumpSwap subscriptions. It does not yet guarantee capture of every arbitrary SPL-token transfer involving token accounts where the mint itself is absent from the transaction account list, nor events missed during WebSocket disconnects. We preserve loaded account keys and full raw RPC results to support later decoding. The legacy Standard collector subscribes to each detected launch mint, bonding curve, and associated bonding-curve token account after the create transaction is fetched, so the earliest changes can be missed. Parsed mode currently does not open those account subscriptions. The current collector caps tracked accounts at 900 per WebSocket connection to leave room for program subscriptions; any accounts skipped after reaching that cap are explicitly logged and counted in `collector_status.json`. It does not yet track every buyer token account, creator wallet, PumpSwap pool/vault, or arbitrary token account. No RPC collector can promise literally every event if the upstream subscription disconnects or the provider omits/delays data; gaps must be measured.

Each session produces:

| File | Contents |
|---|---|
| \`events.jsonl\` | WebSocket and slot notifications, subscription state, connection events, transaction summaries and fetch errors |
| \`raw_transactions.jsonl\` | Full fetched transaction payloads and normalized facts |
| \`launches.jsonl\` | Transactions whose logs are classified as token creation |
| \`collector_status.json\` | Session duration, counts, reconnects and collection health |

Raw JSONL is intentionally retained. We should derive filter thresholds and strategy features from the raw evidence rather than prematurely discarding launches that our first filters might reject.

## Configure Helius

1. Open the repository **Settings → Secrets and variables → Actions**.
2. Create a repository secret named exactly \`HELIUS_API_KEY\`.
3. Paste the Helius API key as its value. Do not put the key in source files, workflow YAML, commits, issues or logs.

The workflow uses the Helius mainnet WebSocket and HTTP RPC endpoints. The standard \`logsSubscribe\` method is used, so this initial implementation does not require Helius's enhanced \`transactionSubscribe\` method.

## Run a collection

1. Open the repository **Actions** tab.
2. Select **Collect Pump.fun data**.
3. Click **Run workflow**.
4. Set \`duration_minutes\` to \`30\` for the initial session (allowed range: 1–180).
5. Start the workflow and wait for it to finish.
6. Open the completed run and download the \`pumpfun-raw-...\` artifact.

Artifacts are retained by GitHub for 30 days. The workflow is manual-only so a collection does not unexpectedly consume Helius credits or GitHub runner time.

## Important data interpretation notes

- A 30-minute run captures activity from that session onward. It does not backfill launches that happened before the collector started.
- The collector records local notification receipt time and transaction fetch time separately from Solana's \`blockTime\`. \`blockTime\` has only second-level precision; do not treat it as a millisecond execution timestamp.
- Slots and notification receipt order are retained, but this RPC path does not provide a definitive transaction index within each slot. For sub-second replay, treat the available ordering as an approximation and preserve uncertainty.
- The collector records failed transactions and transaction-fetch misses. A missing transaction is not a successful trade. Transactions in the 10-second completion tail are tagged with `observed_in_completion_tail`.
- \`logsSubscribe\` notifications are followed by \`getTransaction\` calls. High launch volume, RPC limits, temporary null responses, or disconnects can create gaps. Inspect \`collector_status.json\` and \`events.jsonl\` before using a session.
- The \`launches.jsonl\` classification is log-pattern based. Use the raw transaction instructions and logs as the source of truth when building the decoder.
- Pump.fun bonding-curve activity and PumpSwap activity are different venues. Keep the venue label when building replay state; do not treat their reserve mechanics as interchangeable.
- This is a research collector, not a live sniper. No trading keys or wallet secrets are required.

## Intended research loop

1. Preserve every observed Pump.fun/PumpSwap program log notification, and fetch full transactions for launch/trade/liquidity operations with launch-first priority.
2. Decode launches, buys, sells, creator activity, early-wallet concentration, reserve changes and migration events.
3. Reconstruct each launch's first 10 seconds using the best available event ordering and explicit timing uncertainty.
4. Develop qualification filters and entry/exit hypotheses from the collected dataset.
5. Replay candidates with realistic fees, price impact, transaction delay, failed execution and sellability assumptions.
6. Compare filter thresholds and strategies on later, unseen collection sessions.

The initial collector deliberately avoids hard-coded qualification thresholds. The data should inform those thresholds.
