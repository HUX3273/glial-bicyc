# BT-APG R1 Protocol

**Version:** R1.0  
**Status:** implementation + preflight/equivalence only. The 15-run formal matrix has **not** been executed. No performance claim is made in this document.

## 0. What this round is allowed to answer

1. Does APG, attached only to the 64-D backbone-feature gradient of BiCyC, improve the stability–plasticity trade-off relative to the same-protocol BiCyC baseline?
2. Should APG modulate all backbone representation gradients (B1), or only the classification/anti-collapse plasticity path (B2)?
3. Is any gain attributable to the learned directional spectral geometry, rather than to a global dose change (B4) or a random rotation of the same spectrum (B3)?

This round does **not** implement A-Jacobian coordinate transport, does not change the official training budget, does not scan APG hyper-parameters, and does not declare SOTA.

## 1. Archived baseline configuration (read, not guessed)

The local comparison point is the archived 200-epoch BiCyC run:

```
evidence/runs/official_cf_lbi1_s1993/args-2026-11-25-21-51-15.txt
```

Its relevant values are:

| Key | Archived value |
|---|---|
| `approach` | `bicyc` |
| `nepochs` | 200 |
| `batch_size` | 256 |
| `num_tasks` | 10 |
| `nc_first_task` | 10 |
| `S` | 64 |
| `lamb` | 1.0 |
| `lambda_bi` | 1.0 |
| `lambda_cycle` | **2.0** |
| `pair_preserve` | true |
| `lambda_pair` | 0.05 |
| `alpha` | 1.0 |
| `beta` | 1.0 |
| `lr` | 0.1 |
| `weight_decay` | 5e-4 |
| `lr_backbone` | 0.01 |
| `lr_adapter` | 0.01 |
| `momentum` | 0.9 |
| `clipping` | 1 |
| `normalize` | true |
| `rotation` | true |
| `distillation` | `projected_bi` |
| `classifier` | `bayes` |
| `criterion` | `ce` |
| `use_test_as_val` | true |

The official implementation's default is `lambda_cycle=1.0` (`bicyc.py` argument default). **The default is not the archived run value.** The archived local baseline used `lambda_cycle=2.0`, and `scripts/run_btapg_round1.sh` reads that value from the archived args file. It stops with a diff if `lamb`, `lambda_bi`, or `lambda_cycle` does not match the frozen comparison point.

The 30-epoch screen is not a performance adjudicator. Any Gate C/D decision must use the full 200-epoch runs.

## 2. Data protocol

There are two code-lock tracks:

| Track | `data_loader.py` md5 | Augmentation |
|---|---|---|
| local repo | `f3d5806b0d85af8a58d0c6efc842d4d4` | upstream, includes `TrivialAugmentWide` |
| server `/data/hxz/official_repro/` | `202461662ddb0a003b41922ebf7594f1` | crop+flip only |

The BT-APG formal matrix must run on the **same track as its B0 comparator**. The archived `official_cf_lbi1` baseline is the server crop+flip track. Do not put a local upstream result and a server crop+flip result in one table without labelling the protocol.

`scripts/verify_btapg_round1.py --track local|server` checks the corresponding md5.

## 3. APG implementation decisions

### 3.1 Time constant: task-length-aware, R059 gain preserved

R059 used 12-D toy streams with 60–500 optimizer steps per task and `rho=0.999`, i.e. a ~1000-step horizon spanning several tasks. BiCyC-CIFAR100-10×10 does **not** have 50,000 samples per task: the 10-task split gives 5,000 samples/task. With batch 256 and the official `drop_last=True` loader,

\[
H_{\text{task}} = \left\lfloor \frac{5000}{256} \right\rfloor \times E = 19E
\]

updates per task. For R1-S (`E=30`) this is **570** updates; for R1-F (`E=200`) it is **3,800**. Copying `rho=0.999` would make K a short-window filter relative to either task.

> Correction: an earlier draft used 50,000 samples/task and `H≈39,000`. That was an error in reading the 10×10 split. The implementation and this protocol now use the measured 5,000/task and 19 updates/epoch. No formal run used the erroneous 39k value.

The implementation therefore uses

\[
\rho = \exp\left(-\frac{1}{H}\right), \qquad H = \text{horizon\_tasks} \times H_{\text{task}},
\]

and rescales the innovation weight to preserve the R059 steady-state gain:

