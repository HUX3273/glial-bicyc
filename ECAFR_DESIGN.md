# ECAF-R — Relational Engram Capture（第 5 轮实现规格）

Brain 2026-11-26 第二轮指令的实现对照。代码：`src/approach/lebt_controller.py` +
`src/approach/bicyc_lebt.py`，全部由 `GLIA_ECAFR*` 开关控制，默认关闭。

---

## 0. 一句话

D 路不再要求 `D_g(z_new) ≈ z_old`，而是要求 **`π(D_g(z_new)) ≈ π(z_old)`**（旧类别后验）；
捕获不再打开 D 路，而是决定 **A 路在哪些旧类别的高斯支持域上训练**；
同时修掉 `covs_raw` 不随 A 路搬运的坐标不一致问题。

---

## 1. 五条任务 → 代码

| # | Brain 任务 | 代码位置 | 实现 |
|---|---|---|---|
| 1 | 修坐标一致性 | `_adapt_routed()` | `covs_raw[c] = torch.cov(samples_new.t())`（未 shrink），与 `means/covs` 同步 |
| 2 | D 路 MSE → 后验关系 | `relational_kl()` + `_distill_routed()` | `L_D,rel = Σ q_i KL[sg π(z_o) ‖ π(D_g(z_n))] / Σ q_i` |
| 3 | 旧空间 cycle → 关系 | 同上 | `L_cycle,rel = Σ q_i KL[sg π(z_o) ‖ π(D_g(A_g(z_o)))] / Σ q_i` |
| 4 | 捕获迁到 A 路支持域 | `ecafr_engram_loss()` + `_adapt_routed()` | `L_eng = Σ_c w_c E_{z~N(μ_c,Σ_c)}[−log π_c(D(A(z)))] / Σ_c w_c` |
| 5 | 保留旧实现 | 全局 | `GLIA_ECAF*` 全部保留；ECAF-R 是独立开关组 |

### 1.1 后验（`gauss_stats` / `posterior_logits`）

```
log π_c(z) = [ -½ d_c²(z) - ½ log|Σ_c| + log(1/C) ] / τ
d_c²(z)    = (z-μ_c)^T Σ_c^{-1} (z-μ_c)
```

`Σ_c` 用 `appr.covs`（已 shrink 的类协方差），加 `1e-4·mean(diag)` 相对抖动后 Cholesky，
`prec = chol_inv`、`logdet = 2·Σlog(diag L)`、`chol` 同时用于无图像采样。

### 1.2 再激活门（`relational_kl`）

```
q_i = exp( -min_c d_c²(z_o^i) / (2S) )        S = 64（与特征维一致）
L   = Σ_i q_i · KL_i / (Σ_i q_i + ε)
```

`KL_i` 在 `klmax=50` 处截断（仅作数值护栏，实测截断率 0，见 `ECAFR_AUDIT.md`）。

### 1.3 捕获 → A 路权重

```
w_c = 1 + κ · a_c / (max_j a_j + ε)          κ = 2.0
```

`a_c` 仍是第 4 轮的三因子捕获（`r_c` → `e_c` → `ν_b` → `a_c`），但 `ecafr` 打开时
`ecaf_batch()` **不再调用 `_ecaf_write_PD()`**，所以 `P_D` 在整个训练中保持 build 时的值。

---

## 2. 必须报告的三个实现判断

### A. 后验温度 τ：无温度时 KL 与梯度**精确为 0**

按 Brain 公式直接算（τ=1），在真实 64 维统计量上：

| 量 | 实测 |
|---|---|
| logit 跨度 | −6046 … +47 |
| 0.5σ 扰动后的 `max|p−q|` | **0.0**（float32 已饱和） |
| 对应 KL 与 `dKL/dz` | **0 与 0** |

也就是说，未加温度的 KL 是"只有 argmax 翻转才非零"的 0/1 损失，梯度几乎处处为 0——
这会重演第 4 轮"机制没接上"的失败模式。因此引入每个任务自动标定的温度：

```
τ_task = median_c( std_{c'}( logit_{c'}(μ_c) ) )
```

即"用类别中心的跨类 logit 离散度作单位"，与 `q_i` 的 `exp(-d²/2S)` 同一量纲。
它是**尺度无关的自动标定**（10⁴ 与 10² 的间隔都会得到 ≈1–5 的 logit 差），不是剂量旋钮；
可用 `GLIA_ECAFR_TAU` 覆盖。测试实测 τ=1207.6（合成 fixture）、默认走自动值。

### B. engram 损失的 D 是"参数冻结、输入可导"

```
d_routed(u) = u + ( D(u).detach() - u ) @ P_D
```

冻结的是 D 的**输出**（参数不更新、也不参与反传），路由几何 `(I−P_D)` 保留对输入的梯度，
所以 A 仍能通过 `D(A(z))` 收到梯度。这与"冻结 D 但反传到 A"等价，且省一次反传。
D 取 `self.distiller_module`（backbone 训练结束时 deepcopy 的 eval 副本）。

### C. `w_c` 只由捕获的**形状**决定

`a_c/max a` 归一化后，即使 `a_max=0.005`，权重仍然展开到 `1 … 1+κ`。
这是 Brain 公式的直接结果（尺度无关），不是 bug：它表达"相对更被再激活的类别获得更多
训练支持"，而不是"捕获绝对强度不足就不训练"。代价是：捕获整体很弱时，权重仍会给出 3×
的类别差异，需要靠 `q_i`/KL 的量级来判断它是否真的有意义。

---

