# C070 GACC — evidence ledger

## A. Source facts (base tree 14e1fdc2, parent C015 lineage)

| Fact | Location |
| --- | --- |
| Routed transport maps: `LEBTSpectralTransport.forward(x) = x + (net(x) - x) @ P`; `wrap(net, "D")` uses `P_D` (U_old basis), `wrap(net, "A")` uses `P_A` (U_new basis) | `src/approach/bicyc_lebt.py:440-446`, `lebt_controller.py:2506-2517` |
| Masks: `P_A = (U_new * M_A) U_new^T`, `M_A = floor_A + (1-floor_A) ca_new`; `P_D = (U_old * M_D) U_old^T`, `M_D = floor_D + (1-floor_D) core + bridge_D bridge`; `floor_A = floor_D = 0.15`, `bridge_D = 0.55` | `lebt_controller.py::build` (~lines 1037-1060), C060 archive source facts |
| Joint training loss (LEBT active): `kd = lambda_bi*(L_new2old + L_old2new) + lambda_cycle*(L_cycle_new + L_cycle_old) + lambda_pair*L_pair`, `lambda_bi=2.95`, `lambda_cycle=2.0` | `bicyc_lebt.py::_distill_routed` (~lines 1207-1224); `fsccl74/run_h6_reset.py:421,424-425` |
| Boundary refit objective drops the cycle terms: `loss = MSE(A_g(z_old), z_new)` + `alpha*loss_ac(A_g(z_old))` + affine support anchor (weight `n_centres/n_pairs` ~0.01-0.04) | `bicyc_lebt.py::_adapt_routed` refit loop; C057 archive source facts; `h6_affine_support.py` |
| Frozen task-trained distiller available at the boundary: `self.distiller_module = copy.deepcopy(distiller).eval()`; same frozen-D pattern used by ECAF-R via `Dnet.parameters().requires_grad_(False)` keeping input Jacobian | `bicyc_apg.py:1079-1080`; `bicyc_lebt.py` ECAF-R block (~lines 1296-1317) |
| Boundary adapter optimizer: `SGD(lr_adapter=0.01, wd=5e-4, momentum=0.9)`, MultiStepLR milestones `(30,60,90)` absolute; refit epochs `nepochs // 2` | `bicyc.py:673-676`; `bicyc_lebt.py::_adapt_routed` |
| Canonical readout: L2-normalised Mahalanobis (`bicyc.Appr.eval` via `run_h6_reset.patch_eval_official`); `norm_cov` = correlation; `shrink_cov(cov, 3)` = `cov + 3*diag_mean*I + 1e-8 I` — correlation-normalised metric + unit vectors => prototype DIRECTIONS are the consumed coordinate | `run_h6_reset.py:81-101`; `bicyc.py:359-365, 699-705, 719-733` |
| C058 crash forensics: raw-coordinate cycle-closure penalty on Gaussian probes inflated prototype/covariance scales (`lebt_old_sig_trace` 330,923.8 vs C015 761.9) and `torch.linalg.cholesky` raised non-PD at t7 -> CANDIDATE_RUNTIME_ERROR | `knowledge_archive/C059.md` (prior facts), daily memory 2026-12-26 C058 crash entry |
| C058 design: penalty `(lambda_cycle/lambda_bi) * mean ||D_g(A_g(u)) - u||^2` on deterministic probes from the stored Gaussians | `knowledge_archive/C057.md` (C058 OSCC design) |

## B. Historical evidence (memory snapshot ms_0c7a70bd1466df3d)

- **C015 parent 10ep seed0 (7dfec3241f23)**: P0 +1.44/+0.469/+1.73 cov 8/10;
  P3 +1.94/+0.909/+0.74 cov 16/20; 30ep FAILED P0 +0.02/+0.268/-0.43 cov 5/10;
  P3 +1.35/+0.346/+0.28 cov 13/20.
- **dtaw/dgap decomposition** (C058/C059 archives): 10ep P0 dtaw +2.35 vs dgap
  -0.91; P3 dtaw +3.98 vs dgap -2.04; P3 t8 +13.6/-14.4; t19 +11.0/-13.6;
  30ep P3 early tasks t1..t5 dtaw near 0 but dgap -1.0..-4.0.
