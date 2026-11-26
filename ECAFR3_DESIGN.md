# ECAF-R3 — Captured Readout-Geometry Homeostasis（第 7 轮实现规格）

Brain 2026-11-26 第四轮指令的实现对照。代码 `src/approach/lebt_controller.py` +
`src/approach/bicyc_lebt.py`，开关 `GLIA_ECAFR3*`，默认关闭。

---

## 0. 一句话

A 路不再承载任何"绝对分布"目标（W2、协方差、`S_b` 全部移除），改为直接保持
**旧类两两之间的 Mahalanobis 判别间隔**；捕获状态从"类别标量"升级为"类别对矩阵"；
D 路保留已被证明安全的加性结构；`covs_raw` 的坐标同步升为无条件正确性修复。

---

## 1. 三个核心改造 → 代码

| # | Brain 任务 | 代码 | 说明 |
|---|---|---|---|
| A | 关系量 `J_cd` | `pairwise_mahalanobis_relation()` | 解析式、对称、`J_cc=0`、共同仿射不变 |
| B | 持久关系记忆 `J*` | `update_pair_reference()` + `J_ref`/`J_valid` | 只填新类别涉及的格，旧对永不覆盖 |
| C | 成对捕获 | `_ecafr3_pair_step()` + `pair_elig`/`pair_capture` | 需**共同**再激活 + 学习事件 |
| D | A 路关系损失 | `ecafr3_relation_loss()` | `A_g(z)` 直接进，**不过 D** |
| E | 捕获改道修复 | `ecaf_batch()` 的 `capture_to_D` | `not (ecafr or ecafr2 or ecafr3)` |
| F | `covs_raw` 无条件同步 | `_adapt_routed()` | `ecafr_fixcov = True`（不再依赖开关） |

---

## 2. 关系量的数学与三条性质

对 `z ~ N(mu_c, Sigma_c)`：

```
E[delta_d(z)] = tr(Sigma_d^-1 Sigma_c) + (mu_c-mu_d)^T Sigma_d^-1 (mu_c-mu_d)
E[delta_c(z)] = S
J_cd = 0.5 [ tr(Sd^-1 Sc) + tr(Sc^-1 Sd) + d^T(Sc^-1 + Sd^-1) d - 2S ],  d = mu_c - mu_d
```

单元测试逐条验证（`scripts/test_ecafr3_ops.py` §1–§4）：

| 性质 | 断言 | 实测 |
|---|---|---|
| 对称、对角为零、非负 | `max|J-J^T|`、`max|diag|`、`min` | `0`、`0`、`0` |
| 与读出量一致 | 从 `N(mu_c,Sigma_c)` 采样 6 万个点，比较 `E[d1]-E[d0]` 的对称化值 | MC 135.9 vs 解析 135.6 |
| **共同仿射不变** | `J(W mu + b, W Sigma W^T) == J(mu, Sigma)` | 相对误差 `2.3e-4`（同期 `||dmu||^2=3.8e5`） |
| 对均值/协方差失配敏感 | 拉开一类、放大一类协方差 | 135.6 → 701.9 / 168.9 |

**共同仿射不变性是选它而不是 W2 的理由**：R6 的 W2 会惩罚所有类别的共同可逆变换，
而读出（Mahalanobis 最近类）对这种变换完全不变。R3 因此允许 A 改变坐标，只禁止
改变**类别之间的关系**。

### 2.1 一个必须写明的推论：共同缩放也是免费的

`z -> alpha z`（所有类同比例）是仿射变换，所以 `J` 严格不变。单元测试把这个写成
正向断言（§8：`L_uni = 0.0025 ≈ L_id`），而不是失败——这是设计意图，不是漏洞。
需要被惩罚的是**非均匀/秩亏**畸变，例如把全部类别投影到一条线上（实测 `L = 11.5`，
是 identity 的 3000 倍）。

> 诚实的边界：如果 A 把所有旧类整体压到原点附近而新类保持原尺度，`J` 看不出来。
> 这种情形下读出的破坏来自"旧类 vs 新类"的相对位置，不在 R3 的目标里。R3 只对
> **旧类之间**的关系负责——这也是本轮只承诺改善 `sep_all`（旧-旧）的原因。

---

## 3. 持久记忆 `J*`：为什么不能每任务重锚

`update_pair_reference(means, covs, t, task_offset)`：

- 任务 `t` 的新类别索引 `>= task_offset[t]`；
- 只有"涉及新类"且"尚未记录"的格被写入：`mask = (new_row | new_col) & ~J_valid`；
- 旧对**永不覆盖**（单测 §7：写入后再用漂移后的数据调用，`max|dJ*| = 0.00e+00`）。

这与 Brain §3.2 一致：若每轮用当前模型重锚，系统可以每轮丢一点、九轮后彻底塌缩。

### 3.1 参照必须用**同样的采样**计算（本轮最重要的实现判断）

最初 `J*` 用存储的 `(mu_c, Sigma_c)` 解析计算，而 `J^A` 用 A 的输出样本协方差估计。
实测这会让 `J^A` **系统性偏高**（样本协方差的小特征值被低估 → 逆矩阵放大）：

