# C093 — DABC research evidence

## 1. Startup Read Manifest (actual reads this session)

| Path / ref | Version / id | Category | Read | Use |
|---|---|---|---|---|
| `_claim_C093.json` (claim result + task JSON) | task `evolve_C093_01_b547ceac`, gen 1, base `951d503c81e9c15eb8930eab2e484bed990d809b`, snapshot `ms_b865bb58e9c04a67` | constraint | full | contract, gates, postmortem, manual_research, variant mapping |
| `task.manual_research` | `MR-20261228T092122Z-794da3`, created 2026-12-28T09:21:22Z, `binding: true` | user_requirements | full (3873 chars) | R1-R5 below |
| `task.memory_freshness` | `stale=false`, frontier sha `614637f8...c949443` | constraint | full | snapshot freshness verified |
| snapshot `RESEARCH_CONSTITUTION.md` | ms_b865bb58e9c04a67 | constraint | full | immutable constraints |
| snapshot `H6_CURRENT_ARCHITECTURE.md` | ms_b865bb58e9c04a67 | source navigation | full | code map |
| snapshot `RESEARCH_KNOWLEDGE.md` | ms_b865bb58e9c04a67 | historical hypotheses | full | frontier, falsified mechanisms, lessons |
| snapshot `CANDIDATE_HISTORY.md` | ms_b865bb58e9c04a67 | historical index | full | candidate lineage C001-C094 |
| snapshot `mechanism_fingerprints.json` | ms_b865bb58e9c04a67 | historical hypotheses | selective (C005, C051, C053, C060, C061-C068, C073-C076, C081-C092) | mechanism-level dedup |
| snapshot `knowledge_archive/C074.md`, `C089.md`, `C090.md`, `C091.md`, `C092.md` | ms_b865bb58e9c04a67 | historical hypotheses / raw summaries | full | parent and recent failure analysis |
| `autoresearch-lifecycle/verify/{dfd61c3e5a77,0ebde93260a2,909cf745dcc3,ad5b29e22730}/result.json` + `evidence/C09{0,1,2}/10ep/report.md` + `evidence/C09{1,2}/10ep/mechanism_diagnostics/diag_counts.json` | local Controller verify/evidence | raw evidence | full for result matrices/diag summaries | per-task terminal/immediate deltas, C091/C092 activation counters |
| `_rgcapg_brain_export_wt/.../C089/10ep_full/telemetry/P3/seed0/diag/{apg,lebt,pgq_eval}_s0.jsonl` | export worktree | raw evidence | sampled/aggregated (all 400 profile batch rows for param_groups; all 20 lebt rows; 210 pgq_eval rows scanned for task-13 classes) | private/shared gradient norms, LEBT SNR, per-class accuracy |
| `evidence/C092/10ep/source_snapshot/src/approach/{h6_c092_cmg.py,bicyc_lebt_apg.py}` | C092 sha `0ebde93260a2` | source | partial | telemetry/emit pattern reference only |
| worktree base `951d503c` `src/approach/{bicyc.py,bicyc_apg.py,bicyc_lebt.py,bicyc_lebt_apg.py,lebt_controller.py,h6_invariant_ops.py,glia61/config.py,pgq_state.py}` | base `951d503c` (src identical to C074 `3e2b5361`) | source | selective sections | training loop, clipping site, config, telemetry |
| worktree base `fsccl74/{run_h6_reset.py,run_b0_official.py}` | base `951d503c` | source | selective (argv, protocols, B0 arms) | active hyperparameters, baseline identity caveat |
| `_dabc_inspect/repo.git` branch `dabc` = `candidate/H6-AR-DABC` HEAD `a09a261b980ce41025f6096d04e7c9da7291f112` (12 commits above `3e2b5361`) | remote branch fetched read-only into a temp bare repo | source / manual deliverable | full for `research/analysis/H6_AR_DABC_EXECUTOR_TASKBOOK.md`, `src/approach/h6_dabc_clip.py`, diff of 5 src files, `tests/test_h6_dabc_clip.py` | ported implementation and taskbook |

Missing / not read: `task.agent_feedback` is null; the live memory file was not read separately
(snapshot marked fresh); C091/C092 full raw telemetry JSONL not present locally (only diag
summaries); C089/C090 full P0 telemetry not scanned (P3 seed0 used); the DABC branch commits
`31902c0`/`fb09499`/`a09a261` beyond the 7 listed files were not applied (harness/docs only, and
the base already carries the b54ff770 harness sync).

## 2. Source locations (base `951d503c`, identical `src/approach` to C074 `3e2b5361`)

