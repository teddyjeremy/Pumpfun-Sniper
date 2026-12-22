# Coordinated wallet relationships and buy-sequence audit — first 10 seconds

Date: 2026-12-22  
Dataset: existing replay artifact `17475553911` (no new collection)  
Scope: normal-mode launches only; Mayhem excluded; successful decoded TradeEvents in the first 10 seconds; creator excluded using launch creator identity where available. Timing is local confirmed-notification receipt time, not exact chain execution time.

## Questions

1. Do recurring co-buyers behave similarly enough to suggest a relationship?
2. Do they fund one another, or receive funds from the same source in the observed tape?
3. Do they buy in the same size, add to positions, or sell in a consistent order?
4. Can the available data prove common ownership or coordination?

## Results

### Recurring pair behaviour

The reconstructed tape contains 3,628 distinct wallet pairs that both bought the same mint within the first 10 seconds on at least three launches. These pairs account for 16,399 pair-launch observations.

A subset is repeatedly tightly synchronised. Examples among the strongest recurring pairs include:

- `2cuDdUkdHDNmTbst3VU78URXhscwRpev5yLLQxXuQ7Yo` + `FaNaUysvKBbfoRAhu7P7R5wPfHe7PaCXs9xy5LgLj3gu`: 10 shared launches; median first-buy receipt gap 1ms; 100% of observed appearances in the same slot; median smaller/larger first-buy SOL ratio 0.89.
- `6aZvwB4irPdz5z8HiiS6FbYSKZdUzV3n37S2ijuhUcwa` + `FaNaUysvKBbfoRAhu7P7R5wPfHe7PaCXs9xy5LgLj3gu`: 9 shared launches; median gap 1ms; 100% same slot; median size ratio 0.91.
- `2cuDdUkdHDNmTbst3VU78URXhscwRpev5yLLQxXuQ7Yo` + `6aZvwB4irPdz5z8HiiS6FbYSKZdUzV3n37S2ijuhUcwa`: 9 shared launches; median gap 2ms; 100% same slot; median size ratio 0.86.

These are high-priority candidates for a deeper wallet-history check. The three wallets above also form a recurring tightly synchronised trio in this sample. However, same-slot timing is not transaction ordering: transaction indexes and bundle metadata are unavailable. Similar purchase sizes can result from a shared bot template, copied settings, common execution infrastructure, or coincidence; they do not prove a common controller.

Other recurring pairs are much less synchronised. For example, the most frequent pair in the sample appeared together on 46 launches but had a median first-buy gap of 620ms and only 20% of appearances within 100ms. Repeated co-occurrence alone is therefore a weak relationship indicator.

### Buy-size and repeated-buy behaviour

Across 4,691 observed first buys, median first-buy size was approximately 0.209 SOL and the 90th percentile was approximately 1.412 SOL. There were 694 later buy events by wallets that had already bought the same mint; their median size was approximately 0.247 SOL and their 90th percentile approximately 0.893 SOL.

The tape contains 439 wallet-mint cases with more than one buy. Most had exactly two buys (312 cases), with smaller numbers making three or more. This confirms that some wallets scale in or re-enter during the 10-second window, but the present summary does not establish a single standard add-on pattern.

The repeated pair examples above show similar first-buy sizes in some cases. This should be treated as a descriptive fingerprint, not evidence of common funding or ownership.

### Observed funding links

I inspected `native_transfers` in the recorded launch-window transactions and matched transfer endpoints against external buyers in the same mint.

- Direct native transfers from one observed external buyer to another observed external buyer: 0.
- Observed source wallets that sent native SOL to two or more distinct external buyers in the same launch window: 0.
- Distinct source wallets observed: 1,605; distinct source-to-buyer wallet pairs: 1,605; source-wallet/mint edges: 1,901.

This is a narrow negative result. The data only contains transactions admitted into the launch window. It does not contain the wallets' earlier funding histories, exchange withdrawals, off-window transfers, or complete wallet histories. It therefore cannot establish that the wallets are unrelated. The common-funder question remains unresolved until we retrieve pre-launch funding ancestry for the candidate wallets.

### Sell sequence and inventory limitations

The current transaction tape can identify first observed sells and later buys/sells, but it cannot provide a fully reliable token-account balance history for every wallet. Event-derived inventory estimates can be wrong when events are missing, ordering is ambiguous, or the wallet buys again after the first buy. A same-slot sell order cannot be established without transaction indexes.

Accordingly, this audit does not claim that a recurring pair shares an owner, sells as a unit, or follows a leader. A proper leader/follower test needs ordered transaction metadata and wallet-level token balance changes.

## Interpretation

The evidence supports three different categories:

1. **Strong repeated synchrony:** pairs or trios that recur across launches with near-simultaneous same-slot first buys and similar purchase sizes. These deserve funding-history investigation.
2. **Repeated co-buyers without stable timing:** wallets that often appear on the same launches but enter at different times. This can reflect common interest in popular launches rather than a relationship.
3. **Same-wallet scaling:** a wallet makes multiple buys after its first entry. This is a separate behaviour from multiple wallets coordinating.

No category is proof of common ownership. The current launch-window transfer data provides no direct common-funder evidence.

## Next required evidence

To test whether the strongest candidates are actually related, collect or query full wallet history before the launch:

- SOL transfers into each candidate wallet, with sender, receiver, amount, signature and timestamp.
- Common funders and common upstream funders, with a minimum material-transfer threshold to avoid treating rent refunds or dust as funding.
- Whether one wallet repeatedly funds another shortly before their shared launches.
- Token-account creation and fee-payer overlap, where available.
- Repeated transaction co-occurrence and exact transaction ordering from a source that exposes transaction indexes or bundle metadata.
- Full token balance deltas to distinguish first entry, add-on buys, partial exits and full liquidation.

Use a time-bounded pre-launch funding window (for example 7 days) and test sensitivity at 1, 3 and 7 days. A shared exchange hot wallet or service wallet is not sufficient by itself; common funding must be traced to a more specific upstream source and corroborated with repeated behaviour.

## Decision

Do not label any wallet pair or trio as insiders or commonly owned. Do not add wallet-cluster entry rules to the strategy. Keep the three high-synchrony wallets as candidates for an external funding-history investigation. Any future trading test must still be evaluated on the first 10 seconds with realistic $1 curve fills, latency, costs, failed transactions and sellability.
