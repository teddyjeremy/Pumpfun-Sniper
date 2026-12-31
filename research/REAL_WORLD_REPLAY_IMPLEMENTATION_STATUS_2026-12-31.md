# Real-World Replay Implementation Status — 2026-12-31

This status report records the repository changes made after the real-world replay acceptance standard. The strategy base currency is native SOL: wallet balance, position sizing, entry cost, exit proceeds, fees, slippage and realized/unrealized PnL are to be recorded in lamports/SOL. USD conversion is not a replay requirement. It is deliberately conservative: the collector is improved, but the repository still does not contain a live transaction executor, and the current replay is not yet a fully qualified real-world replay. The evidence audit now asks for SOL market snapshots rather than USD snapshots.

## Implemented and committed

### 1. Raw account-state capture
- `collector/account-state-snapshot.mjs` calls Solana `getMultipleAccounts` with base64 account data and `getBlockTime` for the launch slot.
- Preserves account owner, lamports, executable flag, rent epoch, raw base64 bytes, byte length and SHA-256.
- Preserves mint, bonding curve, associated curve and selected metadata/pool/vault account roles.
- Separates exact decision slot from an RPC minimum-context lower bound. It never labels the global collector's latest slot as the mint's exact decision slot.
- Records the RPC-returned context slot. A later context is explicitly not the state at the signal slot.
- First-stage passing launches trigger a launch account snapshot. The first observed PumpSwap pool transaction triggers a pool/vault snapshot.

### 2. PumpSwap/migration coverage
- Parsed Streams now subscribes to both Pump.fun and PumpSwap program IDs.
- Preserves PumpSwap instruction order, instruction account lists, decoded args, transaction slot, status, transaction fee and token/native transfers in `pool_events.jsonl`.
- Captures the first observed PumpSwap pool/vault account state for each admitted mint where account roles are available.
- This improves migrated-pool evidence; it does not yet provide a complete historical pool reserve series at every fill slot.

### 3. Measured SOL volume windows
- `collector/market-window-metrics.mjs` calculates gross SOL volume from Pump.fun TradeEvent raw lamports using the on-chain TradeEvent timestamp.
- Emits exact 30-second event-time windows and cumulative volume since the first captured trade.
- Keeps raw lamport strings and reports timestamp precision.
- This is SOL volume, not USD volume. Missing events or collector gaps can make the since-launch total incomplete.
- It does not infer market cap, FDV, executable liquidity or migrated-pool volume.

### 4. Security evidence decoding
- `analysis/decode_live_account_snapshots.py` converts raw captured account bytes through the repository's pinned security fixture decoders.
- Decodes mint, bonding curve, Metaplex metadata, PumpSwap pool and supported token-account roles.
- Unknown account roles/layouts remain unknown. Decoding is not a security pass and does not establish liquidity lock or sellability.

### 5. Execution evidence contract
- `collector/execution-ledger.mjs` defines append-only event types for decisions, quotes, submissions, confirmations, failures, retries, fills, position marks and exits.
- Requires exact raw input/output amount strings, quote source/route, price impact, slippage tolerance, fee object, transaction signature, inclusion slot and confirmed status for measured fills.
- Provides quote-to-fill adverse slippage and observed wall-clock latency calculations.
- This is a contract/validator, not a transaction executor. No live `sendTransaction`/signing execution path was found in this repository. Therefore no actual strategy quotes, submissions, fills, retries or execution latency are being produced by the current bot code.

### 6. Replay evidence audit
- `analysis/real_world_replay_evidence_audit.mjs` counts account snapshots, slot provenance, Pump.fun trade events, PumpSwap events, SOL volume windows and measured confirmed execution fills.
- It fails qualification when USD market snapshots or actual execution telemetry are missing.
- The collector workflow writes `real_world_replay_evidence_audit.json` and `security_decoded_snapshots.jsonl` into the collection artifact.
- Regression tests cover raw account capture, decision-slot provenance, volume windows, slippage arithmetic, execution latency and fail-closed audit output.

## Still not implemented / not evidenced

1. Point-in-time SOL-denominated market snapshots are not yet implemented. The strategy wallet, trade sizing, PnL and cost accounting use native SOL; USD conversion is not required. Token valuation in SOL still requires a defensible circulating-supply basis and a contemporaneous executable token/SOL price.
2. A defensible circulating-supply basis and point-in-time market-cap calculation in SOL. Do not substitute FDV or reserve-derived proxies. SOL-denominated market cap must be computed from circulating supply and a point-in-time token/SOL price.
3. Complete security evidence at the exact decision slot, including metadata authority, all Token-2022 extensions, mint/freeze authority and pool/curve ownership.
4. Historical reserve snapshots for every assumed inclusion slot, especially PumpSwap vault balances after migration.
5. PumpSwap global fee configuration and exact fee calculation at each fill slot.
6. Official SDK/simulation quotes for the actual strategy order size and route.
7. A live/paper executor that emits the execution ledger, including quote expiry, priority fee, signature, inclusion, confirmation, failed attempts and retry timing.
8. Measured quote-to-fill slippage and signal-to-submit/submit-to-inclusion/confirmation latency.
9. Full discovery-to-exit replay that applies all launch, market, security, liquidity, age and sellability gates before strategy entry.
10. Historical archive recovery for account state at past slots. Current RPC account reads return current state at their context slot; they cannot be treated as historical state at an earlier slot.

## Validation

- Evidence-contract workflow run `52937031333` completed successfully: Node syntax checks, Python decoder compilation, raw account snapshot tests, execution-ledger tests, volume-window tests and fail-closed replay-audit tests passed.
- Collector validation run `52937031331` completed successfully.
- A separate historical collector-validation workflow was still running when this status was recorded; it is not being represented as complete.

## Acceptance decision

**Current status: NOT YET QUALIFIED for a fully real-world replay.**

The current reserve-state replay remains a modelled research replay. New collector artifacts will be richer and auditable, but they must not be used to claim realistic USD market cap, USD volume, exact historical pool state or actual strategy fills until the missing evidence and executor integration above are complete.

Do not change the eligibility gates, execution assumptions or outcome labels to improve the win/loss ratio. The 3:1 win/loss count objective remains a target, not a reason to weaken evidence requirements.
