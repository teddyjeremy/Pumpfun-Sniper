# Pump.fun migration transaction and LP burn proof — 2026-12-28

## Source and capture boundary

- Pool: `GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J`.
- Base mint: `7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump`.
- Derived bonding curve: `3MUkKMbuornHohtAtzrToSzqkj1gEEhQqYVz8sZnmQg1`.
- Earliest-transaction query: Helius `getTransactionsForAddress`, ascending, limit 100, one request, no pagination.
- Workflow run: `52277681048`; artifact ID: `18041398590`.
- The result contained 100 transactions and a pagination token, so older/later pages exist. No further page was requested.

## Definitive migration transaction

| Field | Value |
|---|---|
| Signature | `3xP4ZANkJexrT75PmWKEAA5bjhNnzJcK6JkV1pxwkHJZmMtt4KpB9tj3aw9fK6N7wRCCPGakkzYzhB76TRLXPGHN` |
| Slot | 330,423,899 |
| Block time | 2025-03-31 17:27:39 UTC |
| Transaction result | Success (`meta.err = null`) |
| Pump.fun program | `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P` |
| PumpSwap program | `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA` |
| Pool account | `GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J` |
| LP mint | `6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH` |

The successful transaction's logs and inner instructions show:
1. Pump.fun instruction: `Migrate`.
2. PumpSwap instruction: `CreatePool`.
3. Token-2022 instruction: `MintTo` for the LP mint.
4. Token-2022 instruction: `Burn` for that same LP mint and the same temporary LP token account.

The Token-2022 instruction data decodes as:
- `MintTo`: instruction tag `7`, amount `4,193,388,284,700` raw LP units.
- `Burn`: instruction tag `8`, amount `4,193,388,284,700` raw LP units.

The mint and burn amounts are exactly equal. The LP mint address in both instructions is the same LP mint later read from the Pool account. This is transaction-level evidence that the canonical Pump.fun migration minted the LP tokens to the migration flow and burned that exact amount in the same successful migration transaction.

## Reconciliation with current pool and mint state

| Quantity | Raw units |
|---|---:|
| Migration MintTo amount | 4,193,388,284,700 |
| Migration Burn amount | 4,193,388,284,700 |
| Pool account recorded `lp_supply` | 4,194,352,106,721 |
| Current LP mint supply | 919,287,139 |
| Pool recorded supply minus current supply | 4,193,432,819,582 |
| Pool recorded supply minus migration burn | 963,822,021 |
| Residual after subtracting current supply | 44,534,882 |

The migration transaction proves the specific 4,193,388,284,700-unit mint/burn pair. The current Pool `lp_supply` and mint supply differ by 4,193,432,819,582 raw units. The 44,534,882 residual after accounting for the migration burn is not attributed here; later direct burns, pool-account semantics, or other supply changes require transaction-level attribution before drawing a more specific conclusion.

The current LP mint supply of 919,287,139 raw units is fully reconciled to five Token-2022 token accounts at the later snapshot slot. Four have zero; one key-controlled wallet authority holds all 919,287,139.

## Linkage cross-check

The separate finalized account snapshot found:
- Pool index `0`.
- Pool base mint equals the Pump.fun curve mint.
- Curve `complete=true`.
- Pool `coin_creator` equals the bonding-curve creator.
- Curve's default SOL quote sentinel corresponds to PumpSwap's wrapped-SOL quote mint.

Together with the successful transaction's explicit `Migrate` and `CreatePool` instructions, this confirms the pool is linked to the Pump.fun migration flow; it is no longer merely an inference from account shape.

## What is now proven and what is not

**Proven by the captured transaction/state:**
- The Pump.fun curve migrated through a successful transaction containing `Migrate`.
- PumpSwap `CreatePool` ran for the documented pool.
- The LP mint was minted and an equal amount was burned in that same transaction.
- The current outstanding LP mint supply is entirely held by one key-controlled token-account authority in the later snapshot.

**Not proven:**
- Beneficial identity of the signing wallet.
- Attribution of every raw-unit difference between Pool `lp_supply` and current LP mint supply.
- Whether any future pool LP additions/withdrawals can change balances.
- Any claim about the safety or profitability of the base token.
- Actual sell execution or future liquidity.

No transaction was submitted. This work only reads historical public transactions and finalized account state.
