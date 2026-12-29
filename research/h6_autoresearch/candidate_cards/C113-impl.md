# C113 — PVQ-FNIR (Functional-Nullspace Innovation Reinvestment) — Implementation Card

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Part of the APG-attenuated current-task CE feature gradient is functionally invisible to the stored old-class Gaussian Mahalanobis decision margins yet discriminative for the current task; bounded reinvestment filtered by the generalized spectrum of current-task empirical CE Fisher against the old-margin Jacobian Fisher recovers late-task acquisition without touching KD, AC, heads, adapters, LEBT, transport or the frozen C101 PVQ readout.", "falsifier": "No APG attenuation (fnir_lost_norm ~ 0), no generalized innovation (fnir_mean_gate / fnir_max_gen_eig ~ 0), safety mask removes corrections (fnir_negative_sample_frac ~ 1), or active correction (fnir_active=1, fnir_corr_norm > 0) yet any 10ep P0/P3 signed delta <= 0 or coverage below 8/10 / 16/20 or no late-task immediate acquisition I_t improvement.", "activation_counts": ["apg", "fnir_active"], "effect_counters": {"fnir_lost_norm": 0.0001, "fnir_corr_norm": 0.0001, "fnir_mean_gate": 0.0001}} -->

- **Candidate ID**: C113 (variant index 0 / A), task `evolve_C113_01_0077f7ca`
- **Manual target**: request `MR-20261229T064436Z-849563`, branch `brain/C111-PVQ-FNIR`
  @ `bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b` — exact re-delivery, no tuning
- **Config**: `H6-AR-FNIR` (exact identical alias of the enabled `H6-AR` production
  entry); flags `use_two_view_flip_consistent_readout=True`,
  `use_pooled_view_query_readout=True` (C101 PVQ frozen parent),
  `use_functional_innovation_reinvestment=True`
- **New modules**: `src/approach/h6_functional_innovation.py` (FNIR helper,
  byte-identical to Brain branch `bf657daa`), `src/approach/h6_c101_pvq.py`
  (C101 PVQ readout parent, verbatim from `08d06ee8`)
- **Telemetry events**: `h6_functional_innovation` (profile batch + task aggregate),
  `h6_c101_pvq` (PVQ decision change / pool shift), `h6_c074_ttfc`
- **Tests**: `tests/test_h6_functional_innovation.py` (11 unittest cases V1–V11),
  `tests/test_h6_c101_pvq.py`, `tests/test_h6_c074_ttfc.py`
- **Base**: `bcf041045a3cf692d1c5156a11b00e29fe0a0cf4` (= C074 `3e2b5361` + harness
  `320acf09`; same tree as C111's parent `09f9b235`)

## Mechanism

For the current batch (`z` raw shared features, linear CE head `W`, zero smoothing):

```
g_i    = W^T (softmax(W z_i) - e_{y_i}),   g_CE = (1/B) sum_i g_i
P      = U diag(p_k) U^T (symmetric APG operator),  D_att = U diag((1-p_k)_+) U^T
g_lost = D_att g_CE
J_c    = (1/||mu_c||)(I - u_c u_c^T) 2 Lambda_{j(c)} (u_c - u_{j(c)})
F_old  = (1/C_old) sum_c J_c^T J_c      (stored old-class margin Jacobian Fisher)
F_new  = (1/B) sum_i g_i g_i^T          (current-task empirical CE Fisher)
R      = F_old/tr(F_old) + I/S,  A = R^{-1/2} (F_new/tr(F_new)) R^{-1/2} = Q diag(lambda_k) Q^T
h_k    = lambda_k/(1+lambda_k)
g_corr = D_att R^{-1/2} Q diag(h_k) Q^T R^{1/2} g_lost
g_corr <- g_corr * min(1, ||g_lost||/||g_corr||);  rows zeroed where <g_CE[i], g_corr[i]> < 0
g_CE,new = g_routed + g_corr   (temporary feature-tensor backward hook)
```

Wired in `bicyc_apg.Appr.train_backbone` after CE/KD/AC and before backward; the hook
is appended to the existing `handles` list removed in the existing `finally`. The
routed CE gradient is obtained with `torch.autograd.grad(cls_loss, features,
retain_graph=True)`; `F_old` is built once per task from `self.means`,
`self.covs_inverted`, `self.is_normalization`. Fail-closed on non-linear/smoothed
head, non-finite gradient, non-symmetric P, route mismatch, zero Fisher or exception.

## Prior 10ep evidence (C111, same code)

C111 10ep seed0 vs Official B0: P0 +2.050/+0.811/+1.640 coverage 8/10 (pass); P3
+1.610/+0.977/+0.390 coverage 15/20 (gate failed only on P3 coverage, one task short).
Telemetry: active on every routed batch, fail_closed 0, old_rank 64 (full rank), APG
suppressed 7.6%/11.8% of raw CE norm, generalized mean gate 0.117/0.058, correction
0.24%/0.56% of raw CE norm. C113 re-delivers this exact manual target without tuning.

## Independence from C114 (PVT)

C113 modifies the **CE feature gradient after the fact** (functionally gated
reinvestment of the APG-attenuated component, using stored old-class margin Jacobian
Fisher vs batch CE Fisher). C114 changes **which feature statistic the training losses
and frozen teacher consume** (two-view pooled statistics matching the PVQ readout
estimator; no gradient gating, no Fisher, no APG operator use). Different failure
source, mathematical object, action path, telemetry and falsifier.
