# BT-APG R1 Implementation Audit

## 1. Files added

| File | Role |
|---|---|
| `src/approach/apg_geometry.py` | NumPy APG state, EventCapture, gradient preconditioner, B3/B4 controls, stats |
| `src/approach/bicyc_apg.py` | `Appr(OfficialAppr)` sibling plugin; modes `off/all/plastic/shuffled/isotropic` |
| `src/approach/test_apg_geometry.py` | standalone T1–T9 tests |
| `scripts/run_btapg_round1.sh` | archived-config launcher, explicit seeds, GPU worker pool |
| `scripts/verify_btapg_round1.py` | hash/config audit, unit tests, toy B0 equivalence, toy APG smoke |
| `research/BTAPG_R1_PROTOCOL.md` | frozen protocol |
| `research/BTAPG_R1_REPORT.md` | current report |
| `results/BTAPG_R1/` | results scaffold + preflight/toy evidence |

No existing official file was edited.

## 2. Official-file hash audit

Local track, measured 2026-11-29:

| File | md5 | Lock status |
|---|---|---|
| `src/approach/bicyc.py` | `354a3180412069941b483826cae3a0dc` | PASS (lock) |
| `src/main_incremental.py` | `002b273c3a9e917b221bf5a8ae6f2421` | PASS (lock) |
| `src/datasets/data_loader.py` | `f3d5806b0d85af8a58d0c6efc842d4d4` | PASS (local upstream track) |
| `src/utils.py` | `452bbeea9818253888f336e4b5cfbdc2` | PASS (lock) |
| `src/approach/models/resnet18.py` | `63743c728ce58d5ec52e69e0119c340b` | **OBSERVED_ONLY**; no lock entry |

The verifier fails closed on `resnet18.py` unless `--accept-observed-resnet18` is passed. This is a lock-file gap, not a verified PASS.

The server crop+flip data-loader track is `202461662ddb0a003b41922ebf7594f1`; the verifier accepts either track only when explicitly selected.

## 3. `bicyc_apg.py` behavior

### 3.1 `off` mode

```python
if self.apg_mode == "off":
    return super().train_backbone(t, trn_loader, val_loader, num_classes_in_t)
```

No reimplementation. The toy B0 test confirms bitwise equality of initial/final parameters, per-batch CE losses, post-step parameter checksums, distiller/adapter parameters, and prototype means/covs.

### 3.2 On-path loop

The on-path mirrors `bicyc.py:371-497`:

- rebuild train/val loaders with `shuffle=True/False`, `drop_last=True`;
- task-0 rotation path with `local_C=4*num_classes_in_t` and batch division by 4;
- `_build_mlp()` distiller/adapter;
- `criterion = self.criterion(local_C, self.S, self.device, smoothing=0.0)`;
- `flat_params` and `param_groups` exactly as official;
- `get_optimizer(...)`, `lr_scheduler.step()` per epoch;
- warm-up `features = features.detach()` when `epoch < int(nepochs*0.01)`;
- official `compute_rotations`, `distill_bidirectional`, `loss_ac`, `_fp_make_adv`, `_fp_gradnorm`;
- `total_loss.backward()`, `clip_grad_norm_(flat_params, 1.0)`, `optimizer.step()` in that order;
- `distiller_module`/`adapter_module` deep-copied at task end.

Only the feature tensors passed to `criterion`, `loss_ac`, and `distill_bidirectional` are changed, and only in the on modes.

### 3.3 Gradient routing

`GradientPrecondition.forward` returns `x.view_as(x)`; `backward` returns `grad_output @ P.T`. It is applied only to the 64-D feature. Tests verify:

- B1: `(g_CE + g_D + g_AC) @ P.T`;
- B2: `g_CE @ P.T + g_AC @ P.T + g_D`;
- classifier/adapter/distiller parameter gradients unchanged;
- B2 D-path gradient bitwise unchanged.

### 3.4 State timing

```
P_used = operator from previous batch
features = model(images)
route features
losses
backward
clip
optimizer.step()
EventCapture.update(current features)
APG.form(current features, q)
```

The current batch never modulates its own gradient.

### 3.5 Task boundary

`pre_train_process(t>0)` calls `EventCapture.reset_fast()`:

- `e = 0`
- `h_prev = None`
- `c` kept
- `K` kept

Task 0 only accumulates; it does not route. This is a task-local eligibility / persistent geometry combination, not the original continuous R059 state.

## 4. B3/B4 controls

- B3: `Q` generated once per run with `np.random.default_rng(seed)`; `P_shuffled = Q P Q^T`; eigenvalues preserved; Q fixed across tasks; no global RNG consumption.
- B4: `scale = sqrt(sum(P*P)/64)`; `P_iso = scale * I`; Frobenius norm matched. `trace(P)/64` is not used.

## 5. Diagnostics

`apg_diag.jsonl` records:

- batch, epoch, task;
- q mean/max/nonzero/saturated fraction;
- K trace/min/max eig;
- P min/max eig/fro norm/delta;
- P identity flag, K zero flag, refresh flag;
- CE/AC and D-path gradient norms before/after routing.

The toy B1/B2/B3/B4 smoke passed. The toy data showed some q saturation; that is reported, not tuned.

## 6. Known issues / boundaries

1. `resnet18.py` lock gap (above).
2. Local vs server data-loader augmentation track; formal matrix must use one track consistently.
3. Official `--save-models` saves the outer `LLL_Net`, not `bicyc.Appr.model`; R1 does not rely on those checkpoints.
4. No A-Jacobian transport; K is a 64-D activity covariance, not a transported old-knowledge geometry.
5. No formal matrix and no performance claim.