| S | n | J_true | J_sampled | 偏差 |
|---:|---:|---:|---:|---:|
| 16 | 128 | 103.4 | 121.4 | +18% |
| 16 | 512 | 103.4 | 104.3 | +1% |
| 64 | 128 | 444.3 | 982.7 | **+121%** |
| 64 | 1024 | 444.3 | 475.3 | +7% |

若两侧估计方式不同，**"把协方差整体缩小"就成了降低损失最省事的办法** —— 这会重演 R2
的失败。因此 `J*` 改为从存储高斯中**采样** 1024 个点后用同样方式估计（固定 generator，
每任务一次），把偏差从"惩罚项"变成"两侧共有的常数"。改后 identity A 的损失从 0.353
降到 **0.0036**（单测 §8）。

代价：损失有一个**采样地板**（S=64、n=512 时 `|dlog| ≈ 0.04`），它是平坦的、不可通过
收缩 A 降低，因此不改变最优解，只抬高基线。这个地板在 `r3_edge` 探针里可直接看到。

---

## 4. 成对捕获

```
R_cd^(b) = r_c r_d                (对角置零：单个类别不构成关系)
E_cd <- rho_e E + (1-rho_e) R
A_cd <- rho_a A + alpha * nu_b E,   alpha = 1 - rho_a
w_cd  = 1 + kappa * A_cd / max(A)
```

单元测试（§6）覆盖四条语义：

| 条件 | 断言 |
|---|---|
| 只有单个类别被再激活 | `pair_elig` 全为 0（`max=0.00e+00`） |
| 两个类别共同再激活 | `E_01 = 0.9948`，且对角仍为 0 |
| 有资格但 `nu = 0`（无学习事件） | 捕获**不增长**（`dA = -6.1e-02`，即只有衰减） |
| 无关类别对 | 捕获保持 0 |

`pair_elig` 每任务重置，`pair_capture` 跨任务保留并按全局类号增长（Brain §7C）。

---

## 5. 损失与总目标

```
L_A,edge = sum_cd w_cd [ log(1+J^A_cd) - log(1+J*_cd) ]^2 / sum_cd w_cd
L_R3 = L_CE + lambda_bi (L_D + L_A,pair) + lambda_cycle L_cycle + lambda_edge L_A,edge
```

- `J^A` 的协方差用 BiCyC 的 `shrink_covs()`（与 `adapt_distributions` 写进分类器的规则一致）；
- 对数形式：类间间隔可差几个数量级，直接平方差会被少数高间隔类主导；
- **A_g 的输出直接进损失，不经过 `d_routed`**（R6 的教训）。

D 路（Brain §6）：`L_D = MSE + lambda_rel * KL`，即 R5 已验证安全的加性形式，
由 `ecafr3_dadd` 控制（默认 1）。

---

## 6. 开关与默认值

| 环境变量 | 默认 | 含义 |
|---|---|---|
| `GLIA_ECAFR3` | 0 | 总开关 |
| `GLIA_ECAFR3_PAIR` | 1 | 关系损失 |
| `GLIA_ECAFR3_CAP` | 1 | 成对捕获加权（0 → 所有对等权） |
| `GLIA_ECAFR3_DADD` | 1 | D 路加性 KL |
| `GLIA_ECAFR3_LEDGE` | 0.5 | `lambda_edge` |
| `GLIA_ECAFR3_NSAMP` | 512 | 每类采样数（损失内） |
| `GLIA_ECAFR3_REFSAMP` | 1024 | 每类采样数（`J*`，每任务一次） |
| `GLIA_ECAFR3_CSUB` | 32 | 每批参与关系计算的类别子集上限 |
| `GLIA_ECAFR3_KAPPA` | 2.0 | 捕获增益（复用 `GLIA_ECAFR_KAPPA`） |
| `GLIA_ECAFR3_RHO_E` / `_RHO_A` | 0.9 / 0.99 | 资格 / 捕获时间常数 |
| `GLIA_ECAFR3_ALPHA` | 0 | >0 时覆盖 `1-rho_a` |

---

## 7. 执行偏差（必须列出）

| # | 偏差 | 原因 | 影响 |
|---|---|---|---|
| 1 | `J*` 用采样估计而非解析 | §3.1 的 +121% 系统性偏差会让"缩协方差"成为最优解 | identity A 的损失从 0.353 → 0.0036；代价是平坦采样地板 |
| 2 | 关系损失每批只用 32 个类别（`csub`） | `C=90` 时 8100 对 × 64³ 每批太贵 | 每批覆盖 32/90 类，跨批轮换；单测覆盖了子集逻辑 |
| 3 | 参照写入用整块 `torch.where` 而非布尔索引赋值 | `J_ref[:C,:C][mask]=` 在非连续视图上触发了异步 CUDA illegal instruction（冒烟实测） | 数值等价，性能更好 |
| 4 | 新增一次无条件的基线重跑（`r3_base_*`） | `covs_raw` 同步升为无条件后，旧 D1 基线的坐标语义不再相同 | 新基线是唯一可比参照；旧行保留但标注 |
| 5 | `pair_capture` 以全局类号索引，容量固定 100 | 与 `class_ca_states` 同风格；CIFAR-100 够用 | 换数据集需改 `_ecafr3_alloc` |
