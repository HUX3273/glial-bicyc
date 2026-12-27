# Late-task acquisition vs backward facilitation: checkpoint cross-evaluation handoff

Date: 2026-12-27

Status: **diagnostic-first; no algorithm candidate selected; no training authorized by this handoff.**

## Research decision

The next algorithm iteration must primarily restore late-task immediate acquisition while preserving the already observed post-task advantage. Do not preselect stronger LEBT protection, weaker APG routing, or readout calibration. Those are competing hypotheses, not conclusions.

The current matrices establish a two-process pattern in P3:
- late-task diagonal/immediate acquisition is badly depressed;
- later training is more favorable to C074/R371/C008 on several old tasks, with R371's paired relative post-training advantage positive on T1-T19.

Accuracy matrices cannot identify whether the latter comes from representation change, Gaussian/readout-state change, or their interaction. **Do not implement an algorithmic intervention until the checkpoint cross-evaluation below is completed or its infeasibility is explicitly demonstrated.**

## Source-code facts already verified on GitHub

Repository: `HUX3273/glial-bicyc`, branch `ar/base`.

1. `src/approach/r359_state.py` implements opt-in boundary snapshots:
   - `capture_pre`: saves `taskNN/backbone.pt`, `pre_state.pt`, and `val_features.pt`;
   - `capture_mid`: saves old Gaussian state after the transport step;
   - `capture_post`: saves `post_state.pt` with means, covariances, inverse covariances, class-CA states, task offsets, class counts and readout config.
2. `src/approach/bicyc_lebt.py` calls `capture_pre` inside `adapt_distributions` after the current task's backbone training, calls `capture_mid` after distribution adaptation, and calls `capture_post` in evaluation after the task's prototypes/readout state are ready.
3. `capture_pre` / `capture_post` are gated by `GLIA_R359_STATE_DIR`. The inspected `fsccl74/run_h6_reset.py` does not itself set that variable. Its `env.json` records inherited `GLIA_*` variables, so the historical runs must be checked rather than assuming snapshots exist.
4. `src/approach/r346_capsule.py` is another opt-in writer gated by `GLIA_H6_CAPSULE_DIR`; the runner does not set it by default.
5. The R371 P3 run directories are explicitly recorded in `research/r371_forensics/outputs/results_200ep.json`; C008 P3 run directories are in `research/h6_autoresearch/candidates/C008/200ep/result.json`. C074's raw artifact/run directory was not found in the previously inspected GitHub refs.

Important alignment: for a task t>0, R359's `capture_pre` occurs **after backbone training for t**, not before it. Therefore `taskNN/backbone.pt` is the desired F_t checkpoint; `taskNN/post_state.pt` is the corresponding post-task readout R_t. The final feature checkpoint F_T should be `task(last)/backbone.pt`, if that capture exists. Task 0 is not captured by this path because distribution adaptation is skipped at t=0; the present investigation targets late tasks only.

## Stage A — artifact existence audit (read-only; do this first)

Inspect these exact run roots from the archived result records:

### R371 P3
- seed 0: `/data/hxz/fsccl74_h6_autoresearch/runs/R371_SGCP200_P3_s0/H6-RESET_s0_91e770d405b2_6db442f096e5_R371_SGCP200_P3_s0`
- seed 1: `/data/hxz/fsccl74_h6_autoresearch/runs/R371_SGCP200_P3_s1/H6-RESET_s1_91e770d405b2_6db442f096e5_R371_SGCP200_P3_s1`
- seed 2: `/data/hxz/fsccl74_h6_autoresearch/runs/R371_SGCP200_P3_s2/H6-RESET_s2_91e770d405b2_6db442f096e5_R371_SGCP200_P3_s2`

### C008 P3
Read `run_dir` for seeds 0 and 1 from `research/h6_autoresearch/candidates/C008/200ep/result.json` (do not reconstruct or shorten the recorded path).

### C074
Search the run registry and known run roots for the exact C074 P3 200ep seed 0/1 run directories. Report any missing identity or ambiguous matches; do not guess a path.

For every located run, inspect:
- `env.json`: specifically `GLIA_R359_STATE_DIR` and `GLIA_H6_CAPSULE_DIR`;
- R359 task directories and files: `task*/backbone.pt`, `pre_state.pt`, `mid_state.pt`, `post_state.pt`, `val_features.pt`;
- R346 capsule `task*/manifest.json` and tensor files, if present;
- all file sizes, task coverage, timestamps, SHA-256 hashes, and run/config/source identity.

Return a compact availability matrix by candidate × protocol × seed × task. A run is eligible only if the late-task feature checkpoint and matching post-task readout state are both present and pass tensor/hash/shape/finite checks. Do not upload raw weights to GitHub.

**Stop after Stage A and report** if no eligible historical checkpoints exist. Do not silently start a new 200ep run.

