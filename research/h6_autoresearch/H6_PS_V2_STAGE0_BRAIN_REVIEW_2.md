# H6-PS v2 Stage 0 — Second Brain Review

**Reviewed implementation:** `executor/h6-ps-v2 @ 72902baa0152ff803d2b475f252127e8c53c0f0f`  
**Reviewed addendum:** `evidence/H6-PS-V2-STAGE0-ADDENDUM`  
**Decision:** **Stage 0 remains NOT signed off. No GPU authorization and no candidate ID.**

## 1. Accepted corrections

### A — covariance / precision separation

Source review confirms that `SidecarBank.recalibrate_official` now:
- samples with `sample_covs` sourced from the passed post-adaptation `covs`;
- scores samples with `precision` sourced from `covs_inverted`;
- fails closed when `covs` is missing;
- keeps the sampling-only Cholesky jitter separate from deployed H6 covariance/precision.

The added diagonal and full-SPD empirical covariance tests, missing-covariance test, and spy regression test directly address the previous inverse-covariance defect. **Correction A is accepted.**

## 2. Remaining blocker B — loader RNG isolation is not yet complete

The new `isolated_rng_state` is a sound improvement for Python, NumPy, CPU torch, and CUDA RNG state in the calling process. The task-sidecar constructor and complete `train_task` body are now scoped by it, and the per-task seed is passed at the lifecycle call site.

However, the implementation of `_loader_rng_guard` currently snapshots only:
- `loader.generator`;
- `loader.dataset.generator`.

It does **not** snapshot a separately supplied `loader.sampler.generator` (or the effective sampler under `batch_sampler`). A `RandomSampler(generator=private_generator)` can therefore be advanced by the Sidecar's training/prototype passes even while the global torch RNG and `DataLoader.generator` are restored.

The new T18 test does not close this gap: it uses `DataLoader(..., shuffle=True, generator=...)` with the default single-process worker configuration. It checks the DataLoader's generator state, but does not exercise a sampler with its own independent generator or compare the actual next-task loader order.

There is a second conditional gap for multiprocessing loaders. With `persistent_workers=True`, iterating the shared loader advances Python/NumPy/torch RNG streams inside persistent worker processes. Those worker-process RNG states are not captured by `isolated_rng_state` in the parent process and are not restored by `_loader_rng_guard`. The Sidecar iterates the train loader for optimization and again for prototype extraction, and iterates the validation loader for margin calibration, so this matters if the production loaders retain workers across iterators.

This review does not assume the production loader uses either configuration. It means the current evidence has not established that it does not, and the helper as written does not protect against them.

### Required focused closure

1. Extend `_loader_rng_guard` to capture/restore explicit generators attached to the effective sampler (including a sampler nested under `batch_sampler`), deduplicating generator objects.
2. Add a CPU test using `RandomSampler(dataset, generator=separate_generator)` with `DataLoader(generator=None)`; after a full Sidecar lifecycle, assert the sampler generator state and the next iterator's sample order are identical to a no-Sidecar control.
3. Inspect and record the actual production train/validation loader settings: `num_workers`, `persistent_workers`, sampler type, and generator ownership.
4. If production uses persistent workers, do not claim parent-process RNG restoration covers worker RNG. Either make Sidecar iteration use a non-persistent/dedicated deterministic loader over only the current task's permitted data, or implement and test an explicit worker-state-safe strategy. If production demonstrably uses `num_workers=0` or non-persistent workers, record the source evidence and add a test matching that exact configuration.
5. Add an end-to-end next-task loader-order equivalence test, not only a comparison of the parent process's next `torch.randn` draws.

Do not change H6 training, data transforms, official runner, Sidecar algorithm, or any frozen identity to close this. Keep the fix narrow and CPU-only.

## 3. Re-certification status

The reported 32/32 H6-PS tests and 235-test suite are acknowledged as reported evidence, not independently executed by Brain. Source review confirms A and identifies the remaining B coverage gap above.

**Stage 0 status: NOT SIGNED OFF.** Preserve the current code and evidence commits as historical records. No GPU work, no candidate allocation, and no 10ep P0/P3 screen until a focused CPU addendum closes B and Brain explicitly re-reviews it.
