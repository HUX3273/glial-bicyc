# R345 Stage 0 — Offline decision-sufficiency feasibility (read-only)

**Verdict: `BLOCKED_MISSING_ARTIFACTS`.** No training, no optimizer step, no training-path source edit, no 10ep/30ep/200ep.

## 1. Identity

- Executor HEAD `c708c38bfd561abc6d4a20379da1e24772239de5` (PR #35 merged fast-forward from `f0410af`), clean tree, source manifest SHA256 `84030c0e7d4f581fe107576692a8c3cb10e1528bb6ef92e5571c3d0e167d6ddb`. No new commits since R344 report.
- All checks below are offline under `research/r345_stage0/`; `src/approach/` was not modified. Full suite: **76/76 OK** (`outputs/stage0_tests.log`).

## 2. Artifact inventory

- **R344 exact run dirs** (`QMC-GC_STAGE30_R344`, `B0_P3_STAGE30_R344_RETRY1`, reused P0 baseline): contain identity/config/acc_tag/telemetry JSONL and logs, but **0 state-like snapshots** (`*.pt`/`*.pth`/`*.npz` with model/adapter/router/state/means/covs names). No task-local A/D adapter, router, Gaussian state, or `class_ca_states` snapshot. Exact paths/hashes: `outputs/stage0_feasibility.json`.
- **R340/R330 historical bundles**: 279 complete boundary directories, each with `model_state.pt`, `old_model_state.pt`, `backbone_adapter_state.pt`, `backbone_distiller_state.pt`, `router.pt`, `transport_adapter_state.pt`, `stats_pre/post.pt`, `covs_inverted.pt`, `probe_current.pt` (raw current-task images + labels), `probe_old.pt`, and `manifest.json`. These are exact snapshots but from **e2e5ef5 H6/B0/C016/C017 R330 runs, not R344 QMC-GC at f0410af**. Provenance kept distinct; no substitution or reconstruction was made.
- Required exact R344 snapshots for constructing \(\mathcal G_t^-\) and \(\mathcal G_t^+\) are absent → teacher reliability and gradient feasibility were **not evaluated**.

## 3. Ca gate audit

`git grep class_ca_states HEAD -- src fsccl74`:

- `bicyc_lebt.py:446`: `self.class_ca_states = torch.zeros(100, device=self.device)` — the only write-like line.
- `bicyc_lebt.py:1553`: read in `ca_protect_gate(dist, self.class_ca_states[:n], beta)`.
- `lebt_controller.py:1310,2520`: passed as state/diag only; no assignment.
- `pgq_state.py:213-215`: telemetry read only.

No runtime snapshot of `class_ca_states` exists; source proves the vector remains all zeros. Therefore every gate factor is exactly 1 and the branch labelled `lebt_raw_ca_gate` is **raw-feature Mahalanobis without nontrivial Ca modulation**. Verdict: **`CA_GATE_IDENTITY`**. The R342.1 DummyAppr parity test used manually populated nonzero values and is not evidence of production population. No gate repair was made.

## 4. Exact score parity

Offline helper `scripts/score_helper.py` implements official normalized/raw Mahalanobis and LEBT raw+Ca(+hybrid) scores from the exact source, with no logdet/prior term and identical covariance processing. Parity sweep: 32 cases covering `is_normalization` true/false, Ca zero/nonzero, hybrid off/on, LEBT inactive / `scope=train` / `scope=full` / `scope=readout`.

- Max absolute score-vs-source-formula difference: **0.0** (≤1e-6 required).
- Argmax identical in all cases; helper accuracy matches canonical `OfficialAppr.eval` / `LEBTAppr._evaluate_raw_gate` predictions in all cases.
- Helper includes all seen classes in `means`/`covs_inverted`/`task_offset` order.

**Score parity passes**; no approximate readout blocks the idea.

## 5. Teacher reliability and gradient feasibility

- `NOT_EVALUATED_BLOCKED`: no exact R344 A/D adapter, router, Gaussian state, or current-task paired-feature snapshots. R340 historical bundles have the required fields but may not be substituted for R344 evidence under the taskbook's explicit prohibition.
- Consequently no `FAIL_TEACHER_UNRELIABLE`, `FAIL_GRADIENT_PATH`, or `PASS_OFFLINE_FEASIBILITY` claim is made. No adapter fitting, optimizer step, or synthetic gradient probe was performed.

## 6. Handoff

Stage 0 returns **`BLOCKED_MISSING_ARTIFACTS`**. The readout math is trustworthy and the Ca gate is an identity in production, so the score-preservation hypothesis is not killed by score parity; it cannot be evaluated for teacher reliability or A-only gradients without exact snapshots. No source training-path change and no candidate training were authorized or performed. Return to Brain for the next decision.
