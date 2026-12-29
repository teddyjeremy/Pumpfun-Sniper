# Official Pump SDK Read-Only Quote Harness — 2026-12-29

## Implementation

The repository now has a read-only Node.js harness at `tools/pump-sdk-quote-harness/`, pinned to `@pump-fun/pump-sdk@4.3.2`.

It derives the bonding-curve PDA and fetches mint, curve, Global and FeeConfig in one `getMultipleAccountsInfoAndContext` call. All four account records therefore share one confirmed bank context and slot. It decodes each account with `PUMP_SDK.decodeBondingCurve`, `decodeGlobal` and `decodeFeeConfig`, then uses the official SDK's fee-aware quote functions:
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

No private key, signer, transaction builder, simulation submission, or send method is used. The placeholder user is the zero public key and is only used for SDK state fetching.

## Important limits

This harness is deliberately a live quote observation tool, not a trading quote service:
- It supports only active, native-SOL-quoted, non-cashback bonding curves.
- It rejects completed curves rather than trying to quote migration or PumpSwap.
- Mint, curve, Global and FeeConfig are read in one context-pinned account batch; raw account SHA-256 hashes and the context slot are recorded.
- A curve whose creation slot equals the snapshot slot is rejected because Block0 treatment depends on the actual transaction slot and signer exemption. Older curves with a known creation slot can be quoted without this same-slot tax ambiguity.
- A sell amount is quoted independently against the current curve state. It is not represented as the exit quote for tokens acquired by the buy in the same output.
- SDK quote math does not establish inclusion, simulation success, account rent, priority fees, realized slippage or fill.
- The output always has `execution_cost_evidence_complete=false` and `strategy_authorization=false`.

Therefore the output is not accepted by the strict quote-evidence validator and cannot open the integrated strategy's execution-cost gate.

## Why this is the right next stage

The official SDK exposes dynamic fee-aware buy and sell quote helpers, including current fee configuration and market-dependent fee tiers. This replaces the repository's constant-product approximation for live quote observation. The quote state is now decoded from one coherent confirmed bank context, rather than stitched together from separate RPC reads.

The next required stage is a coherent, context-pinned state reader (one bank context for mint, curve, Global and FeeConfig), followed by quote-vs-simulation reconciliation. Only then should a size-specific round-trip cost model be considered. A same-state sell mark must never be treated as the post-buy exit value.

## References

- Official SDK package and API: https://www.npmjs.com/package/@pump-fun/pump-sdk
- Official Pump v2 instruction semantics: https://github.com/pump-fun/pump-public-docs/blob/main/docs/instructions/PUMP_SWAP_TRADE_V2.md
