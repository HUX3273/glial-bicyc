# C116 — HIBR: horizon-invariant convergence-gated boundary adapter refit (implementation card)

- **cid**: C116
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `d65df5f6a7798a45a5325b06dafd2b8f0eecb1ab` (C074 `3e2b5361` + harness `320acf09`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

At every task boundary H6-AR fits the boundary transport map `A_g` (64->2048->64
GELU MLP, ~131k params) on the current task's paired features for
`nepochs // 2` epochs: 5/15/100 at 10/30/200ep (45/135/900 optimizer steps on
P3, 95/285/1900 on P0). The boundary optimization size therefore scales with
the global training budget while the fitted map is applied to **out-of-support**
stored old-class Gaussians. The boundary operator should be fitted to the same
*convergence state* at every budget and protocol: a fixed horizon-invariant
6-epoch cap plus a plateau stopping rule on the epoch-mean refit loss.

## Mathematical mechanism

```
parent:  E = nepochs // 2            (5 / 15 / 100 at 10 / 30 / 200 ep)
HIBR:    E_cap = 6                   (fixed; independent of nepochs/protocol/size)
         stop at epoch e iff e >= E_cap
            or [ e >= 3 and rel_e < 0.01 for patience=2 consecutive epochs ]
         rel_e = (L_{e-1} - L_e) / max(|L_{e-1}|, 1e-12)
```

- Flag off -> parent bound `nepochs // 2` bit-for-bit.
- Flag on -> 10ep 5 -> <=6 epochs (one extra epoch at most), 30ep 15 -> <=6,
  200ep 100 -> <=6 (up to 16x less boundary over-fit). Adapter LR milestones
  (30/60/90 epochs) never fire inside a <=6-epoch refit at any budget.
- Non-finite epoch loss resets the plateau streak and fails closed to the cap;
  `stopped_early` only from the plateau rule.
- Only the refit loss already computed in the loop enters the rule: no label,
  task index, protocol literal, held-out data or new loss term.

## Code changes

- `src/approach/h6_c116_refit_gate.py` (new): `flag_enabled`, `gate_params`,
  `refit_epoch_budget`, `RefitStoppingGate`, `build_gate`, `telemetry_record`.
- `src/approach/h6_invariant_ops.py`: appended-last fields
  `use_convergence_gated_refit: bool = False`,
  `refit_gate_min_epochs: int = 3`, `refit_gate_max_epochs: int = 6`,
  `refit_gate_rel_tol: float = 0.01`, `refit_gate_patience: int = 2`.
- `src/approach/glia61/config.py`: `use_convergence_gated_refit=True` on the
  `H6-AR` entry only.
- `src/approach/bicyc_lebt.py`: import; both boundary refit loops
  (`_adapt_unrouted_quadrature`, `_adapt_routed`) use `range(_c116_epochs)`,
  accumulate the epoch-mean refit loss, `observe(...)`/break, and emit one
  `h6_c116_refit_gate` record per boundary via `_apg_emit` (guarded).
- `tests/test_h6_c116_refit_gate.py` (new): Verification Contract V1–V6 (11
  tests).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary adapter refit budget nepochs//2 (5/15/100 at 10/30/200ep) ties the boundary operator's optimization size to the global training budget while the fitted map is extrapolated to out-of-support old-class Gaussians; a fixed horizon-invariant 6-epoch cap with a plateau stopping rule on the epoch-mean refit loss fits the operator to the same convergence state at every budget and protocol.", "falsifier": "c116_gate_active == 0 or c116_refit_epochs_run == 0 (inert); or epochs_run == nepochs//2 at 30ep/200ep (gate never binds); or 10ep P0/P3 coverage drops below 8/10 and 16/20 or any signed delta turns <= 0 with active telemetry.", "activation_counts": ["c116_gate_active", "lebt", "apg"], "effect_counters": {"c116_refit_epochs_run": 1, "c116_refit_epochs_cap": 1}} -->

## Verification Contract

V1 flag only on H6-AR + env kill switch; V2 epoch budget horizon-invariance
(5/15/100 vs 6); V3 plateau/min/cap/non-finite/invalid-parameter gate
semantics; V4 telemetry record; V5 simulated refit loop; V6 source wiring of
both refit loops and config. Server CPU verification result is recorded in
`research_evidence.md` and `scientific_fields.json`
(`mechanism_fingerprint.verification_result`).

## Falsifier summary

- Inert/miswired: `c116_gate_active == 0` or `c116_refit_epochs_run == 0`;
  epochs_run == nepochs//2 at 30ep/200ep.
- No effect: plateau never fires and F_last / transport displacement unchanged.
- Harmful: 10ep P0/P3 coverage below 8/10 and 16/20 or any signed delta <= 0.
