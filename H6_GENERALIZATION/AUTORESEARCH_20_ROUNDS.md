# H6-TCR autoresearch plan — prepared, not yet authorized

This file defines the next search phase. It is deliberately **not** an authorization to start the 20-round loop yet.

## Why the loop is deferred

The current task is one targeted H6-TCR validation on already audited CIFAR protocols P0–P3. The full BiCyc paper protocol registry still has unresolved source gaps for ImageNet-100 and CUB-200 (public launch scripts are absent), plus the paper/code `lambda-cycle` discrepancy. Do not call the current four-protocol validation “universal generalization” and do not start broad autoresearch until the paper protocol matrix is closed.

## Search scope

Only vary the four existing H6 APG task-projection settings. Keep H6 LEBT, APG start tasks, APG blend, global old projection, `lambda_bi`, optimizer, loader, class order, and training protocol fixed.

| Parameter | Allowed values / range | Interpretation |
|---|---|---|
| `GLIA_APG_TASK_K` | 4, 6, 8, 9, 12, 16 | Maximum basis rank; automatically capped at classes-per-task minus one |
| `GLIA_APG_TASK_TEMP` | 0.05–0.40 | Softmax temperature for task-overlap allocation |
| `GLIA_APG_TASK_MIX` | 0.25–1.00 | Blend between global and task-conditioned old-class projectors |
| `GLIA_APG_TASK_BASE` | 0.35–1.00 | Existing task-projection strength |

Fixed flags: `GLIA_H6_TCR=1`, `GLIA_APG_TASK_PROJ=1`.

Each candidate must be a tracked JSON profile under `H6_GENERALIZATION/profiles/autoresearch/`. Commit the profile before execution so the runner's clean-tree check, profile SHA256, source manifest, and run-config hash are reproducible. Use `--candidate-profile` to select it.

## 20-round search protocol (future phase)

- R00 is the current default profile `h6_tcr_v1.json`.
- R01–R19 are selected adaptively by the autoresearch skill within the parameter ranges above. Do not change source code, add modules, change losses, or tune H6's unrelated parameters during this phase.
- Each round runs seed 0, 30ep/task, on P1 permutation-T10, P2 permutation-T10, and P3 canonical-T20. These are the protocols where H6's Forget penalty was observed.
- Run the three protocols in parallel where GPU capacity permits. Do not rerun B0 or H6 controls.
- All 20 candidates must complete unless an engineering/runtime identity failure occurs. Do not stop early because a candidate has an unfavorable metric.
- Use task-level risk/basis diagnostics to explain candidate behavior, not to add task-specific post-hoc gates.

### Search objective

For each protocol (p), calculate deltas against the archived H6 control:

[
J_p = rac{Delta A_{last,p}+Delta A_{inc,p}}{2}-Delta F_{old,p},
]

where (Delta) means candidate minus H6, and (Delta F_{old}>0) means worse forgetting. Use F9 for P1/P2 and F19 for P3. Rank candidates by:

[
J = 0.5,operatorname{mean}_p(J_p)+0.5,min_p(J_p).
]

This score balances average improvement and worst-protocol behavior. Preserve the full three-metric table; the scalar is for ranking only.

## Finalist validation (future phase)

Select the top two profiles by (J), then run each on P0/P1/P2/P3 with seeds 0,1,2 at 30ep/task. Reuse all archived B0/H6 controls. This final validation checks both generalization and preservation of the original P0 performance.

Final research target remains strict: on every supported protocol, the generalized method should improve A_last and A_inc and reduce Forget versus H6, while also exceeding official BiCyc. A mixed finalist is an iteration signal, not a reason to close the H6 line.

## Explicitly not included

- No 200ep runs in this phase.
- No TinyImageNet, ImageNet-100, or CUB-200 runs until their exact paper protocol manifests and baseline identities are closed.
- No new mechanism families, losses, memory modules, or controller networks.
- No post-hoc seed replacement or protocol-specific manual tuning.