\[
\alpha = \alpha_{\text{ref}} \frac{1-\rho}{1-\rho_{\text{ref}}}, \qquad
\frac{\alpha}{1-\rho} = \frac{\alpha_{\text{ref}}}{1-\rho_{\text{ref}}} = 500.
\]

With `horizon_tasks=1.0`:

| Stage | Epochs/task | Updates/task | rho | alpha |
|---|---:|---:|---:|---:|
| R1-S | 30 | 570 | `0.9982471520705772` | `0.8764239647113814` |
| R1-F | 200 | 3,800 | `0.9997368767282647` | `0.13156163586763858` |

`beta=10.0` is unchanged. This is a time-unit conversion, not a hyper-parameter search. It keeps `beta*K` at the same dimensionless working point as R059 while changing only how long K remembers. `horizon_tasks` is fixed at 1.0 for R1 and is recorded in every diagnostic record.

Task 0's rotation wrapper expands the number of actual updates by a factor of four. K is only accumulated during task 0 (APG is not applied at task 0), so this only makes the task-0 warm-up reach steady state faster; the time constant is defined on the standard un-rotated task length. This is recorded explicitly in the protocol rather than hidden.

### 3.2 64-D spectral coverage and the compensation term

R059 used `top_k=8` in a 12-D representation, i.e. two-thirds spectral coverage. For `S=64` the implementation preserves that ratio:

\[
k = \operatorname{round}\left(64 \times \frac{8}{12}\right) = 43.
\]

The operator is

\[
P = (I+\beta K)^{-1/2} + g_{\text{free}}\,(I-UU^\top),
\]

where `U` is the top-k eigenvector subspace of K and `g_free=0.5`. The first term shrinks gradients most strongly along high-variance activity directions. The second term adds a positive gain on the complement of the top-k subspace, i.e. on directions that the recent activity covariance does not occupy. It is a **plasticity allocation** term, not a claim that those directions are "unprotected old knowledge"; A-Jacobian transport is out of scope for R1.

### 3.3 Gradient routing: the actual B1/B2 split

`GradientPrecondition` is an identity in forward and applies `P.T` only in backward:

\[
\text{forward}(x,P)=x, \qquad
\frac{\partial L}{\partial x} = \frac{\partial L}{\partial y} P^\top.
\]

The 64-D feature is the only tensor routed. Classifier, adapter, and distiller parameter gradients are not routed.

| Arm | CE / AC input | Distillation input | Backbone feature gradient |
|---|---|---|---|
| B0 | official `features` | official `features` | official |
| B1 | `route(features,P)` | `route(features,P)` | \(P(g_{\text{CE}}+g_D+g_{\text{AC}})\) |
| B2 | `route(features,P)` | `features.view_as(features)` | \(P(g_{\text{CE}}+g_{\text{AC}})+g_D\) |
| B3 | as B2, \(P\leftarrow QPQ^\top\) | as B2 | as B2 with shuffled directions |
| B4 | as B2, \(P\leftarrow sI\) | as B2 | as B2 with isotropic dose |

The `view_as` in B2 is a numerically identity operation used only to attach a diagnostic hook to the distillation path. It has an identity backward, so the D path receives exactly the gradient it would receive without APG. This is verified in `test_apg_geometry.py` and in the toy B2 smoke test (`grad_distill_norm_before == grad_distill_norm_after`).

Official stop-gradient semantics are preserved:

- \(L_{\text{new}\to\text{old}} = \mathrm{MSE}(D(z_{\text{new}}), z_{\text{old}})\): backbone has gradient.
- \(L_{\text{old}\to\text{new}} = \mathrm{MSE}(A(z_{\text{old}}), z_{\text{new}}.\mathrm{detach}())\): backbone has no gradient.
- Cycle terms use `detach()` exactly as in `bicyc.py`.

The official order is preserved:

```
total_loss.backward()
clip_grad_norm_(flat_params, 1.0)
optimizer.step()
```

APG's multiplication happens inside `backward`, before clipping. The warm-up

```
if epoch < int(self.nepochs * 0.01):
    features = features.detach()
```

is unchanged. `adapt_distributions()` is not overridden and remains the official implementation.

### 3.4 State lifecycle

