# ECAF-R2 — Captured Distributional Homeostasis（第 6 轮实现规格）

Brain 2026-11-26 第三轮指令的实现对照。代码 `src/approach/lebt_controller.py` +
`src/approach/bicyc_lebt.py`，开关 `GLIA_ECAFR2*`，默认关闭。

---

## 0. 一句话

修掉"冻结 D 却切断了输入 Jacobian"这个梯度语义错误；把 A 路的目标从"类别身份正确"
（`−log π_c(D(A(z)))`）换成"旧类条件分布被保留"（均值 + 协方差的 Gaussian 2-Wasserstein），
再加一项类间 Fisher 布局保持。

---

## 1. 三个核心改造 → 代码

| # | Brain 任务 | 代码 | 说明 |
|---|---|---|---|
| A | 修冻结 D 的输入 Jacobian | `_adapt_routed()` 的 `d_routed` | `Dnet.eval()` + 参数 `requires_grad_(False)`，前向正常走 |
| B | 分布距离 | `gaussian_w2_sq()` + `psd_sqrt()` | Bures/W2，批量 eigh，特征值截断 |
| C | A 路分布稳态 | `ecafr2_distribution_loss()` | 采样 → `D(A(z))` → 类内矩 → W2 + 类间 `S_b` |
| D | 类间结构 | 同上 `ecafr2_between` | `‖Ŝ_b − S_b‖²_F / ‖S_b‖²_F` |
| E | 捕获权重有界 | `ecafr2_capture_weight()` | `w_c = 1 + a_c ∈ [1,2]` |
| F | 目标模式显式化 | `_distill_routed()` 的 `_dmode` | `ecafr2_dmode ∈ {add, mse, kl}`，修掉"drel 先命中"的优先级 bug |

### 1.1 的梯度语义（本轮首要修复）

改前（第 5 轮）：

```python
with torch.no_grad():
    _d = _D(u)
return u + (_d - u) @ _P
```

`∂D_g/∂u = I − P_D`。而 `P_D = fI + (1−f)Π_F`（或 D1 掩码，开放 ~44/64 个模），
于是 `I − P_D` 在**所有已开放的模态上恒为 0** —— A 只能在 floor（约 0.2 的补空间）里收到梯度，
而旧类判别结构恰恰住在被开放的那部分。这不是"梯度变小"，是方向冲突。

改后：

```python
Dnet.eval()
for p in Dnet.parameters(): p.requires_grad_(False)
def d_routed(u, _D=Dnet, _P=P_D_now):
    return u + (_D(u) - u) @ _P
```

`∂D_g/∂u = I + (J_D − I)P_D`：参数不更新，`J_D` 完整保留。

**单测实测**（`test_ecaf_ops.py §8`，`e` 取 `P_D` 最大特征值方向）：

| 实现 | `‖∂(e·y)/∂u‖` |
|---|---:|
| 旧（`no_grad`） | **1.4e-07** |
| 新（冻结参数） | **2.13** |

差 7 个数量级，且旧实现是**精确**的 0 方向。

### 1.2 分布距离（`gaussian_w2_sq`）

```
W2²(μ_a,Σ_a; μ_b,Σ_b) = ‖μ_a-μ_b‖² + tr(Σ_a + Σ_b − 2(Σ_a^{1/2} Σ_b Σ_a^{1/2})^{1/2})
```

- 两侧都先对称化 + 加 `1e-6·mean(diag)` 抖动 + 特征值截断，再做 `psd_sqrt`（eigh 实现）；
- 样本协方差在小 n 下天然秩亏，直接 `sqrt` 会出 NaN；
- 单测：`W2(X,X)=0`（float32 下 1.9e-6）、纯平移 = `‖δ‖²`、纯缩放 = `(1+a−2√a)tr(Σ)`。

### 1.3 A 路分布稳态（`ecafr2_distribution_loss`）

```
对每个旧类 c（每 batch 随机取 m = min(C, 32) 个类，避免 90 类 × n 的爆炸）：
  z_{c,j} ~ N(μ_c, Σ_c),  j = 1..n (n=128)
  y = D(A(z))                       ← D 冻结参数、保留输入梯度
  μ̂_c = mean_j y,  Σ̂_c = cov_j y
  L_dist  = Σ_c w_c [ W2²(μ̂_c,Σ̂_c; μ_c,Σ_c) / tr(Σ_c) ] / Σ_c w_c
  L_between = ‖Ŝ_b − S_b‖²_F / ‖S_b‖²_F ,  Ŝ_b 由同一子集的 μ̂ 构造
  loss = L_dist + λ_between · L_between        λ_between = 0.5
```

