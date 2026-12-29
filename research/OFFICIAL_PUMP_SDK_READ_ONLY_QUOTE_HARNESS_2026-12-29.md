# Official Pump SDK Read-Only Quote Harness — 2026-12-29

## Implementation

The repository has a read-only Node.js harness at `tools/pump-sdk-quote-harness/`, pinned to `@pump-fun/pump-sdk@4.3.2`.

It derives the bonding-curve PDA and fetches mint, curve, Global and FeeConfig in one `getMultipleAccountsInfoAndContext` call. All four account records therefore share one confirmed bank context and slot. Before decoding, it verifies:
- Mint owner is the legacy SPL Token program or Token-2022.
- Bonding curve and Global are owned by the official Pump program.
- If present, FeeConfig is owned by the official Pump Fees program.

It then decodes each account with `PUMP_SDK.decodeBondingCurve`, `decodeGlobal` and `decodeFeeConfig`, and uses the official SDK's fee-aware quote functions:
- `getBuyTokenAmountFromSolAmount`: token output for a specified SOL-lamport budget.
- `getBuySolAmountFromTokenAmount`: exact quote cost for the computed token amount (rounding cross-check).
- `getSellSolAmountFromTokenAmount`: quote output for an independently specified token amount.

Usage:

```bash
cd tools/pump-sdk-quote-harness
npm install
SOLANA_RPC_URL="https://your-read-only-rpc" npm run quote -- --mint <MINT> --buy-lamports 100000000
SOLANA_RPC_URL="https://your-read-only-rpc" npm run quote -- --mint <MINT> --sell-token-units 1000000000
```

No private key, signer, transaction builder, simulation submission, or send method is used. The reader is read-only.

## Important limits

This harness is deliberately a live quote observation tool, not a trading quote service:
- It supports only active, native-SOL-quoted, non-cashback bonding curves. Native SOL is represented on Pump curves by the System Program quote-mint address (`11111111111111111111111111111111`); wrapped SOL (`So11111111111111111111111111111111111111112`) is also accepted. Other quote mints remain unsupported.
- It rejects completed curves rather than trying to quote migration or PumpSwap.
- Mint, curve, Global and FeeConfig are read in one context-pinned account batch; raw account bytes (base64), owners, SHA-256 hashes and the context slot are recorded. The workflow also attempts to fetch the blockhash for that exact slot; if the RPC cannot provide it, the output records an explicit unavailable status.
- Account owner checks run before SDK decoding. The quote-mint gate accepts both Pump native-SOL encodings (System Program and wrapped SOL), rather than rejecting the System Program mint used by the historical archive.
- A curve whose creation slot equals the snapshot slot is rejected because Block0 treatment depends on the actual transaction slot and signer exemption. Older curves with a known creation slot can be quoted without this same-slot tax ambiguity.
- A sell amount is quoted independently against the current curve state. It is not represented as the exit quote for tokens acquired by the buy in the same output.
- SDK quote math does not establish inclusion, simulation success, account rent, priority fees, realized slippage or fill.
- The output always has `execution_cost_evidence_complete=false` and `strategy_authorization=false`. The four raw account records make the quote math reproducible offline; they do not supply historical pre-trade state, actual fill evidence or complete execution costs.

Therefore the output is not accepted by the strict quote-evidence validator and cannot open the integrated strategy's execution-cost gate.

## Next required evidence

The next stage is not another quote-only feature. It is historical reconciliation: replay archived reserve transitions, calculate the official SDK quote from the exact pre-state, and compare it with the transaction's decoded actual token/lamport deltas and fee fields. Only matched, identity-verified examples can calibrate quote error and realized execution cost. After that, use a controlled simulation or read-only live observation to measure account rent, compute budget, priority fee and slippage. Do not fit thresholds on the same candidate cohort used to report results.

A same-state sell mark must never be treated as the post-buy exit value.

## References

- Official SDK package and API: https://www.npmjs.com/package/@pump-fun/pump-sdk
- Official Pump v2 instruction semantics: https://github.com/pump-fun/pump-public-docs/blob/main/docs/instructions/PUMP_SWAP_TRADE_V2.md
