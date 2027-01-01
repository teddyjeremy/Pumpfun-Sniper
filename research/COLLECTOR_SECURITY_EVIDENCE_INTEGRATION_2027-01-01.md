# Collector security evidence integration — 2027-01-01

## What changed

1. Added `analysis/build_collector_security_evidence.py`.
   - Converts the collector's decoded raw account snapshots into the existing versioned security-evidence contract.
   - Reuses the pinned security policy and decoder outputs.
   - Preserves mint, launch signature, actual RPC context slot, and actual observation timestamp.
   - Does not infer LP lock, liquidity safety, sellability, creator distribution, or safety from missing accounts.
   - Missing/unsupported evidence remains unknown and the policy abstains.

2. Integrated the adapter into `.github/workflows/collect-latest-point-in-time-evidence.yml`.
   - Collection now runs raw snapshot decoding and then writes `security_evidence.jsonl` into the collection artifact.
   - Added Python compile validation for the adapter.
   - Removed the workflow-file push trigger so editing the workflow does not automatically start a live collection run. Use workflow_dispatch for deliberate collection.

3. Corrected account snapshot observation timestamps in `collector/account-state-snapshot.mjs`.
   - `requested_at` records when the RPC request began.
   - `observed_at` is now assigned when the RPC response is received.
   - The returned `rpc_context_slot` remains the actual context slot reported by Helius.
   - This prevents a slow RPC response from being backdated to the strategy decision time.

## Validation

- Collector/security adapter unit workflow: successful, run [53151676451](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53151676451).
- Full collector validation after timestamp correction: successful, run [53151731508](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53151731508).
- Parsed collector validation after timestamp correction: successful, run [53151731597](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53151731597).
- Real-world replay evidence validation: run [53151731589](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53151731589) was still running at report time.

## Important evidence interpretation

- A security snapshot is usable at a strategy decision only if its actual response observation time and RPC context slot are both no later than that decision boundary. The downstream full eligibility gate enforces this. A later RPC context is not historical state at the earlier decision.
- The security builder can still emit a complete contract-shaped record whose policy result is abstain because liquidity or sellability is not proven. This is intentional.
- The current collector still starts most account snapshots after the first-stage launch decision. Those snapshots will commonly be too late for that decision and must remain excluded. This integration makes the evidence visible and correctly typed; it does not pretend the capture is timely.
- The current market-window tracker reports observed gross native-SOL volume, not USD volume. The repository still has no verified point-in-time SOL/USD conversion plus circulating supply path that can support a $5,000–$10,000 USD market-cap gate. The full eligibility gate must therefore continue to mark those fields unknown.
- Creator/early-wallet attribution, LP lock, exact-size fresh two-sided SDK quotes, size-dependent impact, and executable fill feasibility are not made production-pass merely by this adapter.

## Strategy status

No strategy thresholds were changed. No Run16 research results were promoted. No production-eligible universe was claimed. This work is evidence-pipeline integration and point-in-time integrity hardening only.
