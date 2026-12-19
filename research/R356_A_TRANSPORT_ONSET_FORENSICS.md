# R356 — A-Transport Onset Forensics (Offline Only)

**Status:** Brain adjudication and Executor handoff.  
**Parent:** current `executor/h6-autoresearch` HEAD at branch creation.  
**Purpose:** explain the first-boundary catastrophic forgetting in R355-RMAR before proposing another H6 modification.  
**Authorization:** offline artifact inventory and analysis only. No training, no fine-tuning, no replay experiment, no new candidate, no hyperparameter search.

---

## 0. Brain ruling

R355-RMAR is closed. Do not continue, retune, reduce its coefficient, replace its precision bank, or revive the same objective under a new name.

R355 is a strong negative result, not merely a missed promotion gate:

- P0: (A_{last}=10.130), (A_{inc}=26.967), (F_{last}=29.890), terminal wins 2/10.
- P3: (A_{last}=3.740), (A_{inc}=16.859), (F_{last}=41.860), terminal wins 2/20.
- The first five pre-onset rows are bit-identical to the R351 QMC-GC reference.
- At the first RMAR-on boundary, old-task accuracy collapses while the newly added task becomes unusually strong.
- Precision matrices are finite/SPD and moderately conditioned (P0 max condition about 4.75; P3 about 9.80). This is not evidence of a numerical singularity.

The next research step is **not R356 training**. It is an offline forensic study of the A-transport failure mode.

## 1. What the R355 evidence currently supports

### 1.1 First-onset difference

Compare the first RMAR-on evaluation row with the matched B0 row.

P0, after the first RMAR-on task (task 6), candidate minus B0 terminal-row accuracy by task is:
\[
[-8.3,-7.1,-1.2,-3.9,-4.9,+14.6] 	ext{pp}.
\]

P3, after the first RMAR-on task (task 6):
\[
[-7.4,-10.6,-10.0,-8.8,-11.6,+19.8] 	ext{pp}.
\]

The matched transition difference-in-differences for the old tasks (R355 row-6 minus row-5, less B0 row-6 minus row-5) is:
- P0 old tasks 1–5: `[-8.8,-6.7,-2.0,-4.0,-5.1]` pp; new task 6 is +14.6 pp versus B0.
- P3 old tasks 1–5: `[-6.4,-7.0,-6.6,-8.8,-16.8]` pp; new task 6 is +19.8 pp versus B0.

The consistent pattern is old-task loss plus new-task gain. This is consistent with an A-map that fits the current task more aggressively but extrapolates poorly over stored old Gaussian support. It does **not yet prove** that the A adapter alone caused the full effect; the exact candidate A checkpoints and post-transport class statistics must be inspected if they were saved.

### 1.2 Geometry and objective scope

R355 constructs (Q_y) solely from the current task's class precision matrices and weights the current-task paired residuals. It does not contain old-class precision matrices or old Gaussian support samples in the A regression objective.

The adapter is trained on paired current-task observations:
\[
z^- = f_{t-1}(x_t),qquad z^+=f_t(x_t),
\]
then the same learned (A_g) is applied to old class Gaussian samples to update all old means/covariances. This is a train-support / deployment-support mismatch: the loss is measured on current-task image pairs, while the state write transports old Gaussian distributions.

The R355 result is consistent with the hypothesis that emphasizing current-task discriminative directions biases this extrapolation and damages old Gaussian transport. It does not establish that covariance weighting alone is the cause.

### 1.3 Correction to the previous R355 derivation

The earlier R355 taskbook overstated the pairwise-margin algebra. For
\[
m_{yc}(z)=d_c^2(z)-d_y^2(z),
\]
the quadratic term in the change caused by residual (e) is
\[
e^T(P_c-P_y)e,
\]
not (e^T(P_c+P_y)e). The sum (P_c+P_y) can upper-bound the absolute quadratic contribution by bounding the two class-score perturbations separately, but it is not the exact margin curvature. Thus (Q_y=P_y+\operatorname{mean}_{c\ne y}P_c) is at best a conservative current-class score-perturbation envelope, not the exact pairwise margin metric claimed in the earlier taskbook.

