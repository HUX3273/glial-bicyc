# FSCCL-76 · H6 Generalization Audit

## 任务书 v1.1（Stage 0R 修订版）

**状态：** `APPROVED_FOR_STAGE0R_P3_SMOKE_AND_30EP_VALIDATION`  
**修订日期：** 2026-12-10（UTC+8）  
**修订依据：** Brain 对 Stage 0 三项阻断的正式裁决；本文件取代任务书 v1.0 中与 H6 身份、P3 阶段映射、P0 增强名称冲突的段落。  
**执行边界：** 本版本只授权 Stage 0R、P3 10ep smoke、P1/P2/P3 30ep validation。完成并提交 Brain 复核前，不得启动 200ep。

---

## 1. 研究问题（不变）

H6 在 CIFAR-100 上的优势，究竟是可重复的持续学习能力，还是原始 B0-Inc10 的类别顺序、任务粒度与训练协议造成的偶然优势？

本轮检验同一个 H6_eff 在四种任务协议下的表现，不寻找新的 H6 最优配置。研究顺序仍是：先确认 H6 是否具有可重复优势，再研究 FSCCL 的功能记忆机制。

---

## 2. 冻结身份

### 2.1 H6 的唯一身份：Stage 3 H6_eff

| 项 | 冻结值 |
|---|---|
| 名称 | `H6_eff`（FSCCL-74 Stage 3 H6-RESET 的配置身份） |
| 唯一代码 commit | `e7b2946509eefe699e0246096dbd840a49a40476` |
| Base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| `GLIA_LEBT_START_TASK` | `5` |
| `GLIA_APG_START_TASK` | `6` |
| `GLIA_LEBT_LAMBDA_TASK_SCALES` | `1.0` × 10 |
| `GLIA_APG_BLEND` | `0.10` |
| `GLIA_APG_OLD_PROJ` | `0.5` |
| IUSM | OFF |

完整 27 项 effective config 以 FSCCL-74 Stage 3 原始正式 run 的 `effective_config.env.json` 为唯一权威来源，见 `protocol/CONFIG_IDENTITY_V1.1.json` 与 `protocol/H6_EFF_PROFILE.json`。

**明确撤销：** 任务书 v1.0 中的 `APG_START=5`、`LAMBDA_SCALES=0.339×5,1.0339×5`、`APG_BLEND=0.25`、`APG_OLD_PROJ=0.75` 属于历史 H6-legacy（commit `545b3d1`），不得用于本轮，不得与本轮 H6_eff 混名。

### 2.2 H6 配置的权威性与再审计

1. 只信 `effective_config.env.json`，不信历史任务书里的环境变量文本。
2. 对 Stage 3 三个 H6-RESET seed 的完整 effective config 做逐字段比较；三者必须完全一致。
3. 重新计算 canonical SHA256（JSON sort_keys、separators `,`/`:`）；必须等于 `2d93f81d...`。
4. 检查 `H6-RESET` 的 `GLIA_FSCCL61_PURE_BASE=1` 路径，确认实际调用的是 `apply_policy61()`，而不是 `apply_policy()`；确认冻结字段未被覆盖。
5. 不得手工修改 `effective_config.env.json` 后再宣称仍是原 H6_eff；任何字段变化都必须产生新的 profile 名称与新 hash。

### 2.3 P0 数据增强：`official_loader_v1`

| 项 | 冻结值 |
|---|---|
| 名称 | `official_loader_v1` |
| Train transform | `RandomCrop(32, padding=4)` + `RandomHorizontalFlip()` + `TrivialAugmentWide(BILINEAR)` + `ToTensor()` + `Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))` |
| Test transform | `ToTensor()` + 同一 Normalize |
| `data_loader.py` blob | `9e189e571028d0711ded9e7fc6a48e5f109273b1` |
| 官方 B0 与 H6 | 共用同一 loader |

不改成纯 crop+flip，不重跑已经通过身份验证的历史结果。纯 crop+flip 若要做，是另一个协议，不属于 FSCCL-76。

---

## 3. P3 的 `H6-EFF-PHASE20`

### 3.1 阶段比例迁移

H6_eff 的两个阶段边界不同：LEBT 从 task index 5 开始，APG 从 task index 6 开始。P3 是 20 个 5 类任务，因此按原始 task index 比例迁移，不能把两个边界都粗略映射到 task 10。

| 参数 | T=10 H6_eff | T=20 H6-EFF-PHASE20 |
|---|---|---|
| `GLIA_LEBT_START_TASK` | `5` | `10` |
| `GLIA_APG_START_TASK` | `6` | `12` |
| `GLIA_LEBT_LAMBDA_TASK_SCALES` | `1.0 × 10` | `1.0 × 20` |
| `GLIA_APG_BLEND` | `0.10` | `0.10` |
| `GLIA_APG_OLD_PROJ` | `0.5` | `0.5` |
| IUSM | OFF | OFF |

其余 22 项 H6_eff 配置逐字段保持不变。P3 的完整 phase20 effective config 与 hash 见 `protocol/H6_PHASE20_PROFILE.json`；base config hash 为 `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4`。

