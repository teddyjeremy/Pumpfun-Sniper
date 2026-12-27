# Reserve-chain-ordered matched entry-timing protocol

Date: 2026-12-27

## Purpose

The prior matched entry-timing experiment sorted candidate TradeEvents by local notification receipt elapsed time. That is not a defensible authoritative order for same-slot transactions. This version uses the reconstructed reserve-state chain for same-slot ordering where a linear component establishes a unique order.

## Eligibility window

The provisional screen still uses local receipt elapsed time:
- first-2s observation window: `elapsed_ms <= 2000`;
- candidate observation window: `2000 < elapsed_ms < 10000`;
- candidate slot must be at least the configured wait (2, 4 or 6 slots) after the latest slot observed in the provisional first-2s window.

These are observation-window bounds, not chain execution-time guarantees. No blockTime or transaction_index exists in the archived Parsed Streams records.

## Trigger ordering and execution unit

- Only successful, normal-mode external buys are candidates.
- Candidate TradeEvents are grouped by transaction signature. Multiple same-mint TradeEvents in one transaction count as one trigger transaction.
- Within each transaction, the earliest external-buy TradeEvent in its linear reserve component identifies the trigger position.
- The hypothetical entry occurs only after the trigger transaction completes. The entry quote uses the post-reserve state of the final same-mint TradeEvent from that transaction, not an intermediate instruction state.
- Candidate transactions are ordered by slot. When multiple candidate transactions share a slot, they must all belong to the same linear reserve component and are ordered by reserve-chain position.
- If a candidate transaction cannot be mapped into one linear component, its same-mint events span components, or same-slot candidates belong to different components, the variant abstains rather than guessing.
- The existing 2/4/6-slot wait and first/second/third external-buy variants are retained.

## Fixed execution assumptions

The same assumptions are retained for comparability:
- $1 stake at $58/SOL;
- event-specific protocol + creator fee basis points;
- 100 bps adverse slippage on each side;
- 65,000 lamports network fee per side (still a proxy, not actual per-trade fee coverage);
- first fee-complete later-slot state in the same linear component reaching +8% net TP or -5% net SL;
- unresolved paths remain unresolved;
- per-mint analysis only; portfolio capacity is not applied.

## Interpretation limits

- The receipt-time 2s/10s observation windows remain provisional.
- Reserve continuity orders events only inside connected linear components. Disconnected and isolated events are not ordered; the algorithm abstains when they affect the candidate trigger order.
- Same-slot ordering by reserve continuity is not transaction_index. It is an inferred ordering from exact pre/post reserve-state continuity.
- The reserve model is a constant-product approximation, not an SDK quote or signed transaction simulation.
- Fixed network fee, slippage and no priority-fee / inclusion-latency model remain material execution assumptions.
- Sessions 1–5 are exploratory and not an independent holdout. Session 6 remains sealed.

No Helius calls, new collection, Session 6 access, wallet signing or live trading are part of this experiment.
