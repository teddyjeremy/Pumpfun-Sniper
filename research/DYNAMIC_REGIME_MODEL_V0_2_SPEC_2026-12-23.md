# Dynamic regime model v0.2 — session-adaptive mathematical rules

Status: design specification; research and paper simulation only. No live execution.

## Correct objective

The system is not trying to discover one universal set of thresholds. It must estimate the current session's environment, infer each launch's evolving state, and select a decision policy whose parameters adapt to those conditions.

The first-10-second limit is strict. Every feature at decision time t must use only events observed by t. Wallet-history features may use only launches completed before the current launch. No future events, future outcomes, or full-session statistics may leak into a decision.

## Architecture

Three layers operate together:

1. Session context: estimates the current activity, volatility, concentration, flow and data-quality environment from launches observed so far.
2. Launch state: estimates the current coin's latent regime from its sequential first-10-second tape.
3. Policy mixture: combines regime-specific entry/exit policies using regime probabilities and uncertainty, and abstains when expected utility is not sufficiently positive.

This is a mixture-of-experts with a context-dependent gating model, not a fixed threshold list.

## A. Session context

For session-observable metric j, maintain a causal robust baseline from prior eligible launches only:

- location: rolling median m_j(t)
- scale: 1.4826 * rolling MAD_j(t) + epsilon
- standardized value: z_j(t) = clip((x_j(t)-m_j(t))/scale_j(t), -4, 4)

Use bounded windows or exponentially weighted quantiles; never calculate a session baseline from future launches in the same run.

Candidate context dimensions:
- launch arrival rate and event rate;
- first-2s and first-10s flow distributions;
- reserve-normalized volatility and price impact;
- buyer count and wallet concentration distributions;
- creator-sell incidence;
- reserve-chain coverage and event completeness.

The session vector C_t contains these robust z-scores plus data-quality indicators. Low data quality is not a bearish market regime; it is reduced confidence and a reason to abstain.

## B. Launch state features

At each causal checkpoint (500ms, 1s, 1.5s, 2s, then every new event up to 10s), calculate:

- net external flow divided by current virtual SOL reserve;
- buy and sell flow separately divided by reserve;
- unique external buyers and new-buyer arrival rate;
- HHI and effective buyer count 1/HHI;
- top-1 and top-3 buyer shares;
- creator net flow and creator sell indicator;
- flow acceleration and sell acceleration;
- reserve-derived return and price impact per unit net flow;
- event inter-arrival median / dispersion;
- same-slot batch size and signature diversity, only where transaction ordering is actually known;
- wallet recurrence / co-buy evidence from prior launches only;
- reserve-chain continuity and quoteability confidence.

Do not use receipt-time ordering to invent transaction order. If multiple signatures share an unresolved receipt-time bucket, represent the bucket as a set or interval.

## C. Regime gating

Candidate latent regimes:
- organic expansion;
- coordinated accumulation;
- whale-led impulse;
- second-wave continuation;
- exhaustion / distribution;
- uncertain / unclassified.

Use a probabilistic gate, not hard if/else labels:

P(z=k | x_t, C_t) = softmax_k(a_k + b_k^T x_t + d_k^T C_t).

For small data, initialize interpretable rule-based experts and fit/calibrate the gate only on training sessions. Do not fit a large neural model to three small sessions. Keep an explicit unknown state when the maximum regime probability is low or entropy is high.

Regime descriptions are hypotheses. For example, coordinated accumulation requires repeated independent-wallet evidence and follow-through; multiple wallets alone do not establish common ownership or coordination.

## D. Adaptive policy experts

Each regime k has a policy expert pi_k that estimates:
- entry utility;
- exit hazard / adverse-flow risk;
- expected holding horizon;
- probability of reaching TP before SL;
- execution/data-quality confidence.

Policy parameters are conditioned on both coin state and session context. Example:

U_k(t) = p_TP,k(t) * G - p_SL,k(t) * L - c_fee(t) - c_slippage(t) - c_gap(t)

