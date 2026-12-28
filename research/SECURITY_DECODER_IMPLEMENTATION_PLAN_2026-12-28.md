# Security decoder implementation plan — 2026-12-28

Status: design only; no RPC/Helius reads or new collection performed.

## Objective

Turn the evidence contract into trustworthy, versioned decoders that can produce point-in-time evidence for the strategy screen. The implementation must distinguish verified state from unknown state, preserve source bytes and slots, and fail closed on unsupported account layouts or program versions.

## Decoder order

### 1. Token program and mint state

Input: raw mint account response, including owner program, executable flag, lamports, data encoding and RPC context slot.

- Dispatch by account owner: original SPL Token program or Token-2022 program. Do not infer the program from the mint address or a launch event.
- Decode base mint state: initialization, decimals, supply, mint authority and freeze authority.
- For Token-2022, decode the extension TLV region using the official Token-2022 layout/decoder. Record every extension, its raw bytes, parsed fields and decoder version. Unknown extension type or malformed TLV means unknown/abstain, not pass.
- Test both standard SPL and Token-2022 mints. Do not treat "Token-2022" itself as an automatic fail; policy evaluates each extension's actual effect.

Official references:
- https://solana.com/developers/docs/tokens
- https://solana.com/developers/docs/tokens/extensions
- https://spl.solana.com/token-2022

### 2. Metadata authority

Support both metadata forms:
- Metaplex Token Metadata account and its update-authority/mutability fields.
- Token-2022 metadata pointer / token metadata extensions.

Record the metadata account address, owning program, update authority, mutability, URI and decoder version. Do not treat an off-chain URI as authenticated token state. If the token can point to mutable metadata, expose that as a policy input rather than silently labelling it safe or unsafe.

### 3. Pump.fun bonding curve and migration

- Verify the account owner is the expected Pump program before decoding.
- Derive the curve PDA from the documented `["bonding-curve", mint]` seeds and compare it with the observed account address.
- Decode the Anchor discriminator and Borsh state using a pinned IDL/program version.
- Decode reserve fields, `complete`, creator, Mayhem flag, quote mint and all supported appended fields.
- Support older shorter account layouts; a missing trailing field must be represented as unavailable/default only where the pinned program documentation explicitly defines that behavior.
- Treat non-SOL quote mints as a separate quote path. Never feed non-SOL reserve amounts into SOL-only curve math.
- Determine migration from account state and verified pool linkage, not launch age or an event name alone.

Official reference:
- https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_PROGRAM_README.md

### 4. PumpSwap liquidity disposition

For canonical Pump.fun migrations:
- Verify the migrated PumpSwap pool account and its base/quote mint linkage.
- Resolve the LP mint and inspect mint supply and token-account balances.
- Prove the LP tokens were actually burned / irrecoverably disposed of using transaction/account state, not merely a migration log.
- Keep the pool reserves and vault ownership evidence as separate checks.

For non-canonical pools:
- Identify the actual AMM and LP token program.
- Identify the locker program and lock account.
- Verify LP mint, locked amount, lock owner, unlock timestamp/condition and whether the lock can be withdrawn or transferred.
- If the locker or pool program is unsupported, return unknown.

Pump.fun's published program documentation says canonical migration sends liquidity to PumpSwap and burns the LP tokens received. This is a different proof from a third-party time-locked LP locker. Do not collapse both into a generic `lp_locked=true` flag.

### 5. Sellability and executable exit

Keep this distinct from token authority checks:
- Verify the intended route and quote asset.
- Obtain a current sell quote for the observed token balance / target position size.
- Simulate the actual sell instruction path where possible, including ATA, transfer-hook and Token-2022 requirements.
- Record simulation slot, logs, units, route, expected output and failure reason.
- A successful simulation is evidence of current instruction viability, not a guaranteed future fill. Actual market depth, slippage, landing delay and changing state remain separate execution risks.
- If the sell path cannot be evaluated, sellability remains unknown and the strategy abstains.

## Evidence and provenance contract

Every decoder result must include:
- raw account bytes (base64) or a stable content hash plus the exact archived raw response;
- account address and account owner program;
- RPC provider and method;
- context slot and block time if available;
- request ID, commitment and response timestamp;
- decoder name, package/version, IDL hash or program version;
- parsed values and any warnings;
- status and explicit reason.

Batch related accounts with `getMultipleAccounts` where possible so the snapshot has one returned context slot. Never combine data observed after the decision slot. Cache by account address + slot + decoder version. Persist progress per mint so retries do not duplicate successful reads. Record rate-limit responses and do not rotate keys in a way that hides provider errors or breaches provider limits.

## Test fixtures required before live integration

The Run13 TradeEvent archive is not sufficient for these decoders: it lacks raw mint, metadata, bonding-curve and pool account bytes. Before enabling the collector, acquire a small, bounded fixture set covering:
- standard SPL mint with mint/freeze authorities revoked;
- standard SPL mint with a non-null authority;
- Token-2022 mint with representative benign and restrictive extensions;
- pre-migration Pump.fun curve with raw account bytes;
- completed-but-not-yet-migrated curve;
- migrated canonical PumpSwap pool with LP burn evidence;
- at least one supported third-party LP-lock example if non-canonical pools are to be accepted.

Each fixture must include the RPC response and slot, not just a decoded explorer screenshot. Include malformed/truncated account fixtures and older Pump.fun curve account lengths. Freeze expected decoder outputs in tests.

## Approval boundary and required new data

No new RPC/Helius collection has been performed for this plan. Run13 does not contain the raw account state required to implement and validate these decoders.

The next implementation stage **does require new, bounded account-state reads** for the fixture matrix above. It does not require reopening Session 6, collecting new trade histories, or backfilling wallet histories. Before any reads begin, approve:
1. the exact fixture count and token mix;
2. provider(s) and which of the existing Helius keys or standard Solana RPC endpoint may be used;
3. a hard request/credit ceiling;
4. whether only public mainnet account state is allowed;
5. whether raw responses may be stored as a separate security-fixture artifact.

Until that approval and fixture capture, keep all missing security checks unknown and do not allow the contract to certify a live candidate.
