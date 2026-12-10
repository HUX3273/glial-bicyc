# FSCCL-76 · H6 Generalization Audit

## Stage 0 静态审计报告

**日期：** 2026-12-10（UTC+8）  
**Executor：** FSCCL-76 Stage 0  
**结论：** `BLOCKED_BEFORE_TRAINING` — 未启动任何 smoke、30ep 或 200ep。  
**原因：** 发现 3 项必须在训练前由 Brain 裁决的身份/协议问题；另有 1 项 runner 缺失属于已知工程工作，不构成研究方向变化。

---

## 1. 总结

| 项目 | 结果 |
|---|---|
| FSCCL-76 worktree | `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl76_h6_audit` |
| Branch | `fsccl76-h6-generalization-audit` |
| HEAD / tree | `e7b2946509eefe699e0246096dbd840a49a40476` / `485c50d6e9c25be7906631c6c16b06561d120ff9` |
| Working tree | clean |
| 官方 `bicyc.py` blob / SHA256 | `b6b82e4308066d209fd40670d145b8052a4cec49` / `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2` |
| 数据 train/test MD5 | `16019d7e3df5f24257cddd939b257f8d` / `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| GPU 状态 | GPU 1/3/4/5/6/7 空闲；GPU 2 被外部进程占用 9206 MiB；GPU 0 空闲但按项目规则不可用于 >1h 训练 |
| 已启动训练 | 无 |
| Stage 0 交付物 | 本报告、`PROTOCOL_MANIFEST.json`、`CLASS_ORDER_MANIFEST.json`、`CONFIG_IDENTITY.json`、`SOURCE_MANIFEST.sha256`、类别顺序 JSON |

**Stage 0 不能标记 PASS。** 当前阻断项不是性能问题，而是“H6 到底指哪一套配置”和“T=20 是否存在隐藏 10 类假设”。在这两项澄清前启动训练，会使 P0 复用身份和 P3 协议归因同时失效。

---

## 2. 阻断项 A：H6 配置身份冲突

### 2.1 任务书声明的 H6 环境

任务书第 2 节要求：

```text
GLIA_LEBT_START_TASK=5
GLIA_APG_START_TASK=5
GLIA_LEBT_LAMBDA_TASK_SCALES=0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339
```

### 2.2 FSCCL-74 Stage 3 实际 H6-RESET 环境

`H6-RESET_s0_e7b2946509ee_c97379ecb865_fsccl74_200ep` 的 `effective_config.env.json` 实际值：

```text
GLIA_LEBT_START_TASK=5
GLIA_APG_START_TASK=6
GLIA_LEBT_LAMBDA_TASK_SCALES=1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0
GLIA_APG_BLEND=0.10
GLIA_APG_OLD_PROJ=0.5
GLIA_APG_OLD_MIX=0.75
GLIA_LAMBDA_BI=2.95
```

对应身份：

| 项 | 值 |
|---|---|
| 代码 commit | `e7b2946509eefe699e0246096dbd840a49a40476` |
| Base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| H6-RESET run config hash | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` |
| Stage 3 H6-RESET 3-seed 指标 | A_last `53.317`、A_inc `67.593`、F9 `15.863` |

### 2.3 这两套不是同一身份

`src/approach/ar_policy_overrides.json` 是 `e7b2946` 内的代码文件，实际内容为：

```json
{"lebt_lambda_task_scales": "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0", "apg_start_task": 6, "apg_blend": 0.10, "apg_old_proj": 0.5}
```

`src/approach/glia61/config.py` 的 `FROZEN_H6_EFF` 也冻结为同一组值。`bicyc_lebt_apg.Appr.__init__` 会调用 `apply_policy61()` 或 `apply_policy()`，把上述值写入进程环境。因此：

- 即使启动前 `export GLIA_LEBT_LAMBDA_TASK_SCALES=0.339,...`，进入 Appr 后也会被覆盖为 `1.0,...`；
- 任务书声明的旧 H6 值在 `e7b2946` 中**不能通过环境变量生效**；
- 若要跑旧 H6 值，必须改 `FROZEN_H6_EFF` / `ar_policy_overrides.json`，或新增显式 H6-legacy profile。这不是“只改环境变量”。

