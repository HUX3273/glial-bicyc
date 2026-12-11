# Executor Taskbook — H6-TC2 Gate B Offline Analysis

**Task ID:** H6-TC2-GATE-B-OFFLINE-ANALYSIS-20261212  
**Branch:** h6-tc2-gate-b-offline-analysis  
**Base:** H6-TC2 Gate A3 commit 8d54bee7b542e1116e0f81c65118a8a20eee1ea5  
**Current implementation commit:** c0d7c67306e8f9a3b604e249220a4b25d19cf41c (analysis script; branch has subsequent test/taskbook commits)  
**Status:** CPU-only offline analysis preparation. No training, evaluation, smoke, GPU, or model inference is authorized.

## 1. Purpose

Gate B has already completed for P1/P2/P3, and the user has reported exact acc_tag identity and integrity PASS. Brain now needs a reproducible offline synthesis of the saved diagnostics before deciding whether H-TC2 is supported.

This taskbook does not authorize a new experiment. It only analyzes existing files under:

/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_tc2_instrumentation_20261212/

Expected run directories (use these exact names; do not search for substitutes):

- P1_H6_T10_s0_8d54bee7b542_c97379ecb865_tc2_gate_b_20261212
- P2_H6_T10_s0_8d54bee7b542_c97379ecb865_tc2_gate_b_20261212
- P3_H6_T20_s0_8d54bee7b542_db0016e23f46_tc2_gate_b_20261212

## 2. Code

New script:

scripts/analyze_h6_tc2_gate_b.py

New scripts:

- scripts/analyze_h6_tc2_gate_b.py
- scripts/summarize_h6_tc2_gate_b_strata.py

New tests:

tests/test_h6_tc2_offline_analysis.py

The script uses NumPy and Python standard library only. It must not import Torch, instantiate models, load datasets, initialize CUDA, or run forward passes.

## 3. Executor actions — CPU only

1. Sync branch h6-tc2-gate-b-offline-analysis and record exact HEAD.
2. Run:
   python -m unittest tests.test_h6_tc2_offline_analysis -v
   python -m py_compile scripts/analyze_h6_tc2_gate_b.py scripts/summarize_h6_tc2_gate_b_strata.py
3. Execute exactly:
   python scripts/analyze_h6_tc2_gate_b.py --run P1=<P1_RUN_DIR> --run P2=<P2_RUN_DIR> --run P3=<P3_RUN_DIR> --out <NEW_OUTPUT_DIR>
   where each <P*_RUN_DIR> is the exact path above under the given root, and <NEW_OUTPUT_DIR> is a new sibling directory, not inside any input run.
4. After the first command passes, run:
   python scripts/summarize_h6_tc2_gate_b_strata.py --analysis-dir <NEW_OUTPUT_DIR>
5. Confirm neither process imported Torch, initialized CUDA, or accessed any dataset. Record CPU model, wall time, exit code, and output file inventory.
6. Preserve the original three run directories and all input artifacts unchanged.

## 4. Scientific outputs required

Return the generated CSV/JSON files and a concise factual report containing:

### A. Support-domain comparison
- Per task: class-macro current-class versus historical-class mapped MSE and normalized mapped MSE.
- Per protocol: median and range of historical-minus-current gaps.
- The second script must produce support_age_activation_strata.csv and support_age_activation_summary.json, stratifying historical/current residual by class age, LEBT active/inactive, APG availability, and APG applied_first_batch. Do not treat APG availability as application.
- Report raw backbone drift separately from mapped residual. Do not call feature MSE a Gaussian transport error.

### B. Readout trajectory
- Per-class accuracy at every task boundary.
- Accuracy at class introduction and subsequent changes.
- Descriptive association between task-t mapped residual and the same class's task-(t+1) readout accuracy change; separately repeat with raw backbone drift.
- Do not calculate p-values or treat class-boundary observations as independent seeds.

### C. Gaussian and operator state
- Per old class, pre/post mean displacement normalized by pre-transport covariance scale; covariance and covs_raw relative Frobenius change.
- LEBT P_A/P_D/U_old/U_new/M_A/M_D and APG K/P start-to-end relative change and effective rank.
- A_joint versus A_transport parameter delta/cosine.
- Keep LEBT P_A and APG P distinct.

### D. Integrity
- Manifest byte-size/SHA256 verification for every artifact.
- Expected task count, class coverage, CPU-only flags, RNG restoration, no parameter/buffer mutation, and backbone hash chain.
- Report any discrepancy as STOP; do not interpret scientific metrics if an integrity check fails.

## 5. Interpretation boundary

- P1/P2/P3 are one seed each; classes and repeated task boundaries are not independent experimental replicates.
- This is 30ep/task only. Do not infer 200ep results.
- A support gap alone does not establish causal relevance. It must co-occur with a consistent subsequent per-class readout decline.
- If raw backbone drift tracks readout decline while mapped residual does not, H-TC2's adapter-support explanation is weakened; the next analysis should focus on backbone/APG update geometry.
- Do not propose or implement a new method from this offline report. Brain owns the scientific interpretation.
- No additional experiment or training is authorized.

## 6. Return format

Return:
1. Branch HEAD and clean/dirty state.
2. Unit-test and py_compile output.
3. Exact input paths and output path.
4. Manifest/artifact integrity summary.
5. Output file list and report.
6. Confirmation: zero GPU use, zero model forward, zero training/evaluation/smoke.
