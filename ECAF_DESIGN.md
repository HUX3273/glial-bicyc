# ECAF — Engram-Conditioned Astrocytic Fisher Capture

**实现规格（Brain 2026-11-26 指令）→ 代码 → 实测行为的逐条对照**

代码版本：`src/approach/lebt_controller.py` + `src/approach/bicyc_lebt.py`（本轮唯一改动）
开关：`GLIA_ECAF=1` 总开关，其余默认关闭时**逐字节**保持 P0B3/D1 行为。

---

## 0. 一句话

ECAF 把胶质控制器管理的对象从「旧特征协方差能量大的方向」换成「旧类别可分的判别子空间」，
并让**类别级**的局部再激活 × 学习事件决定哪些旧记忆判别方向额外获得 D 路运输能力；
A 路的样板搬运另加一条 capture 加权的类别几何保持损失。

---

## 1. 五层规格 → 代码映射

| # | Brain 规格 | 代码位置 | 说明 |
|---|---|---|---|
| 1 | 旧记忆判别算子 `S_w,S_b,F,Π_F` | `fisher_discriminative_basis()` | 正则化 Fisher，Cholesky 白化，K 由 Fisher 特征值累计贡献决定 |
| 1b | 用判别结构定义旧空间保护 | `fisher_d_operator()` + `build()` | `P_D^0 = floor_D·I + (1-floor_D)·Π_F`（**不是**逐模 profile，见 §4 偏差 A） |
| 2 | 类别条件化再激活 `r_c` | `ecaf_batch()` 前 8 行 | 旧模型特征对旧类别高斯的 Mahalanobis 后验 + 绝对匹配强度 `q_i` |
| 3 | eligibility / 事件 / capture | `ecaf_batch()` | `e_c` 快痕迹、`ν_b` CE 惊讶、`a_c` 慢捕获，三因子同时出现才增长 |
| 4 | PSD 有界 D 算子 | `capture_operator()` | `P_eff = P0 + η (I-P0)^{1/2} G (I-P0)^{1/2}`；`B=(I-P0)^{1/2}` 每任务算一次 |
| 5 | A 路 engram 拓扑 | `ecaf_engram_loss()` | `L_engram = Σ w_cd (cosΔ)^2 / Σ w_cd`，`w_cd = 1+κ(a_c+a_d)` |
| 5b | 读出 Ca 不混入本轮 | — | `class_ca_states` 保持全零 → `ca_protect_gate` 恒等于 1，读出与官方 raw 口径一致 |

### 1.1 Fisher 判别基（`fisher_discriminative_basis`）

```
S_w = mean_c Cov_c          (均匀 π_c；用 appr.covs_raw，未经 adapt 的原始类内散度)
S_b = mean_c (μ_c-μ̄)(μ_c-μ̄)^T
A   = S_w + λI,  λ = 1e-2 · tr(S_w)/S     ← 相对正则，不随特征尺度漂移
A   = LL^T,  Y = L^{-1}(μ_c-μ̄)^T
L^{-1}S_b L^{-T} = (1/C) Y Y^T =: M,  eigh(M) → (λ_k, w_k)
v_k = L^{-T} w_k         (A-正交的 Fisher 方向)
U_F = svd(v_1..v_K)      (欧氏正交基，取 span)
K   = min{ k : Σ_{i<=k} λ_i / Σ λ >= 0.9 }，上限 kmax=32
v̂_c = normalize(L^{-1}(μ_c-μ̄))          ← 捕获算子的类别判别向量
```

- `L^{-1}` 是白化（`R^T R = A^{-1}`），与 Brain 的 `R=A^{-1/2}` 给出**同一个子空间**
  （`A^{-1}S_b` 的特征空间），但不显式开方，数值更稳。
- 旋转不变性已测：`‖Π'_F − QΠ_FQ^T‖_max = 3.1e-7`。

### 1.2 D 路基础算子（`fisher_d_operator`）

```
P_D^0 = floor_D·I + (1-floor_D)·Π_F,     Π_F = U_F U_F^T
```

判分子空间内全通（1.0），正交补内 = `floor_D`（默认 0.05，即第 3 轮实测最优的 D1 设置）。
`P_D^0` 是**真·64×64 PSD 矩阵**，不再对 `U_old` 对角。

### 1.3 类别再激活 / 捕获（`ecaf_batch`）

```
输入：当前 batch 的旧模型特征 z（`_distill_routed` 里已算好，无额外前向）

d²_ic = (z_i-μ_c)^T (Σ_c+εI)^{-1} (z_i-μ_c)          ε = 1e-4·mean diag
p(c|z_i) = softmax_c[ -½d²_ic - ½log|Σ_c| + log π_c ]
q_i      = exp( -½ min_c d²_ic / S )                  S = 64（与特征维一致）
r_c      = (1/B) Σ_i q_i p(c|z_i)                     ← 层 2
e_c     ← ρ_e e_c + (1-ρ_e) r_c                       ρ_e = 0.90
ν_b      = clip( (ℓ_b - EWMA_{0.98}(ℓ)) / τ_ℓ , 0, 1)  τ_ℓ = 0.2
a_c     ← ρ_a a_c + (1-ρ_a) ν_b e_c                   ρ_a = 0.99, clip[0,1]  ← 层 3
```

