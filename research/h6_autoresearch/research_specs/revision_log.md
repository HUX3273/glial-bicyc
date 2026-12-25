# C038 Revision Log

## B-class local revision — residual augmentation formula

Context: the initial C038 RACE construction stated `Sigma_aug=U_r diag(w)U_r^T/r` while also requiring `sum(w*v)=sum(v)` and trace conservation. These are incompatible: `tr(U_r diag(w)U_r^T/r)=sum(w)/r`, not `sum(w*v)`. The supplied counterexample `v=[10,5,2,1,1,1,1,1]` therefore triggers the original fail-closed check despite correct gain normalization. No source code or test implementation had been changed.

Scientific resolution: preserve the existing `w` definition and bounded redistribution hypothesis, but define the augmented residual covariance by its eigenvalues `w_j*v_j`:

`Sigma_aug = U_r diag(w ⊙ v) U_r^T` with no `1/r` factor.

The retained trace is `trace_R=sum_{j=1}^r v_j`; therefore `tr(Sigma_aug)=sum(w⊙v)=trace_R`, PSD holds because `w>=0` and `v>=0`, and uniform retained energy gives `w=1` and recovers `U_r diag(v)U_r^T`. Zero retained energy gives exactly zero augmentation. A single nonzero direction has trace one after correction. This is a rank-r approximation: full-D `trace_full` and `tail_trace=trace_full-trace_R` are optional diagnostics only and are not used in the algorithm.

Telemetry decision: `c038_race_residual_trace` means retained top-r `trace_R`. `c038_race_augmented_trace=tr(Sigma_aug)` equals `trace_R` up to floating-point tolerance. `c038_race_residual_trace_to_qmc` remains `trace_R/max(tr(Sigma_Q),1e-12)`, consistent with its effect-counter description. `c038_race_augmented_trace_to_qmc` remains `0.05*trace_R/max(tr(Sigma_Q),1e-12)`; no key rename is required. Optional full/tail diagnostics do not alter activation or effect semantics.

Locally edited:
- `C038_research_spec.md`: Sections 4, 11 and 12 and the WORKER_CARD_BODY mathematical construction now use `U_r diag(w⊙v)U_r^T`; trace means retained top-r trace; added counterexample and single-direction oracle requirements.
- `C038_research_pseudocode.md`: Section 3 constructs `Sigma_aug=(U_r*(w*v).unsqueeze(0))@U_r.t()` with no `1/r`; retains `trace_R=sum(v)`; adds diagnostic-only full/tail trace fields and clarifies telemetry consistency.
- `C038_scientific_fields.json`: `mathematical_derivation` now states the corrected eigenvalue construction; `scientific_hypothesis` and `knowledge_contribution.new_hypotheses` qualify trace preservation as retained-top-r; `mechanism_evidence.effect_counters.c038_race_residual_trace_to_qmc_mean` explicitly defines retained trace and equality with `tr(Sigma_aug)`.

Unchanged: target-residual definition, mean correction `mu_Q+0.25*r_bar`, `beta=0.5`, `gamma=0.05`, top-8 cap, QMC mapped support, routed `covs_raw=Sigma_Q`, lifecycle, no-grad contract, scientific predictions and Gate criteria. `C038_research_evidence.md` remains unchanged because it indexes immutable evidence and contains no erroneous covariance formula.
