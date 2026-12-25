# C040 Research Evidence Index

## Immutable Evidence Sources

### C039 Postmortem (previous candidate)
- **Evidence commit**: `d595af556c3dc1dbdee008f457c49c78e8a50d4f`
- **Candidate SHA**: `0d53e79455da5545c7373b1584c6bffeec69aa24`
- **Branch**: `autoresearch-evidence`
- **Bundle root**: `research/h6_autoresearch/candidates/C039/10ep/`
- **Gate verdict**: ALGORITHM_GATE_FAILED
- **Gate reason**: coverage P0 seed0 7/10 < 8/10 (80%)
- **Key metrics**:
  - P0: d_A_last=+1.490, d_A_inc=+0.520, d_F_last=+1.650, coverage 7/10
  - P3: d_A_last=+1.760, d_A_inc=+0.974, d_F_last=+0.520, coverage 17/20
- **P0 terminal row**: [35.0, 9.8, 21.8, 10.1, 29.6, 14.0, 20.8, 19.1, 15.0, 15.0]
- **P0 diag (peak)**: [66.3, 26.4, 30.3, 17.8, 36.1, 24.1, 20.7, 23.8, 13.3, 15.0]
- **B0 P0 terminal row**: [30.9, 9.6, 18.9, 8.7, 27.4, 14.5, 14.7, 19.5, 14.3, 16.8]
- **P3 terminal row**: [20.2, 8.6, 5.0, 4.2, 7.0, 7.0, 9.2, 3.6, 7.8, 18.4, 15.2, 2.4, 13.0, 8.2, 6.4, 9.0, 9.6, 4.8, 14.6, 9.4]
- **B0 P3 terminal row**: [17.8, 7.2, 3.8, 2.4, 1.6, 7.0, 3.8, 1.8, 7.4, 15.6, 14.2, 2.2, 4.4, 10.0, 8.6, 6.4, 7.4, 3.4, 11.0, 12.4]
- **diag_counts**: generic apg/lebt/pgq/pgq_eval only; no candidate-specific activation records
- **Files**:
  - `per_seed/P0/seed0/acc_tag_matrix.json`: sha256 `8dcfd8c87b020b4da3183c4aa0e3d8539db856c2af2be16a4da37ef5c0119c50`
  - `per_seed/P3/seed0/acc_tag_matrix.json`: sha256 `a5264966a4bd8a26c2d7df62555e6a691e8d425cf28f27745232feab36ec8efc`
  - `mechanism_diagnostics/diag_counts.json`: sha256 `ecc023a33752e0536855cc2bee7a47c00f76c3f50770043f744d40f1ebcf673f`

### C038 Postmortem
- **Knowledge archive**: `knowledge_archive/C038.md` (snapshot `ms_e5e6694bb3f6c461`)
- **Candidate SHA**: `e15c7d1de77ac4e04d2696d5739d369c924338f6`
- **Gate verdict**: ALGORITHM_GATE_FAILED (P3 coverage 15/20)
- **Key metrics**:
  - P0: d_A_last=+1.160, d_A_inc=+0.321325, d_F_last=+1.120, coverage 8/10
  - P3: d_A_last=+1.420, d_A_inc=+0.804494, d_F_last=+0.100, coverage 15/20
- **Mechanism**: RACE (target-residual augmented QMC Gaussian closure)
- **Failure**: bounded residual augmentation insufficient for strict coverage; thin F margin

### C015 Postmortem (parent candidate)
- **Knowledge archive**: `knowledge_archive/C015.md` (snapshot `ms_e5e6694bb3f6c461`)
- **Candidate SHA**: `7dfec3241f237c271ae61f773497d01d52c36b6f`
- **10ep verdict**: STAGE_PASSED
- **30ep verdict**: ALGORITHM_GATE_FAILED
- **10ep metrics**:
  - P0: d_A_last=+1.440, d_A_inc=+0.469095, d_F_last=+1.730, coverage 8/10
  - P3: d_A_last=+1.940, d_A_inc=+0.909362, d_F_last=+0.740, coverage 16/20
- **30ep metrics**:
  - P0: d_A_last=+0.0200, d_A_inc=+0.268187, d_F_last=-0.4300, coverage 5/10
  - P3: d_A_last=+1.3500, d_A_inc=+0.345842, d_F_last=+0.2800, coverage 13/20
