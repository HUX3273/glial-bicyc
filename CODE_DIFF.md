# CODE_DIFF — 本轮代码改动（2026-11-26）

## 0. 原则

官方 BiCyC 源码（`src/` 中 81 个 upstream `.py`）**零改动**，由
`python scripts/verify_baseline_lock.py --strict` 在每次启动前校验（本地 6/6）。

本轮所有改动都在**我们自己新增的文件**里，以及插件文件的可选分支上。

## 1. 新增文件

| 文件 | 行数 | 作用 |
|---|---:|---|
| `src/approach/glial_mask.py` | ~330 | **A**（`EligibilityCapture`）+ **C**（`SpectralEnsembles`）+ `GlialMask` 聚合与审计 |
| `src/approach/ewc_compat.py` | ~40 | EWC 参数兼容层（按官方签名过滤 kwargs） |
| `src/approach/lwf_compat.py` | ~40 | LwF 同上 |
| `scripts/run_baseline.py` | ~30 | 以 `--approach {ewc,lwf}_compat` 跑官方 main |
| `scripts/collect_v2.py` | ~140 | v2 表格批量汇总 + 双源交叉校验 |
| `scripts/check_free_names.py` | ~50 | **静态检查未定义的自由变量**（防止再出现漏 import） |
| `scripts/watch_experiments.py` | ~90 | 单次状态探针（进度 / 错误 / ΔM 审计） |

## 2. 修改文件（均为我们自己的插件）

### 2.1 `src/approach/bicyc_lebt.py`

| 改动 | 位置 | 说明 |
|---|---|---|
| `import hashlib` | 头部 | **修 bug**：`_adapt_routed` 的 SHADOW 分支用到但未导入 |
| `from approach.bicyc import loss_ac` | 头部 | **修 bug**：模块级函数，插件从未导入，导致所有 lebt run 在 task1 崩溃 |
| `ctl.glial_step(z_new)` | `_distill_routed` | 唯一的机制接入点（`GLIA_GLIAL=off` 时为 no-op） |
| `GLIA_DIAG_PATH` dump | `create_distributions` 末尾 | 每 task 追加一行 ΔM 审计 JSONL |

### 2.2 `src/approach/lebt_controller.py`

| 改动 | 说明 |
|---|---|
| `from .glial_mask import build_from_env as _build_glial` | 构造胶质控制器 |
| `self.glial = _build_glial(...)` | 在 `__init__` 中按环境变量决定是否启用 |
| `build()` 开头：C 的 `form()` | 用上一 task 的谱基与 `h_ema` 形成集合 |
| `glial_step(z_new)` | 每 batch 计算 Δ，`M_eff = M_A + (1-M_A)·Δ`，**原地 `copy_`** `P_A`/`P_D` |
| `glial_diag(t)` | 每 task 的审计记录 |
| `diagnostics()` 加 `"glial": extra` | 并入原诊断 |

## 3. 关键设计约束（已验证）

1. **`G(M, 0) = M` 逐位成立**：`GLIA_GLIAL=off` 时 `glial_step` 直接返回，
   `P_A/P_D` 不被触碰；`λ=0` 时 `M_eff = M + (1-M)*0`。
   实测：旧插件 vs 新插件 + `off`，3 task **6/6 个评估点 `max|diff| = 0.00000000`**。
2. **调制不破坏 PSD**：`M_eff ∈ [M, 1]`，`P = U diag(M_eff) Uᵀ` 仍是投影算子。
3. **不改 forward 结构**：`LEBTSpectralTransport.forward` 未改动，只是 `P` 的 buffer 值被更新。

## 4. 已知的实现陷阱（已修，写下来防止复发）

1. **漏 import**（`loss_ac`、`hashlib`）：插件从 5145 行旧文件提取时，依赖了原文件的全局
   import。**教训**：`scripts/check_free_names.py` 现在是启动前必跑项。
2. **`last_*` 覆盖累计统计**：`glial_diag` 原先用最后一个 batch 的 `dM`/`dC` 覆盖 `stats()`
   的累计值，导致 `c1b` 出现 `dM_n=12.15` 但 `dM_max=0.0` 的自相矛盾。
   已改为 `dM_last_*` / `dC_last_batch_*` 与累计 `stats()` 分列（`lebt_controller.py:695-704`）；
   `GlialMask` 内维护 `trace`（dM 逐步统计）。
   **注意**：dC 的逐步累积 `dc_trace` 只在本地 `3aa56fce` 后继版本里加过，
   **从未参与任何 run**（17 个 `glial_diag/*.jsonl` 都没有 `dC_nz_mean` 字段）；
   交付的 `glial_mask.py` 是实际运行的 `43465cf4`，C 是否生效一律以 `C_n_match` 判定。
3. **分配量级不匹配**：首版 `q` 的和 ≈0.02 而池 = 4.0，**永不竞争**。
   修正为 `q̂ = q / max(q)` 后再分配。

## 5. 未改动（有意）

- `src/approach/bicyc.py`、`main_incremental.py`、`datasets/*`、`networks/*`、`utils.py`
- `src/approach/incremental_learning.py`
- 所有 `third_party/` 外部基线

## 6. 复现命令

```bash
# 0) 基线锁校验
python scripts/verify_baseline_lock.py --strict          # 本地
python scripts/verify_baseline_lock.py --server --strict  # 服务器

# 1) 静态检查（防漏 import）
python scripts/check_free_names.py src/approach/*.py

# 2) 机制单元测试（13 项）
python scripts/test_glial_mask.py

# 3) P0 基线（200ep 双 seed）
GLIA_VAR=lebt GLIA_LEBT_SHARED=1 GLIA_LAMBDA_BI=1 GLIA_LEBT_R1=off \
GLIA_LEBT_SHADOW=1 GLIA_GLIAL=off \
python run_lebt_plugin.py --approach bicyc_lebt ... --nepochs 200 --seed 1993

# 4) A1（资格—资源捕获）
GLIA_GLIAL=A GLIA_GLIAL_LAMBDA_A=0.5 GLIA_DIAG_PATH=.../a1.diag.jsonl ...

# 5) 空转对照（同代码路径，λ=0）—— 判定的真正基线
GLIA_GLIAL=A GLIA_GLIAL_LAMBDA_A=0.0 ...
```
