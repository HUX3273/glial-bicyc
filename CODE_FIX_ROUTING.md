# 路由坐标系缺陷：定位、修复与验证（2026-11-26）

> Brain 复审提出的问题：`shared=1` 时 `glial_step` 把 **新空间**的谱矩阵直接写进
> **旧空间**的路由矩阵。本文给出源码证据、修复、控制器级测试与逐位冒烟对照。

---

## 1. 缺陷（已在源码确认）

`build()` 里两个路由器**从来不是同一个坐标系中的同一个矩阵**：

```python
# lebt_controller.py:329-330（修复前）
self.P_A = ((U_new * M_A) @ U_new.t()).detach()   # A: 旧 -> 新，U_new 基
self.P_D = ((U_old * M_D) @ U_old.t()).detach()   # D: 新 -> 旧，U_old 基
```

`shared=1` 只表示**掩码数值共享**（`M_D = M_A.clone()`，第 319 行），
即在各自基下取相同的对角值。但 `glial_step` 写成了：

```python
# lebt_controller.py:734-735（修复前）
if self.shared:
    self.P_D.copy_(self.P_A)      # ← 把 U_new 基的矩阵塞进 U_old 基
```

后果：

- 只要 `GLIA_GLIAL != off`，**第一个 batch 起** D 路由就变成新空间矩阵；
- 与调制量是否为 0 无关（Δ≡0 也照抄）；
- 两个矩阵都是 64×64，形状检查永远发现不了；
- 因为发生在每个 batch，扰动被 200ep 的训练放大成 1–2 pt 的"空转偏移"。

**因此 H-14 原解释（"浮点重算 1e-8 被混沌放大"）是错的，予以撤回。**

### 1.1 为什么不是浮点问题（决定性证据）

修复后新增零调制保护（`delta` 全 0 时在写 buffer 之前返回），再做三路 2-task 冒烟：

| run | 控制器 | 配置 | (0,0) | (1,0) | (1,1) |
|---|---|---|---|---|---|
| `smoke_off_new` | **修复版** | `GLIA_GLIAL=off` | 88.70000243 | 73.60000014 | 57.30000138 |
| `smoke_off_old` | 修复前 `3668a1e2` | `GLIA_GLIAL=off` | 88.70000243 | 73.60000014 | 57.30000138 |
| `smoke_null_new` | **修复版** | `GLIA=A, λA=0`（真空转） | 88.70000243 | 73.60000014 | 57.30000138 |

- `off_new` vs `off_old`：**3/3 逐位相同，max|diff| = 0.0** → 修复没有碰 P0 路径；
- `null_new` vs `off_new`：**3/3 逐位相同，max|diff| = 0.0** → 空转偏移**归零**。

若偏移来自 `M + (1−M)·0` 的 1e-8 浮点差，不可能得到 bitwise 0；它只能来自被删掉的
`P_D.copy_(P_A)` 与无条件写回。**空转偏移的根因是坐标系覆盖，不是浮点。**

---

## 2. 修复（`lebt_controller.py`，md5 `97e5c91c`）

```python
delta, dA, dC = g.delta(self.U_new, h)
if delta is None:
    return
if not bool(torch.any(delta != 0)):      # ← 零调制：状态照常更新，路由一律不碰
    self.glial_skips += 1
    return
Meff = g.apply(self.M_A, delta)
self.P_A.copy_(((self.U_new * Meff) @ self.U_new.t()).detach())    # 新空间，U_new 重建
if self.U_old is None:
    return
dM = Meff - self.M_A
# 把新空间的改变投影回旧空间：diag(U_old^T · U_new diag(dM) U_new^T · U_old)
d_old = torch.diagonal(self.U_old.t() @ (self.U_new * dM) @ self.U_new.t() @ self.U_old)
Meff_D = (self.M_D + d_old.clamp_min(0.0)).clamp(0.0, 1.0)
self.P_D.copy_(((self.U_old * Meff_D) @ self.U_old.t()).detach())  # 旧空间，U_old 重建
```

要点：

