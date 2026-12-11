# DECISION_LOG — 本轮决策记录

周期：2026-11-26。每条决策记录"依据 / 否决的替代 / 后果"。

| # | 决策 | 依据 | 否决的替代 | 后果 |
|---|---|---|---|---|
| D-01 | 以 `src/`（官方 81 个 .py + 插件 2 + `glial_mask.py` + 兼容层 2 + runner/test 2 = 88）为唯一代码真源 | 用户 2026-11-26 裁定"旧结果全部抛弃" | 沿用旧 `m_gslam.py` | v2 表格重跑，旧数字全部作废 |
| D-02 | 掩码调制写成 `M_eff = M + (1−M)·Δ` | 实测 `P = U diag(M) Uᵀ` 且 `M∈[floor,1]`，加法会破坏 PSD | `M_eff = M + λΔ`（可 >1） | 保证 `P` 仍是投影算子 |
| D-03 | A 的分配改为优先级归一化 + 硬容量 `q̂ = q/max(q)` | 首版 `Σq≈0.02` vs 池 4.0，**永不竞争**（`alloc/request=1.0`） | 保持原始 `q`；或 softmax | `losers=689`、`alloc/request=0.022`，竞争真实存在 |
| D-04 | C 的 θ 从 0.5 降到 0.2 重跑 | 8 维子空间在 64 维的随机投影基线 `r≈0.125`，θ=0.5 数学上不可能达到 | 保持 θ=0.5（C 永远空转） | `C_n_match` 从 0 → 1136（30ep） |
| D-05 | E0/机制实验一律加**空转臂**（同代码路径、Δ≡0） | 发现 `glial_step` 在 Δ=0 时仍重算 `P_A`，产生 +0.1~0.3pt（30ep）/ +0.28~1.82pt（200ep）偏移 | 只用 P0 作基线 | A1 的"增益"被判为噪声 |
| D-06 | EWC/LwF 用 compat 薄层跑通，不改算法 | 官方 `ewc.py`/`lwf.py` 与 BiCyC 版 `main_incremental` 有 3 处接口不兼容 | 改官方文件；或放弃 | 跑通但 30ep 不可比（欠拟合） |
| D-07 | EWC/LwF 不作为主表基线 | 30ep 得 24.49/9.59 与 28.01/14.86，远低于论文 200ep 的 30.9/31.9 | 直接并列 | 主表仍以 BiCyC/DPCR 为准 |
| D-08 | SDC 标记为"不可跑" | `sdc.py` 缺 `approach/learning_approach.py` | 自己补一个（会引入不可比） | 引用论文数字 |
| D-09 | 200ep 的 A1/C1b/null 补第二 seed | 30ep 的噪声地板已量化，200ep 的空转偏移更大，单 seed 无法判定 | 只跑 s1993 | 交付时能给出双 seed 结论 |
| D-10 | 不实现微域（B）与 C2/A3 消融 | 主效应为零时消融无解释力；`align=0.325` 说明谱域不能当微域 | 按 Brain 6 配置全做 | 明确写入"未完成" |
| D-11 | 空转偏移**不**作为机制灵感，仅作判定基线 | 偏移量级 1e-8，经长训练混沌放大；参数化"平滑"与它无因果关系 | 据此提出"掩码平滑" | 明确写入报告：不可据此设计机制 |
| D-12 | 最终报告以"预算反转"为主线，而非 A/C | 预算反转是 2pt 量级、双 seed、双预算可复现；A/C 是 0.1pt 且不过噪声 | 以机制为卖点 | 建议下一轮转向保留路径 |
| D-13 | 打包前补齐逐 run 证据（25 run × raw_log/args/stdout），不只留 4 个 | 首版包内多数数字无法追溯，"任何数字可在一份记录内追溯"是用户硬要求 | 只补报告文字 | 包体从 99KB → ~1.3MB，但 `verify_all_runs.py` 可离线重算全部表格 |
| D-14 | 交付代码以**服务器运行版**为准，而非本地最新版 | 自查发现 `glial_mask.py` 本地 `3aa56fce`（仅加审计字段、从未参与 run）≠ 服务器 `43465cf4`（17 个 run 实际使用） | 交本地版（会导致"代码与结果不对应"） | 交付 `43465cf4`，并在服务器重跑 13 项单元测试 ALL PASS；`dC_nz_mean` 字段缺失反证所有 run 用的都是它 |
| D-15 | DPCR 的 Forget/task0 留空而不推算 | DPCR 只打印每任务均值，无 task×task 矩阵 | 用 A_last 与某条曲线反推 | 明确标注"不可得"，避免构造数字 |
| D-16 | **撤回** H-14 的"浮点扰动"解释，改判为 `shared=1` 分支的坐标系覆盖 | Brain 指出 `P_D.copy_(P_A)`：P_A∈U_new、P_D∈U_old；修复后空转与 off 逐位相同（3/3，max\|diff\|=0），浮点假说无法解释 bitwise 0 | 继续用 1e-8 解释 | `CODE_FIX_ROUTING.md`；H-14 解释改写，H-15/H-16 撤回 |
| D-17 | 修复方式：共享**掩码数值**而非矩阵；`ΔM_D = diag(U_old^T ΔP_A U_old)`，`P_D` 由 `U_old` 重建；Δ≡0 时在写 buffer 前返回 | 与 `shared=False` 已有的投影式统一；新增 15 项控制器级不变量测试 | 只在 shared 分支打补丁、保留矩阵复制 | 修复版 `97e5c91c`；零调制与 off 逐位等价 |
| D-18 | A/C 的**绝对**指标标记为"修复前、D 路由污染"，**不重跑、不调剂量** | Brain 裁决：A 已有充分负面证据，C 属"未有效验证"而非无效；重跑 A/C 不是当前最高价值 | 立刻重跑全部 A/C | 表中保留并加注；结论只作"指示性" |
| D-19 | 下一轮主线改为 **D1（`shared=0` 独立旧空间掩码）**，先 30ep 单 seed 筛选，过阈值才上 200ep 双 seed | P0B3 的缺口是 task0 保留 −20.45，而 `shared=1` 时 `M_D = M_A`，旧空间没有自己的结构 | 继续调 A/C 组合 | 判据：task0 最终保留 +2pt、A_last 不降、cur9 不明显损失 |

