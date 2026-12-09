# FSCCL-75 预检与 B0-native IUSM 10ep Smoke 回执

生成时间：2026-12-09（Asia/Shanghai）
状态：**工程验证与 smoke 完成；正式 200ep 未授权、未启动。**

## 0. 结论先行

1. integration 方案已按批准执行：以 `e7b2946` 为代码父、`cd9ae13` 为证据父合并，保留双父历史，不 squash、不重写。
2. integration commit `13ca740`，tree `a21e9958`，合并新增 186 个证据文件，`NON_ADD_COUNT=0`；`src/approach/bicyc.py` 未被改动。
3. B0-native IUSM 实现已提交为 `a22c77b`，只继承 `approach.bicyc.Appr`，只覆盖 `__init__`、`get_optimizer`、`train_backbone`；不覆盖 `eval`/`train_loop`，不引入 H6/LEBT。
4. 官方五 seed 配置审计通过：22 项协议检查全部一致，核心文件 blob 与 CIFAR md5 全部匹配。
5. 14 个 CPU 单元/集成测试全部通过，包含真实 B0 `Appr` 的 62 个 backbone momentum 映射与跨任务恢复测试。
6. 两个 10ep smoke 均 COMPLETED：
   - `B0-RESET` 与官方 10ep s0 **逐项完全一致**，acc_tag SHA256 也完全相同；
   - `B0-IUSM` 相对 `B0-RESET`：`A_last +0.7800`、`A_inc +0.6600`、`ForgetF9 -0.1333`、`ForgetF10 -0.1200`。
7. 上述 smoke 是单 seed 方向性证据，**不是**正式 Gate 结论。正式 200ep 矩阵仍须 Brain 审核后授权。

## 1. Git 身份与 integration

### 1.1 分支与提交

| 项目 | 值 |
|---|---|
| 分支 | `fsccl75-iusm-b0-20261209` |
| integration commit | `13ca74081f96d4ad5dff4dabd67396591bff3471` |
| integration tree | `a21e99588ede173fc85be8a2ed2a5b68ed53de1a` |
| 代码父 | `e7b2946509eefe699e0246096dbd840a49a40476` |
| 证据父 | `cd9ae132942bc62c8ae91e668299edc3c234e5b1` |
| 实现提交 | `a22c77b2c7915e0619f66820247ee5028043d55d` |
| 实现 tree | `d4309919e056a3589766b4170dc0fa1785beb854` |
| 实现提交父 | `13ca74081f96d4ad5dff4dabd67396591bff3471` |

Git 历史（截取）：

```text
* a22c77b (HEAD -> fsccl75-iusm-b0-20261209) FSCCL-75: add B0-native IUSM sibling and engineering tests
*   13ca740 FSCCL-75: integrate IUSM code with FSCCL-74 200ep evidence
|\
| * cd9ae13 (fsccl75_evidence_import) FSCCL-74 Stage 3: add 200ep dual-gate evidence and official reference
| * cd52581 FSCCL-74 Stage 2: split IUSM NO-GO from benchmark-reference advantage
| * 2a4e5c5 FSCCL-74 Stage 2: add official BiCyC B0 30ep same-seed reference
| * 14a5043 FSCCL-74 Stage 2: 30ep IUSM NO-GO evidence
| * cfdf157 FSCCL-74 IUSM: add per-seed per-task accuracy matrix
```

### 1.2 合并文件清单

`git diff --name-status e7b2946..a22c77b`（实现提交范围）：

- `ADD_COUNT=194`
- `NON_ADD_COUNT=0`

其中 `13ca740`（integration）新增 186 个证据文件；`a22c77b` 新增 8 个代码/工具/测试文件：

- `src/approach/bicyc_iusm_b0.py`
- `fsccl75/run_iusm_b0.py`
- `fsccl75/aggregate_iusm_b0.py`
- `fsccl75/audit_official_config.py`
- `fsccl75/audit_b0_code.py`
- `fsccl75/launch_iusm_b0.sh`
- `fsccl75/tests/test_iusm_b0.py`
- `fsccl75/tests/test_b0_identity.py`

证据目录与报告另行提交；本报告所列 smoke 运行时身份均以 `a22c77b` 为准。

### 1.3 `bicyc.py` 身份

| 项目 | 值 |
|---|---|
| git blob | `b6b82e4308066d209fd40670d145b8052a4cec49` |
| SHA256 | `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2` |
| 与官方 `989ebd3` 的 diff | 空 |
| `git ls-tree HEAD` | `100644 blob b6b82...  src/approach/bicyc.py` |

代码审计 `CODE_AUDIT.json` 的 `identity_ok=true`、`worktree_clean=true`、`official_bicyc_diff_empty=true`。

## 2. B0-native IUSM 实现

`src/approach/bicyc_iusm_b0.py`：

