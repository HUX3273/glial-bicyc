# Executor Taskbook — H6 Archived Artifact Inventory (READ-ONLY)

**Task ID:** H6-ARCHIVE-INVENTORY-20261212  
**Purpose:** Determine whether existing H6 runs retained enough per-task state to test the support-domain / sequential prototype-transport hypothesis.  
**This is not a training experiment. No GPU use. No training, smoke, evaluation, or checkpoint loading is authorized.**

## 1. Exact source

Repository: HUX3273/glial-bicyc  
Branch: h6-internal-generalization-diagnostics  
Required inventory script: FSCCL76/audit_h6_archive_artifacts.py  
Required tests: tests/test_h6_archive_inventory.py  
The branch must contain commit 852f7e06c65a47b54de1ddcb82b9d960df0be66a (this commit includes the final inventory script/tests and the current research synthesis). Do not edit H6 source or the inventory script during this task.

Audit JSON source branch: fsccl76-h6-generalization-audit  
Audit JSON path: FSCCL76/stage2r_forgetting_audit.json

## 2. Preflight

1. Fetch both branches and check out h6-internal-generalization-diagnostics.
2. Confirm HEAD contains commit 852f7e06c65a47b54de1ddcb82b9d960df0be66a.
3. Confirm working tree clean.
4. Confirm the audit JSON exists on fsccl76-h6-generalization-audit and can be exported to /tmp/stage2r_forgetting_audit_20261212.json.
5. Do not alter the audit JSON or any archived run directory.

If any required branch/file is unavailable or the worktree is dirty, STOP and report. Do not repair or substitute paths.

## 3. Unit tests

Run only:

    python -m pytest -q tests/test_h6_archive_inventory.py

Expected: 5 tests pass. If not, STOP and report the full error; do not patch.

## 4. Read-only inventory

Export the exact audit JSON:

    git show origin/fsccl76-h6-generalization-audit:FSCCL76/stage2r_forgetting_audit.json > /tmp/stage2r_forgetting_audit_20261212.json

Then run:

    python FSCCL76/audit_h6_archive_artifacts.py --audit-json /tmp/stage2r_forgetting_audit_20261212.json --output /tmp/h6_archive_inventory_20261212.json

The JSON defines the only authorized roots:
- validation root from audit.run_root;
- smoke root from audit.smoke_root.

The script should scan 18 validation runs plus 2 smoke runs (20 unique run directories), deduplicated by exact run_dir. It must refuse paths outside these roots.

Expected output file:
    /tmp/h6_archive_inventory_20261212.json

## 5. Required report

Return:
1. run_count_expected, run_count_scanned, and any missing run directories.
2. For every run: protocol/method/seed, run_dir, file_count, total_bytes, and all matched relative paths/sizes under:
   - prototype_or_state;
   - adapter_or_distiller;
   - apg_or_update;
   - checkpoint_or_weights;
   - metrics_or_audit.
3. Every text-hit path, matched terms, and SHA256.
4. Which runs contain any prototype/covariance state, adapter parameters, APG traces, and model/checkpoint files.
5. Explicitly state whether the archive contains enough information to reconstruct:
   - per-task old/new backbone pair;
   - adapter A_t parameters;
   - old means/covariances before transport;
   - transported means/covariances after transport;
   - per-class transport samples or diagnostics;
   - task-boundary APG operator state.
6. Report the inventory JSON SHA256 and attach/copy its contents to Brain.

## 6. Safety constraints

- Do NOT invoke the training runner or evaluation runner.
- Do NOT allocate/use a GPU.
- Do NOT call torch.load, pickle.load, model deserialization, or execute archived code.
- Do NOT write inside either archive root.
- Do NOT hash large binary checkpoints; inventory names and sizes only.
- Do NOT change any archived file, source file, config, or GitHub branch.
- The only permitted output file is /tmp/h6_archive_inventory_20261212.json; pytest cache files, if created, must remain outside the archived roots.
- If the script fails or any path is missing, STOP and report; no improvisation.

## 7. Stop condition

After the inventory and report, stop. Do not begin offline feature analysis until Brain has inspected the inventory and explicitly selected the next analysis. Do not start any training run.
