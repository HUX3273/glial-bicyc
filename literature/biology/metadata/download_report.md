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
| B03 | Microglia-dependent regulation of fear memory extinction | Nat Neurosci 2026 | **部分**：完整摘要 + 全部 6 个主图图注 + 数据/代码声明 + 参考文献列表（文章 HTML）；**主文正文付费墙，未获得** | Zenodo 18976528 ✅（xlsx 数据 + rar 分析代码） | 部分（如实标注） |
| B04 | Control of Ca²⁺ signals by astrocyte nanoscale morphology at tripartite synapses | Glia 2023 | 作者版 PDF ✅ | ModelDB 266928 GitHub 镜像 ✅ (`fec195b`) | 完整 |
| B05 | Learning-associated astrocyte ensembles regulate memory recall | Nature 2025 | **部分**：完整摘要 + 主图图注 + Data availability（文章 HTML）；主文正文与 Code availability 未获得；PMC 作者稿被反爬拦截 | 无完整仓库（GSE254016 数据公开） | 部分（如实标注） |
| B06 | Tripartite synapses: astrocytes process and control synaptic information | TiNS 2009 | 作者个人版 PDF（UMN 托管，Wayback 快照）✅ | 无（经典综述） | 完整 |
| B07 | Long-term potentiation depends on release of D-serine from astrocytes | Nature 2010 | Europe PMC JATS XML ✅（开放） | 无（经典论文） | 完整 |
| B08 | Astrocytes Mediate In Vivo Cholinergic-Induced Synaptic Plasticity | PLOS Biology 2012 | PDF ✅ | 无（实验论文） | 完整 |
| B09 | Synaptic pruning by microglia is necessary for normal brain development | Science 2011 | **部分**：Zenodo 14444428 文件实为 SOM（方法+补充图）；正文付费墙、无 PMCID；已获完整摘要 | 无（经典论文） | 部分（如实标注） |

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

## 2026-12-13 补充：三篇受限论文的恢复与两级分类（Research Brain 指令）

### 两级分类体系（取代单一"必须有代码"口径）
| 类 | 纳入标准 | 论文 |
|---|---|---|
| **A. 可复现计算机制论文** | 作者代码或明确社区模型实现 | B01 Gong 2024（GitHub 官方）、B04 Denizot 2023（ModelDB 266928） |
| **B. 生物学机制原始证据** | 顶刊原始研究，正文与关键补充材料可获取；代码非必要条件 | B02 Dewa 2025（全文+官方分析仓库）、B03 Liu 2026（部分正文+全套官方补充材料）、B05 Williamson 2025（全文+GEO 数据）、B06/B07/B08/B09（经典机制论文） |

### 恢复结果
| # | 恢复动作 | 结果 | 正文 | Methods | 代码 | 数据 |
|---|---|---|---|---|---|---|
| B05 | E-utilities efetch PMC11924044 → JATS XML；GEO GSE254016 | **全文完整**（Results+Discussion+Methods）+ counts 矩阵 | **YES** | **YES** | NO（未确认） | **YES** |
| B09 | uff.br 机构存档正文 PDF；Zenodo SOM 定性为补充材料 | **正文完整**；SOM 与官方同内容（science.org 反爬已记录） | **YES** | **YES**（正文内）+ SOM | NO（无算法贡献，无确认实现） | 实验数据随文 |
| B03 | 官方免费入口全套：Reporting Summary + SourceData ×10 + 视频 ×5；Zenodo 文件定性 | 摘要/图注/ED/ReportingSummary/源数据完整；**主文叙述仍缺** | **PARTIAL** | **PARTIAL**（ReportingSummary 补齐设计级） | 分析脚本 YES（Zenodo，非模型代码） | **YES** |

### SHA256（关键恢复文件，截断 16 位）
- `c3c378073174f44f` B09_Paolicelli2011_Science_main.pdf (410105 B, uff.br 存档)
- `99a7a1c0f91c0cba` B05_Williamson2025_Nature_fulltext.xml (120342 B, EPMC-efetch)
- `b21127df8fb26e45` Liu2026_ReportingSummary_MOESM1.pdf (66793 B)
- `9113e602e5a433f8` GSE254016_Engram_counts.csv.gz (567082 B)

### 未决事项
1. B03 主文叙述段：待作者接受稿申请（通讯 paul.frankland@sickkids.ca）或馆际互借——
   涉及以用户身份对外发信，**需 Research Brain 确认署名与发信账户后执行**。
2. B03 Zenodo rar 的文件级清单：本地无 rar 解压工具，未展开（官方描述已定性）。
3. B05 作者代码：GitHub 检索未确认；保持"代码未确认"标注，不以 GEO 数据冒充代码。
4. B09 博士论文（Milan 存档）作为辅助阅读来源已记录，不与正式论文混同。
