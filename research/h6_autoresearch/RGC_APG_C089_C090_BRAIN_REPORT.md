# RGC-APG 手动科研 10ep 结果报告（C089 / C090）

- 手动科研请求：`MR-20261228T064421Z-c19005` — "RGC-APG（版本绑定：tracker_version × batch parent 算子快照）工程验证与 10ep"（`auto_resume=true`，本轮完成后已 `completed`）
- 派发任务：`evolve_C089_01_14c29a5c`（双候选 bundle，C089 / C090）
- 科学父基座：`3e2b5361`（C074，H6-AR foundation）；候选基线：`a0337b1e`（harness sync `7dd1e2a8`）
- 实验：10ep seed0，P0 / P3，`gate_policy=v3_strict`，对照 **B0-H6WEIGHT**；按手动要求**未运行 30ep / 200ep**
- 证据分支：`evidence/RGC-APG-C089-C090-10ep`（基于 `evidence/FG-CBW-audit` `4c089a9c`，同分支含 C074/C076/C087/C088/C082 数据）

## 1. 10ep Gate 结果（seed0，vs B0-H6WEIGHT）

| 候选 | 机制 | 协议 | d_A_inc | d_A_last | d_F_last (正=少遗忘) | 终态覆盖 | 门槛 | 裁决 |
|---|---|---|---:|---:|---:|---:|---:|---|
| C089 `909cf745` | RGC-APG（版本绑定） | P0 | +0.7349 | +1.75 | +1.69 | **7/10** | 8/10 | — |
| C089 | | P3 | +0.8893 | +1.60 | +0.37 | **15/20** | 16/20 | **ALGORITHM_GATE_FAILED** |
| C090 `ad5b29e2` | SPTR（边界传输 SNR 保持惩罚） | P0 | +0.6819 | +1.79 | +1.48 | **8/10** | 8/10 | — |
| C090 | | P3 | +0.8685 | +1.55 | +0.04 | **14/20** | 16/20 | **ALGORITHM_GATE_FAILED** |

- **C089**：六项 signed deltas 全正；仅覆盖率未过（P0 差 1 个任务、P3 差 1 个任务）。
- **C090**：六项 signed deltas 全正；P0 覆盖率达标，P3 14/20 差 2 个任务；P3 `d_F_last` 仅 +0.04。
- 两候选均 `stage10_failed`，**未进入 30ep / 200ep**；无 runtime crash，2/2 cell `rc=0`。

## 2. 逐任务（vs B0-H6WEIGHT，seed0）

C089：
- P0：mean D/I/R = **+1.750 / −0.290 / +2.040**；D<0 任务 t5、t7、t9；覆盖 7/10。
- P3：mean D/I/R = **+1.600 / +1.100 / +0.500**；D<0 任务 t8、t13、t14、t17、t19；覆盖 15/20。

C090：
- P0：mean D/I/R = **+1.790 / +0.100 / +1.690**；D<0 任务 t5、t9；覆盖 8/10。
- P3：mean D/I/R = **+1.550 / +1.480 / +0.070**；D<0 任务 t1、t5、t10、t13、t14、t19；t11 D=0（并列，不计覆盖）；覆盖 14/20。

逐任务完整表（B0终态/候选终态/Δ终态/B0即时/候选即时/Δ即时/ΔR）：
- C089：`candidates/C089/10ep_full/matrices/taskwise_report.md`
- C090：`candidates/C090/10ep_full/matrices/taskwise_report.md`
- 机器可读：同目录 `taskwise_decomposition.json`（定义：`I`=对角即时差，`D`=I+R 终态差，`R=P_C−P_B` 相对对角→终态优势，**不是 recovery、不是官方 F_last**；官方 `F_last` 为 peak→final 遗忘，单独上报）。

## 3. 机制遥测（运行时 `diag/apg_s0.jsonl` 聚合，详见各 `mechanism_summary.json`）

### 3.1 C089 RGC-APG：版本绑定机制按设计工作，但梯度实际作用很小

- **版本绑定/一致性（全部通过）**：P0 共 640 个 routed batch（列）/ P3 980 个；`rgc_version_mismatches = 0 / 0`；逐 batch `rgc_version_match=1` 全部；最大合成算子对称误差 `rgc_C_symerr` = 2.77e-16。
- **APG 门控限制**：H6-AR 配置 `GLIA_APG_START_TASK=6`（fixed onset），t<6 时 APG 路由通道直接返回 identity。RGC 窗口 t<6 仍在观察（`h6_rgc_window_install` 正常安装并递增 version），但没有任何 batch 实际绑定：**绑定批次仅出现在 t6–t9（P0，4 任务）与 t6–t19（P3，14 任务）**；P0 另有 40 个 parent-only batch、P3 140 个。
- **强度量级**：`rgc_gamma` 均值 0.459（P0）/ 0.502（P3），最大 0.682 / 0.755；`rgc_H_cond` 最大 2.63 / 3.73；实际路由的 CE 特征梯度余弦（前→后）均值 0.9836 / 0.9784，范数比均值 1.0244 / 0.9893（几乎不变）。
- **关键定量事实**：被严格保留（H=I）的可靠 split-half Fisher 共识子空间 D，只承载 routed CE 梯度能量的 **4.48% （P0） / 2.00% （P3）**；剩余 ~95.5% / ~98.0% 能量在 R 子空间上被 H 与父算子共同作用。也就是说，RGC 与 C087（AR-APG）类似，所“保护/释放”的方向在 CE 梯度能量上本就占比很小；叠加 t≥6 的 APG 门控，10ep 行为与父基座差异被压到很窄，gate 在 coverage 边缘失败。

