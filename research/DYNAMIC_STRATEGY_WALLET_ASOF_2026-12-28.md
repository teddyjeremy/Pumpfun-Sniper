# Strict-slot wallet intelligence join — 2026-12-28

This module adds a point-in-time wallet-history context join for the paired chain decisions.

## Ordering contract

- Only successful normal-mode native-SOL quote TradeEvents are indexed.
- A wallet event is considered prior only when its slot is strictly lower than the decision slot.
- Every event in the same slot as the decision is excluded because the archive has no usable transaction index for global same-slot ordering.
- Later slots are excluded.
- Prior creator launches use the same strict-lower-slot rule and exclude the current mint's own launch record.
- "No prior archive history" is not labelled "new wallet"; the archive may not contain the wallet's earlier activity.

## Wallet context

For each decision, the output reports the prior-history coverage of the external wallets observed in that mint's causal chain prefix, including:
- prior trade count, buys, sells and SOL flow aggregates, with current-mint activity separated from cross-mint history;
- share of prior-history wallets with multi-mint participation, sell-heavy activity or prior TradeEvent creator-role observations;
- prior launch count for the declared launch creator, excluding the current mint;
- explicit coverage and missing-history semantics.

This is descriptive point-in-time context, not a wallet-quality score. Gross SOL flow is not PnL. Creator-role observations do not prove beneficial ownership. No wallet is called profitable, skilled, insider or bot from this dataset alone.

## Current limitation

The first integration uses Run 13's archived TradeEvents and launch records. It does not yet join the raw-transaction funding graph. That graph is based on a partial raw transaction subset, so any future funding link must retain evidence coverage and strict pre-decision slot ordering rather than treating missing edges as no relationship.

The output is not wired to the strategy contract or utility estimator. Incremental value must be tested against the paired flow features on chronological later-session holdouts before wallet context can affect entry decisions.


## Denominator clarification

Wallet summary metrics now expose their actual coverage denominator in the field names. Means computed from indexed profiles are explicitly labelled `per_indexed_external_wallet`; multi-mint shares are labelled `among_indexed_wallets`; sell-heavy and creator-role shares are labelled `among_cross_mint_history_wallets`. The record also reports `indexed_external_wallet_count` alongside the full observed `external_wallet_count`. This avoids implying that an external wallet absent from the archive index was observed with zero prior activity.