where G and L are scenario payoffs, and c_gap captures discontinuity / non-executable exit risk. A policy is eligible only if U_k exceeds a conservative uncertainty-adjusted hurdle and execution confidence is sufficient.

Mixture utility:

U(t) = sum_k P(z=k | x_t,C_t) * U_k(t)

Subtract uncertainty penalty lambda * sigma_U(t), where sigma_U includes regime ambiguity, parameter uncertainty and data-quality uncertainty.

Enter only if:
- U(t) - lambda*sigma_U(t) > 0;
- minimum evidence / execution-quality gates pass;
- no hard veto is active.

Otherwise abstain. This is the core changing mathematical rule: feature weights, regime mixture, payoff estimates and hurdle all depend on current session and launch evidence.

## E. Dynamic thresholds without overfitting

Thresholds should be expressed in session-relative units and learned with shrinkage:

theta_j(t) = theta_global,j + rho_j(t) * (q_session,j(t) - theta_global,j)

where q_session is a causal rolling quantile and rho is a reliability factor based on sample count and data quality. With little session history, rho is near zero and the threshold shrinks toward the global prior. As evidence accumulates, session-specific thresholds receive more weight.

Do not use raw quantiles from the complete holdout session. For early launches, use training-session priors until enough current-session observations exist.

## F. Online learning

Update model parameters only after a launch outcome is fully observable and the replay label is defensible. Use delayed labels and maintain an embargo so a launch cannot influence its own decision.

For each regime and policy, maintain Bayesian/shrunk outcome estimates rather than raw win rates:
- TP-before-SL probability;
- payoff distribution and downside tail;
- unresolved-path probability;
- execution success probability.

An unresolved exit is not a win or loss. It contributes to a separate unresolved / execution-risk model and must not be silently dropped from the denominator.

Use hierarchical shrinkage so a regime with two trades cannot claim a 100% win rate. A regime/session estimate is pulled toward the global prior in proportion to its evidence.

## G. Validation design

Use chronological walk-forward evaluation:
1. Train on sessions 1..t-1.
2. Initialize session context from past data only.
3. Process session t sequentially, updating context only after each launch is completed.
4. Freeze predictions before revealing that launch's future outcomes.
5. Compare fixed baseline, session-adaptive, coin-regime, and hierarchical mixture models on the same eligible launches.

Required metrics:
- net expectancy and median return;
- downside quantiles / worst loss;
- coverage (fraction of launches traded);
- unresolved-path rate;
- return per session, not just pooled return;
- calibration (Brier score / reliability);
- regime confusion and switching frequency;
- sensitivity to fees, slippage and delayed entry.

A model is not accepted because it wins on pooled average. It must show improvement across multiple untouched sessions without catastrophic tail behaviour and without an unresolved-data advantage.

## H. Important correction to the current research

The existing v0.1 is not genuinely adaptive: it uses fixed state cutoffs and fixed score weights. The strict replay also has unresolved exit paths. Therefore neither its apparent returns nor its state labels should be used as ground-truth training labels.

The next implementation should first build causal feature extraction and session normalization, then regime probabilities, then policy experts. It must preserve uncertainty and abstention. Do not tune on the seven strict-holdout candidates or use their disconnected marks as outcomes.

## Build sequence

1. Causal session normalizer with rolling median/MAD and quantile shrinkage.
2. Sequential feature snapshots at fixed checkpoints and event arrivals.
3. Probabilistic regime gate with an explicit unknown state.
4. Expert utility model with Bayesian shrinkage and unresolved-path penalty.
5. Walk-forward harness and comparison against frozen baselines.
6. Only then investigate whether richer wallet graph, Hawkes/event-rate or wavelet features add out-of-sample value.

No new Helius collection is required to implement this architecture. Existing collected data can be used for feature engineering and replay plumbing; the strict holdout remains untouched for evaluation until the model and protocol are frozen.
