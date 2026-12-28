# H6-AR-PARETO (C098) — Executor Taskbook

## 0. Identity and scope

- Candidate: **C098 — Norm-Preserving Pareto Feature Merge**
- Branch: `candidate/H6-AR-ParetoFeature`
- Parent: clean H6-AR foundation / C074 composition at `fc93a035577de87e73ad7814a860ec5af2c2dfea`
- Controller-facing variant: `H6-AR-PARETO`; the original `H6-AR` config remains unchanged.
- Scientific report: `research/analysis/H6_AR_PARETO_FEATURE_BRAIN_DESIGN.md`
- Scope: Stage 0 CPU validation, then **10ep seed0 P0/P3 only**. No 30ep or 200ep.
- Keep current Executor infrastructure/harness including `executor/h6-infrastructure-v1@b54ff770`. Do not alter the live Controller or unrelated C097 work.

C098 deliberately does not inherit DABC, MRAA, MRAA-CC, RGC, or SPTR. It starts from the clean H6-AR foundation and changes only how the CE and KD gradients are combined at the shared feature tensor.

## 1. Evidence motivating C098

C095/C096 evidence (seed0 10ep, vs B0-H6WEIGHT diagnostic baseline, not Official-B0):
- C096 reproduces C094 exactly; P3 aggregate deltas are positive, but terminal coverage is 15/20 (<16/20).
- P3 t8: immediate acquisition I=+3.0pp, relative post-training component R=-4.4pp, terminal D=-1.4pp.
- P3 t13: I=+2.6pp, R=-4.8pp, terminal D=-2.2pp.
- P3 t14: I=-4.2pp, R=+1.8pp, terminal D=-2.4pp.
- P3 t19: I=-3.6pp, R=0, terminal D=-3.6pp.
- t10 is another near-boundary failure: I=-2.0pp, R=+1.8pp, terminal D=-0.2pp.
- MRAA feature-gradient telemetry does not support a monotonic 1/sqrt(C) dilution. C095 is closed; no multiplier tuning.

The APG profile in C096 also shows severe private-block dominance on late tasks. Examples from P3 sampled batches:
- t8 epoch0 batch0: backbone/classifier preclip norms 23.92/8.65; distiller/adapter 205.58/69.65; global clip scale 0.00458.
- t13 epoch0 batch0: 40.07/12.73 vs 311.68/108.69; scale 0.00301.
- t14 epoch0 batch0: 25.93/8.29 vs 286.90/113.18; scale 0.00323.
- t19 epoch0 batch0: 51.45/12.72 vs 347.00/192.66; scale 0.00250.

C093 DABC then showed why norm-only block reallocation is unsafe: balanced clipping increased shared-block postnorm while decreasing distiller/adapter postnorm and caused severe acquisition damage. C098 does not alter private parameter gradients, optimizer clipping, or their update budget.

## 2. Hypothesis

The current training objective is:
`L = L_CE + L_KD + L_AC`.

CE and KD are computed through distinct feature paths and meet at the shared backbone feature tensor. APG already exposes the paths separately:
- CE path: `features_cls`, with APG's feature-gradient routing;
- KD path: `features_kd`, identity in the transport-aware H6-AR mode.