- **C058 OSCC (b7739d2f85a8)**: crashed (CANDIDATE_RUNTIME_ERROR) - not
  falsified; root cause unconstrained radial inflation of the raw-norm cycle
  penalty; never produced canonical metrics (evidence_scope none_crashed).
- **C059 PGST (098e865b1b19)**: gauge-free Gram shape penalty w=2.0 on
  A_map(old_means), no distiller reference -> P0 +1.23/+0.364/+1.34 cov 6/10;
  P3 +1.47/+0.646/-0.39 cov 15/20; ALGORITHM_GATE_FAILED (P3 F_last -0.39).
- **C057 HRS (123d95c8bcf1)**: lowering the boundary refit LR dose collapsed
  between-prototype scatter (P3 btr 321->185.8 at t5, ->110.6 at t19), task0
  taw 55.2% vs tag 0.0% -> the boundary refit is load-bearing for
  inter-prototype separation.
- **C060 VMWB (76967ced9bb5)**: view-matched newborn moments -> P0 7/10, P3
  14/20, six positive deltas; ALGORITHM_GATE_FAILED on coverage.
- **C067 FATD (9c3ca4a67505)**: teacher train-mode frame -> P3 F_last -0.37,
  cov P0 7/10 P3 10/20; C068 IWO (c87b30de3ce2): companion identity init ->
  P0.d_F_last -6.28, P3.d_F_last -14.22, cov 7/10, 9/20.
- **Same thin cells across C016-C068**: P0 t1/t5/t7/t8/t9; P3 t5/t8/t11/t13/t14/t19.

## C. Do-not-repeat boundary (why GACC is a legitimate new candidate)

- **C058 (OSCC)** crashed deterministically and produced no canonical metrics:
  per §5B this is NOT a falsified algorithm hypothesis; a root-cause repair
  re-run with independent identity is explicitly permitted. GACC changes the
  mathematical object: raw squared norm on Gaussian probes -> scale-free
  angular residual `1 - cos(D_g(A_g(mu_c)), mu_c)` on the stored class means,
  whose gradient is exactly orthogonal to the output and whose value is
  exactly invariant to positive rescaling — the crash's radial descent path is
  removed identically, not clamped.
- **C059 (PGST)** penalised the gauge-free Gram SHAPE of `A_map(old_means)`
  with no distiller reference (relational constellation preservation).
  GACC's target object is the COMPOSITION `D_g ∘ A_g` with the frozen
  task-trained distiller — a cross-map direction-consistency anchor, a
  different mathematical object and a different causal story (cycle
  inconsistency on old support vs constellation warping), and it uses the
  joint objective's cycle:MSE dose ratio instead of a hand-set w=2.0.
- **C057 (HRS)** changed the boundary refit optimizer dose (failed); GACC
  leaves the optimizer, schedule, warm start and MSE term untouched.
- Other exhausted families (transport moment closures/covariance edits,
  readout precision edits, basis/mask edits, APG edits, momentum carry,
  affine anchor reparameterizations/anchor dose, gradient projection, BN
  frames, companion init, parameter anchor, epoch ramp) are untouched by GACC.

## D. Evidence paths

- Snapshot `autoresearch-lifecycle/memory_snapshots/ms_0c7a70bd1466df3d/`:
  `RESEARCH_KNOWLEDGE.md` (frontier, do-not-repeat), `knowledge_archive/C057.md`
  (C058 design), `C059.md` (C058 crash forensics, PGST result), `C060.md`
  (dtaw/dgap decomposition), `mechanism_fingerprints.json`.
- Task postmortem (C067) and sibling summary (C068):
  `evolve_C069_01_d53981eb` task JSON; C067 evidence commit
  `fd981be1798cea1668b0de4f364a0255c55459ff` on `autoresearch-evidence`.
- Daily execution log `D:\Desktop\H6 generalization\.workbuddy-ai\memory\2026-12-26.md`
  (C058 CANDIDATE_RUNTIME_ERROR incident, root-cause analysis, §5B fix).