1. **共享的是掩码数值，不是矩阵**；`shared` 与 `non-shared` 现在走同一条投影式，
   区别只在 `M_D` 的来源（`M_A` vs `ca_old/core/bridge`）。
2. 新增 `glial_writes` / `glial_skips` / `glial_dM_D_max` / `glial_coord_err` 审计字段，
   写入 `glial_diag` 的 JSONL，可直接看出"有没有写、写了多大、两个路由器差多少"。
   **读法**：`glial_coord_err` 记录的是**最后一次写入时** `max|P_D − P_A|`，
   所以 `writes=0` 时它必然为 0（表示"没写过"，不是"两个矩阵相等"）。
   修复后真实 run 的记录示例（`null_30_s1993`，task 4）：
   `glial_writes: 0, glial_skips: 2280, A_n_steps: 2280` ——
   胶质状态在更新（A 的捕获量 `A_sum_c` 持续增长），但路由一个字节都没动。
3. 官方 BiCyC 源码零改动；`GLIA_GLIAL=off` 路径连 `glial_step` 都不会进。

---

## 3. 控制器级测试（13 项，全 PASS）

`src/approach/test_controller_routing.py`，用**U_old ≠ U_new 的合成控制器**直接测不变量
（不再只测 `GlialMask`）：

| # | 检验 | 结果 |
|---|---|---|
| T1 | λ=0 时 `P_A`/`P_D` 逐位不变、`writes=0` | PASS |
| T1b | `glial=None`（off）逐位不变、`writes=skips=0` | PASS |
| T2 | `P_A` 由 `U_new` 重建（max\|err\|=0.0），且确实变化 | PASS |
| T3 | `P_D` 由 `U_old` 重建（max\|err\|=0.0） | PASS |
| T3 | `P_D` **不是**新基矩阵（gap=0.265）、**不是** `P_A`（gap=0.294） | PASS |
| T4 | A/D 路由 forward 输出与解析式一致，且两者不同（max\|diff\|=0.970） | PASS |
| T5 | `U_old==U_new` 退化时 `P_D==P_A`（公式自洽） | PASS |
| T6 | `glial_diag` 暴露路由审计字段 | PASS |

T3 的两个 gap 是关键：修复前它们必然为 0（因为 `P_D` 就是 `P_A`）。

---

## 4. 影响范围（哪些结论要改）

| 内容 | 是否受缺陷影响 | 处理 |
|---|---|---|
| **P0 / ours 主表（200ep、30ep）** | **否**。`GLIA_GLIAL=off` 不调用 `glial_step`；冒烟 3/3 逐位相同 | 表 1/表 2 的 ours 行**继续有效** |
| 官方 BiCyC / DPCR 基线 | 否（不经过插件） | 不变 |
| A1 / A1hi / A2 / C1 / C1b 的**绝对**指标 | 是（D 路由被污染） | 标注"修复前，D 路由污染"；不作绝对水平引用 |
| A1/C1b 相对空转臂的**差值** | 同受污染，但两侧同错 | 只能作"指示性"，不升级为结论 |
| H-14（空转=浮点） | 解释错误 | **撤回**，改为"坐标系覆盖" |
| H-15（空转改善保留） | 观测本身是 bug 路径的产物 | 保留为"bug 路径的观测"，**不得**作为机制灵感 |
| H-16（掩码平滑） | 由 H-15 反推 | **一并撤回**（原动机不成立） |

> 注：`GLIA_GLIAL=off` 的 P0 结果不受影响，这一点由三路冒烟的**逐位相同**直接证明，
> 不是推断。

---

## 5. 复现

```bash
# 控制器级不变量（CPU 即可）
cd /data/hxz/official_repro/BiCyc
PYTHONPATH=src CUDA_VISIBLE_DEVICES="" python src/approach/test_controller_routing.py

# 三路 2-task 冒烟（新旧控制器各一份源码树）
bash /data/hxz/official_repro/launch_ctrlfix_smoke.sh
```

原始证据：`evidence/smoke_fix/{off_new,off_old,null_new}.raw.txt`、
`evidence/ctrlfix/test_controller_routing.stdout`。