The current implementation simply adds their gradients at the shared feature tensor. If they are anti-aligned, the sum can partially cancel one objective or point against one objective. This can plausibly contribute to both:
- under-acquisition failures (current CE direction opposed by KD, leaving the task below baseline at its own boundary);
- relative-retention failures (KD's old-teacher direction opposed by current CE, causing an initially positive task advantage to erode during later tasks).

C098 tests whether a Pareto compromise at the shared feature tensor is better than an unexamined vector sum.

## 3. Exact algorithm

Obtain the actual routed shared-feature gradients:
`g_CE = d L_CE / d features`
`g_KD = d L_KD / d features`.

If `dot(g_CE, g_KD) >= 0`, preserve the original sum exactly.

If `dot(g_CE, g_KD) < 0`, compute the minimum-norm point on the convex segment:
`g_P = a*g_CE + (1-a)*g_KD`,
where
`a = (||g_KD||^2 - <g_CE,g_KD>) / ||g_CE-g_KD||^2`,
clamped only for floating-point safety to [0,1].

For an interior non-degenerate solution, projection optimality gives:
`<g_P,g_CE> = <g_P,g_KD> = ||g_P||^2 > 0`.
So the resulting direction is a common first-order descent direction for both losses.

To avoid changing the feature-gradient magnitude budget, rescale `g_P` to:
`||g_CE + g_KD||`.
Thus C098 changes only the direction of the conflicting shared-feature gradient, not its norm.

If gradients are zero, non-conflicting, non-finite, shape-mismatched, or nearly antiparallel/degenerate, fail closed: non-finite/shape errors raise; zero/non-conflict/degenerate cases retain the original sum.

The feature hook corrects the incoming aggregate by:
`g_in - g_CE - g_KD + g_merged`.
Therefore any other gradient entering the feature tensor (e.g. AC) is preserved unchanged.

Important isolation:
- Only the shared feature tensor gradient is modified.
- Distiller and adapter parameter gradients are untouched.
- Classifier parameter gradients are untouched.
- Global `clip_grad_norm_(flat_params, 1.0)` remains unchanged.
- Loss values, `lambda_bi`, LR, optimizer, APG operator, LEBT masks, PGQ state, Gaussian transport, readout, and schedule remain unchanged.
- No task/protocol/epoch IDs, replay, future information, fitted coefficient, or external controller.

## 4. Implementation and telemetry

Changed files:
- `src/approach/h6_pareto_feature.py`: pure Pareto merge helper, analytical alpha, norm-preserving scale, degenerate fallback.
- `src/approach/bicyc_apg.py`: opt-in feature-gradient hook; exact routed gradients obtained with `torch.autograd.grad` w.r.t. the shared feature tensor, retaining the existing graph. The hook changes only the shared feature gradient.
- `src/approach/h6_invariant_ops.py`: default-false `use_pareto_feature_merge`.
- `src/approach/glia61/config.py`: adds `H6-AR-PARETO`; original `H6-AR` remains unmodified.
- `src/approach/pgq_state.py`: registers matching QMC-GC mode.
- `tests/test_h6_pareto_feature.py`: algebra, symmetry, non-conflict identity, anti-parallel fallback, shape/finite validation, config/PGQ identity, production wiring.

New APG telemetry event `h6_pareto_feature` is emitted per training batch and contains:
- `pareto_active`, `pareto_degenerate`;
- `pareto_cos`, `pareto_alpha_ce`;
- CE/KD/original/merged gradient norms;
- norm ratio;
- post-merge dot products against both objectives.

The APG sampled batch record also includes the latest Pareto fields. Per-batch events are the primary evidence.

## 5. Stage 0 — mandatory CPU validation

Checkout the exact branch head recorded at handoff. Run:
```bash
python -m unittest discover -s tests -p 'test_h6_pareto_feature.py' -v
python -m unittest discover -s tests -p 'test_h6_ar_foundation.py' -v
python -m unittest discover -s tests -p 'test_*.py'
```

Also run an instrumented CPU/mock training step or a minimal autograd integration test to verify:
1. the feature hook changes only the shared feature gradient;
2. the private KD parameter gradient is bit-identical to the unmodified KD backward;
3. the classifier parameter gradient is unchanged;
4. AC/other auxiliary feature gradient is preserved;
5. non-conflict path is bit-identical;
6. when active, merged norm equals original CE+KD sum norm within tolerance and dot products with both CE and KD are nonnegative;
7. hook handles are removed after each batch and no hook accumulates across batches;
8. APG route probes and per-batch telemetry are finite and correctly labelled.

Do not run GPU until these checks pass.

## 6. Stage 1 — 10ep seed0 screen

Only after Stage 0 passes:
```bash
python tools/autoresearch/h6_verify.py --stage 10ep --variant H6-AR-PARETO
```
Run P0 and P3 at seed0 only. Preserve full `acc_tag` matrices, exact code/config/runtime identity, source manifest and all diagnostic JSONL.

Strict screening:
- all three canonical signed deltas strictly positive in P0 and P3;
- terminal taskwise coverage >=8/10 P0 and >=16/20 P3;
- inspect P3 t8/t10/t13/t14/t19 separately;
- report acquisition I, terminal D, relative post-training component R, and absolute per-task accuracy growth after the task boundary;
- use existing APG `epoch_end.train_acc` records to compare the candidate's within-task learning curve against matched B0-H6WEIGHT and Official-B0 logs where available; report the final-epoch training accuracy separately from diagonal evaluation accuracy (they are not interchangeable);
- for t10/t14/t19, explicitly test whether the candidate starts behind and gains accuracy later without closing the gap; for t8/t13, test whether the candidate starts ahead and then loses relative ground;
- report per-task conflict fraction, cosine distribution, alpha, degeneracy fraction, norm ratio, and post-merge dot products;
- compare Pareto-active vs inactive sampled batches and relate them to subsequent taskwise retention, without treating correlation as causality.

Baseline identity blocker:
- Current inspected `h6_verify.py` / `b0_10ep.json` use B0-H6WEIGHT, not Official-B0.
- Any run against that reference is diagnostic/screening evidence only. Do not relabel it Official-B0 or claim formal promotion.
- If the active Controller has independently corrected the baseline, record the exact protocol/budget/seed-matched Official-B0 reference identity before formal gating.

## 7. Stop policy

- If either protocol fails any strict metric or coverage gate, stop C098. No coefficient tuning, no 30ep/200ep.
- If both pass, report all evidence to Research Brain. No automatic promotion.
- Do not interrupt or rewrite unrelated C097 work or the live Controller.
