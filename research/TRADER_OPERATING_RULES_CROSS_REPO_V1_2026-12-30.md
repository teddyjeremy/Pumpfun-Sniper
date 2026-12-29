# Trader operating rules v1 — cross-repository synthesis — 2026-12-30

**Purpose:** turn the existing experiments into a selective, deterministic trader's playbook. This is not a claim of proven profitability. No live trading or signing is enabled.

## The trade I want to take

I want a young Pump.fun curve where one meaningful buyer starts a move, a second genuinely independent buyer confirms it, the curve moves efficiently rather than merely printing volume, and the early buyers are not immediately distributing. I do not buy the first green candle, the first non-creator buy, or a coin simply because it has many transactions.

The strategy is **two-stage demand confirmation + curve-depth pressure + distribution vetoes**. The absorption and reclaim setups are secondary; the primary setup is the clean early continuation.

## What the other repositories actually taught us

| Prior evidence | Trader interpretation | Decision |
|---|---|---|
| `pumpfun-scalper`: first non-creator buy, 5,114 entries, approximately -$287.87 | Being first is not an edge; first buyer may be an isolated initiator or exit liquidity | Reject first-buy entry |
| `pumpfun-scalper`: multi-buyer early cohort Runs 2–3, +$16.93 across 124 vs single-buyer -$126.04 across 1,751 | Independent buyer confirmation is the clearest positive cross-repo clue, but the positive cohort is small | Keep as a required confirmation hypothesis, not a proven edge |
| `pumpfun-scalper`: 3-transaction confirmation, 24 trades, 6W/18L, -$3.10, PF 0.387 | More transactions / waiting for a generic third transaction does not automatically improve entry | Reject generic 3-tx confirmation |
| `pumpfun-scalper`: Run 27 highest-breadth cohort median forward return -8.18% | Raw breadth can be late, crowded, or full of low-quality participants | Do not require or reward maximum buyer count |
| `pumpfun-paper-trader`: 77 holdout launch-snipe trades showed +$0.0288/trade, equity $2.40→$4.24; 409/746 tokens had no price path and fills were coarse | There may be a narrow launch-window opportunity, but the sample has severe missing-path and fill/survivorship limitations | Use only as support for studying early launch opportunities; do not copy its return as expected edge |
| `pumpfun-paper-trader`: 5-minute momentum was negative | Chasing an already-developed move is dangerous | Do not buy solely on 5m momentum |
| `entry-and-exit`: 389 complete launches; strict impulse/pullback/reclaim+flow produced zero entries; relaxed 34 trades, 8W/26L, -7.38% after illustrative 4% costs | Complex labels and relaxed entries did not create edge; filters were either too strict or economically poor | Do not use generic impulse/pullback/reclaim as primary setup |
| `scalping-bot`: data/infrastructure work, only 10 partial complete samples and none research-ready | Useful decoding and attribution infrastructure, not a trading signal | Reuse infrastructure, not a signal |

The multi-buyer finding is the only prior-repo positive clue worth elevating, and even it conflicts with the later broad-breadth result. Therefore the rule is **two independent, economically meaningful buyers**, not “many buyers”, not “three transactions”, and not a high-breadth score.

## Rule 1 — tradable universe

- Pump.fun bonding curve only for this playbook. A migrated coin is a separate strategy and must not inherit curve rules.
- Token age at decision: 0–300 seconds. No entry after 5 minutes.
- Market-cap context: $5,000–$10,000, using a timestamped SOL/USD conversion.
- Minimum volume must be explicitly configured and measured in a defined window; if missing, skip.
- Avoid tokens with missing/ambiguous mint, curve, quote asset, reserve state, or transaction ordering.
- Historical research may inspect later outcomes, but the live decision must not use future information.

## Rule 2 — do not buy the first buyer

The first non-creator buy is an observation, not an entry.

Wait for:
1. A meaningful initiating buy relative to current virtual SOL reserve and the intended trade size.
2. A second buyer with a distinct wallet identity, not the creator, fee payer, known linked funder, or an obvious same-entity wallet cluster.
3. The second buyer must contribute non-dust economic demand. Its size is assessed against curve depth and quote impact, not a fixed token count.
4. The second buy must occur after the first in a provable transaction order. Same-slot order ambiguity means no confirmation.
5. The reserve price must respond in the expected direction without a disproportionate price impact that makes the entry uneconomic.

Two buyer identities are a confirmation clue, not proof of independence. Funding and timing links lower confidence; do not claim common ownership without evidence.

## Rule 3 — demand must beat available supply

At the proposed decision state:
- Cumulative external net SOL flow > 0.
- Recent-five external-event net SOL flow > 0.
- Recent-five buys > sells.
- Net external flow / post-event virtual SOL reserve > 0.
- The pressure should be material relative to curve depth, but do not hard-code the previously explored 2% as a proven threshold.
- Creator net selling must not be accelerating into the demand.
- Recent sellers must not be overwhelming the buy-side reserve impact.
- The second buyer must add actual demand; two tiny buys after one whale buy do not qualify.

