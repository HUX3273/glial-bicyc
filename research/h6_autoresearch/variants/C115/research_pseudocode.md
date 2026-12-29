# C115 — SGAT statement-level pseudocode

## Module `src/approach/h6_c115_state_gate.py`

```
ENV_FLAG = "GLIA_H6_C115"
LEBT_STATE_THRESHOLD = 50          # stored classes at the verified P0 onset (t=5, 10/task)
APG_STATE_THRESHOLD  = 60          # stored classes at the verified P0 onset (t=6, 10/task)

function flag_enabled(cfg):
    if env[ENV_FLAG] == "0": return False
    return bool(getattr(cfg, "use_state_gated_activation", False))

function thresholds(cfg):
    return (int(getattr(cfg, "state_gate_lebt_classes", 50)),
            int(getattr(cfg, "state_gate_apg_classes", 60)))

function lebt_active_by_state(n_old, lebt_mode, threshold):
    return bool(lebt_mode) and int(n_old) >= int(threshold)

function apg_gate_by_state(n_old, threshold, t, end_task):
    return int(n_old) >= int(threshold) and int(t) <= int(end_task)

function gate_record(t, n_old, lebt_on, apg_on, lebt_threshold, apg_threshold,
                     lebt_fixed_start, apg_fixed_start):
    return {
        event: "h6_c115_state_gate", phase: "task_start", task: t,
        c115_gate_active: 1,
        c115_n_old: n_old,
        c115_lebt_on: int(lebt_on), c115_apg_on: int(apg_on),
        c115_lebt_state_threshold: lebt_threshold,
        c115_apg_state_threshold: apg_threshold,
        c115_lebt_deferred: int((not lebt_on) and t >= lebt_fixed_start),
        c115_apg_deferred:  int((not apg_on)  and t >= apg_fixed_start),
    }
```

## `bicyc_lebt.Appr.pre_train_process(t, trn_loader)` (edited branch)

```
n_old_e = means.shape[0] if means is not None else 0
old_energy = trace(mean(covs_raw[:n_old_e])) if n_old_e >= 2 else 0
if lebt_onset == "energy":
    lebt_active = lebt_mode and old_energy >= onset_energy
elif lebt_onset in ("ready", "count"):
    lebt_active = lebt_mode and n_old_e >= need
else:
    cfg = hooks.cfg if hooks is not None else None
    if flag_enabled(cfg):                       # C115 SGAT
        thr_lebt, _ = thresholds(cfg)
        lebt_active = lebt_active_by_state(n_old_e, lebt_mode, thr_lebt)
    else:
        lebt_active = lebt_mode and t >= lebt_start_task     # parent
if lebt_active:
    _lebt.build(t, self, trn_loader)
```

## `bicyc_lebt_apg.Appr` (new override + telemetry)

```
function _apg_gate_open(self, t):
    cfg = hooks.cfg if hooks is not None else None
    if flag_enabled(cfg) and self.apg_onset == "fixed":
        n_old = means.shape[0] if means is not None else 0
        _, thr_apg = thresholds(cfg)
        return apg_gate_by_state(n_old, thr_apg, t, self.apg_end_task)
    return super()._apg_gate_open(t)            # parent index rule

function pre_train_process(self, t, trn_loader):
    super().pre_train_process(t, trn_loader)
    self._apg_old_q = self._build_old_class_basis()
    self._install_apg_support_prior(t)
    if self.task_proj > 0: self._build_task_conditioned_basis(t, trn_loader)
    cfg = hooks.cfg if hooks is not None else None
    if flag_enabled(cfg):
        try:
            n_old = means.shape[0] if means is not None else 0
            thr_l, thr_a = thresholds(cfg)
            self._apg_emit(gate_record(t, n_old,
                lebt_on=bool(self.lebt_active), apg_on=bool(self._apg_gate_open(t)),
                lebt_threshold=thr_l, apg_threshold=thr_a,
                lebt_fixed_start=self.lebt_start_task,
                apg_fixed_start=self.apg_start_task))
        except Exception as e:
            print("[c115-state-gate] telemetry skipped", repr(e))
```

## Expected per-protocol gate sequences

```
P0 (nc_first=10): n_old(t) = 10t
  t:            0  1  2  3  4  5  6  7  8  9
  LEBT active:  0  0  0  0  0  1  1  1  1  1     (parent identical)
  APG gate:     0  0  0  0  0  0  1  1  1  1     (parent identical)
P3 (nc_first=5): n_old(t) = 5t
  t:            0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19
  LEBT active:  0 0 0 0 0 0 0 0 0 0  1  1  1  1  1  1  1  1  1  1   (parent: 1 from t=5)
  APG gate:     0 0 0 0 0 0 0 0 0 0  0  0  1  1  1  1  1  1  1  1   (parent: 1 from t=6)
```
