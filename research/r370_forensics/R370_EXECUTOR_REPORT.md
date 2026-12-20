# R370 Executor Report — QMC-GC-C003-ODGP (Stage 0 failed at runtime identity)

**Status:** `STOPPED_AT_STAGE_0_IDENTITY_FAILURE`. Focused/full unit tests passed, but the
first Stage 1 launch failed immediately at Appr construction because the runner did not inject
`GLIA_H6_RUN_SEED` for `QMC-GC-C003-ODGP`. Per taskbook, stop and report Brain; no tuning, no
shared QMC/Cholesky change, no repaired run, no 30ep/200ep.

**Candidate identity.** Branch `brain/r370-qmc-gc-c003-odgp-handoff`, PR #55, exact HEAD
`a9f4c3cb9e614e1a5a33eb7dcf9947e600d5d600`, clean worktree, base `ee35f1da`. PR remains Draft
and not merged.

## Stage 0 results

- Focused `tests.test_h6_invariant_ops`: **33/33 OK**; full suite: **124/124 OK**.
- Config delta vs R369 (`QMC-GC-C003-C019`) is exactly `disable_apg_routing` (True → False).
  C003 router, QMC Gaussian closure, and normal APG plastic/KD-split path all present.
- Runtime source checks passed: ODGP variant detection, C003-basis fail-closed, plastic/KD-split
  requirement, KD-hook identity, and gate telemetry present.
- **Missed critical check (our Stage 0 verification was insufficient):** we checked that the
  runner contains seed-injection code, but did not check that `QMC-GC-C003-ODGP` is a member of
  the variant tuple that triggers it. The runner line 345 tuple is
  `("PGQ","QMC-GC","QMC-GC-C003-C019")`, omitting `QMC-GC-C003-ODGP`; line 404 correctly
  includes ODGP for PGQ diagnostic paths. This is a candidate/identity wiring inconsistency.

## Stage 1 attempt (failed before training)

Both P0 `R370_ODGP10_P0_s0` and P3 `R370_ODGP10_P3_s0` exited rc=1 in ~8s:

```
fsccl74/run_h6_reset.py:458 main_incremental.main
 -> src/approach/bicyc_lebt_apg.py:210 Appr.__init__
 -> src/approach/pgq_state.py:301 validate_quadrature_config
RuntimeError: PGQ/QMC-GC require GLIA_H6_RUN_SEED (run seed) to be set
```

No canonical task×task matrix was produced; no 70% coverage evaluation was performed.

## Stop decision

- No parameter tuning, no algorithm change, no patching of the runner tuple, no shared QMC
  recursion change. Taskbook requires stopping and reporting Brain on any key identity failure.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with exact failure location and preserved logs.

## Deliverables / preserved artifacts

- `research/r370_forensics/`: `R370_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `stage0_verify.py`, launch/analysis scripts.
- Raw failed logs and manifests on server: `/data/hxz/fsccl74_h6_autoresearch/r370_runs/logs/`.
- No files overwritten; R369 and earlier artifacts untouched.
