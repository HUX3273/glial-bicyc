# C111 — PVQ-FNIR (Functional-Nullspace Innovation Reinvestment) — Implementation Card

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Part of the APG-attenuated current-task CE feature gradient is functionally invisible to the stored old-class Gaussian Mahalanobis decision margins yet discriminative for the current task; bounded reinvestment filtered by the generalized spectrum of current-task empirical CE Fisher against the old-margin Jacobian Fisher recovers late-task acquisition without touching KD, AC, heads, adapters, LEBT, transport or the frozen C101 PVQ readout.", "falsifier": "No APG attenuation (fnir_lost_norm ~ 0), no generalized innovation (fnir_mean_gate / fnir_max_gen_eig ~ 0), safety mask removes corrections (fnir_negative_sample_frac ~ 1), or active correction (fnir_active=1, fnir_corr_norm > 0) yet any 10ep P0/P3 signed delta <= 0 or coverage below 8/10 / 16/20 or no late-task immediate acquisition I_t improvement.", "activation_counts": ["apg", "fnir_active"], "effect_counters": {"fnir_lost_norm": 0.0001, "fnir_corr_norm": 0.0001, "fnir_mean_gate": 0.0001}} -->

- **Candidate ID**: C111 (variant index 0 / A)
- **Config**: `H6-AR-FNIR` (exact identical alias of the enabled `H6-AR` production
  entry); flags `use_pooled_view_query_readout=True` (C101 PVQ frozen parent),
  `use_two_view_flip_consistent_readout=True`, `use_functional_innovation_reinvestment=True`
- **New modules**: `src/approach/h6_functional_innovation.py` (FNIR helper, byte-identical
  to Brain branch `brain/C111-PVQ-FNIR` @ `bf657daa`), `src/approach/h6_c101_pvq.py`
  (C101 PVQ readout parent, ported verbatim from `08d06ee8`)
- **Telemetry events**: `h6_functional_innovation` (per profile batch and per-task
  aggregate), `h6_c101_pvq` (PVQ decision change / pool shift), `h6_c074_ttfc`
- **Tests**: `tests/test_h6_functional_innovation.py` (11 unittest cases, V1–V11),
  `tests/test_h6_c101_pvq.py` (ported), `tests/test_h6_c074_ttfc.py` (ported)
- **Parent base**: `09f9b235` (C074 `3e2b5361` + harness sync); frozen readout parent
  C101 PVQ `08d06ee8`; manual request `MR-20261229T064436Z-849563`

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
g_CE,new = g_routed + g_corr   (added via a temporary feature-tensor backward hook)
```

Wired in `bicyc_apg.Appr.train_backbone` after CE/KD/AC and before backward; the hook is
appended to the existing `handles` list removed in the existing `finally`. The routed CE
gradient is obtained with `torch.autograd.grad(cls_loss, features, retain_graph=True)`;
`F_old` is built once per task from `self.means`, `self.covs_inverted`,
`self.is_normalization`. Fail-closed on non-linear/smoothed head, non-finite gradient,
non-symmetric P, route mismatch, zero Fisher or exception.

## Independence from C112 (TLGC)

C111 acts on the **training-time CE feature gradient** at the shared 64-D tensor using
the stored Gaussian decision-margin Jacobian and the batch CE Fisher (optimization /
acquisition mechanism). C112 acts on the **boundary state transition rule** that maps
the stored old-class Gaussian moments through the nonlinear adapter `A_g`
(`(mu, Sigma) -> (A_g(mu), sym(J Sigma J^T))` instead of QMC cloud moments). Different
failure source (APG suppression of CE acquisition vs curvature/Jensen closure bias
compounding across hops), different mathematical object (generalized Fisher eigenfilter
vs Jacobian congruence), different action path (backward feature hook vs stored-state
write), different falsifier and telemetry. C111 does not touch the boundary transport;
C112 does not touch the CE gradient or the APG operator.
