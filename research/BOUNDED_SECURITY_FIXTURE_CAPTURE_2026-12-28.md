# Bounded security fixture capture — 2026-12-28

## Approval and hard limits

The user approved bounded mainnet account-state capture. This first fixture batch is deliberately capped at:
- **1 Helius JSON-RPC request maximum** (one `getMultipleAccounts`, no retries).
- **8 mint accounts**: one legacy SPL Token mint and seven Token-2022 mints selected deterministically from the existing Run13 launch archive.
- **8 corresponding Pump.fun bonding-curve accounts**.
- **16 account entries maximum** in that one request.
- Finalized commitment, no key rotation, no transaction-history scan, no new trade collection.

The existing Run13 artifact is downloaded from workflow run `52148521337`; it is reused as a source of mint/curve addresses. This does not rerun Run13 or access Session 6.

## Workflow

`.github/workflows/security-fixtures.yml` runs offline decoder tests, downloads the existing Run13 artifact, makes the single bounded Helius request using the repository's existing `HELIUS_API_KEY` secret, decodes the returned account bytes, and uploads raw plus decoded fixtures. The API key is not printed or included in artifacts.

## Decoder scope

`analysis/security_fixture_decoder.py` currently:
- Verifies the account owner is one of the two supported SPL token programs before decoding a mint.
- Decodes base mint supply, decimals, initialized state, mint authority and freeze authority.
- Parses Token-2022 TLV boundaries and preserves every extension's raw type ID and bytes.
- Semantically decodes Token-2022 MetadataPointer (type 18) and TokenMetadata (type 19), including pointer authority/address, update authority, mint binding, name, symbol, URI and additional key/value metadata.
- Marks the mint decode unknown if any extension type is not semantically supported; unknown extension bytes remain preserved.
- Verifies the Pump program owner and bonding-curve discriminator, decodes the stable five-reserve-field prefix and the currently repository-supported appended fields (creator, Mayhem/cashback flags, quote mint, creator fee and two flags), and preserves the remaining appended bytes without assigning unpinned semantics.
- Preserves raw base64 account data and SHA-256 hashes.
- Never returns a security pass/fail or profitability decision.

## What this first capture cannot establish

- Historical authority/extension state at the original launch slot.
- Metaplex metadata PDA and update-authority/mutability for legacy SPL mints (not implemented).
- Whether a completed curve has migrated to a particular PumpSwap pool.
- PumpSwap LP burn proof or third-party LP lock proof.
- Current executable sellability or future fill quality.

A present-day account snapshot is not a historical snapshot. It is suitable for decoder fixtures only. Token-2022 metadata pointer and embedded metadata decoding is now implemented and tested. The next stage is legacy Metaplex metadata, version-pinned Pump curve decoding, and PumpSwap pool/LP verification, then historical account-state sourcing if available.

## Budget enforcement

The capture script contains fixed constants for the request, mint and account ceilings. It issues one HTTP request with no retry. If the archive lacks the required one-legacy/seven-Token-2022 mix, the workflow fails before contacting Helius. If the secret is absent, it fails before contacting Helius.


## Actual capture results

GitHub Actions run `52274597577` completed the single RPC capture. The raw fixture artifact is `pumpfun-security-fixtures-52274597577-1` (artifact ID `18041098671`). Its finalized context slot is `486960762`. The run used exactly one `getMultipleAccounts` request for 16 account entries. A later PR-only workflow re-decoded the same raw artifact with the updated metadata decoder and used zero RPC requests; decoded artifact ID `18042081076`.

Observed across the eight selected mints:
- All eight mint accounts and all eight bonding-curve accounts existed at the snapshot slot and had the expected account-owner programs.
- All eight decoded mint states had no mint authority and no freeze authority.
- Seven Token-2022 mints had exactly the observed MetadataPointer (type 18) and TokenMetadata (type 19) extensions. For all seven, pointer authority and metadata update authority decoded as absent, the metadata pointer pointed to the mint itself, and the embedded metadata mint matched the account address.
- The one legacy SPL mint had no Token-2022 extensions; its Metaplex metadata account was not requested.
- All eight bonding curves decoded with `complete=false`; this sample contains no migrated PumpSwap pool fixture.
- One curve's quote mint was not the repository's SOL sentinel. Its quote asset remains unclassified and must not be included in SOL-only reserve calculations.
- Each curve account was 206 bytes. The decoder interprets the first 125 bytes under the repository's existing field offsets and preserves 81 further bytes as uninterpreted. Those bytes are not evidence of any particular field until an IDL/program version is pinned.

These observations are decoder results, not security certification. They are current state, not launch-time state; they do not prove sellability, liquidity burn/lock, or future tradability.
