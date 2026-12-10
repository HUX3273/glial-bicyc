# FSCCL-76 · Stage 0R 修订审计

**日期：** 2026-12-10（UTC+8）  
**状态：** `PASS_FOR_STAGE1_SMOKE`  
**依据：** Brain 正式裁决（H6 A、P3 B1、P0 loader 确认、P3 phase20 比例迁移）。  
**结论：** 任务书已更新为 v1.1；三项阻断已解除；允许进入 P3 10ep smoke，尚未启动任何训练。

---

## 1. 本轮修正

| 项目 | v1.0 错误 | v1.1 冻结值 |
|---|---|---|
| H6 身份 | 混入 H6-legacy 的 `APG_START=5`、`0.339/1.0339`、`blend=0.25`、`old_proj=0.75` | Stage 3 H6_eff：`LEBT_START=5`、`APG_START=6`、`scales=1.0×10`、`blend=0.10`、`old_proj=0.5` |
| P3 映射 | `APG_START=10`、`scales=0.339/1.0339` | `H6-EFF-PHASE20`：`LEBT_START=10`、`APG_START=12`、`scales=1.0×20`、`blend=0.10`、`old_proj=0.5` |
| P0 增强 | 纯 crop+flip | `official_loader_v1`：RandomCrop + RandomHorizontalFlip + TrivialAugmentWide + Normalize |

完整规格见 `FSCCL76_TASK_BOOK_V1.1.md` 与 `PREREGISTRATION.md`。

---

## 2. H6 身份再审计

### 2.1 三个 Stage 3 H6-RESET seed 的完整配置逐字段比较

来源：FSCCL-74 Stage 3 `CONFIG_AUDIT/H6-RESET_s{0,1,2}_.../effective_config.env.json`。逐字段比较结果：**27/27 完全一致**。

| seed | 字段数 | effective_config.env.json SHA256 | canonical config hash | run config hash |
|---|---:|---|---|---|
| 0 | 27 | `456cadc5224d94eb7f2bb5d632caa90f16737183efb22846d94a72153c22f6ed` | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` |
| 1 | 27 | 同上 | 同上 | 同上 |
| 2 | 27 | 同上 | 同上 | 同上 |

canonical hash 复算方式：`json.dumps(cfg, sort_keys=True, separators=(",", ":"))` → SHA256。结果与 Brain 指定的 `2d93f81d...` 一致。

### 2.2 关键冻结字段

```text
GLIA_LEBT_START_TASK=5
GLIA_APG_START_TASK=6
GLIA_LEBT_LAMBDA_TASK_SCALES=1.0×10
GLIA_APG_BLEND=0.10
GLIA_APG_OLD_PROJ=0.5
GLIA_APG_OLD_MIX=0.75
GLIA_LAMBDA_BI=2.95
GLIA_VAR=lebt
GLIA_GLIAL=off
```

### 2.3 `apply_policy()` 未被使用

`src/approach/bicyc_lebt_apg.py` 的构造分支：

```text
GLIA_FSCCL61_ARM 非空        -> apply_policy61()
GLIA_FSCCL61_PURE_BASE=1     -> apply_policy61()
否则                          -> apply_policy()
```

三个 H6-RESET run 的 `env.json` 均记录：

```text
GLIA_FSCCL61_PURE_BASE=1
GLIA_FSCCL61_CONFIG_HASH=2d93f81d...
```

因此实际调用 `apply_policy61()`。最终 `env.json` 中 H6 字段是 Stage 3 冻结值，不是 H6-legacy 的 `0.339/1.0339`、`APG_START=5`、`blend=0.25`、`old_proj=0.75`。**冻结字段未被覆盖。**

### 2.4 复用身份

Stage 3 H6-RESET 三 seed 的指标（原 summary，不由本轮重跑）：

| 指标 | 均值 |
|---|---:|
| A_last | 53.317 |
| A_inc | 67.593 |
| F9 | 15.863 |

P0 复用 seeds 0–2 时必须重新验证原始 `acc_tag` SHA256、summary SHA、run commit、loader blob 与 class order；本 Stage 0R 只确认配置身份，不把 summary 数字当作唯一复用证据。

---

## 3. P3 `H6-EFF-PHASE20`

由 H6_eff 27 项逐字段复制，只改三项：

```text
GLIA_LEBT_START_TASK: 5 -> 10
GLIA_APG_START_TASK: 6 -> 12
GLIA_LEBT_LAMBDA_TASK_SCALES: 1.0×10 -> 1.0×20
```

其余 24 项不变。canonical hash：

```text
a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4
```

完整 profile 见 `protocol/H6_PHASE20_PROFILE.json`。明确不使用 H6-legacy 的 `0.339/1.0339`。

---

## 4. P0 `official_loader_v1`

`src/datasets/data_loader.py` blob `9e189e571028d0711ded9e7fc6a48e5f109273b1` 的 CIFAR 分支实际为：

```text
RandomCrop(32, padding=4)
RandomHorizontalFlip()
TrivialAugmentWide(BILINEAR)
ToTensor()
Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))
```

官方 B0 与 H6 共用该 blob；不改成纯 crop+flip，不重跑已验证历史结果。P0 正式名 `official_loader_v1`。

---

## 5. P3 的 10 类路径

`src/approach/bicyc_lebt_apg.py` 的 task-risk projection 路径：

```text
n_tasks = n_old // 10
old = means[:n_tasks * 10]
reshape(n_tasks, 10)
Mu = old[u * 10:(u + 1) * 10]
```

仅在 `GLIA_APG_TASK_PROJ > 0` 时执行。Brain 批准 B1：不改 H6 数学；强制 `GLIA_APG_TASK_PROJ` 未设置或 0。

Runner 的五阶段 config 审计之外，另做：

- 启动前硬断言；
- policy 应用后复查；
- 运行期记录 `pre_train_process`、`_build_task_conditioned_basis`、`_current_operator` 是否触发；
- 任一触发/非零/无法确认 → STOP。

T=20 还必须检查 `class_ca_states`（100 类维度）、prototype storage（每任务 5 行）、old/new class offsets（0,5,...,95）、adapter 输入维度（64）、每任务类别数（5）。不能因 `task_proj=0` 推断其他 10-task 假设不会触发。

---

## 6. Stage 0R 交付物

- `FSCCL76_TASK_BOOK_V1.1.md`
- `PREREGISTRATION.md`（v1.1）
- `protocol/CONFIG_IDENTITY_V1.1.json`
- `protocol/H6_EFF_PROFILE.json`
- `protocol/H6_PHASE20_PROFILE.json`
- `protocol/H6_CONFIG_SEED_AUDIT.json`
- `build_stage0r.py`
- `FSCCL76/audit.py`
- `FSCCL76/run_protocol.py`
- `FSCCL76/test_audit.py`
- `src/approach/bicyc_h6_phase20.py`

---

## 7. 下一步

Stage 1：P3 10ep smoke，B0 seed0 + H6-EFF-PHASE20 seed0。只检查 20-task 生命周期、类别索引、projection 禁用、F19/F20；不进入 30ep，直到 smoke 通过。

Stage 2：P1/P2/P3 30ep validation（18 runs）。完成后交 Brain 复核；未复核不得启动 200ep。