**采样下限**：n 个样本在 S=64 维上估计协方差，W2 有 `O(√(2/n))` 的下限。
实测 n=128 → 0.138、n=512 → 0.033（单测「more samples lowers the floor」）。
这是常数偏移，但它的梯度不是，所以默认 n=128 并把 `cov_ratio` 记进审计。

---

## 2. 与第 5 轮的关系

| 对象 | ECAF-R（第 5 轮） | ECAF-R2（第 6 轮） |
|---|---|---|
| 冻结 D | `no_grad` 切断输入梯度 | 冻结参数、保留 `J_D` |
| A 路支持目标 | `−log π_c(D(A(z)))`（类别身份） | `W2`（均值+协方差）+ 类间 `S_b` |
| 捕获权重 | `1 + κ a_c/max a`（形状） | `1 + a_c`（有界，[1,2]） |
| D 目标 | 三选一靠 if 顺序 | 显式 `ecafr2_dmode` |
| 坐标修复 | 有 | 有（`GLIA_ECAFR_FIXCOV`，R2 默认开） |

历史实现（P0B3 / ECAF / ECAF-R）全部保留，互不覆盖。

---

## 3. 执行偏差（需 Brain 裁决）

| # | 偏差 | 理由 |
|---|---|---|
| A | 每 batch 只取 `min(C,32)` 个旧类 | 90 类 × 128 样本 = 11520 条/batch 的 A、D 前向会明显拖慢；子集在一个 epoch 内轮转覆盖 |
| B | `n=128`（而非更大） | 采样下限 0.138 已是常数偏移；再大 4 倍只把下限降到 0.033，但前向成本 ×4 |
| C | `L_between` 用 Frobenius 相对误差（Brain 的公式即如此） | 无需新增尺度参数 |
| D | 捕获权重 `1+a_c` 在 `a_c~0.005`（第 4/5 轮实测）时几乎均匀 | 这是 Brain 有界形式的直接后果；若要它起作用，捕获本身必须先达到 O(1)，见结果 §5 |

---

## 4. 不变量测试（`scripts/test_ecaf_ops.py §8`，全部 PASS）

1. 旧实现（`no_grad`）在开放模态上梯度 = 1.4e-07（≈0）；新实现 = 2.13；
2. 冻结参数不阻止输入梯度（`u.grad` 仍非零）；
3. `W2(X,X)=0`；平移项 = `‖δ‖²`；缩放项 = `(1+a−2√a)tr(Σ)`（相对误差 <2%）；
4. 协方差塌缩时 `W2 > 0.9·tr(Σ)`（能检测塌缩）；
5. 恒等 A + 恒等 D → 只剩采样下限 0.138；样本 ×4 → 0.033（下限随 n 下降）；
6. `cov_ratio = 1.00`（恒等）/ `0.0025`（塌缩 A）；
7. 塌缩 A 的损失 54.25 ≫ 恒等 0.138；
8. 分布损失梯度到达 adapter；
9. 捕获权重落在 `[1, 1+a_max]`。

全套（含第 4/5 轮）**91 项全 PASS**。

---

## 5. 开关

| 变量 | 默认 | 含义 |
|---|---|---|
| `GLIA_ECAFR2` | 0 | 总开关 |
| `GLIA_ECAFR2_DMODE` | add | `add`=MSE+KL / `mse`=只 MSE / `kl`=只 KL |
| `GLIA_ECAFR2_DIST` | 1 | A 路分布稳态 |
| `GLIA_ECAFR2_BETWEEN` | 1 | 类间 Fisher 布局项 |
| `GLIA_ECAFR2_LENG` | 0.5 | `L_dist` 权重 |
| `GLIA_ECAFR2_LBETWEEN` | 0.5 | `L_between` 权重 |
| `GLIA_ECAFR2_NSAMP` | 128 | 每类采样数 |
| `GLIA_ECAFR2_CSUB` | 32 | 每 batch 的类子集大小 |
| `GLIA_ECAFR_FIXCOV` | 1 | `covs_raw` 坐标同步（R2 默认继承） |
| `GLIA_ECAFR2_DIAG_PATH` | — | 每任务一行 JSONL |

---

## 6. 审计字段（`ecafr2_diag`）

`d_mode`、`switches.{dist,between}`、`params.{leng,lbetween,nsamp,csub,fixcov}`、
`losses.{dist,between,w2_mean,cov_ratio,transport_sep}`、`capture.{mean,max,w_min,w_max}`、`P_D_trace`。

其中 `cov_ratio = mean_c tr(Σ̂_c)/tr(Σ_c)` 是 Brain 要的"类内协方差是否坍缩"的直接读数：
1.0 = 分布被完整保留，→0 = 塌缩。`transport_sep` 是"搬运后旧类是否仍判回自己"。