- **Active mechanism**: max-normalized P_old calibration (support_installed=1 at all boundaries)
- **Covariance accumulation**: P0 raw old-class trace grew 273.6 -> 605.2 (task5->9); P3 325.8 -> 1984.6 (task5->19)

### C008 Postmortem (APG long-horizon)
- **Knowledge archive**: `knowledge_archive/C008.md` (snapshot `ms_e5e6694bb3f6c461`)
- **Candidate SHA**: `62a49045373393febba2f62e9998c1d801bf4950`
- **10ep/30ep**: passed; **200ep**: ALGORITHM_GATE_FAILED
- **200ep metrics**:
  - P0: d_A_last=-1.475, d_A_inc=-0.254, d_F_last=+1.045
  - P3: d_A_last=-0.720, d_A_inc=-0.893, d_F_last=+5.800
- **Mechanism**: A-map displacement gate g=1/(1+delta)
- **Failure**: monotone release too aggressive; A_last/A_inc collapse on long chains

## Historical Research Rounds

### R115: Peak Deficit Analysis
- **File**: `research/autoresearch/round115_peak_deficit_is_the_whole_gap.json`
- **Key finding**: removing negative peak deficits on tasks 6-9 would leave zero tasks worse than baseline
- **A_last headroom**: +1.58 vs official, +4.21 vs aligned control
- **Per-task d_peak**: [0.00, 3.33, -0.43, -0.53, 0.23, -0.70, -2.23, -4.50, -5.17, -3.87]

### R122: Per-Task Gap Localization
- **File**: `research/autoresearch/round122_per_task_gap.json`
- **Key finding**: tasks 6-9 are 1.0-3.9 pp worse; F margin is 4.7x reference
- **Transport contribution on task 9**: -7.30 pp accuracy (plasticity cost)

### R123: Transport Causes Late-Chain Deficit
- **File**: `research/autoresearch/round123_transport_is_the_late_chain_cost.json`
- **Key finding**: transport, not distillation weight, causes late-chain deficit
- **C31 design**: `g(f) = 1 - f^3` with `f = n_old/(n_old+n_new)`

### R118: C29 Span Defect
- **File**: `research/autoresearch/round118_c29_span_defect_and_redesign.json`
- **Key finding**: span of means fills 64-D space by task 6 on P0; discriminative subspace (top-r eigenvectors of Sb) is the correct object

## Source Code References

### Current H6-AR Configuration
- **File**: `src/approach/glia61/config.py`
- **H6-AR variant**: whitened_centers_fisher basis, QMC-GC, amap_separability_apg, apg_support_refresh
- **Frozen base**: lambda_bi=2.95, LEBT start_task=5, APG start_task=6, APG blend=0.10, old_proj=0.5, old_mix=0.75, old_k=16, free_gain=0.5, refresh=10

### APG Operator Construction
- **File**: `src/approach/bicyc_lebt_apg.py`
- **Method**: `_current_operator()` (line 566)
- **Current decay**: `_apg_frac_gain()` uses `frac_dose()` with raw class fraction
- **Integration point**: `_current_operator()` returns P; decay applied to blend factor

### LEBT Controller C_slow
- **File**: `src/approach/lebt_controller.py`
- **C_slow update**: `self.C_slow = tau * C_slow + (1-tau) * Sig_n` (line 905)
- **Basis construction**: `U_old` from discriminative basis, `U_new` from current-task activity

### Support Confidence Computation
- **File**: `src/approach/h6_invariant_ops.py`
- **Function**: `apg_support_confidence()` (line 155)
- **Formula**: `c_j = b_j / (b_j + w_j + eps)` where `b_j` is between-class, `w_j` is within-class

## Memory Snapshot
- **Snapshot ID**: `ms_e5e6694bb3f6c461`
- **Manifest verified**: 47 files, all hashes match
- **Core files verified**: RESEARCH_CONSTITUTION, H6_CURRENT_ARCHITECTURE, RESEARCH_KNOWLEDGE, CANDIDATE_HISTORY

## Worktree Identity
- **Base SHA**: `becfdd0f5e627cb3a2746e1e6981c7eef268e96f`
- **HEAD**: `becfdd0f5e627cb3a2746e1e6981c7eef268e96f` (verified clean)
- **Parent**: C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`)
