# FSCCL-75 Official B0 200ep Configuration Audit

- generated_utc: `2026-12-09T12:21:10.093216+00:00`
- official_root: `/data/hxz/official_repro/full_budget_repro_v1/official`
- baseline_json: `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/official5_paired_baseline.json`
- baseline_sha256: `72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2`
- seeds: `[0, 1, 2, 3, 4]`
- overall_consistent: **True**

## Protocol checks

| check | value |
|---|---|
| `approach` | `True` |
| `nepochs` | `True` |
| `num_tasks` | `True` |
| `batch_size` | `True` |
| `use_test_as_val` | `True` |
| `lambda_bi` | `True` |
| `lamb` | `True` |
| `lambda_cycle` | `True` |
| `pair_preserve` | `True` |
| `lambda_pair` | `True` |
| `lr` | `True` |
| `weight_decay` | `True` |
| `lr_backbone` | `True` |
| `lr_adapter` | `True` |
| `momentum` | `True` |
| `clipping` | `True` |
| `normalize` | `True` |
| `rotation` | `True` |
| `criterion` | `True` |
| `classifier` | `True` |
| `distillation` | `True` |
| `S` | `True` |

- protocol_differences: `{}`
- dynamic_differences: `{"exp_name": {"0": "FULL200_OFFICIAL_s0", "1": "FULL200_OFFICIAL_s1", "2": "FULL200_OFFICIAL_s2", "3": "FULL200_OFFICIAL_s3", "4": "FULL200_OFFICIAL_s4"}, "seed": {"0": 0, "1": 1, "2": 2, "3": 3, "4": 4}}`
- protocol_checks_all_true: `True`

## Core file identity

| file | sha256 | git_blob | expected | match |
|---|---|---|---|---|
| `src/approach/bicyc.py` | `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2` | `b6b82e4308066d209fd40670d145b8052a4cec49` | `b6b82e4308066d209fd40670d145b8052a4cec49` | `True` |
| `src/main_incremental.py` | `6f84e83db726b18963d148fc3646bd9880b8fd5960c5da78e41f81cc6e1e048d` | `7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2` | `7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2` | `True` |
| `src/datasets/data_loader.py` | `60263fd8d43bddf509fce90e71be1c8f2b3a3de141e4b91ab03d4c22175be550` | `9e189e571028d0711ded9e7fc6a48e5f109273b1` | `9e189e571028d0711ded9e7fc6a48e5f109273b1` | `True` |
| `src/datasets/dataset_config.py` | `bbde4200c149732dc64237d1183714ef69a144698d4e77d5b8210aab35f37501` | `93982ecf518d202f07b480012c4626b53b213ba7` | `93982ecf518d202f07b480012c4626b53b213ba7` | `True` |
| `src/approach/models/resnet18.py` | `798de50fa6c0dbd023d2ce0e80378bd238c195c15568c79ff8eef0c4cebfaa33` | `0be05d150fca538f79a13246f970e67c6971af6c` | `0be05d150fca538f79a13246f970e67c6971af6c` | `True` |

## Data identity

| file | md5 | expected | match |
|---|---|---|---|
| `cifar-100-python/train` | `16019d7e3df5f24257cddd939b257f8d` | `16019d7e3df5f24257cddd939b257f8d` | `True` |
| `cifar-100-python/test` | `f0ef6b0ae62326f3e7ffdfab6717acfc` | `f0ef6b0ae62326f3e7ffdfab6717acfc` | `True` |

## Canonical official protocol config

```json
{
  "DA_lr": 0.0,
  "DA_wd": 0.0,
  "N": 10000,
  "S": 64,
  "adaptation_strategy": "full",
  "alpha": 1.0,
  "approach": "bicyc",
  "batch_size": 256,
  "beta": 1.0,
  "classifier": "bayes",
  "clipping": 1.0,
  "criterion": "ce",
  "datasets": [
    "cifar100_icarl"
  ],
  "distillation": "projected_bi",
  "eval_on_train": false,
  "extra_aug": "",
  "fix_bn": false,
  "fp_use_grad_norm": false,
  "gridsearch_tasks": -1,
  "keep_existing_head": false,
  "lamb": 5.0,
  "lambda_bi": 5.0,
  "lambda_cycle": 2.0,
  "lambda_fp_ce": 0.0,
  "lambda_fp_gn": 0.0,
  "lambda_pair": 0.05,
  "last_layer_analysis": false,
  "log": [
    "disk"
  ],
  "lr": 0.1,
  "lr_adapter": 0.01,
  "lr_backbone": 0.01,
  "lr_factor": 3,
  "lr_min": 0.0001,
  "lr_patience": 5,
  "momentum": 0.9,
  "multi_softmax": false,
  "multiplier": 32,
  "nc_first_task": 10,
  "nepochs": 200,
  "network": "resnet18",
  "nnet": "resnet18",
  "no_cudnn_deterministic": false,
  "normalize": true,
  "num_tasks": 10,
  "num_workers": 4,
  "pair_preserve": true,
  "pin_memory": false,
  "pretrained": false,
  "pretrained_net": false,
  "rho_ce": 0.0,
  "rotation": true,
  "save_models": false,
  "shrink": 0.0,
  "stop_at_task": 0,
  "use_224": false,
  "use_test_as_val": false,
  "use_valid_only": false,
  "warmup_lr_factor": 1.0,
  "warmup_nepochs": 0,
  "weight_decay": 0.0005
}
```

The five per-seed `args-*.txt` differ only in execution fields (seed, exp_name, results_path, gpu); all training-protocol fields are identical.
