# C046 — Research Pseudocode (statement-level, directly translatable to code)

Notation: `P` is `self.covs_inverted`, a `[C_seen, S, S]` float32 tensor of
symmetric positive-definite precision matrices; `D` is the feature dimension;
`τ_c = tr(P_c)`.

```text
# ---------------------------------------------------------------- operator
function EQUALIZE_PRECISION_TRACES(precisions: [C,D,D],
                                   target_trace: float | None = None)
      -> (precisions_eq: [C,D,D], stats: dict):
    assert precisions.ndim == 3
    assert precisions.shape[1] == precisions.shape[2] >= 1 and precisions.shape[0] >= 1
    assert is_finite(precisions)
    p64 := precisions.detach().double()
    sym_err := max |p64 - p64^T|
    assert sym_err <= 1e-4 * max(|p64|, 1.0)          # symmetric-precision guard
    _, info := cholesky_ex(0.5 * (p64 + p64^T))
    assert info == 0 for all classes                  # positive definiteness guard
    tau := sum(diagonal(p64, dim1=-2, dim2=-1))       # [C], traces
    assert tau > 0 and finite(tau)
    tau_target := mean(tau) if target_trace is None
                    else float(target_trace)
    assert finite(tau_target) and tau_target > 0
    scale := tau_target / tau                          # [C] positive scalars
    out64 := p64 * scale[:, None, None]                # eigenvectors/ratios preserved
    out := (0.5 * (out64 + out64^T)).to(dtype=precisions.dtype,
                                        device=precisions.device)
    tau_after := sum(diagonal(out.double(), dim1=-2, dim2=-1))
    stats := {
        "n_classes": C, "dim": D,
        "target_trace": tau_target,
        "trace_before_min/max/mean": min/max/mean(tau),
        "trace_after_min/max": min/max(tau_after),
        "trace_cv_before": std(tau)/mean(tau),           # 0 when C == 1
        "trace_cv_after":  std(tau_after)/mean(tau_after),
        "scale_min/max": min/max(scale),
        "mean_rel_fro_change": mean( ||out_c - P_c||_F / ||P_c||_F ),
    }
    return out, stats
    # invariant: tr(out_c) == tau_target for every c; P'_c = (tau_target/tau_c) P_c
    # no-op when all tau equal; input tensor NOT mutated (out is a new tensor)

# ---------------------------------------------------------------- wiring
function C046_APPLY_READOUT_PRECISION_TRACE_EQUALIZATION(self, t):
    cfg := self._h6_cfg if self._h6_cfg is not None
               else getattr(self._h6_hooks, "cfg", None)
    if NOT bool(getattr(cfg, "use_readout_precision_trace_equalization", False)):
        return None                                    # zero overhead elsewhere
    prec := self.covs_inverted
    if prec is None OR NOT isinstance(prec, Tensor) OR prec.ndim != 3:
        return None
    try:
        out, stats := EQUALIZE_PRECISION_TRACES(prec)     # validation inside
    except (ValueError, RuntimeError) as exc:
        emit {event: "c046_readout_precision_trace_equalization",
              task: int(t), active: 0, error: str(exc)[:200]}   # fail safe, no mutation
        return None
    prec.copy_(out.to(device=prec.device, dtype=prec.dtype))     # in-place
    self._c046_apply_events := self._c046_apply_events + 1
    record := {event: "c046_readout_precision_trace_equalization",
               task: int(t), active: 1,
               c046_apply_events: self._c046_apply_events}
    record.update(stats)
    self._apg_emit(record)                              # -> apg_s<seed>.jsonl
    print("[c046-epte] task", t, "n", record["n_classes"],
          "cv_before", record["trace_cv_before"], "cv_after", record["trace_cv_after"])
    return record

function POST_TRAIN_PROCESS(self, t, trn_loader):
    super().post_train_process(t, trn_loader)         # all parent hooks first
    self._c046_apply_readout_precision_trace_equalization(int(t))
    # ordering: train_loop computed self.covs_inverted from self.covs AFTER
    # adapt_distributions and create_distributions; every training/adaptation/
    # transport/telemetry consumer has already run and saw untouched precisions;
    # main_incremental's stage test loop is the next code to run and it invokes
    # official_eval -> bicyc.Appr.eval -> self.covs_inverted.

# ---------------------------------------------------------------- canonical readout
function OFFICIAL_EVAL_STAGE(obj, t, val_loader) -> (loss, acc_taw, acc_tag):
    u := F.normalize(obj.model(images))                  # unit sphere
    m_c := F.normalize(obj.means[c])
    d_c := u - m_c
    dist_c := d_c^T @ obj.covs_inverted[c] @ d_c         # consumes C046's output
    tag_preds := argmin_c dist_c                          # over all seen classes
    return loss, acc_taw, acc_tag
```

Execution order per task:
1. `pre_train_process` / `train_backbone` / `adapt_distributions` /
   `create_distributions`: unchanged — `self.covs` and every training object
   are hash-identical to C015.
2. `train_loop` tail (`bicyc.Appr.train_loop`): `covs_inverted = inv(norm_cov
   (shrink_cov(self.covs, 3)))` — untouched computation from untouched
   `self.covs`.
3. `post_train_process`: all parent hooks run, then
   `_c046_apply_readout_precision_trace_equalization(t)` rescales each
   precision matrix by `τ*/τ_c` and emits one telemetry record.
4. `main_incremental` stage test loop: `official_eval` → `bicyc.Appr.eval`
   consumes the equalized `self.covs_inverted`; predictions are recorded into
   `acc_tag`, the only quantity that changes vs C015.
5. Next task: `pre_train_process`/`train_loop` rebuild `covs_inverted` from
   untouched `self.covs`; the transform is memoryless per stage.

State lifetime: `self._c046_apply_events` is a cumulative run counter;
`self._c046_last_stats` stores the last emitted record. No parameters, buffers,
state files, or optimizer state are added.
