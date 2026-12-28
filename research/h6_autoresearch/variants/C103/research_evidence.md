# C103 Research Evidence — Decision-Margin Anchor (DMA)

## Startup Read Manifest (actual reads this round)

| Item | Path / ref | Location | Purpose | Complete |
| --- | --- | --- | --- | --- |
| Task queue | `session_agent.py list` output | `D:\Desktop\H6 generalization\glial-bicyc` | pending task selection | yes |
| Task JSON | `autoresearch-lifecycle/agents/tasks/evolve_C103_01_a56365a2.json` | main repo | task/gates/output_schema/manual_research | yes |
| Claim result | `claim.json` (session_agent claim) | `_ctx_C103/` | claim_token, generation, variant_worktrees, worktree_base_sha `3a8ccf5b` | yes |
| Constitution | `.../memory_snapshots/ms_e2ecb4f655348cd7/RESEARCH_CONSTITUTION.md` | snapshot | immutable constraints | yes |
| Architecture | `.../ms_e2ecb4f655348cd7/H6_CURRENT_ARCHITECTURE.md` | snapshot | source navigation | yes |
| Research knowledge | `.../ms_e2ecb4f655348cd7/RESEARCH_KNOWLEDGE.md` | snapshot | Layer-1 summary, frontier, do-not-repeat | yes |
| Frontier | `task.research_frontier` (CURRENT_RESEARCH_FRONTIER block) | task JSON | recent fingerprints C097–C104 | yes |
| Postmortem | `task.postmortem` (C101 30ep) + `task.candidate.failure_context` | task JSON | failed candidate + sibling C102 | yes |
| Manual research | `task.manual_research` / `task.user_requirements` (MR-20261228T182246Z-fe351a) | task JSON | binding user requirements | yes |
| Archive C101 | `.../knowledge_archive/C101.md` | snapshot | PVQ design + do-not-repeat | yes |
| Archive C102 | `.../knowledge_archive/C102.md` | snapshot | WCA design + do-not-repeat | yes |
| Archive C099 | `.../knowledge_archive/C099.md` | snapshot | Pareto merge telemetry | yes |
| Archive C100 | `.../knowledge_archive/C100.md` | snapshot | MSKD collapse, source facts, lessons | yes |
| Direction brief B | `.../directions/B_ANCHOR.md` | snapshot | direction B history (not binding) | yes |
| Long-horizon brief | `.../directions/LONG_HORIZON_BRIEF.md` | snapshot | observable families | yes |
| Source: readout | `src/approach/bicyc.py` (eval 682–742, create_distributions 549–594, train_loop 340–370) | worktree A @ `3a8ccf5b` | readout arithmetic, prototype pooling | yes |
| Source: APG | `src/approach/bicyc_apg.py` (train_backbone 815–1094, _route_features 385–435) | worktree A | CE/KD channels, clip, anti-collapse | yes |
| Source: LEBT | `src/approach/bicyc_lebt.py` (_distill_routed 1024–1224) | worktree A | L_new2old anchor branch | yes |
| Source: LEBT×APG | `src/approach/bicyc_lebt_apg.py` (full) | worktree A | telemetry emit sites, operator | yes |
| Source: config | `src/approach/glia61/config.py` (full) | worktree A | H6-AR flags, FROZEN_H6_EFF | yes |
| Source: invariant ops | `src/approach/h6_invariant_ops.py` (config 27–157, helpers) | worktree A | H6InvariantConfig fields | yes |
| Source: TTFC | `src/approach/h6_c074_ttfc.py` (full) | worktree A | parent readout (C074) | yes |
| C101 commit | `git show 08d06ee8c598` (bicyc.py, h6_c101_pvq.py, config.py) | main repo | PVQ wiring pattern | yes |
| C102 commit | `git show 33db17df462f` (bicyc_lebt.py, bicyc_lebt_apg.py, h6_invariant_ops.py) | main repo | WCA wiring pattern | yes |
| C074 commit | `git show --stat 3e2b5361` | main repo | parent identity | yes |
| Stage config | `tools/autoresearch/stage_config.json` (read-only) | main repo | candidate_variant=H6-AR, gates | yes |
| Missing / not read | full `lebt_controller.py` internals, `pgq_state.py`, all historical PRs | — | not needed for this anchor-level change; transport internals are parent-verified | noted |

Memory freshness: `task.memory_freshness.stale=false`, frontier_sha256
`f7bf8c3c…` matches the live memory at claim time.  The snapshot
`ms_e2ecb4f655348cd7` is the claim-time snapshot.

