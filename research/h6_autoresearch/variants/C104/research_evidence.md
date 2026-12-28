# C104 Research Evidence — Unrouted Anti-Collapse (UAC)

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
| Source: bicyc | `src/approach/bicyc.py` (loss_ac 30–38, train_loop 340–370, eval 682–742) | worktree B @ `3a8ccf5b` | frozen anti-collapse functional, readout | yes |
| Source: APG | `src/approach/bicyc_apg.py` (train_backbone 815–1094, _route_features 385–435) | worktree B | CE/KD channels, anti-collapse call site, clip | yes |
| Source: LEBT | `src/approach/bicyc_lebt.py` (_distill_routed 1024–1224) | worktree B | L_new2old anchor (untouched by UAC) | yes |
| Source: LEBT×APG | `src/approach/bicyc_lebt_apg.py` (full) | worktree B | telemetry emit sites, operator, P_old mix | yes |
| Source: config | `src/approach/glia61/config.py` (full) | worktree B | H6-AR flags, FROZEN_H6_EFF | yes |
| Source: invariant ops | `src/approach/h6_invariant_ops.py` (config 27–157) | worktree B | H6InvariantConfig fields | yes |
| Source: TTFC | `src/approach/h6_c074_ttfc.py` (full) | worktree B | parent readout (C074) | yes |
| C101 commit | `git show 08d06ee8c598` (bicyc.py, h6_c101_pvq.py, config.py) | main repo | PVQ wiring pattern | yes |
| C102 commit | `git show 33db17df462f` (bicyc_lebt.py, bicyc_lebt_apg.py, h6_invariant_ops.py) | main repo | WCA wiring pattern | yes |
| C074 commit | `git show --stat 3e2b5361` | main repo | parent identity | yes |
| Stage config | `tools/autoresearch/stage_config.json` (read-only) | main repo | candidate_variant=H6-AR, gates | yes |
| Missing / not read | full `lebt_controller.py` internals, `pgq_state.py`, all historical PRs | — | not needed for this regularizer-relocation change | noted |

Memory freshness: `task.memory_freshness.stale=false`, frontier_sha256
`f7bf8c3c…` matches the live memory at claim time.

## Key source facts (verified in this round's worktree)

- `bicyc.py:32–38`: the frozen anti-collapse functional
  `loss_ac(features, beta) = −mean(clamp(diag(cholesky(cov(features) + 1e-6 I)),
  max=beta))`; `alpha = 1.0`, `beta = 1.0` in the frozen H6_eff base
  (`FROZEN_H6_EFF` has no alpha/beta overrides).
- `bicyc_apg.py:950–952`: the anti-collapse call in `train_backbone` is
  `ac, _ = loss_ac(features_cls, self.beta)` — computed on the **routed**
  view `features_cls = route_gradient(features, P)` (`:921–925`), while the KD
  anchor is computed on the **unrouted** identity view `features_kd =
  features.view_as(features)` (`:424–431`).
- `bicyc_apg.py:978`: one global `clip_grad_norm_(flat_params, 1.0)` couples
  the CE (routed) and KD (unrouted) gradient channels.
- `bicyc_apg.py:603–630` / `bicyc_lebt_apg._current_operator`: the effective
  operator mixes the APG activity preconditioner with the old-class projector
  `P_old = I − proj · Q Qᵀ` (rank ≤ `apg_old_k`, `GLIA_APG_OLD_PROJ=0.5`,
  `GLIA_APG_OLD_MIX=0.75`), i.e. the routed view suppresses the stored
  old-class directions where the KD anchor pulls.
- `bicyc.Appr.eval:682–742`: the readout consumes the **unrouted** features.
- `glia61/config.py`: H6-AR composition (QMC-GC + whitened-centers-fisher +
  APG separability/support refresh + TTFC); `FROZEN_H6_EFF` hash
  `2d93f81d…b287` preserved by appending config flags.
- C101/C102 added their flags to the `H6-AR` config entry and kept
  `--h6-variant H6-AR` (result `variant == "H6-AR"`).

## Historical evidence cited

- C101 30ep (`08d06ee8`): P0 d_F_last −0.92, coverage 6/10; P3 d_F_last
  −0.01, coverage 16/20 (10ep: STAGE_PASSED) — eval-only readout change that
  helped at 10ep and hurt at 30ep.
- C102 10ep (`33db17df`): P3 d_F_last −0.13, coverage 13/20.
- C100 10ep (`dba21753`): P3 −1.450/−0.661/−2.250, coverage 8/20 — per-instance
  pairing is load-bearing on P3; teacher feature power 16.4 (P0) vs 121.3
  (P3), parent anchor MSE 2.10 vs 38.36.
- C099 10ep (`6a7d402f`): six deltas positive, coverage 6/10 / 15/20;
  `pareto_cos` positive (0.049/0.063) — the CE/KD conflict premise was false.
- C089 P3 APG probes: `grad_cls_norm_before ~0.01` vs
  `grad_distill_norm_before ~0.08–0.12` on LEBT-active tasks — the KD feature
  gradient dominates the CE channel by ~8–12x, so the unrouted tensor is
  dominated by the KD pull.
- Parent C074 (`3e2b5361`): 10ep P0 8/10, P3 16/20; 30ep P0 d_F_last −0.23 cov
  7/10; 200ep P0 A_last −0.16 cov 6/10, P3 F_last +5.19 cov 9–10/20 with a
  −16 pp T11–T19 immediate-acquisition collapse.

## Mechanism evidence for this candidate

- Hypothesis: the retention objective (KD anchor) moves the unrouted feature
  tensor while the plasticity regularizer (anti-collapse) is computed on the
  APG-routed proxy view; because the routing suppresses the old-class
  directions where the KD pull acts, the regularizer is structurally blind to
  the collapse the KD objective induces.  Relocating the frozen anti-collapse
  functional to the unrouted tensor — the tensor the KD objective moves and
  the readout consumes — limits that side effect at unchanged dose.
- Falsifier: `uac_unrouted_viol_frac ≈ 0` on real batches (no collapse to
  limit), retention/coverage damage vs the parent C074 10ep baseline, or a
  pure dose confound indistinguishable from the collapse signal.
- Activation counts: `["uac"]` (emitted as `h6_c104_uac` records with
  `uac_active=1`, `uac_batches`, `uac_routed_ch_diag_mean`,
  `uac_unrouted_ch_diag_mean`, `uac_routed_viol_frac`,
  `uac_unrouted_viol_frac`, `uac_gap` on every training task).
- Distinction from C019/C087–C089 (APG operator edits, do-not-repeat): UAC
  does not change `P`, the routing, or the CE gradient; it relocates a
  pre-existing regularizer to the other view.
- Distinction from C099: UAC does not merge or reweight the CE/KD gradients;
  it acts on the regularizer's viewpoint.
