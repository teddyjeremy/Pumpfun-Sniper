# Sequential first-10s feature pipeline v0.4 — 2026-12-23

The feature builder emits causal snapshots every 500ms from 500ms through 10s.
Each snapshot includes only rows whose local notification elapsed_ms is no
later than the snapshot. Features include reserve-normalized buy/sell/net flow,
buyer breadth, HHI-derived effective buyers, top-buyer concentration, flow
acceleration/decay, creator net selling, reserve-derived price change/reclaim,
and data-quality coverage.

Same-slot buyer breadth is deliberately a lower bound: only buyers represented
in linear exact reserve-transition chains are counted. Price change is computed
inside the largest linked component only; disconnected reserve states are not
stitched. Creator activity is separate from external flow.

Wallet recurrence is explicitly disabled in this first implementation because
the compact trade-event schema does not prove launch chronology. It must only
be enabled after sorting by authoritative launch notification time and carrying
wallet history strictly forward across earlier launches. No wallet identity
recurrence is inferred from unordered file iteration.

Important caveat: elapsed_ms is local notification receipt time, not exact
execution time. Snapshots are causal in information availability, not chain
execution chronology. This distinction must remain in all evaluation reports.

Run:
python analysis/dynamic_first10_features.py --trade-events <dir>/trade_events.jsonl \
  --reserve-chains <dir>/reserve_chains.jsonl --output <dir>/dynamic_features.jsonl

This is feature extraction only. It does not create trade labels, entry decisions,
or P&L. Join to regime experts after session normalization and a chronological
walk-forward split. Research/paper simulation only.
