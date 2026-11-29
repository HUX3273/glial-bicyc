# 基线代码锁定清单（Baseline Code Lock）

锁定日期：2026-11-25 21:45；结构迁移复核：2026-11-25 23:35。
**此文件为不可变版本记录。任何 md5 变化必须重新登记并说明原因。**

## 0. 两条校验轨道（不要混用）

仓库根目录已按官方 BiCyC 仓库布局重建：`src/` = 官方 src，`scripts/upstream/` = 官方 4 个 .sh。
我们的机制只是 `src/approach/` 下的**两个新增文件**。

| 轨道 | 位置 | 校验命令 | 结果 |
|---|---|---|---|
| **本地（本仓库）** | `src/` | `python scripts/verify_baseline_lock.py --strict` | 6/6 PASS |
| **服务器（实际跑数）** | `/data/hxz/official_repro/` | 在服务器上 `python verify_baseline_lock.py --server --strict` | 11/11 PASS |

**两条轨道唯一的实质差异**：`datasets/data_loader.py`

| 轨道 | md5 | 内容 |
|---|---|---|
| 本地 `src/` | `f3d5806b0d85af8a58d0c6efc842d4d4` | **upstream 原样**（第 395 行仍有 `TrivialAugmentWide`） |
| 服务器 | `202461662ddb0a003b41922ebf7594f1` | **协议补丁版**：删除 TrivialAugmentWide，仅 crop+flip |

这不是漂移，是"本地保留可审计的 upstream 快照 + 服务器跑公平协议变体"，两个 md5 都已固定。
任何一侧变动都会被抓到。

## 1. 官方 BiCyC

### 1.1 本地 `src/`（upstream 快照，逐字节）

| 文件 | md5 | 状态 |
|---|---|---|
| `src/approach/bicyc.py` | `354a3180412069941b483826cae3a0dc` | **原样** |
| `src/main_incremental.py` | `002b273c3a9e917b221bf5a8ae6f2421` | **原样** |
| `src/datasets/data_loader.py` | `f3d5806b0d85af8a58d0c6efc842d4d4` | **原样**（含 TrivialAugmentWide） |
| `src/utils.py` | `452bbeea9818253888f336e4b5cfbdc2` | **原样** |

### 1.2 我们的两个新增文件（唯一新增）

| 文件 | md5 | 内容 |
|---|---|---|
| `src/approach/bicyc_lebt.py` | `de952b46dee534a6f145df25ba33d479` | 插件 `class Appr(OfficialAppr)`，6 个 hook |
| `src/approach/lebt_controller.py` | `e4f0c9d7a684ff7122a364a5b5cdbf9f` | `LEBTController`（谱路由 + R1 状态） |

### 1.3 服务器 `/data/hxz/official_repro/BiCyc/src/`

| 文件 | md5 | 状态 |
|---|---|---|
| `approach/bicyc.py` | `354a3180412069941b483826cae3a0dc` | **原样** |
| `main_incremental.py` | `002b273c3a9e917b221bf5a8ae6f2421` | **原样** |
| `datasets/data_loader.py` | `202461662ddb0a003b41922ebf7594f1` | **补丁**：删 `TrivialAugmentWide`（3 行）；备份 `data_loader.py.bak_with_trivial` |
| `approach/bicyc_lebt.py` | `de952b46dee534a6f145df25ba33d479` | 插件（部署副本） |
| `approach/lebt_controller.py` | `e4f0c9d7a684ff7122a364a5b5cdbf9f` | 控制器（部署副本） |

> **路径大小写**：服务器目录名是 `BiCyc`（末尾小写 c）。写成 `BiCyC` 会 MISS——这曾导致一次误报，已修正。

## 1.4 追加登记：谱胶质化之后的最终运行版本（2026-11-26 02:35 起）

§1.2 / §1.3 的插件 md5（`de952b46` / `e4f0c9d7`）是**第一轮（无 glial）**的版本，用于
"MECHANISM_ROUND2 的改造前后逐位等价" A/B。第二轮接入 `glial_mask.py` 后插件与控制器
均被修改，**本轮全部 17 个插件 run 用的是下表版本**（服务器与本地一致）：

