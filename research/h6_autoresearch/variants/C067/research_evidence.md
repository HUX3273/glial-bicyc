# C067 — FATD: research evidence (source locations, historical IDs, data references)

Candidate: C067 (FATD — Frame-Aligned Teacher Distillation).
Worktree: `evolve_C067_01_ed5156cf_g3`, base `c4f644e589caf1c29547f8d073640d67246279bf`.

## 1. Source locations (read-only, verified in the worktree)

- **Routed distillation anchor**: `src/approach/bicyc_lebt.py::Appr._distill_routed`
  (lines ~1024-1224). The D-direction anchor target is
  `z_old = self.old_model(images)` evaluated at lines ~1041-1042 inside
  `with torch.no_grad():`. The anchor `L_new2old = F.mse_loss(z_old_hat, z_old)`
  is at line ~1139 (H6-AR default branch). The A-direction anchor `L_old2new`
  uses `z_new_hat = A_g(z_old)` and `z_new.detach()` at lines ~1142 and
  ~1169-1181.
- **Teacher freeze**: `src/approach/bicyc.py::Appr.train_loop` —
  `self.old_model = copy.deepcopy(self.model).eval()` at task start (line ~346);
  the current model is trained in `.train()` mode by
  `bicyc_apg.py::Appr.train_backbone` (`self.model.train()` per epoch, line ~883).
- **BN running statistics**: ResNet18 backbone `src/approach/models/resnet18.py`
  — 20 BatchNorm2d layers; the H6 runner sets no `fix_bn` and uses PyTorch default
  momentum 0.1 (`--momentum 0.9` SGD, `--momentum` argument maps to the
  optimizer; BN momentum is the PyTorch default 0.1; verified in the C064/C065
  knowledge archives which record "momentum 0.1 and 90 (P3) / 190 (P0) batches
  per task after task 0").
- **Boundary adapter refit**: `src/approach/bicyc_lebt.py::_adapt_routed`
  (lines ~1226-1629) and `_adapt_unrouted_quadrature` (lines ~712-856); both
  compute `z_old = self.old_model(images)` inside the refit loop.
- **H6-AR config table**: `src/approach/glia61/config.py::candidate_h6_config`
  (the "H6-AR" entry, lines ~354-361) — the flag is added here.
- **Config dataclass**: `src/approach/h6_invariant_ops.py::H6InvariantConfig` —
  the flag field is appended at the end to preserve positional layout.
- **Telemetry channel**: `src/approach/bicyc_apg.py::Appr._apg_emit` writes
  JSONL records to `GLIA_APG_DIAG_PATH` (the runner sets
  `diag_root/apg_s{seed}.jsonl`); the C059/C063/C064/C065/C066 precedent
  records survive evidence sync through this channel.

## 2. Historical experiments / candidate IDs cited

- **C015 parent** (`7dfec3241f23`): 10ep seed0 P0 +1.44/+0.469/+1.73 (8/10),
  P3 +1.94/+0.909/+0.74 (16/20); 30ep P0 5/10, P3 13/20. Source of the
  zero-margin baseline. Evidence:
  `autoresearch-lifecycle/verify/7dfec3241f23/result.json` (canonical acc_tag
  matrices, per-task terminal deltas).
- **C064 (KDR, `8a7d44ee8efd`)**: within-task epoch ramp of the routed KD anchor
  — six deltas stayed positive, coverage fell to 6/10 and 15/20. Recorded in
  `knowledge_archive/C064.md` and the frontier (`mechanism_fingerprints.json`
  C064 entry).
- **C065 (FGC, `a2b55c392c62`)**: per-sample PCGrad-style removal of the
  conflicting component of the routed KD feature gradient. Six deltas positive
  (P0 +0.4555/+1.30/+1.53, P3 +0.927/+1.60/+0.35) but coverage 6/10, 13/20.
  Evidence: `autoresearch-lifecycle/verify/a2b55c392c62/result.json` (terminal
  deltas, diag_counts).
- **C066 (BNC, `0165607eed31`)**: cumulative BN running statistics —
  catastrophic: P0 -4.12/-8.20/-8.91, P3 -6.44/-5.04/-15.65, coverage 2/10 and
  1/20. Evidence: `autoresearch-lifecycle/verify/0165607eed31/result.json`.
  **Decisive a-priori falsifier for C067**: C066 moved the student's frame;
  C067 moves the teacher's evaluation frame instead.
- **C035/C036**: readout-side edits were byte-identical to C015 (the official
  runner patches eval to the official readout) — instructive negative controls
  showing that mechanisms must actually change the deployed decision path.
- **C051 (SRWA)**: per-sample anchor reallocation active yet coverage 5/10 at
  30ep — evidence that the acquisition tax is not a per-sample allocation
  problem.

## 3. Data references (peak-vs-final decomposition, measured from C015 10ep)

Canonical acc_tag matrices (candidate vs B0), computed from
`autoresearch-lifecycle/verify/7dfec3241f23/result.json`:

- **P0 t9 (newest)**: candidate diag 14.8 vs B0 16.8 (-2.0), final same. Pure
  acquisition deficit (no forgetting possible).
- **P3 t19 (newest)**: candidate diag 9.8 vs B0 12.4 (-2.6), final same. Pure
  acquisition deficit.
- **P3 t14**: candidate diag 8.4 vs B0 12.6 (-4.2 birth deficit).
- **P3 t8**: candidate peak 24.0 vs B0 peak 20.8 (+3.2), but candidate forgets
  -17.4 vs B0 -13.4 (retention-bound).
- **P3 t13**: candidate peak 10.2 vs B0 peak 10.0, candidate forgets -2.2 vs
  B0 -0.0 (retention-bound).

The decomposition shows the failing razor-thin cells are acquisition-bound for
the newest/mid-chain thin tasks — the axis C067 targets — and retention-bound
for the P3 t8/t13 family — the axis prior retention-only mechanisms targeted and
failed.

## 4. Evidence paths (immutable)

- Frontier and fingerprints:
  `autoresearch-lifecycle/memory_snapshots/ms_39b7fa025d74b4b5/RESEARCH_KNOWLEDGE.md`
  and `mechanism_fingerprints.json` (C061-C066 entries), read-only.
- Candidate history:
  `autoresearch-lifecycle/memory_snapshots/ms_39b7fa025d74b4b5/CANDIDATE_HISTORY.md`
  (C067/C068 rows show `agent_waiting`).
- Live memory: `autoresearch-lifecycle/memory/RESEARCH_KNOWLEDGE.md`
  (`frontier_sha256 9421ed7d…`, `stale=false` at claim time).
- Raw evidence of the sibling failures: `autoresearch-evidence` branch bundles
  `research/h6_autoresearch/candidates/C066/10ep/` and `C065/10ep/`
  (commit `42d4401d…` for C066; verified remote=true).

## 5. Mechanism-level dedup declaration

No historical candidate C001-C066 re-parameterizes the frozen teacher evaluation
under the current model's live BN regime. The nearest mechanism is C066 (BN
estimator change, different object, decisively failed); C045/C047/C051 changed
anchor targets via per-sample/spectral geometry but never touched the teacher's
evaluation frame; C001-C004 re-parameterized the A-map target via affine
teachers fit on current pairs, with the same stale `old_model` teacher
evaluation.