### 2.4 旧 H6 是另一条历史身份

历史 H6 200ep 的 `_meta` 显示：

```text
代码 commit = 545b3d128c841e581299439bea207e5a06b96f91
GLIA_LEBT_START_TASK = 5
GLIA_LEBT_LAMBDA_TASK_SCALES = 0.339×5, 1.0339×5
GLIA_APG_START_TASK = 5
GLIA_APG_BLEND = 0.25
GLIA_APG_OLD_PROJ = 0.75
```

历史 H6 200ep 观测值：A_last `53.3067`、A_inc `67.9867`、F9 `16.311`。  
Stage 3 H6_eff 观测值：A_last `53.317`、A_inc `67.593`、F9 `15.863`。

两者接近，但不是同一个实现/配置。任务书把“Stage 3 的 H6-RESET 正式配置”和“旧 H6 的 0.339/1.0339 环境”混在了一起。

### 2.5 如果强行按任务书环境跑会怎样

按 `FROZEN_H6_EFF` 只替换 `LEBT_LAMBDA_TASK_SCALES` 与 `APG_START_TASK` 计算出的候选 base hash 是：

```text
e650bd5bba226e10d9d94bbef2f2b3e058bb91881e18cfae5820975e3cba5e73
```

它与任务书同时声明的 `2d93f81d...` 不一致。也就是说，任务书的“配置值”和“base config hash”本身不能同时成立。

### 2.6 Brain 需要裁决

请三选一：

**A（Executor 建议）— 冻结 Stage 3 H6_eff。**  
使用 `e7b2946` + `FROZEN_H6_EFF`：`scales=1.0×10`、`APG_START_TASK=6`、`blend=0.10`、`old_proj=0.5`。  
这样 P0 的 H6 seeds 0–2 可以合法复用 Stage 3 的 `53.317 / 67.593 / 15.863`，base hash 保持 `2d93f...`；本轮的 H6 就是 Brain 引用的那个 H6。

**B — 冻结 H6-legacy。**  
使用旧 H6：`scales=0.339×5,1.0339×5`、`APG_START_TASK=5`、`blend=0.25`、`old_proj=0.75`。  
这需要改 H6 配置入口，且 P0 的 H6 seeds 0–2 不能复用 Stage 3；必须重新定义 `H6-legacy` 基线并重跑五个 seed。历史 H6 的 3-seed 结果只能作外部参照，不能混入同一 `H6-RESET` 名称。

**C — 在 e7b2946 上只改 scales/APG 的新混合体。**  
这会同时偏离 Stage 3 H6_eff 和旧 H6，Executor 不建议；除非 Brain 明确把它定义为第三个身份。

在 Brain 回复 A/B/C 前，不生成正式 H6 配置，不跑 P0 seeds 3/4，不跑任何 smoke。


---

## 3. 阻断项 B：P3 T=20 的隐藏 10 类假设

`src/approach/bicyc_lebt_apg.py` 的任务风险投影路径存在固定“每任务 10 类”的写法：

```text
line 169: n_tasks = n_old // 10
line 170: old = means[: n_tasks * 10]
line 171: n_tasks = old.shape[0] // 10
line 199: risk = sim.max(0).values.reshape(n_tasks, 10).max(1).values
line 205: Mu = old[u * 10:(u + 1) * 10]
```

P3 是 20 tasks × 5 classes；如果该路径被启用，`reshape(n_tasks, 10)` 和 `old[u*10:(u+1)*10]` 都会按错误的类数切分。

当前 H6_eff 没有设置 `GLIA_APG_TASK_PROJ`，其默认值为 0，所以这条路径**在默认 H6 下不执行**。但任务书第 3 节明确要求：

> 如果发现其他硬编码的 10-task 假设，立即停止，不允许临时修补后直接启动正式训练。

因此 P3 目前只能标记为 `BLOCKED_BEFORE_SMOKE`，不能以“默认关闭”为由直接放行。需要 Brain 裁决：