If positive flow is caused almost entirely by one initiator and the second buyer is weak, stay out. The historical candidate cohort often had one initiating buyer; that is exactly why follow-through is required.

## Rule 4 — do not chase

Skip the setup if:
- The token has already exceeded the 5-minute age limit.
- The current quote implies that most of the move has already happened.
- The marginal reserve-price response is deteriorating while buys continue.
- The trade's conservative round-trip quote after fees, slippage and network/priority costs no longer leaves adequate upside.
- A fresh sell quote is unavailable or sellability is not established.

The 1.7x target is an aspiration for opportunity selection, not a promise or a reason to enter. The old 1.5x-in-30-min historical screen is an outcome label for research only; it cannot be used as a live filter because it is future information.

## Rule 5 — creator and wallet vetoes

Skip when there is direct evidence of:
- Creator distribution accelerating into early buyers.
- Early wallets selling into the demand that supposedly confirms the setup.
- The initiating wallet stopping while no independent follow-through appears.
- Repeated linked-wallet distribution supported by actual signer/funder history.
- Unresolved creator identity or attribution conflict.

Do not veto merely because a wallet is new, has a bot-like cadence, or appears in a heuristic cluster. Treat these as risk flags until evidence supports a stronger conclusion. Creator launch identity, current event creator field, signer and fee payer must remain separate.

## Rule 6 — the entry trigger

The primary entry trigger is the **first fresh state after the second independent meaningful buy** where all of the following remain true:

- age and market-cap universe gates pass;
- reserve chain and event order are valid;
- cumulative and recent-five external net flow are positive;
- recent-five buys exceed sells;
- the second buyer's demand is not dust and is not obviously linked to the initiator;
- creator selling is not accelerating;
- the reserve response remains efficient;
- size-specific buy and sell quotes exist;
- conservative net utility is positive after protocol/creator fees, network and priority fees, slippage, latency and failure/no-fill costs;
- security, mint/curve identity and sellability evidence pass.

If the first valid quote arrives after the setup has materially extended, skip rather than chase. Never enter on a stale event.

## Rule 7 — secondary setups

### Post-sell absorption
Only consider after a measured sell burst, an established post-sell low, subsequent ordered states holding that low, follow-on buying that offsets the burst, improving price response per unit of net buying, and a fresh quote. A creator sell crossing alone is not a buy signal. Prior matched crossing audits showed that waiting beyond the creator sell avoided some immediate adverse impact but did not establish positive median successor economics.

### Pullback/reclaim
Only consider after a confirmed impulse, a controlled pullback that holds a structural low, a later ordered reclaim, and renewed positive external flow. A negative spot-price change plus positive recent-five flow is not enough. This remains lower priority because prior proxy cohorts were small and weak.

Do not combine these secondary setups into the primary entry trigger. Each needs its own event sequence.

## Rule 8 — exit like a trader

The exit is based on thesis failure and supply/demand deterioration, not a timer.

Exit priority:
1. Security, sellability, route or venue emergency.
2. Structural failure: post-entry swing low breaks and ordered selling confirms it.
3. Demand failure: the recent-five external net flow turns non-positive after the position is open, with a fresh position-bound sell quote.
4. Creator/early-wallet distribution accelerates and the original demand thesis is no longer holding.
5. If none occurs, hold and continue observing; do not force a maximum holding time.

The existing five-event/non-positive-flow trigger is a research baseline, not a guaranteed executable fill. The trigger must be followed by a fresh sell quote and actual fill evidence. No fixed take-profit, stop percentage, trailing percentage, or two-sell rule is promoted because prior tests did not establish stable net results.

## Rule 9 — portfolio discipline

- No fixed trade quota. Zero trades is correct when no setup qualifies.
- One position per mint; do not average down into a broken thesis.
- Limit simultaneous exposure and reserve capital before entry.
- Size from conservative executable loss/impact and portfolio risk, not conviction language.
- If data is missing, conflicting or stale, skip. Do not relax gates to create activity.

## Final decision card

**BUY candidate only when:** young curve + $5k–$10k cap + two independent meaningful buyers + positive depth-normalized and recent-five net flow + buys exceed sells + no creator/early-wallet distribution + efficient reserve response + fresh two-sided quotes + positive conservative net economics + historical security/sellability pass.

**WATCH:** first meaningful buyer has appeared, but independent confirmation or quote/economic confirmation is not yet present.

**SKIP:** first-buy-only, generic three-transaction confirmation, one-wallet spike without follow-through, accelerating creator/early-wallet selling, late/extended move, broken reserve chain, missing safety evidence, missing sell quote, or negative/unknown net economics.

**Current confidence:** the two-independent-buyer plus depth/flow confirmation is the best trader-oriented hypothesis carried forward from the cross-repository evidence. It is not proven profitable: the positive cohort is small, broad-breadth results conflict, and current Pumpfun-Sniper reserve proxies are not executable PnL. Keep this as the frozen primary candidate rule for the next selective replay; do not run another broad threshold sweep.
