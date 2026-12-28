# Run13 Metaplex metadata fixture findings — 2026-12-28

## Capture provenance

- Workflow run: `52281661712`
- Artifact: `pumpfun-security-fixtures-52281661712-1` (artifact ID `18044821311`)
- Capture context slot: `486973221`
- Exactly one Helius `getMultipleAccounts` request; 8 mints and 17 accounts (8 mints, 8 bonding curves, 1 Metaplex metadata PDA).
- No retries, pagination, key rotation or transaction-history calls.
- This is a present-day finalized snapshot, not the mint's launch-time state. The selected legacy SPL mint's launch slot was `486696060`; its current snapshot cannot prove what authorities or metadata flags were at launch.

## Selected legacy SPL mint

- Mint: `26YvJoh7AJwub2RC68fw5fd6epmfvfBwRaZ3aqDvGsZf`
- Bonding curve: `4E3GEwgCFbYcZuzsqznMzHEXTreREey2RPSjvkVGWQN2`
- Metaplex metadata PDA: `FeP1Hgg3pLfrDPmAQqHM4jxEELzKEvb6xAe77vAzA7eU`
- Token program: original SPL Token program.
- Mint authority: none at snapshot.
- Freeze authority: none at snapshot.
- Mint supply: `1000000000000000` raw units, 6 decimals.
- Bonding curve: full 206-byte pinned IDL layout; `complete=false`; native-SOL sentinel quote mint; positive virtual SOL and real token reserves. Curve PDA derivation is not yet independently verified by this capture path.

## Metaplex MetadataV1 decode

The new decoder returned `status=decoded` and verified all three bindings:

1. Account owner is the canonical Metaplex Token Metadata program.
2. The observed metadata account address equals the PDA derived from `["metadata", metadata_program_id, mint]`; bump `253`.
3. The embedded metadata mint equals the requested SPL mint.

Decoded fields:
- Name: `Angry Toast`
- Symbol: `TOAST`
- Metadata URI: `https://paste.rs/uFyOI`
- `is_mutable=false`
- Update authority remains populated: `TSLvdd1pWpHVjahSpsvCXUbgwsL3JAcvokwaKt1eokM`
- Seller fee basis points: `0`
- Primary sale happened: `false`

The immutable flag is the relevant metadata-mutation control here; a populated update-authority field is not equivalent to mutable metadata when `is_mutable=false`. The decoder consumes the stable prefix through `is_mutable` (362 bytes) and preserves 245 remaining bytes without interpreting newer optional fields. Those bytes remain unknown, not silently accepted.

## Interpretation and limitations

- This single current-state example demonstrates that the Metaplex PDA derivation and MetadataV1 prefix decoder work against an actual account returned by Helius, not only synthetic test bytes.
- It supports a metadata-authority policy pass for this snapshot only. It does not establish a complete security pass: curve PDA verification, entry-time historical state, all account/extension checks, migration/liquidity disposition and sell simulation are separate requirements.
- The metadata account was fetched in the same bounded RPC request as the existing mint and curve accounts. No separate RPC call was made for the PDA.
- No trade-event collection, replay, live trading, wallet signing or Session 6 access occurred.

## Re-decode

The PR-only security-fixture workflow now downloads this exact artifact and re-decodes it using the current decoder. That path uses no RPC. It reports the number of Metaplex metadata roles and whether every such role has a verified PDA match.