- 直接继承官方 `approach.bicyc.Appr`，MRO 首位为 `approach.bicyc_iusm_b0.Appr`；
- 只覆盖 `__init__`、`get_optimizer`、`train_backbone`；
- 不覆盖 `eval`、`train_loop`；
- 不 import `bicyc_lebt` / H6 路径；
- 必须设置 `GLIA_IUSM_B0=1`；runner 在导入官方路径前清除所有既有 `GLIA_*`，避免 H6 配置泄漏；
- 只保存/恢复 backbone 参数的 SGD `momentum_buffer`；
- 按稳定参数名映射，校验参数名集合、shape、dtype、逐 tensor SHA256 与整体 checksum；
- 拒绝非 backbone optimizer state，不触碰 classifier、criterion、distiller、adapter、scheduler。

真实 B0 smoke 生命周期确认：

- optimizer 总参数：72
- backbone 参数：62
- 每次保存 state tensor：62
- 保存任务：0–9，共 10 次
- 恢复任务：1–9，共 9 次
- task0 `restore_skipped` 原因 `no_previous_state`
- 每次恢复 checksum 与对应保存 checksum 一致
- `all_state_params_positive=true`
- 62/72 未硬编码，来自运行时真实 optimizer 结构

## 3. CPU 单元/集成测试

执行命令：

```bash
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
PYTHONPATH=src LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
  /home/hxz/miniconda3/envs/jittor_env/bin/python -m unittest discover -s fsccl75/tests -v
```

结果：`Ran 14 tests in 1.104s — OK`。

覆盖：

- task0 不恢复；
- momentum 保存/恢复；
- shape mismatch；
- dtype mismatch；
- 参数名集合 mismatch；
- 状态文件 checksum 篡改；
- 非 backbone optimizer state 拒绝；
- `get_optimizer` 调用顺序；
- `train_backbone` 调用顺序；
- 真实 B0 `Appr` 的 62 个 backbone 映射与跨任务恢复；
- 直接 B0 继承；
- 不覆盖 `eval`/`train_loop`；
- 无 H6 import；
- 官方 `bicyc.py` byte-identical / blob 校验。

测试日志：`tests/UNIT_TESTS.log`。

## 4. 官方五 seed 配置审计

审计对象：

- 官方根：`/data/hxz/official_repro/full_budget_repro_v1/official`
- seed：`0,1,2,3,4`
- 每 seed 原始 `args-*.txt`、baseline JSON、核心文件 blob、CIFAR md5

结果：

- `consistent=true`
- `protocol_checks_all_true=true`
- `protocol_differences={}`
- 动态差异仅 `seed` 与 `exp_name`；训练协议无差异
- 核心文件全部匹配：

| 文件 | blob |
|---|---|
| `src/approach/bicyc.py` | `b6b82e4308066d209fd40670d145b8052a4cec49` |
| `src/main_incremental.py` | `7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2` |
| `src/datasets/data_loader.py` | `9e189e571028d0711ded9e7fc6a48e5f109273b1` |
| `src/datasets/dataset_config.py` | `93982ecf518d202f07b480012c4626b53b213ba7` |
| `src/approach/models/resnet18.py` | `0be05d150fca538f79a13246f970e67c6971af6c` |

- 数据 md5：
  - `cifar-100-python/train=16019d7e3df5f24257cddd939b257f8d`
  - `cifar-100-python/test=f0ef6b0ae62326f3e7ffdfab6717acfc`

### 4.1 `use_test_as_val` 口径

- 实际训练配置：`use_test_as_val=False`
- 协议检查通过标志：`protocol_checks.use_test_as_val=true`

两者含义不同，不构成配置冲突。`B0-RESET` 的 10ep 结果与官方 10ep s0 **逐项完全一致**，也反向确认了实际训练口径没有偏移。

## 5. 两个 10ep smoke

### 5.1 运行条件

| 项目 | B0-RESET | B0-IUSM |
|---|---|---|
| 代码提交 | `a22c77b` | `a22c77b` |
| 分支 | `fsccl75-iusm-b0-20261209` | 同 |
| seed | 0 | 0 |
| epochs | 10 | 10 |
| 物理 GPU | 1 | 3 |
| 启动 UTC | 2026-12-09T12:29:25Z | 2026-12-09T12:29:30Z |
| 完成 UTC | 2026-12-09T12:39:03Z | 2026-12-09T12:39:19Z |
| 状态 | COMPLETED | COMPLETED |

配置身份：

| 项目 | 值 |
|---|---|
| official config SHA256 | `5e9512e6d769d4651b0791f7fa3feea8792f3ec19956bd6592056a79bbbcff32` |
| base protocol hash | `91587566e4ecf91e8a2126d22a4cb37bf926eee2906bb6d6edc5fa9c148da63b` |
| B0-RESET run protocol hash | `888b3e18c5070924a0c70d4e75447a08a02c9cd49636d1a0b35e8f53d27710c2` |
| B0-IUSM run protocol hash | `fafdac88a6209bd95e624ad44599a0a5e87f6828e6453b4edeace2be58b30d8a` |
| source manifest SHA256 | `9fe1dc46b112a00c5a1cc4de15cd30c790bba64f3c4835afb6a2be80893910cd` |

`B0-RESET` 实例化 `approach.bicyc.Appr`；`B0-IUSM` 实例化 `approach.bicyc_iusm_b0.Appr`，MRO 前两位为：

