# FSCCL-74 Stage 3 · 200ep 命令与复现记录

所有命令在服务器 `/data/hxz/official_repro/BiCyc_official30_v1` 下执行；Python 为 `/home/hxz/miniconda3/envs/jittor_env/bin/python`。

## 1. 预检

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
export PYTHONPATH=src:fsccl61/pipeline
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
python ../../preflight_200ep.py \
  --run-root /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep \
  --out /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep/PREFLIGHT.json
```

预检记录：HEAD `e7b2946`、worktree clean、base/RESET/IUSM config hash、CIFAR-100 md5、Python/torch/CUDA、8 × RTX 2080 Ti；详见 `PREFLIGHT.json` 与正式 `RUN_PROVENANCE.md`。

## 2. 六个正式 run

正式启动脚本：`STAGE3_200EP_20261209/code/launch_iusm_200ep.sh`。正式映射：

```text
H6-RESET s0 GPU1 PID9864 tag fsccl74_200ep
H6-IUSM  s0 GPU3 PID9867 tag fsccl74_200ep
H6-RESET s1 GPU4 PID9870 tag fsccl74_200ep
H6-IUSM  s1 GPU5 PID9873 tag fsccl74_200ep
H6-RESET s2 GPU6 PID9876 tag fsccl74_200ep
H6-IUSM  s2 GPU7 PID26925 tag fsccl74_200ep_rerun2
```

IUSM s2 的两次失败证据在 `failed_pre_duplicate_launch/` 与 `failed_pre_import_env/`；正式 rerun2 命令必须显式带：

```bash
export PYTHONPATH=src:fsccl61/pipeline
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
python fsccl74/run_iusm.py \
  --arm H6-IUSM --seed 2 --gpu 7 --nepochs 200 \
  --run-root /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep \
  --tag fsccl74_200ep_rerun2
```

## 3. 结果聚合

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1
python analysis_fsccl74_iusm_200ep_20261209/aggregate_iusm_200ep.py \
  --run-root runs_fsccl74/iusm_200ep \
  --out analysis_fsccl74_iusm_200ep_20261209 \
  --official-baseline runs_fsccl61/stage1c/official5_paired_baseline.json \
  --historical-h6-root runs_autoresearch \
  --stage 200ep
```

## 4. 元数据与报告

```bash
python analysis_fsccl74_iusm_200ep_20261209/audit_200ep_metadata.py
python analysis_fsccl74_iusm_200ep_20261209/render_200ep_report.py \
  analysis_fsccl74_iusm_200ep_20261209
```

## 5. 状态核对

```bash
cd runs_fsccl74/iusm_200ep
find . -mindepth 2 -maxdepth 2 -name summary.json | sort
python - <<'PY'
import json, glob, os
for p in sorted(glob.glob('H6-*/run_record.json')):
    d = json.load(open(p))
    print(os.path.basename(os.path.dirname(p)), d['status'], d['completed_utc'])
PY
```

## 6. 证据清单

```bash
cd analysis_fsccl74_iusm_200ep_20261209
sha256sum -c SHA256SUMS
```

`GATE_PREREGISTRATION.SHA256` 是预注册文件的独立哈希，不随结果改写。

## 7. 参考基线

- 官方 200ep：`runs_fsccl61/stage1c/official5_paired_baseline.json`
- 历史 H6 200ep：`runs_autoresearch/gate_h6_200ep_s{0,1,2}/*/results/acc_tag-*.txt`
- 官方 30ep B0：`runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}`（30ep 报告使用，不混入 200ep Gate）