**B1（Executor 建议）— 允许 P3 在 `GLIA_APG_TASK_PROJ=0` 的冻结路径上运行，但要求 runner 做硬断言。**  
不修改 H6 代码；FSCCL76 runner 在实例化前断言 `GLIA_APG_TASK_PROJ` 未设置或为 0，并在运行记录中保存该断言。这样 P3 只走已验证的 H6 路径，隐藏代码路径不会被触发。

**B2 — 授权修改 `bicyc_lebt_apg.py`，把 task-risk 的 10 类硬编码改为按实际 `taskcla` 分组。**  
这会让 H6 代码与 Stage 3 冻结版本产生 diff；按任务书“H6 机制冻结”原则，需要 Brain 明确授权，并且该修改只能用于 P3，不能回写 P0/P1/P2。

**B3 — 放弃 P3。**  
只做 P0/P1/P2，把 T=20 留到后续版本。这个选择最保守，但会失去任务粒度泛化问题的答案。

在裁决前，P3 的 10ep smoke 不启动。

---

## 4. 非阻断但必须记录：P0 的增强协议名称不准确

`src/datasets/data_loader.py` 的 CIFAR 分支实际为：

```text
RandomCrop(32, padding=4)
RandomHorizontalFlip()
TrivialAugmentWide(interpolation=BILINEAR)
ToTensor()
Normalize((0.5071, 0.4867, 0.4408), (0.2675, 0.2565, 0.2761))
```

不是纯 `crop+flip`。官方 B0 的 `_metadata/seed0.json` 记录的 `src/datasets/data_loader.py` blob 是 `9e189e571028d0711ded9e7fc6a48e5f109273b1`；当前 `e7b2946` 的同一文件 blob 也是 `9e189e...`。因此：

- 官方 B0 五 seed 与 Stage 3 H6 使用**完全相同**的数据加载器/增强；
- P0 复用官方 B0 与 H6 seeds 0–2 在“同一实际 loader”意义上是合法的；
- 但任务书把 P0 称为 `crop+flip` 不准确。纯 crop+flip 是另一个协议，应放到 FSCCL-77，不应改变 P0 的历史复用身份。

建议在 `PREREGISTRATION.md` 中将 P0 的协议名改为：

```text
official_loader_v1: RandomCrop(32,padding=4)+RandomHorizontalFlip+TrivialAugmentWide
```

并在所有结果表标注 `aug=official_loader_v1`。如果 Brain 坚持 P0 必须是纯 crop+flip，则官方 B0 和 H6 seeds 0–2 都不能复用，P0 需要全部重跑；这会改变本轮预算和基线身份。

---

## 5. 已通过的审计项

### 5.1 代码身份

| 文件 | 当前 blob | 官方 B0 记录 | 结果 |
|---|---|---|---|
| `src/approach/bicyc.py` | `b6b82e4308066d209fd40670d145b8052a4cec49` | 同 | PASS |
| `src/main_incremental.py` | `7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2` | 同 | PASS |
| `src/datasets/data_loader.py` | `9e189e571028d0711ded9e7fc6a48e5f109273b1` | 同 | PASS |
| `src/datasets/dataset_config.py` | `93982ecf518d202f07b480012c4626b53b213ba7` | 同 | PASS |
| `src/approach/models/resnet18.py` | `0be05d150fca538f79a13246f970e67c6971af6c` | 同 | PASS |
| `src/utils.py` | `a1ce737a39d7417bf76be05928c1fb529f38ddad` | 同 | PASS |
| `src/approach/__init__.py` | `bfc334c7f2c34407c4a70b208ac0f483a1786619` | 同 | PASS |

官方 `bicyc.py` SHA256：`55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2`，与任务书一致。

### 5.2 数据与类别顺序

- CIFAR-100 train/test MD5 与任务书一致。
- P1 `RandomState(20261210).permutation(100)`：SHA256 `f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4`。
- P2 `RandomState(20261211).permutation(100)`：SHA256 `3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297`。
- 两个排列均为 0–99 的完整置换；T=10 每个任务 10 类；P3 canonical T=20 每个任务 5 类，无重叠、无遗漏。
- 同一协议内 B0/H6 共享同一 `class_order`，不按 seed 重新生成。

