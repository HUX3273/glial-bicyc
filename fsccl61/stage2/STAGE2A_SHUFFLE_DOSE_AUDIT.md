# FSCCL-61 Stage 2A — Independent SHUF Dose Audit

Date: 2026-12-07  
Result evidence commit: `eb5994e41a6815d10c0121ece85540f4b680d267`  
Experiment code SHA: `63ad6fb7d3f3949a496cf2ebf5a53fab52667e64`

## Verdict

Stage 2A's `Keep=[]` remains the only valid selector result for the archived run root. The selector and aggregator are fail-closed and should not be relaxed. However, the State-shuffled counterfactual did not preserve the candidate's *applied* action multiset, so the 11 candidates that passed basic metrics cannot be judged on the state-conditioning gate from this batch.

## Independent evidence

Across all 20 arm aggregation JSONs:

- 40/40 controls cite the exact candidate `actions.jsonl` SHA.
- 40/40 declared source-bank hashes match the candidate's audited bank hash.
- 40/40 paired runtime identities match.
- 40/40 output `bank_multiset_match=false`.
- 40/40 output sequence hashes differ.
- 0/40 have `mean_step_l1_gap > 0.02`.
- 4/40 have `intervention_fraction_gap > 0.02` (M10 seeds 0/1, M17 seed 0, M20 seed 1).

The maximum observed mean-step-L1 gap is approximately 0.002614. The four large intervention-fraction gaps coexist with near-zero mean-step-L1 gaps, indicating sensitivity of the exact (10^{-12}) neutral classification to small post-replay transformations.

## Root cause

1. `Glia61Controller._write_action_log` records the final action after the ordinary control path has passed it through `DoseBalancer.balance`, the GLIA-40 layer mean normalizer, and the GLIA-61 layer projector.
2. `DoseMatchedShufflePolicy61` correctly loads that candidate log and permutes its rows.
3. The shuffled rows then pass through `Glia40Controller.act` again. Its `DoseBalancer.balance` updates the order-dependent `mean_dev` EMA and transforms each action. A permuted sequence therefore produces a different output multiset even when the input bank is exact.
4. Layer scales are also normalized/projected again. This causes further exact-float changes; the bank hash is deliberately exact, not a tolerance-based approximate comparison.

Thus `sequence_changed=true` proves an output sequence difference, but not that a permutation was the *only* transformation.

## Correction implemented in this commit

- Strictly parse the full 7D candidate source log and validate action bounds / mean-one layer scales.
- Preserve every source float verbatim for formal source-bank replay.
- Bypass the second `DoseBalancer.balance`, the GLIA-40 layer normalizer, and the GLIA-61 layer projector for already-applied replay actions.
- Record scalar dose diagnostics without updating the order-dependent EMA.
- Add a controller-level regression test that goes through the real GLIA-61 and GLIA-40 action path, including near-neutral vectors, and requires exact bank hash preservation plus a changed sequence hash.
- Leave the selector, exact bank hash, dose tolerances, H6_eff and all mechanism definitions unchanged.

## Experimental status

The archived 80 runs are immutable historical evidence. Candidate metrics remain descriptive 10ep measurements, but the paired SHUF runs are invalid for the intended dose-matched state-conditioning contrast. This correction does not authorize 30ep or 200ep. A fresh same-commit candidate/control set is required after CPU CI passes and Brain separately reviews the new code.
