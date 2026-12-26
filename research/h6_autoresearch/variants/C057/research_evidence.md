# C057 — HRS research evidence (sources, history, numbers)

All sources read-only from the base worktree `ce092b7b40d464d1533fd7a17292101258183f4c`
(C015 lineage `7dfec3241f23` + harness sync) and the immutable evidence branch
`autoresearch-evidence` / `autoresearch-lifecycle/verify`.

## 1. Source locations (base worktree)

| fact | location |
|---|---|
| backbone optimizer horizon-relative milestones `(int(0.3n), int(0.6n), int(0.9n))`, `lr *= 0.1` for t>0, SGD momentum 0.9, gamma 0.1 | `src/approach/bicyc.py:664-671` |
| adapter boundary optimizer `SGD(lr=lr_adapter, wd=5e-4, momentum=0.9)` + `MultiStepLR(milestones=(30,60,90), gamma=0.1)` | `src/approach/bicyc.py:673-676` |
| boundary refit loops `for epoch in range(self.nepochs // 2)` + `lr_scheduler.step()` per epoch | `src/approach/bicyc_lebt.py:768-802` (`_adapt_unrouted_quadrature`), `1323-1448` (`_adapt_routed`) |
| adapter MLP `Linear(S, 32S)-GELU-Linear(32S, S)`, S=64 (135,232 params) | `src/approach/bicyc.py:261-266` |
| warm start from `self.adapter_module` (backbone-trained adapter) | `bicyc_lebt.py:736-741`, `1236-1242` |
| H6-AR frozen config entry (`H6InvariantConfig` table) | `src/approach/glia61/config.py:354-361` |
| runner argv (nepochs, batch 256, lr 0.1, lr-adapter 0.01, momentum 0.9, wd 5e-4, lambda-bi 2.95, lambda-cycle 2.0, lambda-pair 0.05, normalize, rotation) | `fsccl74/run_h6_reset.py:408-440` |
| flag field appended to `H6InvariantConfig` | `src/approach/h6_invariant_ops.py:28-149` |

## 2. Historical candidate evidence (immutable records)

- **C015 10ep** (`7dfec3241f23`, `autoresearch-lifecycle/verify/7dfec3241f23/result.json`,
  evidence `research/h6_autoresearch/candidates/C015/10ep/`): STAGE_PASSED.
  P0 +1.44/+0.469/+1.73, cov 8/10, terminal deltas `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`;
  P3 +1.94/+0.909/+0.74, cov 16/20, terminal deltas
  `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
- **C015 30ep** (`C015/30ep/result.json` on `autoresearch-evidence`):
  ALGORITHM_GATE_FAILED on `P0.d_F_last -0.43`, `P0 coverage 5/10`, `P3 coverage 13/20`.
  P0 +0.02/+0.268/-0.43, terminal deltas `[1.7, -0.8, 1.4, -1.7, 0.6, -1.2, -2.2, 2.7, 0.2, -0.5]`;
  P3 +1.35/+0.346/+0.28, terminal deltas
  `[1.0, -3.4, -4.0, -0.2, -2.0, -1.6, 2.4, -1.8, 2.4, 5.2, 0.0, 0.4, -0.6, 5.8, 3.6, 0.2, 8.2, 3.2, 5.6, 2.6]`
  (early pre-onset tasks t1..t5 lose 3.4/4.0/0.2/2.0/1.6 pp at 30ep while they were all
  positive at 10ep).
- **C051 30ep** (SRWA, archive C051/C054): P0 -0.15/+0.229/-0.35, cov 5/10; P3
  +1.53/+0.363/+0.67, cov 13/20; P0 LEBT-era diag t5 -0.4, t6 -3.3, t7 -0.4, t8 -1.4, t9 -1.2.
- **C055 10ep** (`10c5dc0b95cd`, `verify/10c5dc0b95cd/result.json`): ALGORITHM_GATE_FAILED
  only on P0 coverage 7/10; P0 +1.48/+0.559/+1.52; P3 +1.64/+0.971/+0.33, cov 16/20.
- **C056 10ep** (`7218be86dade`, task postmortem): P0 +0.56/+0.183/+1.51 cov 7/10; P3
  -0.13/-0.073/-0.22 cov 9/20.
- **C037 10ep** (curvature-only second-moment continuity on the adapter, archive C037):
  P0 7/10 (+1.20/+0.40/+1.60), P3 16/20 (+1.65/+0.84/+0.58) — adapter-optimizer
  perturbations land on the same knife edge.
- **C044 10ep** (Polyak-Ruppert tail EMA of boundary adapter parameters): P0 7/10, P3
  12/20 (+0.04/-0.27/-2.92) — shrinking the boundary map's movement can hurt P3, which is
  why HRS keeps the boundary refit's early full-LR progress and only makes its decay
  horizon-relative rather than removing the refit.
- **R358 forensics** (direction brief `directions/A_A_MAP.md`): 30ep A optimizer steps per
  boundary 255 (P0) vs 120 (P3); boundaries 9 vs 19; total A steps ~2295 vs ~2280;
  transport ops 450 vs 950; APG routed batches 2040 vs 3360.
- **C014 APG refresh precedent** (archive C014 / R52): a fixed step cadence produced
  9..340 rebuilds per task across budgets; replacing it with a horizon-relative cadence
  removed the budget dependence. HRS applies the same horizon-invariance principle to the
  boundary A-map optimizer schedule.
- **Trace growth**: C015 30ep within-class covariance trace P0 273.6→605.2 (2.2x over 9
  boundaries), P3 325.8→1984.6 (6.1x over 19 boundaries); per-hop factor 1.092 vs 1.100.

## 3. Novelty check (mechanism-level, 7-field comparison)

Closest historical mechanisms and why HRS is distinct:

- C005 / C020 / C025 / C037 carry *momentum / second-moment state* across boundaries in
  parameter space; HRS carries no state and changes no gradient — it changes the
  boundary optimizer's LR *schedule* to be horizon-relative.
- C044 averages boundary iterates (Polyak-Ruppert); HRS keeps the exact SGD recursion and
  only applies the backbone's own 0.3/0.6/0.9 fractional decay to the boundary horizon.
- C014/C028 touched APG refresh/onset rules; HRS touches only `get_adapter_optimizer`.
- No candidate C001-C056 modified `get_adapter_optimizer` or the boundary LR schedule
  (fingerprints C001-C056 audited; none lists milestones/scheduler/LR schedule).
- Not a do-not-repeat family: not a readout covariance edit, not an anchor dose/geometry
  edit on L_new2old, not a QMC closure, not a LEBT mask/APG basis edit.

Falsified boundary of the hypothesis: if the boundary refit is *beneficial precisely
because it is hot* at 10/30ep, then HRS will fail the 10ep gate; that would establish that
the 10/30ep gates reward a 3x-hotter boundary refit than the 200ep stage and that the
frozen milestones are a deliberate (not accidental) budget-dependent design.

## 4. Evidence boundary

All cited metrics are single-seed (seed 0) stage results produced by the Controller's
official evaluator; they are screening/confirmation evidence, not cross-seed robustness.
No GPU training was run by the Worker.