- `K` and `P` persist across tasks.
- At task 0, APG only accumulates `EventCapture` and `K`; no routing is applied.
- At each new task, `EventCapture.reset_fast()` clears `e` and `h_prev`; the slow `c` integral and `K` persist.
- The operator used for a batch is the operator formed by the **previous** batch. The current batch's activity updates `EventCapture` and `K` only after `optimizer.step()`, so it can affect only the next batch.
- B3's permutation `Q` is generated once per run with `np.random.default_rng(seed)` and is fixed for all tasks. It does not consume global NumPy or Torch RNG.

## 4. Conditions and seeds

| ID | Approach | APG mode |
|---|---|---|
| B0 | `bicyc` | none (official code path) |
| B1 | `bicyc_apg` | `all` |
| B2 | `bicyc_apg` | `plastic` |
| B3 | `bicyc_apg` | `shuffled` |
| B4 | `bicyc_apg` | `isotropic` |

Seeds and matrix are now split by stage:

| Stage | Epochs/task | Seeds | Matrix | Purpose |
|---|---:|---|---:|---|
| **R1-S** screening | 30 | `1993 1994` | 5 methods × 2 seeds = 10 runs | performance trend, gradient routing, glial geometry state |
| **R1-F** full validation | 200 | `1993 1994 1995` | 5 methods × 3 seeds = 15 runs | formal Gate C/D adjudication, only if R1-S has a positive signal |

R1-S and R1-F must never be merged into one table: their `rho/alpha` are different (Section 3.1), and R1-S is explicitly not a 200-epoch performance predictor. R1-S decision rules are in `research/BTAPG_R1S_PROTOCOL.md`.

## 5. Diagnostics

Each non-B0 run writes `apg_diag/{ARM}_s{SEED}.jsonl`. Records are emitted every 100 batches, at each epoch end, and at each task end. Required fields include:

```
task, epoch, batch,
q_mean, q_max, q_nonzero_fraction, q_saturated_fraction,
K_trace, K_min_eig, K_max_eig,
P_min_eig, P_max_eig, P_fro_norm, P_delta_fro,
P_is_identity, K_is_zero, apg_refreshed,
grad_cls_norm_before, grad_cls_norm_after,
grad_distill_norm_before, grad_distill_norm_after
```

Interpretation rules:

- `q` all zero, `K_trace` not growing, `P` identity forever, or non-finite values are implementation failures first, not reasons to change thresholds.
- B1 should show both `grad_cls_*` and `grad_distill_*` moved by P.
- B2/B3/B4 should show `grad_distill_norm_before == grad_distill_norm_after` for every nonzero D-path record.
- `q_saturated_fraction` is reported, not tuned. A high value is a finding about the feature scale/protocol, not a licence to change `tau` or `kappa` in R1.

## 6. Preflight and acceptance gates

### Gate A — implementation valid

- Official-file md5 audit passes for `bicyc.py`, `main_incremental.py`, `utils.py`, and the declared data-loader track.
- `resnet18.py` is protected by the task spec but has no entry in `BASELINE_CODE_LOCK.md`. The verifier reports it as `OBSERVED_ONLY` (measured `63743c728ce58d5ec52e69e0119c340b`) and fails closed unless `--accept-observed-resnet18` is passed. This is a lock-file gap, not a claim that the file is verified by the lock.
- `test_apg_geometry.py` passes all mathematical, routing, control, and task-boundary tests.
- B0 equivalence passes: official `bicyc` vs `bicyc_apg --apg-mode off`, same seed, same toy protocol, 2 tasks × 2 epochs; initial parameters, per-batch CE loss, post-step parameter checksums, final backbone/distiller/adapter parameters, and prototype means/covs must match. The current toy run is bitwise exact.

### Gate B — APG is actually acting

- q nonzero on at least some batches;
- K nonzero and finite;
- P non-identity and changing;
- B1/B2 routing equations verified item by item, not just final loss.

### Gate C — performance valid (formal matrix only)

B2 vs B0, paired by seed:

- `A_last` improves by at least 1.0 pp;
- `A_inc` does not drop by more than 0.5 pp;
- Forgetting drops by at least 1.0 pp;
- task-9 current-task accuracy does not drop by more than 1.0 pp.

### Gate D — mechanism valid

B2 must beat both B3 and B4. If B2 ≈ B3, the gain is not attributable to the learned activity geometry. If B2 ≈ B4, the gain is a dose effect.

### Gate E — routing choice

