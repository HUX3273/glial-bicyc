# C036 Research Evidence Index

Provenance for every load-bearing claim in `C036_research_spec.md`. Sources are
either (a) the current worktree source at base `4b4a073d436ca4773c85dca688c003deb32b9184`,
(b) the validated memory snapshot `ms_67029a25676b5d50`, or (c) immutable
Evidence commits on branch `autoresearch-evidence`. Distinguishes OBSERVED facts
from SOURCE-derived math and from prior Worker interpretation.

Memory snapshot root:
`D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_67029a25676b5d50/`
Worktree root:
`D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C036_01_1db77689_g1/`

---

## E1 — C035 30ep matrix is identical to C015 (OBSERVED, decisive)
- C035 30ep Evidence commit `f1c52725e45c6ede055e6f9ca15c93981cf1caee`
  `research/h6_autoresearch/candidates/C035/30ep/per_seed/{P0,P3}/seed0/acc_tag_matrix.json`
- C015 30ep Evidence commit `e046e0ba`
  `research/h6_autoresearch/candidates/C015/30ep/per_seed/{P0,P3}/seed0/acc_tag_matrix.json`
- Verification this round: cell-for-cell comparison returned
  `P0 matrices IDENTICAL: True`, `P3 matrices IDENTICAL: True`.
- Implication: C035's reactivation-Ca mechanism changed zero predictions → inert.

## E2 — C035 bundle has no candidate-specific diagnostics (OBSERVED)
- `f1c52725...:research/h6_autoresearch/candidates/C035/30ep/mechanism_diagnostics/diag_counts.json`
  contains only `apg`, `lebt`, `pgq`, `pgq_eval` (P0 apg 948/lebt 15/pgq 19/pgq_eval 55;
  P3 apg 1898/lebt 35/pgq 39/pgq_eval 210). No `c035_reactivation_ca_*` key.
- `git ls-tree` of the bundle shows no `*c035*` JSONL retained.
- Implication: even C035 activation is not auditable from the immutable record.

## E3 — `ca_protect_gate` is min-max + clamp (SOURCE math)
- Worktree `src/approach/bicyc_lebt.py:70-81`:
  `norm_ca=(ca-min)/(max-min)`; `gate=(1-β·norm_ca).clamp(0.5,1)`; β=0.08 default
  (`GLIA_ASG_PROT`). gate ∈ [0.92, 1.0].
- Derivation (this round): an 8% multiplicative distance shrink flips an argmax
  only when competing raw distances lie within `1/(1-0.08)=1.087` (≈8.7%).
  Reactivation near-uniform across old classes → `norm_ca` collapses → gate≈1.
- `_reactivation` at bicyc_lebt.py:1703 returns per-class max-cosine in [0,1].

## E4 — C016 scalar covariance gauge failed at 10ep (OBSERVED)
- Memory snapshot `knowledge_archive/C016.md`: 10ep P0 cov 7/10, P3 cov 12/20,
  all six deltas positive; `cov_gauge_applied_count=n_old` from task 5, zero
  clipping, non-unit scale distributions. Mechanism active but coverage fell
  below C015. Scalar scale on the QMC cloud is not the binding lever.

## E5 — C015 30ep covariance-trace growth / SNR decay (OBSERVED)
- Memory snapshot `knowledge_archive/C015.md` (30ep increment):
  P0 `lebt_old_sig_trace` 273.6→605.2 (tasks 5→9), between-class 143.7→160.3,
  SNR 0.525→0.265; P3 325.8→1984.6, SNR 0.481→0.196. C009 shows the same
  trajectory → APG-independent.

## E6 — Readout decision path (SOURCE)
- `src/approach/bicyc_lebt.py:1710-1756` `_evaluate_raw_gate`: raw Mahalanobis
  `dist = diff @ covs_inverted @ diff`, `logits=-(dist*gate)`, `argmax`.
- `src/approach/bicyc.py:359-365`: `covs_inverted = inv(norm_cov(sym(shrink_cov(covs,3))))`.
- `src/approach/bicyc.py:719-733`: `shrink_cov`, `norm_cov` definitions.
- The per-class covariance normalization is the live decision variable C036 targets.

## E7 — C015 30ep per-task terminal deltas are broad (OBSERVED)
- Memory snapshot `knowledge_archive/C015.md`: P0 deltas
  `[1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5]` (5 negative). Distributed
  old-class retention failure, not a single class.

## E8 — Closed candidate families (OBSERVED, do-not-repeat)
- Memory snapshot `CANDIDATE_HISTORY.md` + `RESEARCH_KNOWLEDGE.md`:
  C001–C004 affine anchors (30ep fail); C007/C012 basis geometry; C008 APG release
  (200ep fail); C009 separability gate; C010/C011 transport residuals; C016 cov
  gauge; C017 basis inertia; C026/C032 QMC closure; C033 C_slow transport; C034
  TCP-APG — all failed their gates. C036 avoids all these objects.

## E9 — `class_ca_states` currently has no writer (SOURCE)
- Worktree `src/approach/bicyc_lebt.py:453`: `self.class_ca_states = torch.zeros(100)`.
- C035's writer (`_c035_*`) exists only on C035 commit `5dbac51`, NOT in the
  current worktree (diff C015..HEAD on src/approach is empty). So `ca_protect_gate`
  is exactly 1 on the live C015 base C036 builds on.

---

## Metric / identity anchors
- C015 10ep pass: P0 +1.440/+0.469095/+1.730 cov 8/10; P3 +1.940/+0.909362/+0.740
  cov 16/20 (snapshot C015.md, Evidence 10ep commit `9eb9dcb0cda0`).
- C035/C015 30ep fail (identical): P0 +0.020/+0.268187/-0.430 cov 5/10;
  P3 +1.350/+0.345842/+0.280 cov 13/20 (Evidence `f1c52725`, `e046e0ba`).
- Gate: v3_strict; 10ep/30ep seed0; 200ep seeds 0/1; coverage ≥80%
  (P0≥8/10, P3≥16/20). d_F_last = B0.F_last − cand.F_last (larger better).
- C035 30ep `result.json` `experiment_identity.variant = H6-AR`,
  `source_manifest_sha256 = e47024bf...`, config `16412d0d...`.

## Evidence gaps (honest)
- C035's per-class Ca / gate values are NOT recoverable from the immutable
  bundle (E2). The inertness conclusion rests on the **identical matrices** (E1)
  plus the **source math** (E3), which together are decisive without needing the
  missing JSONL.
- Whether `g_c` deviates materially from 1 on real P0/P3 readout covariances is
  an open empirical question (the mechanism-absence falsifier, spec §14). The
  design is implementable now; this is a risk, not a blocking ambiguity.
