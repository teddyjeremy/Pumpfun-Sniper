# Security decoder implementation plan — 2026-12-28

Status: first bounded fixture capture completed; decoder implementation is partial. One Helius request captured eight mints and eight curves at finalized slot 486960762.

## Objective

Turn the evidence contract into trustworthy, versioned decoders that can produce point-in-time evidence for the strategy screen. The implementation must distinguish verified state from unknown state, preserve source bytes and slots, and fail closed on unsupported account layouts or program versions.

## Decoder order

### 1. Token program and mint state

Input: raw mint account response, including owner program, executable flag, lamports, data encoding and RPC context slot.

- Dispatch by account owner: original SPL Token program or Token-2022 program. Do not infer the program from the mint address or a launch event.
- Decode base mint state: initialization, decimals, supply, mint authority and freeze authority.
- Implemented: base mint decode plus Token-2022 TLV boundaries; MetadataPointer (type 18) and TokenMetadata (type 19) decode. Unknown extension types remain raw and force unknown/abstain. Additional Token-2022 extension semantics still need decoders and fixtures.
- Test both standard SPL and Token-2022 mints. Do not treat "Token-2022" itself as an automatic fail; policy evaluates each extension's actual effect.

Official references:
- https://solana.com/developers/docs/tokens
- https://solana.com/developers/docs/tokens/extensions
- https://spl.solana.com/token-2022

### 2. Metadata authority

Support both metadata forms:
- Token-2022 MetadataPointer and TokenMetadata are implemented and tested, including update authority, pointer authority/address, mint binding and strings.
- Metaplex Token Metadata account and its update-authority/mutability fields remain unimplemented.

Record the metadata account address, owning program, update authority, mutability, URI and decoder version. Do not treat an off-chain URI as authenticated token state. If the token can point to mutable metadata, expose that as a policy input rather than silently labelling it safe or unsafe.

### 3. Pump.fun bonding curve and migration

- Verify the account owner is the expected Pump program before decoding.
- Derive the curve PDA from the documented `["bonding-curve", mint]` seeds and compare it with the observed account address.
- Implemented against the pinned Pump public IDL blob: all 206 bytes of the Run13 curve accounts now decode, including creator/protocol fees, depth, initial virtual quote reserves, post-completion base/quote amounts, creation slot and tax-exempt creator.
- Historical shorter layouts remain partial. The separate official example curve is 150 bytes and therefore does not expose the later fields; no missing values are defaulted.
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

## Fixture results and remaining coverage

The first eight-mint fixture batch contained one legacy SPL mint and seven Token-2022 mints. All eight mint/freeze authorities decoded as absent. All seven Token-2022 samples had metadata pointer and embedded metadata extensions; both pointer authority and metadata update authority were absent, and each embedded metadata mint matched the mint account. The one legacy SPL sample still needs a Metaplex metadata PDA fixture.

All eight bonding curves were present and decoded as incomplete. There was no migrated PumpSwap pool among these samples. One curve used a non-SOL quote mint. Every curve account was 206 bytes, with 81 trailing bytes still uninterpreted. Full findings are in `research/SECURITY_FIXTURE_FINDINGS_2026-12-28.md`.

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

The first bounded current-state fixture capture is complete. Additional account reads are still required for:
- legacy SPL Metaplex metadata PDA;
- completed-but-not-migrated curve edge case;
- migrated canonical PumpSwap pool, LP mint and vault accounts;
- supported third-party locker examples, if those pools are to be accepted;
- representative Token-2022 extensions beyond metadata pointer/metadata.

The user has approved bounded collection, but the first batch's one-request ceiling has been honored. Before the next batch, define a separate one-request batch or a larger explicit ceiling in its workflow; do not silently expand the first budget. No Session 6 access, new trade history, wallet-history backfill, live trading or signing is required.


The IDL source commit, blob hashes, account lengths and offsets are frozen in `strategy/idl/pump-public-docs.lock.json` and described in `research/PROGRAM_IDL_DECODER_PIN_2026-12-28.md`.
