# H6-Generalization

**Purpose:** turn the already successful H6 into a protocol-adaptive version by modifying H6's existing LEBT/APG mechanisms—not by adding a separate controller or a new mechanism family.

## Current development identity

- Development branch: `h6-generalization-v1`
- H6 source identity: `e7b2946509eefe699e0246096dbd840a49a40476`
- H6 config hash: `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`
- Frozen H6 profile: `FSCCL76/protocol/H6_EFF_PROFILE.json`
- H6 code path: `src/approach/bicyc_lebt_apg.py`, `src/approach/bicyc_lebt.py`, `src/approach/bicyc_apg.py`, `src/approach/lebt_controller.py`
- Official `src/approach/bicyc.py` is not modified.

## Research objective

Find a minimal mapping from protocol properties (task count, classes per task, task order, training budget, data regime) to the existing H6 knobs and operators. The generalized method must retain H6's strengths while reducing protocol-specific failure. The long-term target is to exceed official BiCyc on every supported protocol and, where possible, exceed H6 itself on each protocol.

This is a research target, not a claim that universal generalization has already been achieved.

## First modification: H6-TCR

H6-TCR means **Task-Conditioned Retention reallocation**. It modifies the existing optional task-conditioned old-class projection inside H6's APG operator:

1. Use BiCyc's actual `task_offset` boundaries. Never assume ten classes per task.
2. Build one between-class basis per old task from H6's already stored class means.
3. Estimate the current-task/old-task similarity using only current-task training examples and stored old means.
4. Reallocate the existing projection budget to old tasks most similar to the incoming task.
5. Normalize allocation by each task basis rank. For equal-sized T10 tasks this reduces to the previous mean-one formula; it uses true T20 boundaries and rank-normalizes unequal tasks. The current max-similarity risk score is only validated for balanced task partitions; unbalanced-task risk normalization remains a later H6-internal refinement.
6. Blend this task-conditioned projector into H6's existing global old-class projector. No new loss, network, replay buffer, test-label access, or independent optimizer is introduced.

The feature is opt-in. With `GLIA_APG_TASK_PROJ=0` (the frozen H6 default), the task-conditioned path is not called and the global H6 path remains unchanged.

## Documents

- [Design and evidence](H6_TCR_V1_DESIGN.md)
- [Prepared 20-round autoresearch plan (not yet authorized)](AUTORESEARCH_20_ROUNDS.md)
- [Paper protocol registry](PAPER_PROTOCOL_REGISTRY.md)
- [Complete paper protocol lock for all eight benchmark cells and all ablations](PAPER_PROTOCOL_LOCK.md)
- [Machine-readable eight-cell protocol registry](bi_cyc_paper_protocols_v1.json)
- [Executor taskbook](EXECUTOR_TASKBOOK.md)
- [Executor ZIP contents](BUNDLE_CONTENTS.md)
- [Experiment ledger](EXPERIMENT_LEDGER.md)
- [Candidate profile](profiles/h6_tcr_v1.json)

## Current status

- [x] Inspect H6 source and effective profile.
- [x] Complete Stage2R-R1 offline audit hardening in the script: snapshot all read inputs, verify H6 data MD5/source blobs, require args/argv batch and epoch agreement, require official phase_summary, and fail unless all 18 validation runs plus 8 P0 reuses are verified. 33 CPU unit tests pass; the full server-evidence re-audit remains for Executor.
- [x] Reconstruct all eight BiCyc main benchmark cells and all reported CIFAR ablation/diagnostic families from the paper, official BiCyc code, and AdaGauss references.
- [x] Pre-register ImageNet-100 and CUB seed IDs 0–4 as our own five-seed protocol (not misrepresented as official BiCyc seed IDs); record the remaining per-dataset asset-manifest requirement.
- [x] Implement the first H6-internal, opt-in task-conditioned projection revision.
- [x] Extend the FSCCL76 runner with a separately hashed `H6-TCR` arm and runtime diagnostics.
- [x] Preserve the P3 phase-20 wrapper's baseline behavior while allowing explicit H6-TCR opt-in.
- [x] Add focused unit tests and verify the projection math locally (6 H6-TCR tests + 8 policy tests passed in the available CPU environment).
- [x] Add a curated, SHA256-manifested executor ZIP builder and GitHub Actions artifact workflow.
- [ ] Execute unit tests in the pinned server environment.
- [ ] Run the paired 30ep candidate matrix.
- [ ] Review metrics and choose the next H6-internal adjustment.

No training has been launched from this branch.
