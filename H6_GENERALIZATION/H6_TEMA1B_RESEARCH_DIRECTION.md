# H6-TEMA1B — separated historical KD teacher with feature-frame alignment

## Research objective

Continue the single H6 generalization objective: modify H6's existing continual update/retention path while keeping its LEBT/APG structure, coefficients, optimizer, classifier, loader and official BiCyc implementation fixed.

TEMA v1 demonstrated that directly replacing `self.old_model` with an EMA model is structurally invalid. In BiCyc, `old_model` has two coupled responsibilities:
1. It is the old feature source used by `adapt_distributions` to train the old-to-new adapter.
2. The stored `means/covs` were measured in the previous-task student's feature frame. The adapter transports those Gaussian prototypes from that exact frame.

TEMA v1 changed the first source without changing the prototype frame, destroying the adapter's coordinate invariant. The incident report records the resulting catastrophic forgetting and P3 covariance failure.

## Minimal correction: two model roles, one shared KD coordinate frame

Keep the exact task-boundary snapshot:
```python
self.old_model = copy.deepcopy(self.model).eval()
```
It remains untouched and continues to serve prototype adaptation and all old Gaussian operations.

Add a separate frozen/eval `self.kd_teacher`:
- task 1: initialize it from task-0 `old_model`;
- task t>=2: update its weights from the immediately preceding student snapshot:
[
\bar\theta_t=\rho_T\bar\theta_{t-1}+(1-\rho_T)\theta_{t-1},
\quad \rho_T=\exp(-1/(T-2)).
]
The horizon normalization remains unchanged from TEMA v1.

**Important:** merely separating the objects is not sufficient. The EMA model's raw feature coordinates can differ from the current `old_model` frame. H6's LEBT KD routes, adapter input and old-space spectral bases assume that these features are expressed in the previous-student frame. Therefore, before training task t, fit a closed-form similarity-Procrustes alignment from EMA-teacher features to `old_model` features:

[
R_t,s_t,\mu_t^{(k)},\mu_t^{(o)}
=\arg\min_{R^TR=I,s>0,\mu_k,\mu_o}
\|s(X-\mu_k)R+\mu_o-Y\|_F^2.
]

Here X is the EMA teacher's feature matrix and Y is the previous student's feature matrix, both computed on the same at-most-1024 evenly spaced images from the current task's **training dataset**. Labels are ignored. No validation/test images or old-task images are used.

KD receives:
[
z_{KD}(x)=s_t(f_{\bar\theta_t}(x)-\mu_t^{(k)})R_t+\mu_t^{(o)}.
]
This maps the EMA teacher into the previous-student coordinate frame. The map is a fixed similarity transform (rotation/reflection, one global scale and translation), not a trainable module; it cannot introduce arbitrary shear. A near-zero global scale remains possible in principle, so both scale and calibration residual are recorded for inspection.

At task 1, teacher and old_model are identical, so alignment is exactly identity.

## Exact code-path contract

- `old_model` is never replaced or mutated by the EMA update.
- `adapt_distributions` and `_adapt_routed` continue to call `self.old_model(images)` for adapter source features. Gaussian means/covariances remain in that same frame.
- Only KD feature extraction calls `_h6_get_kd_features(images)`, which evaluates the separate EMA teacher and applies the current task's fixed alignment.
- Pre-LEBT tasks use the original BiCyc bidirectional objective, reproduced without changing its terms or coefficients; only the source of `z_old` is the aligned KD teacher.
- LEBT-active tasks keep the existing routed loss, APG/LEBT operators and coefficients. The one old-feature extraction inside `_distill_routed` uses the aligned KD teacher. The adapter/prototype adaptation path remains untouched.
- The teacher is frozen/eval and never enters the optimizer. No extra loss, trainable parameters, replay, exemplars, controller or data source is introduced.
- The legacy `GLIA_H6_TEACHER_EMA=1` path is rejected explicitly; the candidate uses the distinct key `GLIA_H6_TEACHER_EMA_V1B=1`.

## Main uncertainty

The Procrustes map is fitted on current-task unlabeled images. It enforces a shared coordinate frame on the calibration distribution, but its generalization to old-class feature distributions is an empirical question. The alignment residual is recorded, not silently treated as proof that the old-class frame is perfectly recovered. This is why the first experiment is a small P0/P1 seed-0 smoke, not the full matrix.

## Validation boundary

1. Pinned server compile and 8 focused unit tests.
2. Eight non-training dry-runs: H6 and H6-TEMA1B for P0–P3.
3. Up to four 30ep/task smoke runs: same-commit H6 controls P0/P1 seed 0 and H6-TEMA1B candidates P0/P1 seed 0.
4. Stop and return to Brain after smoke. No full 24-run matrix is authorized by this taskbook. If old tasks no longer collapse and all runtime invariants hold, Brain will decide whether to authorize a full 3-seed matrix.

No 200ep, autoresearch, hyperparameter search, or other datasets are authorized.