## Key source facts (verified in this round's worktree)

- `bicyc_lebt._distill_routed:1138–1139`: the default anchor branch is
  `L_new2old = F.mse_loss(z_old_hat, z_old)`, the only KD term carrying
  backbone gradient (`lambda_bi = 2.95`); `z_old = self.old_model(images)` is
  the frozen teacher response on the current batch (`:1041–1042`).
- `bicyc.Appr.eval:682–742`: canonical readout L2-normalises query and means
  and scores `inv(norm_cov(shrink_cov(cov, 3)))`; C074 TTFC scores the mean of
  the quadratic form over two separately normalised views.
- `bicyc.Appr.create_distributions:549–594`: stored prototypes are pooled
  two-view (f(x), f(flip x)) means/covariances.
- `bicyc_apg.train_backbone:917–952`: `features_cls = route_gradient(features, P)`
  carries CE + anti-collapse; `features_kd = features` (identity) carries the
  KD anchor; one global `clip_grad_norm_(flat_params, 1.0)`.
- `bicyc_apg._route_features:420–431`: APG "plastic" mode routes only the CE
  channel; the KD channel is an identity view with a diagnostic hook.
- `glia61/config.py`: H6-AR = QMC-GC + whitened-centers-fisher basis + APG
  separability/support refresh + TTFC readout; `FROZEN_H6_EFF` hash
  `2d93f81d…b287` is preserved by appending flags to `H6InvariantConfig`.
- C101 (PVQ) and C102 (WCA) both added their flags to the `H6-AR` config entry
  and kept `--h6-variant H6-AR` (result `variant == "H6-AR"`), the established
  wiring pattern for this round.

## Historical evidence cited

- C101 30ep (`08d06ee8`, postmortem in task): P0 d_F_last −0.92, coverage 6/10;
  P3 d_F_last −0.01, coverage 16/20 — an eval-only readout change that helped
  at 10ep and hurt at 30ep; 10ep: STAGE_PASSED.
- C102 10ep (`33db17df`): P3 d_F_last −0.13, coverage 13/20 — coordinate-residual
  metric reshaping fails.
- C100 10ep (`dba21753`): P3 −1.450/−0.661/−2.250, coverage 8/20 — per-instance
  pairing is load-bearing on P3; teacher feature power 16.4 (P0) vs 121.3 (P3),
  parent anchor MSE 2.10 vs 38.36.
- C099 10ep (`6a7d402f`): six deltas positive, coverage 6/10 / 15/20;
  `pareto_cos` positive (0.049/0.063) — the conflict premise was false.
- C097 10ep (`ff3b4d0e`): SGNA factor_mean 0.976/0.980 (near-inert), coverage
  7/10 / 15/20; feature power growth 2.16x P0 / 4.13x P3.
- Parent C074 (`3e2b5361`): 10ep P0 8/10, P3 16/20 (uncovered P0 t5 −0.4, t9
  −1.7; P3 t8 −0.8, t13 −2.6, t14 −1.0, t19 −3.0); 30ep P0 d_F_last −0.23 cov
  7/10; 200ep P0 A_last −0.16 cov 6/10, P3 F_last +5.19 cov 9–10/20 with a
  −16 pp T11–T19 immediate-acquisition collapse.

## Mechanism evidence for this candidate

- Hypothesis: the paired coordinate anchor protects coordinates the scale-invariant
  readout never consumes; its scale-sensitive dose grows along the chain and
  crowds out acquisition.  Replacing the coordinate target by a per-instance
  decision-margin anchor on the stored readout scores preserves the decision
  invariant retention needs, is scale-invariant, keeps pairing, and frees the
  radial/coordinate budget for acquisition.
- Falsifier: `dma_flip_frac ≈ 0` under the parent anchor (inert premise), or
  retention/coverage damage vs the parent C074 10ep baseline, or a
  identically-zero hinge on real batches.
- Activation counts: `["dma"]` (emitted as `h6_c103_dma` records with
  `dma_active=1`, `dma_batches`, `dma_margin_viol_mean`, `dma_flip_frac`,
  `dma_mean_gap`, `dma_old_classes` on every LEBT-active task).
- Distinction from C020/C021: DMA preserves the argmin decision with a margin
  (not the full posterior KL), is in readout score units (not nats), and is
  scale-invariant by construction (not dose-matched by a running ratio).
- Distinction from C102: the coordinate residual is no longer the minimised
  object; C102 kept the coordinate residual and changed its metric.