| D-20 | 第 4 轮主线：实现 Brain 的 ECAF（Fisher 判别子空间 + 类别级捕获 + PSD 有界 D 算子 + engram 拓扑） | Brain 的机制判断：P0B3 保护的对象错了（协方差能量 ≠ 判别价值），且 D/C 路线已到解释上限 | 继续 `core_D` / `floor_D` 剂量扫描 | `ECAF_DESIGN.md`；默认关闭，P0B3 可复现 |
| D-21 | D 路基掩码**不在** U_old 上做逐模 profile，而是直接建在 Fisher 基：`P_D^0 = floor·I + (1−floor)·Π_F` | 实测：一个 5 维子空间投影到 64 个协方差模上必然摊平，90% 累计落在 43/64 模，等价于保护三分之二的空间（`ECAF_DESIGN.md §2`） | 沿用逐模 `_consolidation` | 见 D-21 的代价：D 路总剂量从 trace≈45 降到 8–17，因此必须加剂量匹配对照 |
| D-22 | 加 **剂量匹配对照臂** `ecaf_sham`（同样 K_F、同样 floor，但按方差选模） | 否则无法区分"判别结构"与"D 路运输变少"；实测两者差 1.26 A_last / 3.10 task0 / 9.90 cur9，结构确有效应 | 只跑 ECAF vs D1 | 本轮最关键的归因证据 |
| D-23 | `L_engram` 同时加在 `_distill_routed` 与 `_adapt_routed` | 最终搬运的旧原型由 `_adapt_routed` 重训 adapter 产生，只约束前者会在重训时被覆盖，A 路因果链断裂 | 严格按指令只加在 `_distill_routed` | 结果：`fe−f` = −0.01（因为 A 路 mask 本轮未动，约束的是没被扰动的量） |
| D-24 | 捕获用**有界 EMA**（α=1−ρ_a）作为默认，另开 α=1 饱和型诊断臂 | α=1 时 `a_c` 稳态放大 100 倍，需靠 G 的 λ_max 归一化收住；有界型更符合"捕获强度有上限"的读法 | 直接 α=1 | 实测有界型 `a_max=0.006`、增益 0.013（等于没开）；α=1 增益 1.2–1.7。两种都留档 |
| D-25 | v1→v2 代码在**批中**替换（7 个臂用 v1，α 臂用 v2） | 已验证对 α=1−ρ_a 逐位等价（v1 的 clamp 在 a_max≤0.018 下从未生效），且 GPU 空闲 | 等 7 个臂跑完再改 | 交付里同时记录两版 md5 与 12 行 diff（`ECAF_RESULTS.md §7`） |