### 3.2 实现边界

- 正式名只能是 `H6-EFF-PHASE20`，不能叫原始 H6，不能继续使用 0.339/1.0339。
- 只新增配置包装器 `src/approach/bicyc_h6_phase20.py`，在实例化前把 `FROZEN_H6_EFF` 替换为 phase20 profile；不修改 `bicyc_lebt_apg.py`、`bicyc_lebt.py`、`bicyc_apg.py` 的任何数学逻辑。
- 这不是调参；是原 task index 比例迁移。P3 结果不得反向修改阶段边界或 scale。
- `GLIA_APG_TASK_PROJ` 必须未设置或为 `0`。启动前硬断言；policy 应用后复查；运行期记录实际分支是否触发。非零、意外触发或无法确认，立即 STOP。

---

## 4. 协议矩阵与正式 seeds

| 协议 | 数据/任务 | 类别顺序 | 方法 | 正式 seeds |
|---|---|---|---|---|
| P0 Canonical T10 | CIFAR-100，10×10 类 | canonical，固定 | Official B0 / `H6_eff` | 0–4 |
| P1 Permutation A T10 | CIFAR-100，10×10 类 | `RandomState(20261210)`，固定 JSON | Official B0 / `H6_eff` | 0–4 |
| P2 Permutation B T10 | CIFAR-100，10×10 类 | `RandomState(20261211)`，固定 JSON | Official B0 / `H6_eff` | 0–4 |
| P3 Canonical T20 | CIFAR-100，20×5 类 | canonical，固定 | Official B0 / `H6-EFF-PHASE20` | 0–4 |

### 4.1 P0

- Official B0 seeds 0–4 复用已通过身份验证的官方结果。
- H6 seeds 0–2 复用 FSCCL-74 Stage 3 H6-RESET；只补跑 H6 seed 3、4。
- 复用必须通过原始身份验证，不得仅凭 summary 数字一致就复用。

### 4.2 P1/P2

- 每个排列在 B0 与 H6 之间完全配对；同一 seed 使用同一 `class_order`。
- 不允许两个方法各自随机生成类别顺序。
- P1/P2 的排列必须使用 Stage 0 已生成并审计通过的两个 JSON，不得重新生成。
- 每个排列 5 seeds；30ep 阶段先做 3 seeds（0/1/2）验证。

### 4.3 P3

- B0 与 H6-EFF-PHASE20 使用相同的 20-task 划分，每任务 5 类。
- 两者都按完整任务预算运行；30ep validation 用 3 seeds，200ep formal 用 5 seeds。
- 先做 10ep smoke：B0 seed0 + H6 seed0，检查 20-task 生命周期、类别索引、task_proj 禁用状态与 F19/F20 指标。

---

## 5. 数据与类别顺序

- CIFAR-100 train MD5：`16019d7e3df5f24257cddd939b257f8d`
- CIFAR-100 test MD5：`f0ef6b0ae62326f3e7ffdfab6717acfc`
- P0/P3 canonical flat order SHA256：`997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e`
- P1 A flat order SHA256：`f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4`
- P2 B flat order SHA256：`3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297`
- 所有协议均为 CIFAR-100 全 100 类、无重叠、无遗漏。
- 同一协议内 B0/H6 共享同一 `class_order`，不按 seed 重新生成。

---

## 6. 指标定义

- `A_last = mean(acc_tag[-1])`
- `A_inc = mean(diag(acc_tag))`
- `f_i = max_{k<=i} a[k,i] - a[last,i]`
- T=10：`F10 = mean(f_0..f_9)`，`F9 = mean(f_0..f_8)`
- T=20：`F20 = mean(f_0..f_19)`，`F19 = mean(f_0..f_18)`
- 同时报告每个 task 的 final accuracy、历史最佳、forgetting 与原始 `acc_tag` SHA256。
- 不得把 F9 与论文 `F_last` 直接比较；T=10 同时报 F9/F10，T=20 同时报 F19/F20。

---

## 7. 四项强制审计

### 7.1 Runtime effective config 五阶段审计

每个正式 run 必须保存并对齐：

1. 传入环境变量（runner 明确设置的 `GLIA_*` 与训练参数）；
2. policy 应用前配置；
3. policy 应用后配置；
4. 实际训练中读取的配置（从 Appr 实例字段与运行时 env 快照）；
5. 最终 config hash。

五者不一致时，不允许启动正式训练。H6 run 的 `base_config_hash` 必须等于预期 profile hash；`run_config_hash` 单独记录。

### 7.2 T=20 类别索引审计

不能因为 `GLIA_APG_TASK_PROJ=0` 就推断其他 10-task 假设不会触发。每个 P3 run 必须检查并记录：

- `class_ca_states` 的形状与设备；
- prototype storage：`means`/`covs` 的类维度随任务增长为 5×（t+1），特征维为 64；
- old/new class indices：`model.task_offset[t]`、`appr.task_offset[t]`、`classes_in_tasks[t]`；
- adapter 输入维度：`S=64`；
- task boundary：`taskcla` 长度、每任务 `ncla=5`、累计 offset `0,5,...,95`；
- 每任务类别数量与 `class_order` 切片完全一致。