This mathematical correction further weakens the RMAR motivation. It does not change the empirical STOP decision.

## 2. Existing assets to reuse

1. **R355 outputs** — canonical matrices, manifests, precision diagnostics, full logs:
   - `research/r355_rmar/R355_REPORT.md`
   - `research/r355_rmar/outputs/canonical_cells_full.json`
   - `research/r355_rmar/outputs/rmar_P0.jsonl`
   - `research/r355_rmar/outputs/rmar_P3.jsonl`
   - `research/r355_rmar/outputs/logs/run_R355_RMAR_on_P0_s0.log`
   - `research/r355_rmar/outputs/logs/run_R355_RMAR_on_P3_s0.log`
2. **R346 capsule pipeline** — 9 P0 and 19 P3 complete, paired, hash-verified boundary capsules:
   - `research/r346_capsules/STAGE0B_REPORT.md`
   - `research/r346_capsules/outputs/stage0b_verification.json`
   - `research/r346_capsules/scripts/capsule.py`
   - `research/r346_capsules/scripts/analyze_stage0b.py`
   Capsules are from the QMC-GC reference run, not R355-RMAR. Use them as a reference representation of the baseline A transport path only after verifying exact config compatibility. Never claim they contain R355 candidate internals.
3. **R353/R354 outputs** — taskwise terminal deltas and support-coverage profiles:
   - `research/r353_a_support_probes/outputs/`
   - `research/r354_rapg/outputs/`
   Their pixel-generation support-probe mechanism remains CLOSED. Use only their saved numerical diagnostics as observational evidence.
4. **H6 source**:
   - `src/approach/bicyc_lebt.py::_adapt_routed`
   - `src/approach/bicyc_lebt.py::_distill_routed`
   - `src/approach/bicyc.py::create_distributions`
   - `src/approach/bicyc.py::adapt_distributions`

## 3. Executor task — Stage 0: identity and artifact inventory (offline)

No training or model updates.

1. Confirm the exact R355 training source commit. The run's canonical JSON/log identifies commit `a243f4520eaa18bf49075e4fec2a737a02694b84`, which is a follow-up to implementation commit `13eb94b4c5ad1aec4de3c3407a91b0286544f70e`. The follow-up changes only precision-bank feature iteration to avoid DataLoader RNG consumption. Record both distinctly; do not label the run as if it used only the earlier commit.
2. Resolve or document the `FSCCL74_IDENTITY_WARN` run-config hash mismatch (recorded `f2a0f1879a137ac3`, recomputed `d7ded4b7c6526e9e`). Compare the exact source manifest, resolved config, command, and environment variables. If it is a known benign hash-schema mismatch, show why; otherwise mark identity as qualified. Do not rerun to resolve it.
3. Inspect the two existing R355 run directories on the server for per-task adapter checkpoints, optimizer states, saved Gaussian means/covariances, and any capsule files. Inventory names, sizes, timestamps, SHA256, task/boundary mapping, and source identity. Do not modify originals.
4. If adapter/state artifacts do not exist, report them missing. Do not reconstruct them by rerunning training.
5. Confirm R346 capsule config hashes and resolved settings against the R351 QMC-GC reference. If not identical, treat R346 only as a qualitative reference and do not pool its metrics with R351/R355.

Stage 0 deliverable: an artifact availability and identity table. Stop if R355 candidate adapter states are unavailable; continue only with the analyses possible from raw matrices and reference capsules.

## 4. Executor task — Stage 1: offline A-transport analysis

Only analyze existing files and saved tensors. No gradient updates or optimizer steps.

### A. First-onset temporal diagnosis

For P0 and P3:
- Recompute canonical metrics from raw `acc_tag` using `src/official_metrics.py`.
- Produce the row-5 to row-6 old-task change vector for R355 and matched B0.
- Compute difference-in-differences by old task:
  [
  \Delta_i^{onset}=(a^{R355}_{6,i}-a^{R355}_{5,i})-(a^{B0}_{6,i}-a^{B0}_{5,i}).
  ]