| D-26 | 第 5 轮按 Brain 指令实现 ECAF-R：D 路后验 KL、旧 cycle 关系化、A 路高斯支持域、`covs_raw` 坐标修复 | Brain 判断"保护对象错了"，且指出 Fisher 统计量跨任务坐标不一致 | 直接跑 main200 | `ECAFR_DESIGN.md`；全部默认关闭 |
| D-27 | 后验加**自动温度** τ（每任务 median 跨类 logit 离散度） | 无温度时后验在 64 维上饱和：logit 跨度 ±6046、0.5σ 扰动后 \|p−q\|=0、KL 与梯度精确为 0 | 按公式 τ=1 硬跑 | 自动 τ 下 KL≈0.05、梯度可用（0.037） |
| D-28 | engram 损失的 D 冻结方式：「网络输出 detach + 保留路由几何 (I−P_D)」 | 等价于冻结参数但保留对输入的梯度，省一次反传 | 冻结整个 D_g（梯度会断） | `ECAFR_DESIGN.md §2.B` |
| D-29 | 失败后**不调参**，先量化损失/梯度量级再决定 | 结果全崩时"再调 λ"等于猜；测量显示 KL/MSE 梯度比 0.84、eng/mse 0.21，不是强度问题 | 直接扫 λ | 加性/降权两个修正臂由测量直接推出 |
| D-30 | 交付里**撤回**"搬运可分性两者相同"的早期论据 | 2-task 冒烟的 adapter 只训 1 epoch，0.56 是欠训练造成的；30ep 健康值是 0.99→0.68 | 保留该论据 | `ECAFR_RESULTS §3.2` 明确标注撤回 |

| D-31 | 第 6 轮按 Brain 指令实现 ECAF-R2：修冻结 D 的输入 Jacobian、A 路改 W2 分布传递 + 类间二阶矩 | Brain 判定第 5 轮失败源于"目标只约束类别身份"与 D 冻结语义错误 | 继续调 `λ_eng` | `ECAFR2_DESIGN.md`；独立开关 `GLIA_ECAFR2*`，历史实现不动 |
| D-32 | 后验加自动温度 τ（每任务 median 跨类 logit 离散度）；`gauss_stats` 加 jitter 阶梯 | 64 维后验饱和（KL 与梯度精确为 0）；搬运后协方差可能秩亏（`fullF` 崩于 cholesky） | 手工调 τ / 固定 jitter | 已有单测覆盖（§7、§8） |
| D-33 | 把 `ecafr_drel`/`ecafr_dadd` 合并成显式 `ecafr2_dmode ∈ {mse,add,kl}` | 第 5 轮两个开关同时打开时，`drel` 先命中，实际跑的是替换而非加性 | 保留隐式优先级 | `ecafr2_d` 与第 5 轮 `dadd` **五项指标逐位相同**，证明重构行为保持 |
| D-34 | 失败后不加新臂调参，先加**搬运审计**（`sep_all`/`hit_old`/`proto_shift`）定位 | 第 5 轮的教训：全崩时调 λ 等于猜 | 直接扫 λ | 审计直接否掉了"被新类吃掉"这一看似合理的解释 |
| D-35 | 因探针闸门 bug（`ecafr_probe_once` 只认 `self.ecafr`）没拿到梯度比，补跑 `probe_r2b` | 梯度比是"是不是权重问题"的唯一直接判据 | 用间接论证代替 | 闸门已修为 `ecafr or ecafr2`；`probe_r2b` 与 `ecafr2_a` 同配方，可同时作 v5 行为中性检验 |

| D-36 | 探针闸门 bug 修好后**补跑** `probe_r2b`（同 `ecafr2_a` 配方），而不是用间接论证代替梯度比 | 梯度比是「是不是权重问题」的唯一直接判据；且补跑同时可作 v5 行为中性检验 | 用损失量级间接推断 | 拿到 `\|g_dist\|/\|g_pair\|=1.34`；且 r2b 与 r2a、ecafr2_a 五项指标逐位相同 ⇒ v3/v4/v5 三版等价 |

| D-37 | README 增加「全部实验结果」两张表（30ep / 200ep），由 `scripts/all_results.py` 从 `evidence/**/raw_log` 统一重算 | 之前各轮数字散落在 6 份文档里，读者无法在一个地方比较、也无法确认口径一致 | 手工汇总 | 63 run / 3391 点；双 seed 臂给均值行 + 逐 seed 明细 |
| D-38 | 剔除 `null_200_s1993/s1994` 不作为独立臂 | 盘点发现它们与 `c1b_200_*` **55/55 个评测点完全相同**（s1994 的 raw_log md5 也相同）⇒ 同一次运行被复制成两个目录。第 3 轮「200ep NULL 零效应对照」因此不成立 | 继续按两臂列出（会被误读为「NULL 与 C1b 同效」） | 30ep 上两者不同（1/55 相同），故 30ep 表保留 NULL；剔除理由写进 README 表 B 下注 |

