# Dynamic first-10s regime strategy v0.1 — initial replay

Date: 2026-12-22  
Repository: `teddyjeremy/Pumpfun-Sniper`  
Code: `analysis/dynamic-regime-replay.py`  
Status: research prototype only; not approved for live use.

## Objective

Replace three unrelated raw-SOL thresholds with one first-10s decision system that:
- measures early external flow relative to virtual SOL reserve depth;
- measures buyer breadth and top-wallet concentration;
- measures early price response and late-window flow acceleration;
- assigns a launch to one of three candidate states;
- uses a shared entry and exit model.

This is a first state-based prototype, not a fully adaptive online model. Its dimensionless thresholds are frozen constants, not rolling percentiles.

## Frozen v0.1 rules

### Feature window
Use only events received within the first 2,000ms after the launch notification. Exclude Mayhem launches. Exclude receipt timestamps that contain multiple signatures because cross-signature ordering is unavailable. Use the first and last unambiguous positive reserve marks in the feature window.

Features:
- price return = last reserve-derived price / first reserve-derived price - 1;
- external net SOL / first observed virtual SOL reserve;
- external sell SOL / first observed virtual SOL reserve;
- distinct external buyer wallets;
- largest external buyer share of external buy volume;
- late 500ms net flow / reserve depth;
- late-versus-early flow acceleration.

### State assignment
- **Expansion:** first-2s price return >=12%, relative net flow >=2.5%, and at least 3 external buyers.
- **Controlled expansion:** price return 1.5–12%, relative net flow >=1.2%, and at least 2 external buyers.
- **Second wave:** price return <4%, late-500ms relative net flow >0.8%, positive flow acceleration, and at least 2 external buyers.

Each state has a weighted score combining normalized flow, price movement, buyer breadth, decentralization and sell-pressure health. A candidate must score >=0.56, top buyer share <=88%, and relative sell volume <=8%. If multiple states qualify, choose the highest score; otherwise do not trade.

### Entry and exit
- One entry per mint.
- First unambiguous external buy at or after 2,100ms.
- Fixed $1 stake, assumed SOL price $58.
- Pump fee and creator fee fields applied to constant-product reserve quote approximation.
- 65,000 lamports network fee per side.
- +8% take profit / -5% stop loss; otherwise exit at last unambiguous reserve mark before 10s.

This is still a reserve-based simulation. It is not an exact SDK quote, and does not model priority-fee bidding, transaction inclusion, failed swaps, migration, ATA/rent, or actual sellability.

## Results

| Session | Launches with tape | Simulated entries | Mean net | Median net | Positive | Worst | TP / SL / time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 baseline | 364 | 48 | -0.41% | -3.24% | 47.9% | -60.66% | 21 / 24 / 3 |
| Dec 22 earlier | 230 | 19 | -3.41% | -5.87% | 21.1% | -12.65% | 3 / 13 / 3 |
| Dec 22 new 30m | 352 | 20 | +5.52% | +9.49% | 65.0% | -14.37% | 13 / 4 / 3 |
| **Combined** | **946** | **87** | **+0.30%** | **-3.11%** | **46.0%** | **-60.66%** | **37 / 41 / 9** |

Combined results are trade-weighted and are not an independent validation result. The Dec 21 and Dec 22 tapes have different coverage and timing properties.

### State breakdown

| Session | State | n | Mean net | Median net | Positive |
|---|---|---:|---:|---:|---:|
| Dec 21 | Expansion | 29 | +1.20% | +4.97% | 51.7% |
| Dec 21 | Controlled | 16 | -4.64% | -6.25% | 37.5% |
| Dec 21 | Second wave | 3 | +6.58% | +14.64% | 66.7% |
| Dec 22 earlier | Expansion | 12 | -2.40% | -5.71% | 25.0% |
| Dec 22 earlier | Controlled | 6 | -6.82% | -6.87% | 0.0% |
| Dec 22 earlier | Second wave | 1 | +5.05% | +5.05% | 100.0% |
| Dec 22 new | Expansion | 11 | +4.89% | +9.27% | 54.5% |
| Dec 22 new | Controlled | 9 | +6.29% | +9.56% | 77.8% |
| Dec 22 new | Second wave | 0 | — | — | — |

## Interpretation

1. The same state does not yet transfer consistently. Expansion was slightly positive on Dec 21, negative in the earlier Dec 22 session, and positive in the newest session.
2. Controlled expansion was negative in the first two sessions and positive in the newest session.
3. Second-wave sample sizes are too small to draw a conclusion.
4. The combined mean is barely positive while the median is negative and the worst trade is severe. This is not a robust edge.
5. The new session's positive result is encouraging as a hypothesis, but the state rules were developed after examining these sessions. It is not an untouched holdout.

## Dataset retrieval check

Downloaded an additional archived raw artifact from Dec 21 run 50842884884. Its collector status reports only 435 seconds elapsed, zero launches detected, and no usable launch tape. It is not a valid holdout and was not included in the results.

A second Dec 21 replay artifact was also inspected; its launch signature and first launch receipt time overlap the existing Dec 21 baseline, so it is a replay of the same underlying session rather than a new independent dataset.

## Decision

- Keep v0.1 as an experimental benchmark, not a winning strategy.
- Do not retune thresholds against these three sessions.
- The next test must be a fresh 10–15 minute normal-mode holdout with Mayhem excluded and a strict event cap.
- Freeze this version before collecting the holdout. Report all launches, no-trade launches, entries, failures, state counts, returns, worst loss and delay sensitivity.
- If v0.1 fails the holdout, do not keep moving thresholds until it fits. Revisit the state variables and use a new untouched holdout after any redesign.

## Limitations

Receipt-time timestamps are not execution timestamps. Some datasets have missing transaction indexes or sparse tapes. Reserve-derived marks are not guaranteed execution prices. The approximate fixed-$1 curve quote does not prove that the buy or sell could have been executed. This report is simulation research only.