- Report current-task gain separately from old-task losses.
- Confirm all pre-onset rows are identical and identify the first exact divergence in the task×task matrix.

### B. Candidate adapter-state reconstruction (only if saved state exists)

For each R355 task boundary with a saved adapter and pre/post Gaussian state:
1. Reconstruct the exact wrapped map (A_g) from adapter state and H6 router state ((P_A,U_{new},U_{old},ldots)).
2. Verify wrapped-A fingerprint and deterministic forward parity on saved probe tensors.
3. For each old class (c), calculate:
   - mean displacement (\|A_g(\mu_c)-\mu_c\|);
   - transported mean vs the empirical mean of mapped Gaussian samples;
   - covariance error (\|\Sigma'_c-\Sigma_c\|_F/\|\Sigma_c\|_F);
   - Bures/Wasserstein covariance distance;
   - class-pair distance and nearest-class margin changes under the official readout;
   - score/accuracy changes on deterministic Gaussian support draws, clearly labelled as synthetic Gaussian diagnostics, not test accuracy.
4. Separate mean transport error, covariance distortion, and class-overlap effects.
5. If only checkpoints exist without exact pre/post Gaussian states, state the limitation; do not invent a reconstruction.

### C. Baseline capsule analysis

Using R346 capsules only after config-compatibility is checked:
- reconstruct A maps and old Gaussian state;
- measure the same mean/covariance/geometry quantities;
- examine how transport distortion varies with class age, protocol, task boundary, and old-class support geometry;
- relate boundary-local quantities to later task accuracy only within the same verified run and metric definition.

Do not infer R355 candidate transport behavior directly from R346 baseline capsules.

### D. Loss/gradient evidence

R355 logs currently expose precision-bank spectra but do not appear to record the actual A-objective loss or per-step A gradient norms. Check whether these are recoverable from saved training checkpoints and fixed task data without updating parameters. If not, mark them unavailable. Do not rerun a gradient/optimizer trajectory.

If recoverable, report on identical fixed batches:
- isotropic MSE loss and gradient;
- RMAR loss and gradient;
- gradient cosine and norm ratio;
- projection of each gradient onto H6's routed A subspace;
- per-class contribution and whether current-task high-precision directions dominate.

This is diagnostic only and must not become a tuning sweep.

## 5. Required scientific output

Produce one report answering:

1. Is R355's catastrophic forgetting temporally localized to the first A adaptation boundary? Quantify it against matched B0.
2. Does the saved A map distort old Gaussian means, covariances, or inter-class geometry? Which component is dominant?
3. Is the distortion already present in the reference H6 A transport, or specific to R355's current-task precision weighting?
4. Does the current-task precision metric emphasize directions that are weakly supported or harmful on old Gaussian distributions?
5. What evidence distinguishes a loss-geometry problem from a support-extrapolation problem?
6. Which quantities are unobservable because R355 did not save candidate adapter state?

Conclude with one of:
- `A_TRANSPORT_EXTRAPOLATION_SUPPORTED`
- `A_TRANSPORT_GEOMETRY_FAILURE_SUPPORTED`
- `MIXED_MECHANISM`
- `INCONCLUSIVE_ARTIFACTS_MISSING`

A conclusion must cite actual tensors/matrices and quantify uncertainty. No candidate proposal in this report.

## 6. Explicit no-go list

- No R355-RMAR tuning or coefficient reduction.
- No new 10ep/30ep/200ep training.
- No replay of old images; no access to test/validation images.
- No pixel generation or revival of R353/R354 support probes.
- No DSP, margin, controller, protector, or second mechanism.
- No claim that R346 baseline capsules represent R355 candidate state.
- No candidate design until the Brain reviews R356's forensic report.

**Brain's current hypothesis (not yet accepted):** the main bottleneck may be that H6 fits A on the current task's paired feature support but then applies A to the full stored old-class Gaussian support. RMAR worsened this by weighting the fit with current-task class precision, increasing current-task plasticity while making the extrapolated old-class transport less faithful. R356 must test this against actual saved A maps and Gaussian state before any new method is designed.
