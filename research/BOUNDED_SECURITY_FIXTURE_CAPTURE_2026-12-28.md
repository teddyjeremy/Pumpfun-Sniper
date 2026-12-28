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
- Parses Token-2022 TLV boundaries and preserves every extension's raw type ID and bytes. Extension semantics are deliberately not guessed.
- Verifies the Pump program owner and bonding-curve discriminator, decodes the stable five-reserve-field prefix and completion flag, and preserves all appended bytes without assigning unpinned semantics.
- Preserves raw base64 account data and SHA-256 hashes.
- Never returns a security pass/fail or profitability decision.

## What this first capture cannot establish

- Historical authority/extension state at the original launch slot.
- Metadata update authority/mutability (Token-2022 metadata extension and Metaplex PDA decoders are not yet implemented).
- Whether a completed curve has migrated to a particular PumpSwap pool.
- PumpSwap LP burn proof or third-party LP lock proof.
- Current executable sellability or future fill quality.

A present-day account snapshot is not a historical snapshot. It is suitable for decoder fixtures only. The next stage is versioned extension/metadata decoding and PumpSwap pool/LP verification, then historical account-state sourcing if available.

## Budget enforcement

The capture script contains fixed constants for the request, mint and account ceilings. It issues one HTTP request with no retry. If the archive lacks the required one-legacy/seven-Token-2022 mix, the workflow fails before contacting Helius. If the secret is absent, it fails before contacting Helius.
