# C115 — SGAT: stored-class-state gated activation of LEBT and APG (implementation card)

- **cid**: C115
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `d65df5f6a7798a45a5325b06dafd2b8f0eecb1ab` (C074 `3e2b5361` + harness `320acf09`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR opens its LEBT transport router and APG plastic-channel protection with
hard-coded task indices (`GLIA_LEBT_START_TASK=5`, `GLIA_APG_START_TASK=6`).
At the same index the two protocols hold different stored memory: P0 has 50/60
old-class Gaussians, P3 only 25/30, so on P3 the state-estimated operators act
on a rank-deficient old-class geometry (whitened Fisher rank <= 24 of 64;
APG top-16 protection basis spans 16/24 = 67% of the achievable between-class
subspace vs 16/49 = 33% on P0) and for 75%/70% of the chain instead of
50%/40%. Replacing the index indicator with a stored-class-count indicator on
`n_old` thresholded at the verified P0 onset state (50 / 60) makes the
operating point protocol-invariant: identity on P0, same stored-class state on
P3 (tasks 10 and 12).

## Mathematical mechanism

```
parent:  lebt_active = lebt_mode * 1[t >= 5]      apg_gate = 1[6 <= t <= end]
SGAT:    lebt_active = lebt_mode * 1[n_old >= 50] apg_gate = 1[n_old >= 60] * 1[t <= end]

n_old(t) = t * nc_first :  P0 -> 10t (50 at t=5, 60 at t=6: identity)
                           P3 ->  5t (50 at t=10, 60 at t=12)
```

- P0 bit-identical: every P0 task takes the parent branch.
- P3 deferred tasks: t=5..9 (LEBT, 5 tasks), t=6..11 (APG, 6 tasks).
- No task index / task count / protocol literal / future information; no
  parameter, loss, state write, rank, dose or readout change.

## Code changes

- `src/approach/h6_c115_state_gate.py` (new): `flag_enabled`, `thresholds`,
  `lebt_active_by_state`, `apg_gate_by_state`, `gate_record`.
- `src/approach/h6_invariant_ops.py`: appended-last fields
  `use_state_gated_activation: bool = False`,
  `state_gate_lebt_classes: int = 50`, `state_gate_apg_classes: int = 60`.
- `src/approach/glia61/config.py`: `use_state_gated_activation=True` on the
  `H6-AR` entry only.
- `src/approach/bicyc_lebt.py`: import + `pre_train_process` fixed-onset branch
  consults `lebt_active_by_state` when the flag is on.
- `src/approach/bicyc_lebt_apg.py`: import; `_apg_gate_open` override; per-task
  `h6_c115_state_gate` telemetry via `_apg_emit`.
- `tests/test_h6_c115_state_gate.py` (new): Verification Contract V1–V7 (10
  tests).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR opens LEBT routing and APG protection at hard-coded task indices (5, 6), which on P3 (5 classes/task) means a rank-deficient old-class regime (25/30 stored classes; APG top-16 basis spans 67% of the achievable between-class subspace vs 33% on P0) and a 3x larger active fraction of the chain. Thresholding activation on the stored old-class count at the verified P0 onset state (50/60) reproduces P0 bit-for-bit and opens the same mechanisms at the same stored state on P3 (tasks 10/12).", "falsifier": "c115_gate_active == 0 or c115_lebt_on/c115_apg_on never 1 (inert); or P0 deviates from the parent gate sequence; or active telemetry with P3 terminal coverage <= 16/20 and unchanged thin cells t8/t13/t14/t19 while P0 is identical (non-binding); or P3 signed deltas <= 0 / coverage < 16/20 with degraded t5..t11 (harmful).", "activation_counts": ["c115_gate_active", "lebt", "apg"], "effect_counters": {"c115_lebt_on": 1, "c115_apg_on": 1}} -->

## Verification Contract

V1 flag only on H6-AR + env kill switch; V2 P0 identity / P3 onset t=10,12;
V3 boundaries + modes; V4 deferred counts 0/0 on P0 and 5/6 on P3; V5 telemetry
record; V6 pre_train_process / _apg_gate_open integration; V7 source wiring.
Server CPU verification result is recorded in `research_evidence.md` and
`scientific_fields.json` (`mechanism_fingerprint.verification_result`).

## Falsifier summary

- Inert/miswired: `c115_gate_active == 0` or `c115_lebt_on`/`c115_apg_on`
  never 1; P0 not identical to the parent gate sequence.
- Non-binding: active telemetry and P0 identical, but P3 coverage <= 16/20
  and thin cells t8/t13/t14/t19 unchanged (t8 stays negative).
- Harmful: P3 signed deltas <= 0 or coverage < 16/20 with degraded t5..t11.
