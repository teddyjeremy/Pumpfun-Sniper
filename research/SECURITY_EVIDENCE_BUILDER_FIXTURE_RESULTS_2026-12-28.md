# Run13 security evidence builder results — 2026-12-28

## Re-decode and evidence artifact

- PR-only workflow run: `52286369119` (latest re-decode)
- Artifact: `pumpfun-security-fixtures-decoded-52286369119-1` (artifact ID `18045353447`)
- Source raw fixture: capture run `52281661712`, artifact `18044821311`
- Snapshot context slot: `486973221`
- Re-decode and evidence construction made zero RPC requests. The capture step was skipped; this reused the existing raw fixture.
- 17 decoded account-role items produced 8 launch-level evidence records.
- All 8 records passed the Python evidence-contract validator.
- Policy decisions: 8 abstain, 0 eligible, 0 reject.

## Per-check results

| Check | Pass | Unknown | Interpretation |
|---|---:|---:|---|
| Mint authority | 8 | 0 | No mint authority in these current snapshots |
| Freeze authority | 8 | 0 | No freeze authority in these current snapshots |
| Token program | 8 | 0 | SPL Token or Token-2022 owner verified |
| Token extensions | 8 | 0 | Current extension sets fully decoded and allowlisted |
| Metadata authority | 8 | 0 | Legacy Metaplex or Token-2022 metadata bindings/immutability passed |
| Bonding curve | 7 | 1 | Seven full-layout native-SOL curves with verified PDA; one non-SOL quote mint abstained |
| Migration | 8 | 0 | All eight are verified not migrated at this observed slot from full curve PDA/layout, `complete=false`, and positive real token reserves |
| Liquidity | 0 | 0 | `not_applicable` for all eight because their curves are verified pre-migration; no LP disposition is claimed |
| Liquidity | 0 | 8 | No verified LP burn/lock disposition in this snapshot |
| Sellability | 0 | 8 | No executable sell simulation was performed |

The single non-SOL curve belongs to mint `FPFyYbGb6HDUpzQhocpKkDpaMRGpuR57qrwsPHCPJ3zH`; its quote mint is `29G8UUE2HLJedHpjUmirfPurscr4ogf7Dn47YPRMpump`. Its bonding-curve PDA matches and its 206-byte layout decodes, but the policy intentionally does not mix non-SOL quote reserves into native-SOL curve checks.

## Decision

All eight records correctly abstain. The policy now verifies pre-migration state at this observed slot and marks pre-migration LP liquidity not applicable; it still does not claim LP burn/lock disposition. Sellability remains unknown for all eight because no executable sell simulation was performed. An evidence record being contract-valid means its source/status/time shape is complete; it does not mean the mint is security-cleared.

The snapshot is current state at slot `486973221`, not historical launch-time state. It cannot prove what these properties were at entry. No live trading, wallet signing, historical trade replay, new RPC collection or Session 6 access occurred during this PR-only re-decode.


## Latest CI validation

- Security evidence contract workflow `52286369068`: success; 73 security contract/schema/decoder/policy/builder tests passed, including PumpSwap migration PDA reference comparison and migration-proof policy tests.
- Validate collector push run `52286366146`: success; 332 repository tests passed (5 skipped), plus Node syntax and parser checks. Archived Run13 replay/collection steps were skipped.
- PR-only security fixture re-decode run `52286369119`: success; 17 account-role items, 8 contract-valid records, 8 abstain, 0 RPC requests. All eight migration checks pass as `not_migrated`; liquidity is `not_applicable`; sellability remains unknown. Seven curve checks pass and one non-SOL curve remains unknown.
- Other PR fixture workflows reused existing artifacts; their RPC capture/history steps were skipped. No additional Helius request was made.