## 3. 与第 4 轮 ECAF 的关系

| 对象 | ECAF（第 4 轮） | ECAF-R（第 5 轮） |
|---|---|---|
| D 路损失 | `‖D_g(z_n) − z_o‖²` | `Σ q_i KL[sg π(z_o) ‖ π(D_g(z_n))]` |
| 旧空间 cycle | 谱加权 MSE | 同一个关系 KL |
| 捕获作用点 | `P_D` 的 PSD 增量 | A 路支持域权重 `w_c` |
| D 掩码 | Fisher 子空间算子 | 默认 D1 掩码；`fullF` 臂用 Fisher 掩码 |
| A 路训练数据 | 仅当前任务图像 | 当前任务图像 + 旧类别高斯采样（无图像） |
| `covs_raw` | 不搬运（坐标不一致） | 与 `means/covs` 同步搬运 |

**为什么 ECAF-R 默认跑在 D1 掩码而不是 Fisher 掩码**：第 4 轮已经证明 Fisher 掩码本身
（相对同剂量方差对照）会把可塑性换成稳定性（task0 +3.35 / cur9 −10.15）。若 ECAF-R 直接
叠在 Fisher 掩码上，任何改善都无法归因于"关系损失"。所以主线用 D1 掩码，另设
`ecafr_fullF` 臂回答"关系损失是否让 Fisher 掩码变得可用"。

---

## 4. 执行偏差清单（需 Brain 裁决）

| # | 偏差 | 理由 |
|---|---|---|
| A | 引入自动温度 τ（Brain 公式无此参数） | 无温度时 KL≡0、梯度≡0（§2.A 实测） |
| B | `L_cycle,rel` 内层 `A_g` 输出 detach | 与官方 cycle 一致，避免 A/D 互相退化为恒等；A 由 `L_old2new` + `L_engram` 训练 |
| C | `L_engram` 只加在 `_adapt_routed`，不叠加到 `_distill_routed` | Brain 只把支持域问题指向 `_adapt_routed`；叠加会混入 backbone 训练期的 A 监督 |
| D | 第一版强制 `adaptation_strategy=full` | `mean` 模式不搬协方差，`covs_raw` 无从同步；`full` 下才有一致的 `(μ,Σ) → (μ̃,Σ̃)` 语义 |
| E | 主线用 D1 掩码而非 Fisher 掩码 | 见 §3；`fullF` 臂保留 Brain 的字面组合 |

---

## 5. 不变量测试（`scripts/test_ecaf_ops.py`，CPU）

新增 §7（20 项），全套 71 项全 PASS：

1. `posterior_logits` 在类中心处 argmax 正确（100%）；
2. `gauss_stats` 的 `prec` 与 `chol` 互逆（max err < 1e-4）；
3. `logdet = 2Σlog diag(L)`（max err < 0.1，float32）；
4. `KL(p‖p) = 0`；
5. 类别身份置换后 `KL > 0.5`（实测 0.66，自动温度下）；
6. 同分布样本 `q ≈ 0.51`；
7. 远离所有旧类别的样本 `q < 0.02`，且损失被门控到 <5%；
8. **在非极小点** `dKL/dz ≠ 0`（实测 3.7e-2）——注意在 `p=q` 处梯度按定义就是 0；
9. `ecafr` 打开时 `ecaf_batch` **从不写 `P_D`**（逐位相同）；
10. `w_c ≥ 1` 且 `max w = 1+κ`（实测 3.0000）；
11. 恒等 A + 恒等 D → engram NLL 小（0.60）；塌缩 A → NLL 大（3.06）；
12. engram 损失梯度到达 A 的参数。

第 4 轮的 51 项仍全 PASS（回归未破坏）。

---

## 6. 开关

| 变量 | 默认 | 含义 |
|---|---|---|
| `GLIA_ECAFR` | 0 | 总开关 |
| `GLIA_ECAFR_FIXCOV` | 1 | `covs_raw` 随 A 路同步搬运 |
| `GLIA_ECAFR_DREL` | 1 | D 路后验 KL |
| `GLIA_ECAFR_CREL` | 1 | 旧空间 cycle 后验 KL |
| `GLIA_ECAFR_AENG` | 1 | A 路高斯支持域训练 |
| `GLIA_ECAFR_LENG` | 0.5 | 支持域损失权重 |
| `GLIA_ECAFR_KAPPA` | 2.0 | 捕获权重上限 |
| `GLIA_ECAFR_NSAMP` | 4 | 每类采样数 |
| `GLIA_ECAFR_TAU` | 0（自动） | 后验温度；0 = 每任务自动标定 |
| `GLIA_ECAFR_KLMAX` | 50 | KL 数值护栏 |
| `GLIA_ECAFR_SEED` | 1993 | 采样用独立 generator 的种子（不碰全局 RNG） |
| `GLIA_ECAFR_DIAG_PATH` | — | 每任务一行 JSONL |

---

## 7. 逐任务审计字段

`switches.{fixcov,drel,crel,aeng}`、`params.{leng,kappa,nsamp,klmax,seed}`、
`relational_D.{n,kl_mean,kl_last,q_mean,batches_with_clamp}`、
`a_support.{n,eng_mean,eng_last}`、`capture.{mean,max,top5,w_mean,w_max}`、`P_D_trace`。

这组字段回答三个问题：关系损失是否在动（`kl_mean>0`、`q_mean`）、支持域训练是否在动
（`eng_mean`）、捕获是否只影响 A 而不影响 D（`P_D_trace` 恒等于 build 值）。
