# Run13 security evidence builder results — 2026-12-28

## Re-decode and evidence artifact

- PR-only workflow run: `52282744576`
- Artifact: `pumpfun-security-fixtures-decoded-52282744576-1` (artifact ID `18044137729`)
- Source raw fixture: capture run `52281661712`, artifact `18044821311`
- Snapshot context slot: `486973221`
- Re-decode and evidence construction made zero RPC requests.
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
| Migration | 0 | 8 | Not proven by this account-only snapshot |
| Liquidity | 0 | 8 | No verified LP burn/lock disposition in this snapshot |
| Sellability | 0 | 8 | No executable sell simulation was performed |

The single non-SOL curve belongs to mint `FPFyYbGb6HDUpzQhocpKkDpaMRGpuR57qrwsPHCPJ3zH`; its quote mint is `29G8UUE2HLJedHpjUmirfPurscr4ogf7Dn47YPRMpump`. Its bonding-curve PDA matches and its 206-byte layout decodes, but the policy intentionally does not mix non-SOL quote reserves into native-SOL curve checks.

## Decision

All eight records correctly abstain. This is the expected outcome: the builder proves several account-level properties but does not infer migration, liquidity disposition or sellability. An evidence record being contract-valid means its source/status/time shape is complete; it does not mean the mint is security-cleared.

The snapshot is current state at slot `486973221`, not historical launch-time state. It cannot prove what these properties were at entry. No live trading, wallet signing, historical trade replay, new RPC collection or Session 6 access occurred during this PR-only re-decode.