Compare B1 vs B2. If B2 > B1, keeping the BiCyC alignment gradient unmodulated is valuable. If B1 > B2, APG may also need to modulate the alignment channel, but the D-path alignment error must be checked for degradation.

## 7. Formal execution

Dry run (R1-S):

```bash
STAGE=R1S DRY_RUN=1 TRACK=local ACCEPT_OBSERVED_RESNET18=1 \
  bash scripts/run_btapg_round1.sh
```

Formal server R1-S run (one process per GPU; use currently free GPUs):

```bash
STAGE=R1S GPU_IDS="0 3 4 5" TRACK=server \
  PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python \
  RUN_PYTHONPATH=shims:src \
  RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
  ARCHIVED_ARGS=/data/hxz/official_repro/BiCyc/results_cf_lbi1/cifar100_icarl_bicyc_official_cf_lbi1_utv_s1993/args-2026-11-25-21-51-15.txt \
  bash scripts/run_btapg_round1.sh
```

`STAGE=R1F` switches to 200 epochs, seeds `1993 1994 1995`, and `results/BTAPG_R1`. Do not launch R1-F until R1-S has a positive signal.

The launcher reads `ARCHIVED_ARGS`, asserts the frozen `lambda_bi/lamb/lambda_cycle` values, passes `--seed "$SEED"` explicitly, and writes to:

```
results/BTAPG_R1S/{args,raw_logs,metrics,apg_diag,tables,code_hashes}/   # R1-S
results/BTAPG_R1/{args,raw_logs,checkpoints,metrics,apg_diag,tables,code_hashes}/  # R1-F
```

`GPU_IDS` defines the worker pool; each GPU receives at most one full training process at a time. The launcher does not backfill a freed GPU until the current batch drains; this is deliberate to avoid two processes sharing a GPU.

## 8. What has and has not been done

Completed in this implementation pass:

- `src/approach/apg_geometry.py`
- `src/approach/bicyc_apg.py`
- `src/approach/test_apg_geometry.py`
- `scripts/run_btapg_round1.sh` with `STAGE=R1S|R1F`
- `scripts/verify_btapg_round1.py`
- `scripts/btapg_metrics.py`
- this protocol and `research/BTAPG_R1S_PROTOCOL.md`
- server worktree `/data/hxz/official_repro/BiCyc_btapg_r1s`
- server preflight, toy B0/APG smoke, and one real CIFAR-100 1-task×1-epoch B2 smoke
- `results/BTAPG_R1S/` scaffolding and 10-command server dry-run manifest

Not done at the time of this protocol revision:

- no completed 30-epoch R1-S run;
- no 15-run 200-epoch R1-F matrix;
- no CIFAR-100 200-epoch BT-APG result;
- no performance adjudication;
- no A-Jacobian transport;
- no change to official BiCyC files.

## 9. Known lock/protocol caveats

1. `src/approach/models/resnet18.py` is listed as protected by the task spec but is absent from `BASELINE_CODE_LOCK.md`. Its measured md5 is `63743c728ce58d5ec52e69e0119c340b`. **R1-S protocol revision (2026-11-29): accepted as an explicit `OBSERVED_ONLY` item for this round.** All B0–B4 runs use the same file, preflight records its hash, and no run modifies it. This is a recorded protocol exception, not a claim that the original lock certified the file. See `research/BTAPG_R1S_PROTOCOL.md` §3 and `BASELINE_CODE_LOCK.md` §1.6.
2. The local repo's `data_loader.py` is the upstream snapshot with `TrivialAugmentWide`; the server's is the crop+flip patch. The formal matrix must run on the same track as its B0 comparator.
3. The server `/data/cifar100` is a non-standard pickle (key `labels`). R1-S stages the standard CIFAR-100 copy at `<worktree>/data/cifar100` and uses a `sitecustomize.py` shim that redirects only requests for exactly `/data/cifar100`. The official `data_loader.py` is not modified. The shim and staged data hashes are recorded in `research/BTAPG_R1S_PROTOCOL.md` §3.
4. The official `--save-models` logger saves the outer `LLL_Net`, while `bicyc.Appr` replaces `self.model` with its own `resnet18`. Checkpoints from that path are not the trained BiCyC backbone. The BT-APG launcher therefore does not treat official checkpoints as the primary evidence; metrics and APG diagnostics are. A dedicated checkpoint hook is future work, not part of R1.
