# FSCCL-74 Stage 2 · exact commands

Server: `hxz@10.108.12.142`  
Worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev`  
Run root: `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_30ep`

## Identity

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
git status --short --branch
git rev-parse HEAD
git diff --stat 76a4f5e..HEAD
git log --oneline -2
```

Expected: branch `fsccl74-iusm-30ep`, HEAD `e7b2946509eefe699e0246096dbd840a49a40476`, clean tree; only `fsccl74/run_iusm.py` one-line stage-label change from `76a4f5e`.

## Formal launch (five runs on GPUs 3–7; s2 moved to GPU1)

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_30ep
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export PYTHONPATH=src:fsccl61/pipeline
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib

nohup "$PY" fsccl74/run_iusm.py --arm H6-RESET --seed 0 --gpu 3 --nepochs 30 --run-root "$ROOT" --tag fsccl74_30ep > "$ROOT/logs/H6-RESET_s0.log" 2>&1 &
nohup "$PY" fsccl74/run_iusm.py --arm H6-RESET --seed 1 --gpu 4 --nepochs 30 --run-root "$ROOT" --tag fsccl74_30ep > "$ROOT/logs/H6-RESET_s1.log" 2>&1 &
nohup "$PY" fsccl74/run_iusm.py --arm H6-RESET --seed 2 --gpu 5 --nepochs 30 --run-root "$ROOT" --tag fsccl74_30ep > "$ROOT/logs/H6-RESET_s2.log" 2>&1 &
nohup "$PY" fsccl74/run_iusm.py --arm H6-IUSM --seed 0 --gpu 6 --nepochs 30 --run-root "$ROOT" --tag fsccl74_30ep > "$ROOT/logs/H6-IUSM_s0.log" 2>&1 &
nohup "$PY" fsccl74/run_iusm.py --arm H6-IUSM --seed 1 --gpu 7 --nepochs 30 --run-root "$ROOT" --tag fsccl74_30ep > "$ROOT/logs/H6-IUSM_s1.log" 2>&1 &
nohup "$PY" fsccl74/run_iusm.py --arm H6-IUSM --seed 2 --gpu 1 --nepochs 30 --run-root "$ROOT" --tag fsccl74_30ep > "$ROOT/logs/H6-IUSM_s2.log" 2>&1 &
```

Actual s2 was first started on GPU0, stopped after about 2 minutes, moved to `failed_pre_gpu0_restart/`, and relaunched on GPU1 exactly as above. Formal s2 is the GPU1 run.

## Aggregation

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1
/home/hxz/miniconda3/envs/jittor_env/bin/python \
  analysis_fsccl74_iusm_30ep_20261209/aggregate_iusm_30ep.py \
  --run-root runs_fsccl74/iusm_30ep \
  --out analysis_fsccl74_iusm_30ep_20261209 \
  --historical-h6 runs_fsccl61/stage1c/h6eff_30ep/per_seed_results.json \
  --official-b0-root runs \
  --stage 30ep
```

`--official-b0-root runs` resolves the archived official BiCyC B0 30ep seeds:
`runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}`. The aggregator validates each
`_meta/seed*.json` for `protocol=official_bicyc_cifar10x10_budget_adaptation`,
`nepochs=30`, train-val validation and `official bicyc.eval()` readout.

## Verification

```bash
# all six formal runs completed and same commit
cd /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_30ep
find H6-*_fsccl74_30ep -name run_record.json -exec grep -H '"status"' {} \;

# six summaries; stage should be 30ep
for d in H6-*_fsccl74_30ep; do
  python3 -c "import json; s=json.load(open('$d/summary.json')); print('$d', s['arm'], s['seed'], s['stage'], s['A_last'], s['A_inc'], s['Forget'])"
done

# IUSM lifecycle audit
for d in H6-IUSM_*_fsccl74_30ep; do
  python3 -c "import json; s=json.load(open('$d/summary.json')); print('$d', s['iusm_audit']['saves'], s['iusm_audit']['restores'], s['iusm_audit']['restore_skipped'])"
done

# checksums over evidence package
cd /data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_30ep_20261209
sha256sum -c SHA256SUMS
```
