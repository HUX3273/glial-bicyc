# C068 — IWO: research evidence (source locations, historical IDs, data references)

Candidate: C068 (IWO — Identity-structured Warm-start Operator).
Worktree: `evolve_C067_01_ed5156cf_v2_g3`, base
`c4f644e589caf1c29547f8d073640d67246279bf`.

## 1. Source locations (read-only, verified in the worktree)

- **Fresh companion operators**: `src/approach/bicyc_apg.py::Appr.train_backbone`
  (lines ~854-855) builds `distiller = self._build_mlp()` and
  `adapter = self._build_mlp()` at every task onset; the base H6
  `src/approach/bicyc.py::Appr.train_loop` does the same at lines ~405-406.
- **Companion MLP architecture**: `src/approach/bicyc.py::Appr._build_mlp`
  (lines ~261-266): `nn.Sequential(Linear(S, multiplier*S), GELU(),
  Linear(multiplier*S, S))` with `--multiplier 32` (bicyc.py line 112/227), so
  `S = 64`, hidden `32*64 = 2048`.
- **Routed anchor consumption**: `src/approach/bicyc_lebt.py::Appr._distill_routed`
  (lines ~1050-1142): `D_g = ctl.wrap(distiller, "D")`,
  `L_new2old = F.mse_loss(z_old_hat, z_old)`; `A_g = ctl.wrap(adapter, "A")`,
  `L_old2new = F.mse_loss(z_new_hat, z_new.detach())`; cycle terms at
  lines ~1169-1181 use the same operators.
- **Default initialization**: PyTorch `nn.Linear` default Kaiming-uniform
  initialization (no explicit `reset_parameters` override in `_build_mlp`);
  verified by reading the module construction and the absence of an
  initialization call in `train_backbone`/`train_loop`.
- **Boundary adapter warm-start (untouched)**: `src/approach/bicyc.py::Appr.
  adapt_distributions` (lines ~606-610) warm-starts the boundary adapter from
  `self.adapter_module`; the deep-copied `distiller_module`/`adapter_module`
  (bicyc.py lines ~496-497) are the frozen eval-mode snapshots used at the
  boundary.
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
  P3 +1.94/+0.909/+0.74 (16/20); 30ep P0 5/10, P3 13/20. Evidence:
  `autoresearch-lifecycle/verify/7dfec3241f23/result.json`.
- **C064 (KDR, `8a7d44ee8efd`)**: within-task epoch ramp of the routed KD anchor —
  six deltas positive, coverage 6/10, 15/20. A scalar-dose change; the random
  operator initialization remained.
- **C065 (FGC, `a2b55c392c62`)**: per-sample gradient-conflict removal — six
  deltas positive, coverage 6/10, 13/20. A gradient-direction change; the random
  operator initialization remained.
- **C066 (BNC, `0165607eed31`)**: cumulative BN running statistics — catastrophic
  (P0 2/10, P3 1/20). A student-frame change.
- **C001-C004 (affine anchors)**: re-parameterized the A-map target via ridge
  regressions on current-task pairs; the companion operator initialization
  stayed random. Failed 30ep.
- **C020/C025 (boundary momentum transport)**: carried SGD momentum buffers into
  the boundary adapter refit; training-side fresh companion operators still
  start random.
- **C037 (curvature-continuity SGD)**: changed the optimizer, not the initial
  operator.
- **C045/C047/C051**: anchor geometry edits (detached D_g, per-sample weights)
  on random-initialized operators.
- **C052 (live-frame rotation)**: rotated the APG protection basis; unrelated to
  companion-operator initialization.

## 3. Data references (peak-vs-final decomposition, measured from C015 10ep)

Canonical acc_tag matrices (candidate vs B0), computed from
`autoresearch-lifecycle/verify/7dfec3241f23/result.json`:

- **P0 t9 (newest)**: candidate diag 14.8 vs B0 16.8 (-2.0), final same. Pure
  acquisition deficit (no forgetting possible) — the direct footprint of the
  first-epoch acquisition tax C068 targets.
- **P3 t19 (newest)**: candidate diag 9.8 vs B0 12.4 (-2.6), final same. Pure
  acquisition deficit.
- **P3 t14**: candidate diag 8.4 vs B0 12.6 (-4.2 birth deficit).
- **P3 t8**: candidate peak 24.0 vs B0 peak 20.8 (+3.2), but candidate forgets
  -17.4 vs B0 -13.4 (retention-bound).
- **P3 t13**: candidate peak 10.2 vs B0 peak 10.0, candidate forgets -2.2 vs
  B0 -0.0 (retention-bound).

## 4. Evidence paths (immutable)

- Frontier and fingerprints:
  `autoresearch-lifecycle/memory_snapshots/ms_39b7fa025d74b4b5/RESEARCH_KNOWLEDGE.md`
  and `mechanism_fingerprints.json` (C001-C066 entries), read-only.
- Candidate history:
  `autoresearch-lifecycle/memory_snapshots/ms_39b7fa025d74b4b5/CANDIDATE_HISTORY.md`
  (C067/C068 rows show `agent_waiting`).
- Live memory: `autoresearch-lifecycle/memory/RESEARCH_KNOWLEDGE.md`
  (`frontier_sha256 9421ed7d…`, `stale=false` at claim time).
- Raw evidence of the sibling failures: `autoresearch-evidence` branch bundles
  `research/h6_autoresearch/candidates/C066/10ep/` and `C065/10ep/`
  (commit `42d4401d…` for C066; verified remote=true).

## 5. Mechanism-level dedup declaration

A targeted search of `mechanism_fingerprints.json` (C001-C066) finds no
candidate that initializes the fresh routed companion operators
deterministically. The mechanism space "companion-operator initialization
transient" is unexplored: C001-C004 re-parameterized the A-map target (not the
operator init), C020/C025 carried optimizer momentum into the boundary refit
(not the training-side operator init), C037 changed the optimizer (not the
init), and C045-C052/C063-C067 edited anchor geometry, dose, gradient direction,
or frames — all on operators that still start from default random
initialization.