| D-39 | 结果表**只收双 seed 臂**；单 seed 臂降级到「C. 单 seed 臂」归档区，不参与比较 | 用户指令；且单 seed 的 seed 间极差可达 3.5（task0），混在一起必然被当成可比较结果 | 保留单 seed 行并标注 | 主表 30ep 12 臂 / 200ep 7 臂；归档 24 个单 seed 臂 |
| D-40 | DPCR 从 `evidence/dpcr/*.log` 自己解析，不引用此前流传的 DPCR 数字（53.97/45.58） | 那些数字无法从归档日志复现：本仓日志重算 30ep = 53.56/42.91、200ep = 63.34/49.27（或 58.56/43.82） | 沿用旧数字 | 解析以 `mean(blocks)==total` 自校（最大差 0.005） |
| D-41 | 200ep 的 `c1b_200_*` 与 `null_200_*` 四个目录**全部剔出主表** | `glial_diag` 显示两者 `dM_n_changed_mean = 0`（都没改动掩码）⇒ 两个不同机制在 200ep 都空转、构成同一有效配置；且 s1994 侧只有一份 raw_log 被复制到两个目录 | 二选一保留 | 30ep 上两者不同（1/55 相同），故 30ep 的 NULL 行保留 |
| D-42 | 新增 `scripts/audit_tables.py`（7 项检查）并产出 `TABLE_AUDIT.md` | 表格数字此前只靠「脚本生成」这一句口头保证；用户要求重新审计 | 人工抽查几行 | A1–A7 全通过；A3 登记了 4 组「正常逐位相同」、2 组「缺陷性相同」 |

| D-43 | 第 7 轮实现 ECAF-R3：pairwise 关系 + 持久 `J*` + 成对捕获 + 关系损失 | Brain 裁决停止 R2 的 W2 路线，改为直接控制读出几何 | 继续调 W2/λ | `ECAFR3_DESIGN.md`；独立开关，历史实现不动 |
| D-44 | `J*` 用**采样**估计且 `refsamp == nsamp` | 解析参照使 `J^A` 系统性偏高（S=64,n=128 时 +121%），会让"缩协方差"成为降损失捷径 | 解析参照 | identity A 损失 0.353 → 0.0036；代价是平坦采样地板 |
| D-45 | 关系损失**每 4 batch** 一次 | 单次 25 ms 且由 kernel 启动开销主导，每批算会把任务从 2.2 min 拉到 13 min | 每批 | 每任务更新 1900 → 475 次；这是 §6 候选 2（梯度稀释）的来源 |
| D-46 | `covs_raw` 同步升为无条件 | Brain §7D | 继续用开关 | 必须重跑基线；旧 D1 行不可直接比 |
| D-47 | 修 `capture_to_D` 门控并把量级写进报告 | Brain §2 指出 | 只改代码不量化 | 实测 +0.105 tr（1%），不足以解释 R2 |
| D-48 | 本轮两处探针缺口**如实登记**而不是补跑掩盖 | `r3_edge` 因未注册键被丢弃；`g_edge/g_pair` 因闸门未含 `ecafr3` 未触发 | 补跑 8 个臂 | 已修代码；缺口写进 `ECAFR3_RESULTS §7` 偏差 7–8 |

## 未决 / 进行中

1. **D1 筛选已完成**（fd005：A_last 41.870/41.420，task0 41.20/44.70）。
   第 4 轮 ECAF 的结论与待裁决项见 `ECAF_RESULTS.md §8`。
2. `shared=0` 是否最终作为默认：需 D1 结果 + 200ep 双 seed 才可决定（会改变全部历史可比性）。
3. checkpoint：stage 3 起用官方 `--save-models`（每 task `models/task{t}.ckpt`），
   支持双评估器复核；历史 run 仍是缺口。
4. A/C 是否在**修复后**重跑：按 Brain 裁决暂停；若未来重启，必须重跑而非沿用旧数字。

| D-49 | 下一轮先冻结并执行 R1-FULL：官方 BiCyC 全预算复现 → T05 同预算、同数据、同 seed 对照 | T05 30ep 优势尚未在官方 200ep/TrivialAugmentWide/10% validation 协议下验证；历史 run 配置混杂 | 继续 R1-S7 或机制实验 | 分支 full-budget-repro-v1；官方 200ep/task + adapter 100ep/task，seeds 0–4；先官方全部通过再跑 T05；src tree 与 data/runtime preflight 锁定 |


## 2026-12-12 — H6-TEMA1B closed after minimal smoke

The authorized P0/P1 seed-0 30ep/task smoke completed 4/4 runs. The candidate passed its structural runtime audit but lost to same-commit H6 on A_last, A_inc and paper F_last in both protocols. Task 0 improved +5.6 pp, while all 18 non-task-0 task accuracies declined. Decision: structural repair succeeded, performance objective failed; close TEMA1B and do not expand to three seeds, P2/P3, 200ep or autoresearch. See `H6_GENERALIZATION/RESULTS_H6_TEMA1B_SMOKE_20261211.md`.