## Stage B — offline 2×2 cross-evaluation (only for eligible runs)

For each eligible P3 run, prioritize task indices 10–18 (human T11–T19), and include T19 only if the final task checkpoint/state is complete. Use the same deterministic official test examples and labels for all four cells.

Define:
- F_t: `taskNN/backbone.pt` saved after learning task t;
- R_t: `taskNN/post_state.pt`;
- F_T: final task's saved backbone;
- R_T: final task's post-state.

Evaluate each fixed task-t test set under:

| Cell | Feature checkpoint | Readout state |
|---|---|---|
| 00 | F_t | R_t |
| 10 | F_T | R_t |
| 01 | F_t | R_T |
| 11 | F_T | R_T |

Cell 00 must reproduce the archived immediate accuracy (within the exact evaluator's numerical tolerance); cell 11 must reproduce the archived final accuracy. If either fails, stop and debug identity, preprocessing, label order, state completeness or evaluator semantics before interpreting cross terms.

### Exact evaluator requirements

- Read the actual `bicyc.eval` implementation and all wrappers it dispatches through. Do not write a merely similar classifier.
- Preserve feature normalization, covariance shrinkage/inversion conventions, class order, class-CA state, hybrid/temperature terms and every other state consumed by the official evaluation path.
- Trace whether APG has any inference-time transform. If APG only routes training gradients and does not transform inference features, document that fact from source; do not invent an APG readout component.
- `post_state.pt` includes means, covariances, `covs_inverted`, `class_ca_states`, offsets and readout config. Confirm these are all sufficient for the exact evaluation path; add only missing state to a diagnostic snapshot if needed.
- Use identical task-t test images for all cells. Recompute features from the saved backbone checkpoints; do not compare `val_features.pt` from one feature state against a different dataset transform.
- Record per-example logits, top-1 predictions, true-class margins, accuracy and calibration statistics. Report seed/task granularity, not only pooled means.

### Factorial decomposition

For each task and seed, let A_ij be the selected score (report accuracy and mean true-class margin separately) for feature choice i and readout choice j.

- Feature main effect: 0.5 * [(A_10 - A_00) + (A_11 - A_01)]
- Readout main effect: 0.5 * [(A_01 - A_00) + (A_11 - A_10)]
- Interaction: A_11 - A_10 - A_01 + A_00

Report per-task and across-seed distributions. Do not collapse heterogeneous task effects into one scalar before showing the per-task results.

If paired B0-H6WEIGHT checkpoints exist, run the same factorial on B0 as a control. Keep B0-H6WEIGHT explicitly distinct from official B0. The feature/readout localization within the candidate does not depend on having B0 checkpoints, but the candidate-vs-baseline interaction comparison does.

## Stage C — decision gate for algorithm design

Only after Stage B:
- If the late-task diagonal deficit is mainly a feature-side limitation, derive a representation/plasticity intervention from the measured feature-state geometry and gradient/feature statistics.
- If it is mainly a readout-side limitation, derive a readout-state intervention from the measured Gaussian sufficient statistics and score geometry.
- If the interaction dominates, design a coupled H6-internal change and explain why a one-sided intervention would be insufficient.
- Separately identify which component produces the post-task gain. Preserve that measured component/function as a non-regression constraint in the next candidate.
- Do not select among LEBT/APG/readout changes by intuition or by the names of the modules.

The next candidate's early screening must explicitly report both:
1. late-task immediate acquisition (diagonal, taskwise, paired to same-protocol/same-seed baseline);
2. subsequent relative post-training advantage R_t = (candidate terminal - candidate immediate) - (baseline terminal - baseline immediate).

A candidate that improves forgetting but further damages late-task immediate acquisition is not a successful answer to this research question.

## If historical checkpoints are absent

Do not claim the old mechanism has been localized. Return the exact missing-state inventory and recommend the smallest new **diagnostic-only** run needed to identify it. Instrumentation must be default-off and must not change training arithmetic, RNG consumption, data order, or official evaluation. It must save:
- post-backbone checkpoint at every task boundary, including the final task;
- complete pre/post Gaussian/readout states at each boundary;
- APG inference transform/state only if the actual eval graph consumes it;
- dataset/split/preprocessing identity and task test indices or deterministic reconstruction metadata;
- hashes, source/config identity and an explicit state manifest.

Prefer reusing a single existing candidate whose paired matrix exhibits both severe late acquisition loss and post-task advantage (R371 P3 is the best first target because its paired matrices are archived). Do not launch multiple diagnostic candidates or any algorithm sweep without a separate Research Brain decision.

## Explicit non-authorization

This handoff authorizes **read-only artifact discovery and, if all historical states exist, offline evaluation only**. It does not authorize training, modifying the frozen H6 algorithm, changing production Worker/Controller prompts, or promoting any candidate.
