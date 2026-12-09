# FSCCL-DSD Gate 0 Taskbook

**Protocol status:** pre-registered before extraction.  
**Date:** 2026-12-09  
**Nature:** offline historical-checkpoint forward-only analysis. No training, optimizer step, adapter reconstruction, controller, or Gate 1.

## Unique question

On current-task train inputs, does the relative decision drift of H6's old-class Gaussian readout after backbone updates predict the independently measured Stage A-2 old-task signed-margin damage at 200 epoch, and does it add information beyond new-task index, old-task index, start old margin, update norm, and raw feature drift?

## Data

- 200ep Stage A-2 checkpoints: `/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt200/s{0,1,2}`.
- Primary: seeds `0/1/2`, new tasks `1..9`, epochs `0/10/20/50`, target `M_{i,j,200}`.
- 30ep diagnostic: `stageA2_ckpt30/s0`, epochs `0/10/20/30`, target `M_{i,j,30}`; never pooled with 200ep.
- Current-task train split only; no old-task train, validation, or test image forward.
- Target readouts inherited from Stage A-2 `offline_readout.json` / `offline_readout_v2.json`; not recomputed.

## DSD definition

H6 readout:

\[
d_c(z)=(z-\mu_c)^T\Sigma_c^{-1}(z-\mu_c),\quad s_c(z)=-d_c(z),\quad m_{cd}(z)=s_c(z)-s_d(z).
\]

For current-task input `x` and four fixed views:

\[
DSD_{i,j}^{(e)}=
\frac{\sum_{(c,d)\in P_i^{(j)}}\mathbb E_{x,v}\left[(m_{cd}(f_{\theta_{j,e}}(x_v))-m_{cd}(f_{\theta_{j,0}}(x_v)))^2\right]}
{\sum_{(c,d)\in P_i^{(j)}}\mathbb E_{x,v}\left[m_{cd}(f_{\theta_{j,0}}(x_v))^2\right]+10^{-12}}.
\]

Views: `view_seed = 930000 + 10000*seed + 100*j + v`, `v=0..3`. Old/current models receive the same transformed image.

Target: `Y = M_{i,j,0} - M_{i,j,200}`; positive means damage.

## Gate

- A: per-seed Pearson and Spearman between `DSD_10` and `Y` positive.
- B: LONTO and LOSO `ΔRMSE = RMSE(controls+DSD) - RMSE(controls) < 0`; full DSD coefficient positive; DSD must beat raw-drift control.
- C: every leave-one-new-task-out pooled Pearson/Spearman positive; per seed at least `6/9` LONTO folds improve; 3000-resample new-task cluster bootstrap DSD coefficient CI lower bound `>0`; LONTO ΔRMSE CI upper bound `<0`.
- D: 30ep s0 computed and reported separately; not used to rescue 200ep.

All A/B/C conditions must pass for PASS. Any failure is NO-GO. No post-hoc epoch switch, normalization scan, old-task subset selection, threshold tuning, pooling, added seeds, or controller.

## Stop conditions

Stop if checkpoint/data identity fails, current-task split is not reproduced, Gaussian readout cannot be matched, target is missing, old-task images would be forwarded, denominators are degenerate, or adapter reconstruction/H6 modification would be required.

## Deliverables

`DESIGN.md`, identity artifacts, `DSD_ALL.csv`, task/interval summaries, targets, controls, LONTO/LOSO metrics, cluster bootstrap, `GATE_SUMMARY.json`, scripts, logs, `SHA256SUMS`, and final report.

**Final decision:** FSCCL-DSD Gate 0 = **NO-GO**; return to Brain, no Gate 1, no controller, no new mechanism.