- `ν_b` 是 CE 的正向惊讶（loss 高于自身 EWMA），**不称"去甲肾上腺素"**，只作计算代理。
- `a_c` 用凸组合 `(1-ρ_a)` 而不是 `α`，保证 `a_c ∈ [0,1]`；否则 `α=1` 时稳态是 `1/(1-ρ_a)` 倍，越界。
- `z` 超过 128 行按固定步长取样，**不碰全局 RNG**（BRAIN-004 之后的状态隔离约束）。

### 1.4 局部捕获算子（`capture_operator`）

```
G      = Σ_c a_c v̂_c v̂_c^T , 若 λ_max(G)>1 则除以 λ_max  ⇒ 0 ⪯ G ⪯ I
B      = (I-P_D^0)^{1/2}        （每任务一次 eigh，训练中不再分解）
P_D^eff = P_D^0 + η B G B       η = 0.75
```

**边界（已证 + 已测）**
- `x^T P_eff x ≤ Σ λ_j y_j² + η Σ (1-λ_j) y_j² ≤ ‖x‖²` ⇒ `P_eff ⪯ I`，`η∈[0,1]` 恒成立。
- `inc = B G B ⪰ 0` ⇒ `P_eff ⪰ P_D^0`，不可能产生负传输特征值。
- `G=0 ⇒ P_eff = P_D^0`（逐位，测得 `max|Δ|=0`）。
- `inc` 在 `Π_F` 上为零（float32 下 `|inc·U_F|_max = 2.3e-5`，是 `λ=1` 的表示误差）。

### 1.5 A 路 engram 拓扑（`ecaf_engram_loss`）

```
G^old_cd = cos(μ_c-μ̄, μ_d-μ̄)
G^new_cd = cos(μ̃_c-μ̃̄, μ̃_d-μ̃̄),   μ̃ = A_g(μ)
L_engram = Σ_{c<d} w_cd (G^new_cd - G^old_cd)² / Σ w_cd,   w_cd = 1+κ(a_c+a_d)
L_total  = L_BiCyC + λ_engram · L_engram      λ=1.0, κ=2.0
```

只约束**类间夹角关系**，不要求恒等映射，也不引入协方差采样损失。

---

## 2. 为什么不能用「把判别 share 投影回 U_old 的逐模 profile」

这是本轮实现中唯一一处与 Brain 指令字面不同、必须报告的判断。

最初按「把 `ca_old` 的来源换成 `s_j = Σ_k p_k (u_Fk·u_old,j)²`」实现，冒烟实测（task 1，C=10）：

| 量 | 实测 |
|---|---|
| `K_F`（Fisher 累计 90%） | 5 |
| `K90`（协方差能量 90%） | 44 |
| 被保护模数（`ca>0.5`） | **43 / 64** |
| 这些模对每个 Fisher 方向的覆盖率 | 均值 0.837，最小 0.728 |

原因：一个 K 维子空间投影到 S 个协方差模上，能量必然摊到几乎全部模（每个模平均拿到 K/S）。
90% 累计阈值因此落在 43/64 ——「保护了三分之二的方向」，与 P0B3 的 44 模几乎无区别。
**逐模 profile 在数学上无法表示一个子空间**，所以改为直接在 Fisher 基上构造 `P_D^0`（§1.2）。
`ca` 仍被计算，只作诊断（`fisher.proxy_cover`），不再进入掩码。

---

## 3. 与 D1/P0B3 的关系（单变量隔离）

| 对象 | P0B3 / D1 | ECAF |
|---|---|---|
| `M_A` / `P_A`（A 路） | `floor_A+(1-floor_A)ca_new` | **完全不变** |
| `W_cyc`（旧空间 cycle 权重） | `ca_energy` 归一 | **完全不变**（新增 `ca_energy` 变量专门保住这一条） |
| `M_D` / `P_D`（D 路） | `floor_D+(1-floor_D)core+bridge_D·bridge`，U_old 对角 | `floor_D·I+(1-floor_D)Π_F` + 捕获增量 |
| core/bridge（复用分层） | D 路的结构来源 | **退役**（Brain §1.2：两个基不同源，谱索引不是功能身份）；仅保留为诊断量 |
| 读出 | raw Mahalanobis + Ca gate（gate≡1） | **完全不变** |

`ecaf_c` 臂（`FISHER=0`）用回 D1 的逐模掩码，只开捕获，用来把「捕获」与「Fisher 结构」分开。

---

## 4. 执行偏差清单（需 Brain 裁决）

