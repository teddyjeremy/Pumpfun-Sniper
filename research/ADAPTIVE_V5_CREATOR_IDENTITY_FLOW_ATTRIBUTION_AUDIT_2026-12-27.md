# Creator identity and external-flow attribution audit — 2026-12-27

## Scope

Research-only diagnostic on the exact session-4 recovered reserve chains and archived session-5 reserve chains. It inspects the last five reserve-chain events through each adaptive v3 / fee-independent v5 exit trigger, maps each event back to the original raw trade-event row, and separates creator-row sells, row-level external sells, missing-creator ambiguous sells, unattributed sells, and creator-identity-variant wallets.

This audit does not change entry/exit policy behavior, does not promote a creator veto, and does not use session 6. Live signing/trading remain disabled.

## Point-in-time identity rule

A first implementation used creator identities from the entire reserve component. That would allow creator fields first observed after a historical trigger to affect the trigger-time classification. It was corrected before accepting results.

The final audit builds the candidate creator-wallet set only from raw creator values observed in the reserve-chain prefix through the current trigger. Events after the trigger cannot enter that set. A regression test asserts that an identity first appearing after the trigger is excluded.

A wallet that appears as a creator value elsewhere in the component is called a **creator-identity variant candidate**, not a proven creator-controlled wallet. This is a conservative identity-quality label, not proof of common ownership or control. The full-component consistency counters are retrospective diagnostics only and are not used by the trigger-time filter.

## Results

All trigger windows in both sessions mapped completely to raw events: zero missing raw rows and zero ambiguous-creator events in the measured windows.

| Session / policy | Triggered windows | Legacy / row-level flow flags | Flags after point-in-time creator-identity filter | Flags removed | Creator-identity-variant sell events |
|---|---:|---:|---:|---:|---:|
| Session 4 v3 | 67 | 38 | 38 | 0 | 0 |
| Session 4 v5 | 65 | 45 | 45 | 0 | 0 |
| Session 5 v3 | 52 | 17 | 14 | 3 | 10 |
| Session 5 v5 | 52 | 28 | 21 | 7 | 13 |

Additional observations:

- Session 4 had 7 trigger windows with a creator-row sell in both policy samples; no trigger-window creator-identity-variant sell was observed. One v5 trigger belonged to a component with more than one creator identity somewhere in the full component, but the trigger-time prefix filter did not find a variant sell.
- Session 5 had 4 trigger windows with creator-row sells in both policy samples. Creator-identity-variant sells appeared in 8 v3 windows and 10 v5 windows.
- Retrospective full-component inspection found 23 session-5 triggered trades in components containing multiple creator identities and 22 in components with at least one creator-wallet/row-creator mismatch sell. These are full-component descriptive counts, not point-in-time evidence available at every trigger.
- Median candidate-filtered external sellers per trigger window were 1 (v3) and 2 (v5) in session 5. Median top-seller share was 100% (v3) and 85.3% (v5). These small-window concentration measures are descriptive and do not establish independent participants or common control.

## Interpretation

Session 4's external-flow trigger flags are unaffected by creator identity filtering. Session 5 is more sensitive: 3/17 v3 flow flags and 7/28 v5 flow flags no longer satisfy the same non-positive-net-flow plus minimum-sell-count condition after creator-identity-variant candidates are excluded.

This is evidence that raw row-level creator metadata can distort the interpretation of external selling in session 5. It is not evidence that the filtered wallets are definitely controlled by the creator. A wallet may have been associated with a creator value due to inconsistent upstream metadata, creator migration, or another data-quality issue. Co-occurrence does not prove common ownership.

The flow flag remains a descriptive participant-behavior feature only. Do not use it as a standalone exit trigger or entry filter. Preserve both the row-level and candidate-filtered versions in future research. A stronger creator-control graph would need independent point-in-time evidence (e.g. transaction signer / funding / authority provenance) and should keep funding relationships distinct from wallet identity.

## Reproducibility

- Script: `analysis/adaptive_v5_creator_flow_window_audit.py`
- Tests: `tests/test_adaptive_v5_creator_flow_window_audit.py`
- Session 4 workflow: [52072420846](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52072420846)
- Session 5 workflow: [52072420771](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52072420771)
- Validation: [52072420775](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52072420775), 179 tests passed.

No strategy rule is promoted. Session 6 remains sealed; live signing/trading remain disabled.
