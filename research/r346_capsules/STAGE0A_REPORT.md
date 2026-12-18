# R346 Stage 0A — boundary capsule implementation and behavior equivalence

**Status:** PASS. No benchmark training. Parent `8a6048ef81c23333c6dff9a23c5db13b44f4c8ad` (PR #36), source identity before edit `0fe362c1a6a8efcd757da9d8485c75914b42676c`.

## Implementation
- New `src/approach/r346_capsule.py`: opt-in (`GLIA_H6_CAPSULE_DIR`) writer; `begin_capture()` returns `None` when disabled. Atomic tensor writes + SHA256 manifest, `complete` flag, finite checks, no raw images/paths.
- Minimal hooks in `src/approach/bicyc_lebt.py::_adapt_routed` and `_adapt_unrouted_quadrature`: capture already-computed `z_old/z_new/targets` from the existing first adapter epoch by detach-copy; capture pre-adaptation Gaussians, post-training bare A adapter state, P_A/U_new/P_D/U_old, router version, wrapped-probe tensor; no extra forward/backward/optimizer/dataloader iteration.
- `src/approach/bicyc_lebt_apg.py::post_train_process` calls `finish_capture` after `covs_inverted` rebuild; write failure logs and never aborts training.
- Research-side `research/r346_capsules/scripts/capsule.py` loads and verifies capsules; historical R330/R340 bundles used only as a format/loader smoke (not DSP evidence).

## Tests (`stage0a_tests.log`, 83/83 OK)
1. capture off/on: identical RNG, adapter params, appr buffer, loss scalar; capture does not consume RNG.
2. paired feature capture: shape (N,S), class coverage, `requires_grad=False`, `grad_fn=None`; no graph retention.
3. wrapped A reconstruction from bare adapter state + P_A: max abs error ≤1e-6 on fixed probe.
4. covariance/score helper parity with R345: max diff 0.0, argmax identical for official and LEBT branches.
5. manifest SHA256/atomic write and partial-write corruption detection.
6. no image/path/filename keys in capsule metadata or tensors.
7. historical bundle loader smoke (format only; provenance explicitly distinct).

No DSP loss, Ca gate change, QMC-GC change, or training-path behavior change was introduced. Stage 0B (two 10ep capture smokes) is authorized only after this report.