| # | 偏差 | 理由 | 影响面 |
|---|---|---|---|
| A | D 路基掩码建在 Fisher 基（非 U_old 对角） | §2 实测：逐模归约不可行 | D1/fd005 → ECAF 的差异包含「剂量」（trace 45→7.95，见结果表），因此加了 `ecaf_sham` 剂量匹配对照 |
| B | `L_engram` 同时加在 `_adapt_routed()` | 最终搬运的原型由 `_adapt_routed` 重新训练一个 adapter 产生；只约束 `_distill_routed` 会在重训时被覆盖，A 路的因果链会断 | `ecaf_fe` / `ecaf_full` 两臂含此项 |
| C | core/bridge 从 D 路退役 | 与偏差 A 同一决定；若保留会与 Fisher 子空间叠加成双重结构 | 记录里仍打 `n_core/n_bridge`，但不再影响掩码 |
| D | `a_c` 增量用 `(1-ρ_a)` 而非 `α=1` | `α=1` 时 `a_c` 稳态是 `1/(1-ρ_a)=100` 倍，`G` 归一化会把绝对强度抹掉 | 只影响捕获强度标定 |
| E | `ν_b` 用 CE 相对 EWMA 的**正向**偏差 | 按 Brain 公式 `clip(·,0,1)`；实测 `ν>0.5` 的 batch 占比 3–4%（任务开头），符合"新任务到来=学习事件" | 捕获窗口集中在每任务前 ~2 epoch |

---

## 5. 不变量测试（`scripts/test_ecaf_ops.py`，CPU，可离线复跑）

```
BICYC_SRC=<BiCyC>/src python scripts/test_ecaf_ops.py   →  ALL ECAF INVARIANTS PASS（31 项）
```

覆盖：
1. Fisher：`U_F` 正交（5.4e-7）、K∈[1,kmax]、share 归一、累计 90%、`λ₁>1`、`v̂` 单位化；
2. **旋转不变**：数据整体旋转后 `Π_F` 同步旋转（3.1e-7）；
3. share：归一、非负、随基置换协变；
4. D 算子：`0⪯P_D^0⪯I`、`rank=K_F`、`trace=K+(S-K)·floor`；`B²=I-P0`；`0⪯P_eff⪯I`、
   `P_eff⪰P0`、`G=0`/`η=0` 逐位退化、增量在 `Π_F` 上为零、在正交补上非零；
   对角掩码特例同样有界；
5. `ecaf_batch`：零捕获不改 `P_D`（逐位）；从类别 c 采样 → `argmax r = c`；`e∈[0,1]`；
   `a≤1`；`a` 的峰值落在被触及类别；`P_D` 仍 `⪯I` 且严格上升；
   **无事件（CE 恒定）→ 捕获恒为 0**；
6. `L_engram`：恒等 adapter → 0；扰动 adapter → >0；梯度到达 adapter；权重 ≥1 且随捕获上升。

---

## 6. 开关

| 变量 | 默认 | 含义 |
|---|---|---|
| `GLIA_ECAF` | 0 | 总开关 |
| `GLIA_ECAF_FISHER` | 1 | 0=用 D1 逐模掩码 / 1=Fisher 子空间算子 / 2=剂量匹配的方差 top-K 对照 |
| `GLIA_ECAF_CAPTURE` | 1 | 层 2–4 |
| `GLIA_ECAF_ENGRAM` | 1 | 层 5 |
| `GLIA_ECAF_ETA` | 0.75 | 捕获算子步长 |
| `GLIA_ECAF_REG` | 1e-2 | Fisher 相对正则 |
| `GLIA_ECAF_COVER` / `KMAX` | 0.9 / 32 | K 的选择 |
| `GLIA_ECAF_RHO_E` / `RHO_A` | 0.90 / 0.99 | 快/慢痕迹 |
| `GLIA_ECAF_TAU` | 0.2 | 惊讶尺度（CE 绝对量纲） |
| `GLIA_ECAF_LENG` / `KAPPA` | 1.0 / 2.0 | engram 损失权重 / 捕获加权 |
| `GLIA_ECAF_DIAG_PATH` | — | 每任务一行 JSONL 审计 |

---

## 7. 每任务审计字段（`GLIA_ECAF_DIAG_PATH`）

`fisher.{K,reg,eig_top8,share_top8,K90_cov_energy,proxy_cover}`、
`disc_share.{top5,top8_mass}`、`mask.{M_D_diag_*,mask_src,ca_src,ca_mean,n_ca_gt_half,ca_energy_mean}`、
`P_D_base.{trace,eig_min,eig_max,n_eig_gt_half}`、`P_D_now.{trace,eig_min,eig_max}`、`P_D_gain`、
`capture.{mean,max,n_gt_half,top5,writes,skips,vhat_src}`、`eligibility`、`surprise.{n,mean,frac_gt_half}`、
`react`、`engram.{last,mean,n}`、`operator_trace.{first,last,base}`。

**这组字段的作用**：任何一层没接上（K=0、捕获恒 0、算子不涨、损失恒 0、`P_D > I`）
都能在 diag 里直接看到，不需要靠最终精度反推。
