# FSCCL-74 Commands

All runs used the Stage-1C source tree at:

`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev`

Python:

`/home/hxz/miniconda3/envs/jittor_env/bin/python`

Environment:

`LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib`

## CPU state-mapping test

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
PYTHONPATH=src \
/home/hxz/miniconda3/envs/jittor_env/bin/python \
  fsccl74/tests/test_iusm_state.py
```

Observed: `IUSM_CPU_TEST=PASS`.

## Formal 6-run 10ep matrix

```bash
bash fsccl74/launch_iusm.sh
```

The launcher writes:

- `H6-RESET` seeds 0/1/2 on GPUs 3/4/5
- `H6-IUSM` seeds 0/1/2 on GPUs 6/7/0

Run root:

`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_10ep`

## Aggregation

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
/home/hxz/miniconda3/envs/jittor_env/bin/python \
  fsccl74/aggregate_iusm.py \
  --run-root /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_10ep \
  --out /data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_10ep_20261209 \
  --official-s0-acc-tag /data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/B0_10ep_s0/cifar100_icarl_bicyc_B0_OFFICIAL_10ep_s0/results/acc_tag-2026-12-03-19-13-29.txt
```

## Per-run protocol

- CIFAR-100, B0-Inc10, 10 tasks, 10 epochs per task
- strict exemplar-free; no old-task images
- official `acc_tag` evaluation
- Adam? No — SGD, momentum 0.9, H6's original optimizer
- batch 256, backbone LR 0.01, base LR 0.1, weight decay 5e-4
- frozen H6_eff config via `apply_policy61`
- seed 0/1/2 for both arms
- candidate: `--approach bicyc_iusm`, `GLIA_IUSM=1`
- control: `--approach bicyc_lebt_apg`, no IUSM env
