# C045 — Research Evidence

## A. Source locations (mutable scope, read directly)

- `src/approach/bicyc_lebt.py`
  - `Appr._distill_routed` — the only routed path that injects new-to-old
    distillation gradient into backbone features (`L_new2old = MSE(z_old_hat,
    z_old)`); all other KD terms detach `z_new`.
  - `Appr.distill_bidirectional` / `_distill_bidirectional_raw` — dispatch to
    the routed path when `self.lebt_active` (true for `t >= GLIA_LEBT_START_TASK`).
  - New C045 integration: `_c045_bds_enabled`, `_c045_d_transport_map`,
    `_c045_record_bds_batch`, `_c045_flush_bds_telemetry`,
    `post_train_process`.
- `src/approach/lebt_controller.py`
  - `LEBTSpectralTransport.forward(x) = x + (net(x) − x) @ P` (lines ~433–446):
    the residual wrapper whose identity-bypass Jacobian `(I − P)` is the target
    of this candidate.
  - `LEBTController.build` — `P_D` construction: `fisher_d_operator`
    (`0.15 I + 0.85 U_F U_F^T`) or `(U_old * M_D) U_old^T` with
    `M_D = 0.15 + 0.85·core + 0.55·bridge`; eigenvalue floor 0.15.
  - `wrap(net, which)` — returns the cached `LEBTSpectralTransport`.
- `src/approach/h6_invariant_ops.py`
  - `H6InvariantConfig.use_bypass_detached_d_transport` (new, default False).
  - New operator `bypass_detached_residual_map`.
- `src/approach/glia61/config.py`
  - `FROZEN_H6_EFF` (hash `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`,
    unchanged) sets `GLIA_LEBT_START_TASK=5`, `GLIA_APG_START_TASK=6`;
    `candidate_h6_config("H6-AR")` is where the new flag is enabled.
- `src/approach/bicyc_lebt_apg.py`
  - `_current_operator` — CE plastic-channel operator `P_ce = 0.25·((1−blend)I +
    blend·P_apg) + 0.75·(I − 0.5·Q_eff Q_eff^T)`; left untouched by C045.
- `fsccl74/run_h6_reset.py`
  - `patch_eval_official` — `official_eval` calls
    `super(lebt_mod.Appr, self).eval` → `bicyc.Appr.eval` (canonical readout:
    L2-normalized features/prototypes, `covs_inverted` Mahalanobis argmin).
  - `PROTOCOLS`: P0 = 10 tasks × 10 classes; P3 = 20 tasks × 5 classes;
    adapter fit steps per boundary ≈ 95 (P0) vs 45 (P3) at 10ep.

## B. Historical experiment / candidate-ID evidence used

- **C015** (parent, sha `7dfec3241f23`, best-checkpoint 10ep pass):
  - 10ep: P0 `d_A_last=+1.440, d_A_inc=+0.469095, d_F_last=+1.730`, coverage
    **8/10**; P3 `+1.940/+0.909362/+0.740`, coverage **16/20**.
    Evidence: `autoresearch-evidence:
    research/h6_autoresearch/candidates/C015/10ep/result.json` and
    `per_seed/{P0,P3}/seed0/{acc_tag_matrix.json,b0_acc_tag_matrix.json,metrics.json}`.
  - 30ep: P0 coverage 5/10, `d_F_last=-0.430`; P3 coverage 13/20; old-class
    covariance trace growth P0 273.6→605.2 (task 5→9), P3 325.8→1984.6 (6.1×).
    Evidence: `knowledge_archive/C015.md` (stage=30ep), `RESEARCH_KNOWLEDGE.md`.
  - Per-task decomposition vs matched B0 (locally recomputed from immutable
    `acc_tag_matrix.json` of C015):
    - P0 `fin=[3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]`, `diag=[0,-0.4,-0.8,-0.3,-0.4,-1.2,+1.9,+0.4,-2.0,-2.0]`.
    - P3 `fin=[2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]`;
      t8 has `peak=+3.2` but `forg=+4.0`; t14 `diag=-4.2`; t19 `diag=fin=-2.6`, `forg=0`.
- **C041** (XPAS, sha `505a1652de79`), **C042** (loss_ac removal, sha
  `63e18f45e3e7`), **C043** (pooled correlation, sha `d79b64a78e74`), **C044**
  (adapter EMA, sha `a91dcbaba189`): all `stage10_failed` on coverage only
  (P0 7/10 or 4/10, P3 12–15/20) despite six positive signed deltas. Their
  per-task vectors localize the weak tail: last-task t9/t19 always negative
  with `forgetting = 0`; P3 t8 excess forgetting; P3 t14 introduction deficit.
  Evidence: `autoresearch-evidence:research/h6_autoresearch/candidates/<cid>/10ep/per_seed/...`
  and `knowledge_archive/<cid>.md`, `CANDIDATE_HISTORY.md`.
- **C035 / C036** (shas `5dbac51ba52e`, `aec5e32e504e`): their `acc_tag` matrices
  are cell-for-cell identical to C015 at 10ep/30ep because their readout
  buffers were never consumed by `patch_eval_official`'s `official_eval`; this
  documents that only objects actually read by `bicyc.Appr.eval`
  (`self.means`, `self.covs_inverted`) affect canonical metrics. C045 does not
  rely on this class of inert buffer.
- **Historical do-not-repeat** (from `RESEARCH_KNOWLEDGE.md` / C041–C044
  postmortems): XPAS angular repulsion, loss_ac deletion, pooled correlation
  shrinkage, adapter EMA, momentum/curvature/covariance-closure families, APG
  activity/support variants — none of these is C045's Jacobian-edit mechanism.

## C. Key observed facts that motivated H-A1

1. `z_old_hat` is the only `z_new`-dependent tensor in the KD loss; every other
   KD consumer detaches `z_new` (source reading of `_distill_routed`).
2. `P_D` eigenvalues are floored at 0.15 → `(I − P_D)` has nonzero weight on
   most of the 64-D feature space, so the bypass gradient is structurally large
   wherever the residual `e` is nonzero.
3. LEBT activation at fixed task index 5 is the only regime change between
   C015's near-B0 `diag` on t0–t4 and its negative `diag` on later tasks on
   both protocols.
4. Parent 10ep pass margins are exactly the coverage thresholds (8/10, 16/20),
   so even a one-task improvement is meaningful; all five children regressed
   those margins.

## D. Local verification performed (Worker, engineering only)

- AST parse of the three changed Python sources and the new test file: all OK.
- Unit-test coverage mirrors the Verification Contract in `research_spec.md`
  (forward bit-identity, distiller-parameter gradient invariance, exact removed
  `(2/(B·S)) e (I−P)^T` gradient identity, `P=I` boundary zero removal,
  identity-net analytic Jacobian, gating/telemetry/reset, real
  `_distill_routed` flag on/off integration).
- Server CPU results are stored in
  `D:/Desktop/H6 generalization/_evidence_evolve_C045_01_30d8f17f/` (new
  candidate-specific test module, AST, and targeted regression results).
- No formal training, no GPU, no Worker push; formal experiments remain
  Controller-owned.