### 3.2 C090 SPTR：10ep 时多数任务的 transport 并未造成相对类内膨胀

- P0：9 个任务事件（t1–t9）；`c090_snr_ratio_mean` 0.837–1.033（均值 0.929），`ratio_max` 最大 1.180；仅 t7、t9 的 ratio_mean > 1；`pen_mean` 平均 4.20e-04。
- P3：19 个任务事件（t1–t19）；`ratio_mean` 0.530–1.034（均值 0.910），`ratio_max` 最大 1.380；仅 t8、t10、t15、t18 的 ratio_mean > 1；`pen_mean` 平均 2.00e-03（最大 5.9e-3，t8）。
- 多数任务 `within_scale_mean < between_scale_mean`（ratio<1，即当前边界 refit 平均在**收缩**而非膨胀相对类内散布），惩罚项接近 0、仅在少数任务上激活，因此机制在 10ep 近乎惰性；与 C076 200ep 的长程膨胀证据（within ~13x vs between ~1.6x）并不矛盾——10ep 窗口尚未进入长程膨胀阶段。

## 4. 与最近候选的横向对照（10ep seed0，vs B0-H6WEIGHT）

| 候选 | 机制 | P0 A_inc / A_last / F_last / 覆盖 | P3 A_inc / A_last / F_last / 覆盖 | 10ep 裁决 |
|---|---|---|---|---|
| C074 | H6-AR foundation | +0.767 / +1.99 / +1.74 / **8/10** | +0.924 / +1.78 / +0.68 / **16/20** | STAGE_PASSED |
| C082 | GBLS（协方差迹规范） | +0.736 / +1.78 / +1.68 / **8/10** | +0.896 / +1.51 / +0.44 / **16/20** | STAGE_PASSED（30ep 失败） |
| C087 | AR-APG（Fisher 子空间释放） | +0.734 / +1.79 / +1.65 / 7/10 | +0.949 / +1.71 / +0.53 / 13/20 | FAILED |
| C088 | AQW（类内协方差预条件） | +0.700 / +1.66 / +1.67 / **8/10** | +0.911 / +1.54 / +0.63 / 15/20 | FAILED |
| **C089** | **RGC-APG（版本绑定）** | +0.735 / +1.75 / +1.69 / 7/10 | +0.889 / +1.60 / +0.37 / 15/20 | FAILED |
| **C090** | **SPTR** | +0.682 / +1.79 / +1.48 / **8/10** | +0.868 / +1.55 / +0.04 / 14/20 | FAILED |

观察：C074 及其上叠加的各类 CE 通道产物（C082/C087/C088/C089/C090）在 10ep seed0 的六项 signed deltas 都同量级为正（d_A_inc ≈ +0.68..+0.95，d_A_last ≈ +1.5..+2.0，d_F_last ≈ +0.04..+1.7），gate 的分野集中在 **1–3 个薄任务的 coverage**；本轮的 C089/C090 也落在同一边界带。

## 5. 裁决与边界

- C089（RGC-APG）与 C090（SPTR）均 **10ep `ALGORITHM_GATE_FAILED`**，未晋级 30ep / 200ep，未做任何 200ep 推断。
- **RGC 的工程/因果版本绑定已被实测验证**（0 version mismatch、0 routed mismatch、每 batch snapshot version 匹配、causal 统计写入在 optimizer/APG 更新之后）；本轮失败不在实现/版本错配，而在 **10ep 行为预测（六项正 + 覆盖≥80%）未达成**：其可作用窗口受 APG onset `t≥6` 限制，且可靠判别子空间 D 只占 routed CE 梯度能量 2–4.5%。
- **SPTR 的 10ep 机制预测不成立**：绝大多数任务 `ratio_mean<1`（相对类内收缩），惩罚近零；10ep 下该机制近乎惰性。长程（200ep）的 within-class 膨胀若需验证，必须实际跑到长程，不能由 10ep 外推。
- 两者均属"整体指标小幅为正、但覆盖不达标"的同一类别；与历史 C087/C088 结论一致（见 frontier / RESEARCH_KNOWLEDGE）。

## 6. 文件地图（同分支 `evidence/RGC-APG-C089-C090-10ep`）

- `research/h6_autoresearch/candidates/C089/10ep_full/README.md` — C089 入口（代码/矩阵/遥测/机制清单）
- `research/h6_autoresearch/candidates/C089/10ep_full/code/` — `C089_code_and_docs.tar.gz`（src/tests/fsccl74/tools/autoresearch/research 全树）、`C089_scientific_only.patch`、`C089_vs_base_a0337b1e.patch`、`identity.txt`
- `research/h6_autoresearch/candidates/C089/10ep_full/matrices/` — `result.json`、`report.md`、`taskwise_decomposition.json`、`taskwise_report.md`、`diag_counts.json`
- `research/h6_autoresearch/candidates/C089/10ep_full/telemetry/{P0,P3}/seed0/` — `diag/{apg,lebt,pgq,pgq_eval}_s0.jsonl` + `env/run_record/summary/identity_audit/telemetry/config_hash/effective_config/source_manifest/runtime_identity`
- `research/h6_autoresearch/candidates/C089/10ep_full/mechanism_summary.json` — 逐任务 RGC 遥测聚合（window installs/绑定/版本匹配/能量/cos/norm）
- `research/h6_autoresearch/candidates/C089/10ep_full/telemetry_inventory.json` — 文件 SHA-256/大小/行数
- 同构路径 `candidates/C090/10ep_full/` — C090 全部数据（`mechanism_summary.json` 为 SPTR 逐任务 ratio/penalty 聚合）
- 代码分支：`ar/C089-10ep` @ `909cf745dcc3`，`ar/C090-10ep` @ `ad5b29e22730`
