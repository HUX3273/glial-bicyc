# H6 Internal Generalization: Prototype Transport Diagnosis

**Status:** research diagnosis only; no training authorized.
**Base branch:** `fsccl76-h6-generalization-audit`
**Frozen learner:** H6_eff, source commit `e7b2946509eefe699e0246096dbd840a49a40476`.
**Current protocol evidence:** FSCCL-76 Stage 2 / Stage 2R, T10 P1/P2 and T20 P3, 30 epochs/task.

## 1. Observed failure pattern

H6 improves A_last and A_inc over protocol-matched B0 at P1/P2/P3 30ep, but F_last is worse. The paired forgetting penalty is highly concentrated in task 0:
- P1 T10: +9.13 pp task-0 forgetting;
- P2 T10: +6.57 pp;
- P3 T20: +14.07 pp.

Some middle tasks have lower forgetting than B0. Therefore a global scalar stability-plasticity adjustment is unlikely to address the observed heterogeneity.

## 2. Source-level mechanism

The official `Appr.train_loop` snapshots the immediately previous backbone as `old_model` at each task boundary.

The H6 LEBT path then:
1. trains the backbone and bidirectional distillation using current-task images;
2. trains an old-to-new adapter A_t on current-task image pairs `old_model(x) -> model(x)`;
3. applies A_t to Gaussian samples from every old class prototype;
4. re-estimates all old class means and covariances in the new feature frame.

Thus every old class is transported again at every later boundary, while each A_t is supervised mainly on the incoming task's image support. The oldest classes experience the longest chain of maps.

APG's old-class projector is built from the aggregate old-class means and routes the plastic feature gradient. It does not directly certify class-conditional Gaussian transport through the sequence of A_t maps.

## 3. Falsifiable hypothesis

**H-TC (transport-chain accumulation):** task-age-dependent forgetting is partly caused by compounded class-conditional error in sequential A_t prototype transport. At fixed protocol and seed, the oldest classes should show larger cumulative normalized displacement and/or greater deterioration in class-conditional separability after successive adapter transports than newer classes. The effect should become stronger as task count increases from T10 to T20.

This hypothesis is not established by the final accuracy matrix alone. It must be tested against an alternative explanation: backbone representation drift during the current-task training stage, before prototype adaptation.

## 4. Existing evidence and limitations

- The FSCCL-76 runner writes LEBT and APG diagnostic JSONL files, but does not set `GLIA_DUMP_STATE_DIR`.
- The LEBT source has an optional state dump (`GLIA_DUMP_STATE_DIR`) for means/covs/covs_raw/task_offset, but this is not enabled by the FSCCL-76 runner by default.
- The LEBT adapter path can compute per-class source/target transport statistics under the historical shadow instrumentation, but the standard H6 run does not automatically persist all per-class records.
- Existing ECAF/R experiments already show that replacing coordinate MSE with relational/KL or W2 objectives can catastrophically damage retention. Any follow-up must retain coordinate continuity and must not revive those failed replacement objectives.

## 5. Required offline evidence inventory

Before proposing a new training run, inspect the archived P0/P1/P2/P3 H6 run roots read-only and report whether they contain:
- task-boundary prototype state files;
- adapter/distiller checkpoints or parameter dumps;
- LEBT per-class transport diagnostics;
- APG task-boundary operator traces;
- task-wise acc_tag and summary evidence.

If full state snapshots are absent, state clearly which causal questions cannot be answered from the archive. Do not infer missing states from acc_tag.

## 6. Diagnostic measurements if state snapshots exist

For each task boundary and each previously learned class:
- normalized mean displacement: `||mu_post - mu_pre|| / sqrt(trace(Sigma_pre)/d)`;
- covariance trace ratio, eigen-spectrum change, condition number, symmetry and PSD checks;
- pairwise centroid-distance ratio;
- nearest-class Mahalanobis accuracy within old classes only;
- nearest-class Mahalanobis accuracy among old plus new classes;
- metrics grouped by class age / number of previous transports;
- association with final task-wise accuracy and forgetting.

Separate the following stages where evidence allows:
1. before current-task backbone update;
2. after backbone update but before prototype adaptation;
3. after prototype adaptation;
4. after new-class prototype creation.

## 7. Decision rule

- If transport error grows with class age and tracks task-wise forgetting, design one H6-internal correction to the existing A_t mapping; do not add an independent teacher/controller.
- If transport error does not grow with age or does not explain forgetting, reject H-TC and investigate the APG/backbone update path.
- If archive evidence is insufficient, request a separately authorized instrumentation-only H6 run. No training is authorized by this document.

## 8. Hard constraints

- Do not modify official BiCyc.
- Do not change the frozen H6 baseline.
- Do not launch training, smoke, parameter sweeps, or autoresearch.
- Do not revive TEMA1B, RAS, RPB, EWK, EAPG, or ECAF-R/R2 as candidate mechanisms.
- Keep the scientific target as all three official metrics better than protocol-matched B0 across protocols.


## 9. Refinement from full per-task paired audit

The Stage 2R machine-readable file `FSCCL76/stage2r_forgetting_audit.json` was re-parsed at full per-task/per-seed resolution. The pattern is not a monotonic age-only law:

- P1 T10: mean excess forgetting by task is +9.13 pp (task 0), +0.60 (task 1), +0.97 (task 2), then −2.03 and −5.47 for tasks 3 and 4; later old tasks are near neutral on average.
- P2 T10: task 0 +6.57, task 1 +3.23; tasks 3 and 4 are −2.63 and −4.67; tasks 5–7 become positive again.
- P3 T20: early tasks 0–5 average +4.53 pp excess forgetting; middle tasks 6–12 average +0.81; later old tasks 13–18 average +1.50. Task 0 is +14.07 and task 1 +5.80.