```text
approach.bicyc_iusm_b0.Appr
approach.bicyc.Appr
```

### 5.2 主结果

| arm | A_last | A_inc | ForgetF9 | ForgetF10 |
|---|---:|---:|---:|---:|
| B0-RESET | 17.2200 | 26.9000 | 10.7556 | 9.6800 |
| B0-IUSM | 18.0000 | 27.5600 | 10.6222 | 9.5600 |
| 差值（IUSM−RESET） | **+0.7800** | **+0.6600** | **−0.1333** | **−0.1200** |

### 5.3 B0-RESET 与官方 10ep s0 的精确复现

`B0-RESET` 的 acc_tag：

```text
.../B0-RESET_s0_a22c77b2c791_888b3e18c507_fsccl75_smoke10ep/
cifar100_icarl_bicyc_B0_SMOKE_10EP_s0_B0-RESET/results/acc_tag-2026-12-09-20-29-27.txt
```

与官方 10ep s0 参考：

```text
.../runs_autoresearch/B0_10ep_s0/cifar100_icarl_bicyc_B0_OFFICIAL_10ep_s0/
results/acc_tag-2026-12-03-19-13-29.txt
```

结果：

- `A_last` 差值 `0.0000`
- `A_inc` 差值 `0.0000`
- `ForgetF9` 差值 `0.0000`
- `ForgetF10` 差值 `0.0000`
- 逐任务 final 差值全部 `0.0`
- 两个 acc_tag 文件 SHA256 均为 `d00666ff2d05d4ef97271b0eddd58dbd914a76c5e08a0fbad85872d5fba3fdcd`

因此本次 10ep B0-RESET 不是“在容差内接近”，而是**逐字节相同的 acc_tag 复现**。

### 5.4 IUSM 逐任务 final 差值

相对同 seed `B0-RESET`：

```text
task0  +0.80
task1  +1.40
task2  +0.90
task3  -0.10
task4  +0.80
task5  +0.20
task6  +1.10
task7  +1.30
task8  +1.60
task9  -0.20
```

8/10 个任务不低于 RESET，task3/task9 略低。

### 5.5 生命周期

`B0-IUSM`：

- events：21
- saves：10（task 0–9）
- restores：9（task 1–9）
- restore_skipped：1（task 0）
- 每次 state params：62
- 每次 state tensors：62
- 保存/恢复 checksum 一一对应且一致
- `all_state_params_positive=true`

`B0-RESET` 无 IUSM 审计，saves/restores 为 0。

状态文件保留在服务器 run 目录：

```text
.../B0-IUSM_s0_.../iusm_states/task00_backbone_optimizer.pt ... task09_backbone_optimizer.pt
```

证据目录只收录轻量元数据、acc_tag、日志和 `iusm_audit.jsonl`，不把 428 MB 的 state 文件纳入 Git。

## 6. 解释边界

- 本次 smoke 只支持“B0-native IUSM 工程链路已打通，并出现单 seed 方向性正增益”。
- `B0-IUSM` 的 `+0.78 A_last / +0.66 A_inc / -0.13 ForgetF9` 不能直接当作正式性能结论；单 seed 10ep 不满足 Gate 条件。
- `B0-RESET` 与官方 10ep s0 精确一致，说明 baseline 复现和配置身份可靠；这不等于 200ep 正式 baseline 已复现。
- 200ep 正式矩阵（5 seeds × B0-RESET/B0-IUSM）尚未获授权，不得启动。
- 研究问题保持不变：验证 IUSM 的跨任务更新状态记忆能否在官方 B0 上独立产生三指标增益；H6 仅辅助参照，不参与本次 B0 主结论。

## 7. 证据索引

```text
FSCCL75_IUSM_B0_20261209/
├── REPORT.md
├── config/
│   ├── OFFICIAL_CONFIG_AUDIT.json
│   └── OFFICIAL_CONFIG_AUDIT.md
├── code/
│   ├── CODE_AUDIT.json
│   ├── CODE_AUDIT.md
│   └── CODE_DIFF.patch
├── tests/
│   └── UNIT_TESTS.log
└── RESULTS/
    ├── PER_SEED.csv
    ├── PAIRED_DELTA.csv
    ├── SUMMARY.json
    ├── README.md
    ├── official_reference/
    │   ├── acc_tag-official-10ep-s0.txt
    │   └── args-official-10ep-s0.txt
    └── runs/
        ├── B0-RESET_s0/
        └── B0-IUSM_s0/
```

服务器根：

```text
/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
```

run 根：

```text
/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl75/iusm_b0
```

## 8. 下一步（待 Brain 授权）

1. 审核本批 integration、代码审计、配置审计、测试和两个 smoke 结果。
2. 授权后再建立正式 200ep 矩阵：5 seeds × {B0-RESET, B0-IUSM}。
3. 正式 run 必须复用同一 `OFFICIAL_CONFIG_AUDIT.json`、同一代码提交身份、同一 runner 和同一生命周期校验；不得临时调参。