任一断言失败，立即 STOP，不进入聚合。

### 7.3 复用历史结果审计

P0 复用必须验证：

- 官方代码 blob（`bicyc.py` 等）；
- 数据 MD5；
- loader blob 与 augmentation；
- class order；
- 训练预算（200ep/task、batch 256）；
- H6 effective config 与 base hash；
- 原始 `acc_tag` SHA256；
- 原始 run commit / summary SHA256。

不允许仅凭 summary 数字一致就复用。

### 7.4 GPU 调度审计

- 当前可用 GPU：1/3/4/5/6/7；GPU0 禁止 >1h 训练；GPU2 被外部进程占用。
- 不允许一次性提交 10 个并行 run；最多 6 个并行，一卡一 run。
- 每个 seed 的随机性独立；不改 batch size、不改 epoch、不因显存不足降配置。
- 不允许跳过失败 run 后直接聚合；失败即停，保留失败证据。

---

## 8. Runner 要求

`FSCCL76/run_protocol.py` 必须支持：

- `--protocol P0|P1|P2|P3`
- `--method B0|H6`
- `--seed`、`--gpu`、`--nepochs`、`--run-root`、`--tag`
- 任意 `class_order`（从固定协议 JSON 读取，不由 seed 生成）
- `num_tasks=10/20`、`nc_first_task=10/5`
- B0 官方参数与 H6_eff 官方参数
- H6-EFF-PHASE20 profile
- 通用 `acc_tag` 维度指标（T=10/T=20）
- 五阶段 config 审计、task_proj 三重断言、T20 类别索引审计、复用身份审计钩子

Runner 必须拒绝：

- dirty source tree；
- 非冻结 H6 hash；
- `GLIA_APG_TASK_PROJ` 非零或无法确认；
- 类别顺序与协议 JSON 不一致；
- `acc_tag` 维度不等于 `num_tasks`；
- 任务类别数不等于 `classes_per_task`。

---

## 9. 阶段与停止条件

### Stage 0R：修订审计

产出 v1.1 任务书、更新后的预注册、H6/phase20 配置身份、三 seed 配置比较与 SHA256。Stage 0R 通过后才能进入 smoke。

### Stage 1：P3 10ep smoke

只跑 P3 B0 seed0 与 H6-EFF-PHASE20 seed0。检查：

- 20 个任务完整跑完；
- 每任务 5 类，offset 正确；
- `GLIA_APG_TASK_PROJ` 未触发；
- `class_ca_states`、prototype、adapter 维度审计通过；
- `acc_tag` 为 20×20，F19/F20 可计算。

任一失败，STOP。

### Stage 2：P1/P2/P3 30ep validation

3 protocols × 3 seeds × 2 methods = 18 runs。每个 run 必须通过身份与类别索引审计。任一配置错误或 task indexing 错误，STOP；失败 run 不得跳过聚合。

### Brain 复核

提交完整报告，Brain 检查配置身份、指标计算、协议和生命周期。未经复核不得进入 Stage 3。

### Stage 3：200ep Formal Matrix（本轮不授权启动）

只有复核通过后，才允许 P1/P2/P3 的 30 个 formal runs 与 P0 两个补充 run。

---

## 10. 禁令

- 不修改 H6 核心数学机制。
- 不修改官方 BiCyc。
- 不调参。
- 不覆盖 FSCCL-74/75 历史证据。
- 不重新生成已经审计通过的 P1/P2 类别排列。
- 所有复用结果必须通过原始身份验证。
- 所有正式配置必须有可复核的 effective config hash。
- 不以“尽快启动”为由牺牲配置身份严谨性。

---

## 11. 当前授权

**允许：** Stage 0R；P3 10ep smoke（B0 seed0 + H6 seed0）；P1/P2/P3 30ep validation（各 3 seeds × 2 methods）。

**禁止：** 200ep 正式矩阵；任何 H6 数学改动；任何 P1/P2 类别顺序重生成；任何未通过身份审计的复用。

---

## 12. 裁决记录

- H6 身份：批准 A，冻结 FSCCL-74 Stage 3 H6_eff，commit `e7b2946`，base hash `2d93f81d...`。
- P3：批准 B1，不修改 H6 数学；`GLIA_APG_TASK_PROJ` 必须未设置或 0；启动前、policy 后、运行期三重检查。
- P3 映射：`H6-EFF-PHASE20`，`LEBT_START=10`、`APG_START=12`、`scales=1.0×20`、`APG_BLEND=0.10`、`APG_OLD_PROJ=0.5`。
- P0：`official_loader_v1`，RandomCrop + RandomHorizontalFlip + TrivialAugmentWide + Normalize；B0/H6 共用；不重跑已验证历史结果。
- 执行授权：Stage 0R、P3 10ep smoke、P1/P2/P3 30ep validation；完成后交 Brain 复核，未复核不得 200ep。