Interpretation: age/exposure matters, but does not explain the non-monotonic task groups. The diagnostic must stratify simultaneously by:
1. class/task age (number of future boundaries);
2. whether the class was learned before, at, or after LEBT/APG phase activation;
3. number of actual prototype transport operations;
4. class-order-specific representation difficulty;
5. whether the measured damage occurs in backbone training or adapter transport.

This rules out a simplistic age-only multiplier as the next mechanism. It also means the cumulative-transport hypothesis remains provisional until per-class boundary states are measured.

## 10. Preliminary literature overlap and novelty boundary

Undermind's completed preliminary searches (not yet a substitute for full-text review) surfaced several direct overlaps:

- The official BiCyc foundation appears to correspond to the 2026 arXiv preprint *Two-Way Is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning* (Xu & Krawczyk, cite key Xu26b). It explicitly uses bidirectional feature maps, cycle consistency, and Gaussian prototype transport. Verify exact identity and full-text details before making any novelty claim.
- LDC [Gom24] fits a linear old/new feature map on current-task inputs and transports old prototypes.
- ADC [Gos24] estimates old prototype displacement from current-task examples.
- AdaGauss [Ryp24] transports old Gaussian means/covariances using an adapter fitted on current-task feature pairs and adds an anti-collapse loss; this is the closest direct comparator to H6's Gaussian transport.
- DPCR [He25b] estimates semantic shift and reconstructs the classifier from stored old-class statistics.
- EFC/EFC++ [Mag24, Mag25] weight feature drift by classifier sensitivity and rebalance prototypes.
- SCROLL [Wan25m] provides explicit 10/50-increment and uneven-arrival schedule robustness, but its strongest invariance is tied to fixed representations and stated task-arrival assumptions.
- InfLoRA [Lia24] and GACL [Zhu24f] are contemporary CIL comparators with different update/state assumptions. EASE was removed from the curated core set because its pre-trained, expandable-branch setting is less aligned with H6's from-scratch fixed-architecture problem.

**Therefore, the existence of sequential prototype transport, or fitting a map on current-task data and applying it to old prototypes, is not novel by itself.** The research contribution must be narrower and stronger:

1. Characterize the *signed, class-/task-conditional functional damage* caused by the existing H6/BiCyc update and transport sequence.
2. Explain why that damage varies with task order, class age, LEBT/APG phase transitions, and T10/T20 horizon.
3. Derive a correction inside H6's existing update/mapping operator, not an independent teacher/controller.
4. Demonstrate all three official metrics against protocol-matched B0 and compare with direct transport baselines from LDC/ADC/AdaGauss/DPCR/EFC and with schedule-robust methods such as SCROLL.

This section is provisional until the listed papers are read in full and their exact assumptions, venue status, and equations are verified.

## 11. Budget and protocol interaction caveat

The Stage 2R pattern is a 30ep/task result. The historical H6 P0 200ep evidence is not interchangeable with P1/P2/P3 30ep results, and earlier H6 runs used different loader/protocol identities. The follow-up must stratify by training budget and verify loader/class-order identity before comparing trajectories.

The task-age hypothesis should therefore be tested as an interaction:
`task age × LEBT/APG activation phase × per-task update budget × class order`.
Do not infer a monotonic age law from the 30ep matrix, and do not claim the same failure mode at 200ep without matched evidence.

## 12. Stronger prior evidence from archived ECAF-R2/R3 (do not repeat)

The historical archived reports `ECAFR2_RESULTS.md`, `ECAFR3_DESIGN.md`, and `ECAFR3_RESULTS.md` were re-read. They provide more direct evidence about the prototype-transport path than the aggregate H6 metric matrix:

### R2: distribution preservation through D∘A did not preserve the actual readout
- R2 optimized Gaussian W2 between `D(A(z_c))` and the old Gaussian, while the classifier consumes the transported `A(z_c)) Gaussians.
- The W2 objective decreased from 0.188 to 0.133 and covariance ratio rose from 0.629 to 0.723, but A_t fell from 64.8 to 32.9 and task0 from 41.2 to 10.6.
- `hit_old=1.0` throughout: the old classes were not swallowed by new classes. Instead, old classes lost separability from one another: `sep_all` fell from 0.988 to 0.246, with a sharp divergence from the baseline beginning at task 4.
- A constructed null-space example proved that D∘A can remain unchanged while A moves prototypes substantially. Thus a low cycle/distribution loss on D∘A is not a valid proxy for the readout geometry consumed by the classifier.

### R3: direct pairwise Mahalanobis relation preservation on A also failed
- R3 moved the relation objective to A's output and used persistent pairwise Mahalanobis geometry, explicitly removing the D-space mismatch.
- The measured `sep_all` was still worse than the same-batch baseline at every task from task 3 onward; final `sep_all` was 0.464/0.451/0.378 vs baseline 0.506.
- A_last was slightly lower (−0.27 to −0.41 pp), and more mechanism components made `sep_all` worse.
- The pairwise capture signal was almost inert; the relation constraint did not yield the intended readout improvement.

### Consequence
Do not repeat:
- W2 or class-posterior objectives on `D(A(z))`;
- pairwise Gaussian/Mahalanobis relation penalties on A with the same sampling/coverage recipe;
- generic “preserve old geometry” losses without proving they improve the exact classifier readout.

A future hypothesis must explain why both distribution preservation and pairwise geometry preservation failed. The remaining promising distinction is **direct, class-conditional readout-function preservation on A's transported output**, or a different internal mapping/update formulation that avoids unsupported extrapolation. This is only a literature-informed hypothesis, not an approved implementation. It must first be checked against the full BiCyc paper and current literature, then tested with a low-cost offline diagnostic.