### 5.3 指标口径

`A_last = mean(acc_tag[-1])`；`A_inc = mean(diag(acc_tag))`。Stage 3 聚合器与官方 baseline 均按此校验，本文档沿用。

Forget 定义：

```text
f_i = max_{k<=i} a[k,i] - a[last,i]
F10 = mean(f_0..f_9)          # T=10 全任务，论文 F_last 可比
F9  = mean(f_0..f_8)          # T=10 旧任务，项目历史对照
F20 = mean(f_0..f_19)         # T=20 全任务
F19 = mean(f_0..f_18)         # T=20 旧任务
```

不得把 F9 与论文 F_last 直接比较；T=10 同时报告 F9/F10，T=20 同时报告 F19/F20。

### 5.4 GPU

当前 8 卡状态：

```text
GPU0 0 MiB used / 11019 MiB free  (但规则禁止 >1h 训练)
GPU1 0 / 11019 free
GPU2 9206 / 1813 free  (外部进程占用，避免)
GPU3 0 / 11019 free
GPU4 0 / 11019 free
GPU5 0 / 11019 free
GPU6 0 / 11019 free
GPU7 0 / 11019 free
```

正式矩阵需要重新做逐 run 的 GPU 分配记录；10 个并行 run 目前只有 6 张可用卡，需分批调度，不能假设 8 卡全可用。

### 5.5 Runner 现状

`fsccl74/run_iusm.py` 不适合 FSCCL-76：

- 硬编码 `--num-tasks 10`、`--nc-first-task 10`；
- `collect_matrix()` 断言 `a.shape[1] == 10`；
- 硬编码 `T05_AR_FSCCL74_*` run name；
- 没有 class-order 参数；
- 只支持 H6-RESET / H6-IUSM，不支持 B0 / P3 T=20。

因此需要新增 `fsccl76` 专用 runner 和聚合器。这是允许的工程扩展，不改变 H6 数学定义；但在 A/B 配置裁决前不实现正式版本。


---

## 6. 当前交付物

已生成：

```text
FSCCL76_H6_GENERALIZATION_AUDIT_20261210/
├── FSCCL76_STAGE0_AUDIT.md
├── PREREGISTRATION.md
├── README.md
├── build_stage0.py
├── SOURCE_MANIFEST.sha256
└── protocol/
    ├── CLASS_ORDER_MANIFEST.json
    ├── CONFIG_IDENTITY.json
    ├── PROTOCOL_MANIFEST.json
    ├── P0_CANONICAL_T10.json
    ├── P1_PERMUTATION_A_T10.json
    ├── P2_PERMUTATION_B_T10.json
    └── P3_CANONICAL_T20.json
```

尚未生成/启动：

- `FSCCL76` runner 源码；
- P0 H6 seeds 3/4；
- P3 10ep smoke；
- P1/P2/P3 30ep validation；
- 任何 200ep 正式 run；
- 正式 run root。

---

## 7. 请求 Brain 裁决

请回复以下三项：

1. **H6 身份：A（Stage 3 H6_eff，建议）/ B（H6-legacy）/ C（新混合体）。**
2. **P3 处理：B1（task_proj=0 硬断言后继续，建议）/ B2（授权改 task-risk 分组）/ B3（放弃 P3）。**
3. **P0 协议名：确认使用实际的 `official_loader_v1`（crop/flip+TAW，建议），还是要求纯 crop+flip（则 P0 全部重跑）。**

收到裁决后，Executor 才会：

- 生成正式 H6 / H6-PHASE20 配置与 config hash；
- 实现 FSCCL76 runner、CPU 协议测试、T=20 静态检查；
- 跑 P3 10ep smoke；
- 按任务书进入 30ep validation；
- 身份与协议 Gate 全部通过后才安排 200ep。

在裁决前，FSCCL-76 保持 `BLOCKED_BEFORE_TRAINING`，不启动任何训练，不修改 H6 数学定义，不覆盖 FSCCL-74/75 历史证据。