| 文件 | md5（服务器 = 本地 = 包内 `code_diff/`） | 相对 §1.2 的改动 |
|---|---|---|
| `src/approach/bicyc_lebt.py` | `e6c07499a1a5d416f7604b13e69e9718` | 增加 `ctl.glial_step(z_new)` 接入点、`glial_diag` JSONL 转储、`hashlib`/`loss_ac` 显式导入 |
| `src/approach/lebt_controller.py` | `3668a1e2a0992118287aaab15a8ba916` | 增加 `glial` 初始化、`glial_step()`、`glial_diag()`；dM 审计拆分 `dM_last_*` 与累计 `stats()` |
| `src/approach/glial_mask.py`（新增） | `43465cf4bbbb34db7d122bd4a63600ee` | `EligibilityCapture` + `SpectralEnsembles` + `M_eff = M + (1−M)·λΔ` |

官方文件仍为零改动：`bicyc.py` `354a3180`、`main_incremental.py` `002b273c`
（`data_loader.py` 的 crop+flip 补丁见 §0）。

**反证**：17 个 `evidence/glial_diag/*.jsonl` 都不含后继版本才有的 `dC_nz_mean` 字段,
说明所有 run 用的都是 `43465cf4`，而不是本地那个只加了审计字段、从未参与 run 的
`3aa56fce` 后继版本。

全量 88 文件清单见 `evidence/code/server_src_md5_v2_results.txt`（聚合指纹 `373427ce`）。

## 1.5 追加登记：路由坐标系修复（2026-11-26 11:00）

| 文件 | md5 | 说明 |
|---|---|---|
| `src/approach/lebt_controller.py`（修复后） | `97e5c91c16e1e00b4e10fb8b9af3c8b7` | `glial_step`：共享分支改为把 Δ 投影回旧基重建 `P_D`；Δ≡0 时写 buffer 前返回 |
| `src/approach/lebt_controller.py`（修复前，归档） | `3668a1e2a0992118287aaab15a8ba916` | 即 §1.4 的版本，含 `P_D.copy_(P_A)` 缺陷；**它跑出了 30/200ep 的 A/C 表** |
| `src/approach/test_controller_routing.py`（新增） | `6f82ba9d0d2861221fcd968c3d291711` | 15 项控制器级不变量测试 |

- 修复后清单：`evidence/code/server_src_md5.txt`（**89** 文件，聚合 `c877b20b`）；
  修复前清单保留为 `evidence/code/server_src_md5_v2_results.txt`（88 文件，聚合 `373427ce`）。
- 两代**只差** `lebt_controller.py` 与新增测试文件，`verify_code_identity.py` 会强制校验这条断言。
- 官方 BiCyC 文件 md5 在两代中完全不变（`bicyc.py 354a3180` 等）。


说明：
- `bicyc.py:188` 无条件 `self.model = resnet18(num_features=self.S, is_224=use_224)`，main 传入的 LLL_Net 被覆盖 → **官方与 ours 使用同一骨干模块 `approach/models/resnet18.py`**。
- `bicyc.py:172` `self.lambda_bi = self.lamb if (lambda_bi is None) else float(lambda_bi)`；`self.lamb` 无其他使用点（仅 L159/L172），故 `--lambda-bi X` 唯一决定蒸馏强度。

## 2. 官方 DPCR（`DPCR/`，仅服务器侧在跑）

| 文件 | md5 | 是否打过补丁 | 补丁内容 |
|---|---|---|---|
| `models/lwf.py` | `4bb7d6b7857c85d6dc3ecfc441096967` | **是** | ①`epochs 100→200`；`milestones [45,90]→[90,180]`；②删除 `ColorJitter` + `CIFAR10Policy`（2 行）。备份 `lwf.py.bak_official200x100`、`lwf.py.bak_aug` |
| `utils/data.py` | `3ea98c7f4f7e47c83b31f87d5fde05a7` | **是** | 删除 iCIFAR100 默认 `ColorJitter`（1 行）。备份 `data.py.bak_aug` |
| `utils/inc_net.py` | `4950817f2f937806fe9057d35ddf7669` | **否**（原样） | — |
| `convs/resnet.py` | `f5172b03e3b8c553ab9072c78e57f68e` | **否**（原样） | `convnet_type="resnet18"` 走此文件；`BasicBlock` 为标准 ReLU、无 `last` 参数 |

DPCR 关键事实（已逐行核实）：
- `lwf.py:99-100` `cosine=true` → `CosineIncrementalNet` → `BaseNet.__init__` → `get_convnet(args)`
- `inc_net.py:24-25` `convnet_type="resnet18"` → `convs/resnet.py:resnet18`（**不是** `ucir_resnet.cosine_resnet18`）
- `convs/resnet.py:38-76` `BasicBlock.__init__` 无 `last` 参数，`forward` 每次 `relu` → **标准 ReLU 变体**
- `convs/resnet.py` ResNet 无 1×1 bottleneck，输出 512-d 直接进 `ALClassifier`
- `base.py:84` `eval_task()` 只用 `self.test_loader` → `CNN:{'total':..}` 是 test 指标，无 train/test 歧义