- `src/approach/bicyc_apg.py:858-859`: `flat_params = model.parameters() + criterion.parameters() + distiller.parameters() + adapter.parameters()`.
- `src/approach/bicyc_apg.py:978`: `torch.nn.utils.clip_grad_norm_(flat_params, 1.0)` (the single global clip replaced by DABC when flagged).
- `src/approach/bicyc_apg.py:456-490`: `_apg_capture_gradients` already computes per-group pre-clip norms (backbone/classifier/distiller/adapter) and `clip_scale = min(1, 1/(total+1e-6))`.
- `src/approach/bicyc_apg.py:815-1102`: `train_backbone` loop (loss, backward, clip, optimizer.step, telemetry).
- `src/approach/bicyc_lebt.py:1024-1224`: `_distill_routed` (CE routed by APG P; KD anchor L_new2old through D_g; lambda_bi = 2.95 scaled by task/bh/frac).
- `src/approach/bicyc_lebt.py:573-636`: `distill_bidirectional` / `_distill_bidirectional_raw` (pre-LEBT tasks use official BiCyc loss).
- `src/approach/glia61/config.py:354-362`: `H6-AR` config entry (the Controller runs `--h6-variant H6-AR`; `stage_config.json:16 candidate_variant: "H6-AR"`).
- `src/approach/h6_invariant_ops.py:157`: `use_two_view_flip_consistent_readout` (last field before DABC's appended flag).
- `fsccl74/run_h6_reset.py:405-440`: active H6-AR argv (`--batch-size 256`, `--lambda-bi 2.95`, `--lambda-cycle 2.0`, `--pair-preserve --lambda-pair 0.05`, `--lr 0.1`, `--weight-decay 5e-4`, `--alpha 1.0 --beta 1.0`, `--normalize --rotation`).
- `fsccl74/run_b0_official.py:130-160`: `B0-H6WEIGHT` (lambda_bi 2.95) vs `Official-B0` (lambda_bi 5.0) distinction noted in the manual taskbook.

## 3. Historical evidence used

- C074 parent 10ep seed0 (verify `3e2b5361` / evidence C074): P0 deltas +1.990/+0.767/+1.740 cov 8/10;
  P3 +1.780/+0.924/+0.680 cov 16/20; 30ep failed P0 d_F_last -0.23 and cov 7/10 / P3 14/20;
  200ep failed P0 d_A_last -0.16 and cov 6/10, P3 cov 9-10/20.
- C092 CMG 10ep seed0 (verify `0ebde93260a2`): P0 +1.710/+0.743/+1.310 cov 8/10; P3
  +1.550/+0.942/+0.270 cov 14/20; gate fail only on P3 coverage. CMG active:
  `c092_cmg_violation_frac` 0.937 (P0) / 0.978 (P3), `c092_cmg_hinge_mean` 0.341/0.489.
- C091 FSOR 10ep seed0 (verify `dfd61c3e5a77`): P0 +1.930/+0.805/+1.530 cov 9/10; P3
  +1.070/+0.686/+0.060 cov 14/20; active: `c091_ov_before_mean` 0.948/0.973,
  `c091_md_delta_mean` 0.0879/0.1011, core mass 3.93/2.10 -> 22.03/23.26.
- C089 RGC-APG and C090 SPTR 10ep seed0: P3 coverage 15/20 and 14/20; all six deltas positive.
- C089 P3 APG profile batch rows (400 rows): mean pre-clip norms by task (backbone / classifier /
  distiller / adapter): t0 3.4/1.4/0/0, t5 13.3/2.9/17.9/21.5, t10 40.0/5.5/136.6/62.9,
  t13 46.7/11.7/177.2/86.3, t19 49.0/10.4/194.5/108.1; mean `clip_scale` 0.337 (t0),
  0.0355 (t5), 0.0071 (t10), 0.00546 (t13), 0.00493 (t19). Private block dominates from t1.
- Manual research taskbook table (C089/C090, 10ep): private norm > shared norm on 95.0% of P3
  profile rows; mean shared post-norm 0.355 (C089) / 0.357 (C090) under the global clip vs
  DABC counterfactual 0.722/0.722; t13 shared/private pre-norms 48.25/197.65, global factor
  0.00546, shared post 0.262; t19 50.16/222.83, factor 0.00493, shared post 0.249.
- P3 thin-cell decomposition (C074/C089/C091/C092): t19 diagonal = terminal (acquisition),
  t13 immediate +2.4..+3.8 but terminal -2.0..-3.0 (relative retention collapse),
  t14 immediate -3.8..-4.4 with partial relative recovery.

## 4. DABC port evidence (this round)

- Branch `candidate/H6-AR-DABC` HEAD `a09a261b980ce41025f6096d04e7c9da7291f112`, parent
  `3e2b536147e670a70c746673df5307fc30363518`; diff vs parent: 7 files (+590/-3):
  `src/approach/h6_dabc_clip.py`, `src/approach/bicyc_apg.py`, `src/approach/glia61/config.py`,
  `src/approach/h6_invariant_ops.py`, `src/approach/pgq_state.py`,
  `tests/test_h6_dabc_clip.py`, `research/analysis/H6_AR_DABC_EXECUTOR_TASKBOOK.md`.
- Port to base `951d503c`: src/approach and tests are byte-identical to `3e2b5361`
  (`git diff --stat 3e2b5361 951d503c -- src/approach tests` empty), so the branch files were
  copied verbatim except the required activation adaptation: `H6-AR` now carries
  `use_dominance_aware_block_clip=True` and `H6-AR-DABC` is an identical alias (Controller runs
  `--h6-variant H6-AR`); the corresponding assertion in `test_h6_dabc_clip.py` was updated.
- Local + server CPU verification: new tests 12/12 OK (rc=0), 15-module regression 108 tests,
  107 pass, 1 pre-existing failure `test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
  reproduced on pristine base `951d503c` on both local and server. Payload SHA256 mismatches 0
  (6 files), remote AST rc=0, remote dir `/tmp/h6_c093_task_c093_r1` removed. Logs:
  `_evidence_C093/server_test_C093_r1.json`.

## 5. Manual research requirements — response (see spec §9 for detail)

- R1/R2: accepted; DABC answers the acquisition/shared-budget side; retention side is delegated to
  independent C094 (MRAA) rather than a second gradient-budget tweak.
- R3: DABC rule implemented exactly as specified (equal `1/sqrt(2)` radii only when
  `n_P > n_S > 0` and `n > tau`; exact global fallback otherwise; norm-bound proof in spec §3).
- R4: user branch ported onto the task base; activation adapted to the live Controller variant
  (`H6-AR`); baseline-identity caveat recorded, not altered (Controller-owned).
- R5: infrastructure base already includes b54ff770; tests/foundation/regression run on server
  CPU; partition/norm/config invariants asserted; formal 10ep is Controller-scheduled; no
  30ep/200ep authorized here.
