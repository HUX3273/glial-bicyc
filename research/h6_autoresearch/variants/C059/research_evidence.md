# C059 PGST — Source and Evidence References

All evidence below was read-only verified during task `evolve_C059_01_0ad8ebff` (claim generation 1,
snapshot `ms_3c5db4b701a5ee6c`, snapshot frontier sha256
`3b76c898c60d4e4da280a32cb9a2e749a250e7798d842d93b5cff8f6c6005f41` matching live frontier;
all four `memory_hashes` verified by local sha256; `memory_freshness.stale == false`).
No formal experiments were run by Worker; no server or local files outside own variant worktrees and
temporary scratch files were modified; server access for forensics was strictly read-only.

## 1. Source locations (worktree base `2e38e36b2b41ec43a246f3e96da3530edc20f2a2`)

| File / lines | Verified content | Role in C059 design |
| --- | --- | --- |
| `fsccl74/run_h6_reset.py:81-101` | `patch_eval_official` replaces `bicyc_lebt.Appr.eval` when `lebt_active` with `super(lebt_mod.Appr, self).eval`; `OfficialAppr.eval` used on all stages | Canonical `acc_tag` uses official normalized-Mahalanobis readout (not `_evaluate_raw_gate`), so `acc_taw` vs `acc_tag` decomposition is readout-consistent |
| `fsccl74/run_h6_reset.py:407-445` | `--normalize`, `--S 64`, `--lambda-bi 2.95`, `--lambda-cycle 2.0`, `--lambda-pair 0.05`, `--alpha 1.0`, `--beta 1.0`, `--lr-adapter 0.01`, `--batch-size 256` | Refit MSE, `loss_ac` and LR match parent parameters |
| `src/approach/bicyc.py:339-370` | `train_loop`: `train_backbone` -> `adapt_distributions` (t>0) -> `create_distributions` -> `covs[i]=shrink_cov(covs[i],3)`, `norm_cov`, `inv` | Readout precision `P_c` depends on transported `self.covs`, so map fitting changes `P_c` via QMC pushforward without touching `train_loop` |
| `src/approach/bicyc.py:549-594` | `create_distributions` computes `mu`, `cov_raw`, `shrink_cov(..., self.shrink)` and appends to `means`, `covs`, `covs_raw` | C059 leaves newborn state creation untouched |
| `src/approach/bicyc.py:681-714` | Official `eval`: `normalize(f)-normalize(means)`, quadratic `diff @ covs_inverted @ diff`, `argmin` | Explains why cross-task prototype geometry (`v_c` positions and `P_c` shapes) governs `tag - taw` |
| `src/approach/bicyc_lebt.py:670-707` | `_h6_affine_support_teacher` active only when `GLIA_H6_VARIANT=="H6-AR"`; `loss_weight = n_old/n_pairs` | Existing weak affine center anchor (~0.01–0.04); C059 adds relational Gram term in addition, does not reparameterize affine anchor |
| `src/approach/bicyc_lebt.py:712-856` | `_adapt_unrouted_quadrature`: warm-start from `self.adapter_module`, `get_adapter_optimizer`, `nepochs//2` epochs, `MSE + affine + alpha*loss_ac`, QMC `map_class` with `adapter`, writes `means/covs` | C059 PGST hook location for pre-onset boundaries; map_fn = `adapter` |
| `src/approach/bicyc_lebt.py:1226-1630` | `_adapt_routed`: `A_g = ctl.wrap(adapter, "A")` at line 1266; refit loss on `A_g(z_old)`; `_pgq.map_class(..., A_g, ...)` at line 1501; `covs_raw[c] = cov_raw_new` at line 1552 | C059 PGST hook location for routed boundaries; map_fn = `A_g` (exact deployed transport map) |
| `src/approach/bicyc.py:673-676` | `get_adapter_optimizer`: SGD lr=`lr_adapter`, wd `5e-4`, momentum `0.9`, MultiStepLR `(30,60,90)` | C059 does not modify optimizer or schedule (C057's channel untouched) |
| `src/approach/lebt_controller.py:433-448` | `LEBTSpectralTransport.forward(x) = x + (net(x)-x) @ P` | `A_g` passes parameter gradients to `adapter` and preserves `M` shape `(n_old, S)` |
| `src/approach/lebt_controller.py:779-1035` | `build`: `Sig` from `covs_raw.mean(0)`, `C_slow = 0.5*C_slow + 0.5*Sig_n`, `U_new` hypergraph basis, `P_A = U_new diag(M_A) U_new^T`, `M_A = 0.15 + 0.85*ca_new` | Mask/profile edit family excluded (C010/C012/C022/C049/C050 do-not-repeat); C059 touches none of `build` |
| `tools/autoresearch/h6_rules.py:157-193, 362-452` | `coverage_formula = count(matrix[-1][i] >= B0_matrix[-1][i])` (ties count), six signed deltas strict > 0, `v3_strict` | Exact Gate conditions quoted in plan and falsifiers |
| `tools/autoresearch/h6_rules.py:676-720` and `remote_runner.py:313-324` | `evaluate_mechanism_evidence` reads `diag_counts` keys; `diag_counts` has `pgq, pgq_eval, lebt, apg` line counts | Card `activation_counts=["apg","lebt"]`, `effect_counters={}`; C059 emits to `apg` JSONL via `_apg_emit` |
| `tools/autoresearch/official` / `src/official_metrics.py` | `compute_official_metrics`: `A_last` mean of last row (uniform class counts), `A_inc` mean stage weighted acc, `F_last` mean `max(0, max_{j>=i} a[j,i] - a[-1,i])` | Exact formulas used in all postmortem numbers |

## 2. Canonical matrices and local Evidence bundles

- Local Evidence root (read-only):
  `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/evidence/<CID>/<stage>/per_seed/<proto>/seed0/{acc_tag_matrix.json,b0_acc_tag_matrix.json,metrics.json,b0_metrics.json}`
  and `result.json`. `acc_tag_matrix.json` stores `{"matrix": [...], ...}` in percentage units.
- C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`) 10ep seed0:
  - P0: `A_last` delta `+1.44`, `A_inc` `+0.4691`, signed `d_F_last` `+1.73`, coverage 8/10; terminal deltas
    `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`; B0 last row `[30.9,9.6,18.9,8.7,27.4,14.5,14.7,19.5,14.3,16.8]`.
  - P3: `+1.94 / +0.909 / +0.74`, coverage 16/20; terminal deltas
    `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
- C015 30ep seed0:
  - P0: `+0.02 / +0.268 / -0.43`, coverage 5/10, terminal deltas `[1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5]`.
  - P3: `+1.35 / +0.346 / +0.28`, coverage 13/20 (ties count), terminal deltas
    `[1.0,-3.4,-4.0,-0.2,-2.0,-1.6,2.4,-1.8,2.4,5.2,0.0,0.4,-0.6,5.8,3.6,0.2,8.2,3.2,5.6,2.6]`.
- C057 (`123d95c8bcf1`) 10ep seed0 (local `evidence/C057/10ep`):
  - P0 deltas `+0.13 / -0.5522 / -1.23`, cov 5/10, terminal deltas `[-5.6,-3.0,-1.3,-0.9,1.2,-2.8,4.0,3.5,4.0,2.2]`.
  - P3 deltas `-1.29 / -2.7465 / -11.02`, cov 8/20, terminal deltas
    `[-17.8,-6.6,-2.8,-2.0,-1.4,-6.0,-3.6,0.4,-6.0,1.6,-10.6,1.0,6.8,-0.2,-5.8,-0.6,7.2,2.8,9.0,8.8]`.
- Near-miss 10ep candidates from local Evidence (for dedup and context):
  - C039 (`0d53e79455da`): 6/6 positive, P3 cov **17/20**, P0 cov 7/10; P3 t8 `-0.8 -> +0.4` (+1.2), P0 t7 `+0.2 -> -0.4` (-0.6).
    Changed only `controller.C_slow` (trace-normalized QMC pushforward `TNSC` at `_adapt_routed` end). In QMC/C_slow do-not-repeat list.
  - C055 (`10c5dc0b95cd`): 6/6 positive, P3 16/20, P0 7/10 (t1 flipped `0.0 -> -0.1`); backbone `loss_ac` replacement (forbidden).
  - C053 (`3d290c178ebc`): 6/6 positive, P0 8/10, P3 15/20 (t10 flipped `+1.2 -> -1.0`, `-2.2` diff); CE radial equalization (forbidden).
  - C054 (`b7cf3414f9ed`): 6/6 positive, P0 8/10, P3 15/20 (t10 flipped `+1.2 -> -1.4`); tangent covariance `Pi Sigma Pi` readout state edit (forbidden).
  - C051 (`8093fe68a0ed`): passed 10ep (P0 8/10 `+1.44/+0.469/+1.79`, P3 16/20 `+1.70/+0.878/+0.69`), failed 30ep
    (`P0 -0.15/+0.229/-0.35` cov 5/10; `P3 +1.53/+0.363/+0.67` cov 13/20); `L_new2old` SRWA (forbidden repeat).

## 3. Server read-only forensic artifacts (no Worker training executed)

Paths on `hxz@10.108.12.142`:
- Run roots: `/data/hxz/fsccl74_h6_autoresearch/ar_runs/<sha>/10ep/<proto>_s0/attempt1/H6-RESET_*`.
  - `<run>/diag/apg_s0.jsonl`, `<run>/diag/lebt_s0.jsonl`, `<run>/diag/pgq_s0.jsonl`, `<run>/diag/pgq_eval_s0.jsonl`.
  - `<run>/cifar100_icarl_bicyc_lebt_apg_T05_*/results/acc_tag-*.txt` and `acc_taw-*.txt`.
- C058 attempt1 logs: `.../ar_runs/b7739d2f85a8/10ep/P3_s0/attempt1.log` and `P0_s0/attempt1.log`; local
  verify summary `autoresearch-lifecycle/reports/verify_10ep_C058.log`.
  - Traceback frames: `run_h6_reset.py:458` -> `main_incremental.py:285 appr.train` -> `incremental_learning.py:56 train_loop`
    -> `bicyc.py:354 adapt_distributions` -> `bicyc_lebt_apg.py:636` -> `bicyc_lebt.py:658/1587` -> `pgq_state.py:416 map_class`
    -> `pgq_state.py:347 cloud_from_gaussian` -> `pgq_state.py:152 safe_cholesky_pgq` (`cholesky(0.5*(cov_spd+cov_spd.T))`).
- B0 official runs (`acc_taw` + `acc_tag`):
  - 10ep P0: `/data/hxz/fsccl74_h6_autoresearch/runs/SCREEN10_20261213/B0-H6WEIGHT-P0_s0_73c9717621cf_H6W10P0`
  - 10ep P3: `.../SCREEN10_20261213/B0-H6WEIGHT-P3_s0_73c9717621cf_H6W10P3`
  - 30ep P0: `.../BASELINE30_MATCHED_20261215/B0-H6WEIGHT-P0_s0_73c9717621cf_B0H6W30P0`
  - 30ep P3: `.../BASELINE30_MATCHED_P3_20261215/B0-H6WEIGHT-P3_s0_73c9717621cf_B0H6W30P3`
- Key `taw` vs `tag` numbers (last row, percent):
  - C015 10ep P3 `taw` last: `[64.4,56.2,47.0,45.4,46.4,60.6,41.4,52.6,55.2,55.0,70.8,44.4,51.0,55.6,48.6,60.4,48.8,42.8,51.8,60.2]`,
    so `tag - taw` on t8 is `6.6 - 55.2 = -48.6` vs B0's gap `(-48.6 + 14.4 = -34.2)`.
  - C057 10ep P3 `taw` last task 0 `55.2`, `tag` last task 0 `0.0` -> cross-task loss `-55.2` (C015 `-44.0`).

## 4. Historical dedup evidence (code + reports checked via read-only git)

- `git log -S covs_raw[c] = cov_raw_new` found C032 (`bfb30903`) pre-onset `covs_raw` sync -> already falsified
  (10ep 6/6 positive but P0 7/10, P3 15/20); C059 does not touch `covs_raw` sync.
- AST touch map over all 58 candidate SHAs in `CANDIDATE_HISTORY.md`:
  - `_adapt_unrouted_quadrature` and `_adapt_routed` refit loops touched by ~20–28 candidates for:
    affine anchors (C001–C004), momentum carry (C005/C020/C025/C037), covariance/Jacobian transport (C011/C016/C019/C021),
    closures (C026/C028/C031/C032/C033/C038), Polyak EMA (C044), LR schedule (C057), cycle penalty (C058).
  - None added a gauge-free prototype-constellation Gram shape term on `map_fn(self.means)` in refit.
  - `tctc_geom` (`GLIA_TCTC_GEOM="0.0"` in `FROZEN_H6_EFF`) is off, lives in `_distill_routed` (backbone training),
    uses unnormalized-weight Euclidean `cdist` ratios, and no autoresearch candidate enabled or modified it.
    PGST differs: centered trace-normalized inner-product Gram (exact rotation+scale+translation gauge group vs
    `cdist` only translation + non-exact scale gauge), normalized squared Frobenius (`||G_Y-G_M||_F^2 / ||G_M||_F^2`),
    applied in **boundary refit** on `map_fn(old_means)` (exact map used by QMC) rather than backbone optimizer.
- Pointwise anchor / MSE geometry variants excluded by do-not-repeat: C001–C004 (affine target `R(mu)`),
  C029 (target-norm spherical), C030 (identity-normalized scalar MSE ratio), C045/C047/C051 (`L_new2old` variants),
  C041 (cross-set angular repulsion on live backbone features), C056/C027 (cycle connectivity), C034/R371 SGCP
  (gradient conflict merging: R371 200ep A_inc -0.20/-0.77, F_last -1.13/-5.37, P0 cov 2–5/10), R1-S3 C5 naive
  (`research/LEBT_APG_INTEGRATION/RESULTS.md`: KD routed through APG `P` compressed KD gradient to 0.18x,
  `Forgetting 21.33` vs C3 `17.46`, C5 failed Gate A).

## 5. Exploratory CPU numerical sanity (synthetic only, not formal results)

Script executed on server CPU (`CUDA_VISIBLE_DEVICES=''`, pure synthetic 64-D Gaussians, SGD lr 0.01 momentum 0.9,
parent refit terms `MSE + loss_ac + sup_w*L_aff` with `sup_w = n_old/Ntr`, spectral wrapper `A_g = x + (A(x)-x)P_A`,
4 random seeds, P3-like `5 classes/task` and P0-like `10 classes/task` chains):

| fixed weight w | P3-like terminal tag (all old tasks) | P3-like cross-task gap (`tag-taw`) | P0-like terminal tag | P0-like cross-task gap |
| --- | --- | --- | --- | --- |
| 0.0 (parent refit) | 71.41% | -14.69 pp | 82.35% | -8.39 pp |
| 0.5 | 73.33% | -13.72 pp | 80.83% | -9.54 pp |
| **2.0** | **79.81%** | **-11.25 pp** | **82.65%** | **-6.71 pp** |
| 8.0 | 73.65% | -16.99 pp | 78.91% | -9.94 pp |
| 32.0 | 72.09% | -14.98 pp | 78.04% | -9.21 pp |

Interpretation boundary: this is a synthetic micro-analogy, not CIFAR and not a formal Gate predictor. It
only (a) verified that `w=2.0` is a shared interior optimum across both task-granularity settings (not
over-constraining shape to old constellation, not too weak to regularize off-support MLP drift), and
(b) confirmed that shape regularization improves cross-task interference (`tag - taw` gap) rather than
merely `taw`. Toy JSON/stdout are not archived in worktree; numbers recorded verbatim here for traceability.

## 6. Worker verification evidence (filled with real measured results)

- Code round 1 (`code_r1`) and final complete-payload verification run on server CPU in fresh dirs
  (`/tmp/h6_c059_task_c059_<tag>` removed after each run). Exact counts and payload file counts are
  recorded in `C059-impl.md`, `scientific_fields.json` `verification_result` and bundle `verification_plan`
  after test completion (never asserted before measurement).