## 3. 旧实现（LEGACY，仅历史结果溯源，禁止用于新实验）

| 用途 | 服务器路径 | md5 | 说明 |
|---|---|---|---|
| **B0P3 全预算结果所用** | `spectral_glia_cam_p0p1_20261115/metric_v1_p0p1_20261122/repo/methods/m_gslam.py` | `0ec8e5ce5445c977623e61e5303536b5` | R1 前版本，产生 B0P3 30ep/200ep 结果 |
| **R1 实验所用** | `spectral_glia_cam_p0p1_20261115/r1_full/methods/m_gslam.py` | `423163d5f2dbebb57302344313ddaf6c` | R1 版（含 carry 解包修复），备份 `d7ce5497` |

本地对应源码已归档：`_ARCHIVE/code_v1_20261125/legacy_lebt_tree/m_gslam.py`。

**严禁混用**：B0P3 结论只能引用 `0ec8e5ce` 的结果；R1 结论只能引用 `423163d5` 的结果；两者都不得与插件架构结果混表。

## 4. 禁改规则

1. 上述 md5 为**冻结值**。如需任何修改，必须：新建备份 → 修改 → 登记新 md5 与本文件 → 说明对已发表数字的影响。
2. `bicyc.py` / `main_incremental.py` / `inc_net.py` / `convs/resnet.py` 为**原样**，不得以任何理由修改。
3. `data_loader.py`、`lwf.py`、`utils/data.py` 的补丁已冻结为"当前协议"；如需恢复官方增强，只能新增配置分支，不得改现有行。
4. 本地改动只能落在 `src/approach/bicyc_lebt.py` 与 `src/approach/lebt_controller.py` 两个文件里。
5. 每次启动实验前必须校验 md5（本地 `--strict` / 服务器 `--server --strict`）；不匹配则拒绝启动。

## 5. 当前实验对应关系（防混淆）

> **警告**：本表是 11-25 的版本对照，其中 `60.70/47.84`、`64.30/51.70`、`62.22/48.02`
> 均为**已作废数字**（解析错误或旧代码），只用于解释"为什么会有多个版本"。
> 现行数字见 `TABLES.md`，旧数字一律不得引用。

| 结果 | 代码版本 | 增强 | λ_bi |
|---|---|---|---|
| 官方 BiCyC cf（60.70/47.84，v1 指标） | `202461/354a31`（无 Trivial） | crop+flip | 5 |
| 官方 BiCyC cf_lbi1（已完成） | 同上 | crop+flip | **1**（62.372 / 48.810） |
| 官方 BiCyC v2（64.30/51.70） | 官方原版 data_loader（有 Trivial） | TrivialAugment | 5 |
| 官方 DPCR cf（58.57/43.82） | `4bb7d6/3ea98c`（无 AutoAug，200+200） | crop+flip | —（无蒸馏） |
| 官方 DPCR AutoAug（63.34/49.28） | 仅预算补丁 | ColorJitter+AutoAug | — |
| ours B0P3（62.22/48.02） | 旧 `0ec8e5ce`（非插件） | crop+flip | 1 |
| R1 六臂 | 旧 `423163d5`（非插件） | crop+flip | 1 |
| **插件等价验证 A/B** | 官方原样 vs 插件+`GLIA_VAR=base` | crop+flip | 1 |

## 1.6 BT-APG R1-S 协议修订：resnet18 观测项（2026-11-29）

BT-APG R1-S 使用的 `src/approach/models/resnet18.py`：

| 文件 | md5 | 状态 |
|---|---|---|
| `src/approach/models/resnet18.py` | `63743c728ce58d5ec52e69e0119c340b` | `OBSERVED_ONLY`，R1-S 明确接受 |

- 该文件不是 BT-APG 新增或修改的文件；官方 `bicyc.py:188` 固定使用它。
- B0–B4 全部使用同一文件，`scripts/verify_btapg_round1.py --preflight --track server` 会记录该 md5。
- 本条是**显式协议修订**：接受其为 R1-S 的观测项，不把它声称为原锁已认证项。若未来修改该文件，必须重新登记并说明对已发表数字的影响。
- 对应 R1-S 协议见 `research/BTAPG_R1S_PROTOCOL.md` §3.1。
