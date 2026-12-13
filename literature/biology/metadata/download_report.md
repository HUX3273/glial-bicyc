# 生物学机制文献层 — 下载报告（2026-12-13）

## 概览

按 Research Brain 2026-12-13 指令补充的"生物学机制启发"文献层。聚焦可映射到项目核心问题
（H6 跨协议泛化：长期状态记忆、条件化调节、保持与重塑）的胶质细胞机制。
筛选口径：近年（2023–2026）优先 + 开山之作不限年；Nature/Science/Nat Neurosci/PLOS 系为主；
代码条件 = 作者公开代码 / Zenodo / ModelDB，实验分析代码与可运行模型分开标注。

## 下载结果（9 篇正文全部可读，3 个代码仓库）

| # | 论文 | 期刊·年 | 正文 | 代码 | 状态 |
|---|---|---|---|---|---|
| B01 | Astrocytes as a mechanism for contextually-guided network dynamics and function | PLOS Comp Biol 2024 | PDF + PMC XML ✅ | GitHub 官方仓库 ✅ (`192a67f`) | 完整 |
| B02 | The astrocytic ensemble acts as a multiday trace to stabilize memory | Nature 2025 | PDF (54MB, OA) ✅ | GitHub 官方仓库 ✅ (`ffee709`) | 完整 |
| B03 | Microglia-dependent regulation of fear memory extinction | Nat Neurosci 2026 | Nature 全文 HTML ✅（含 Methods） | Zenodo 18976528 ✅（xlsx 数据 + rar 分析代码） | 完整（出版方 PDF 付费墙，已如实标注） |
| B04 | Control of Ca²⁺ signals by astrocyte nanoscale morphology at tripartite synapses | Glia 2023 | 作者版 PDF ✅ | ModelDB 266928 GitHub 镜像 ✅ (`fec195b`) | 完整 |
| B05 | Learning-associated astrocyte ensembles regulate memory recall | Nature 2025 | Nature HTML（摘要+Results 级正文；Methods 访问未验证） | 无完整仓库（GSE254016 数据公开） | 部分（如实标注） |
| B06 | Tripartite synapses: astrocytes process and control synaptic information | TiNS 2009 | 作者个人版 PDF（UMN 托管，Wayback 快照）✅ | 无（经典综述） | 完整 |
| B07 | Long-term potentiation depends on release of D-serine from astrocytes | Nature 2010 | Europe PMC JATS XML ✅（开放） | 无（经典论文） | 完整 |
| B08 | Astrocytes Mediate In Vivo Cholinergic-Induced Synaptic Plasticity | PLOS Biology 2012 | PDF ✅ | 无（实验论文） | 完整 |
| B09 | Synaptic pruning by microglia is necessary for normal brain development | Science 2011 | PDF（Zenodo 14444428）✅ | 无（经典论文） | 完整 |

## 已核验的代码事实

- **B01** `lukegong20/Neuro-astrocyte-networks-and-Multi-armed-bandits`：论文 Data Availability 明示；
  含 `NeuAstro_algorithm.py`、`RNN_bandit_algorthims.py`、`Traditional_bandit_algorithms.py`、
  `Bernoulli_bandits_generator.py`、示例 notebook。RNN-astrocyte 网络带 GLIA 可运行。
- **B02** `Jun-Nagai-Lab/Dewa-et-al`：全脑 Fos 成像分析（Rmd）、纤维光度 cAMP/AstroCa 分析（ipynb）、
  scRNA-seq 预处理。R 分析代码，非模型代码。
- **B03** Zenodo `18976528/18976529`：`Liu et al Nature Neuroscience 2026.xlsx`（413KB 图级原始数据）
  + `Microglia_Engram_Analyis_2026.rar`（5.2MB，cellpose 标签过滤与数据处理的 Python 脚本）。
- **B04** ModelDB `266928`（GitHub 镜像）：STEPS 反应扩散仿真（`ip3r_model_mesh.py`、`3d_bleaching.py`、
  三角网格 `.inp`）。可复现的机制仿真模型。

## 技术注记

- 服务器完全断网，全部下载在本机完成后随仓库同步（bundle）到服务器。
- B06 的 PDF 令本地 workbuddy-pdf 渲染器段错误，改用 TeX Live 自带 poppler `pdftotext` 成功提取。
- B03/B05 的出版方 PDF 受付费墙保护；B03 正文完整以 Nature HTML 形式取得并如实标注来源。
- 清单与逐篇笔记见 `literature_manifest.csv` 与 `literature/notes/bio/`。
