# B03 — Liu, Wo, Kramer, et al. & Frankland (2026). Microglia-dependent regulation of fear memory extinction

- **期刊/状态**：Nature Neuroscience 29:1615–1624（2026-05-04 在线；DOI 10.1038/s41593-026-02286-0；
  PMID 42082816）
- **⚠️ 分类（2026-12-13 修正，Research Brain 指令）**：**B 类（生物学机制原始证据）**——
  实验生物学论文；Zenodo 资源 = **分析脚本与原始数据**（非模型代码），不满足"可复现计算机制"条件。
- **材料（2026-12-13 补齐，全部官方入口）**：
  - 摘要 + 全部 6 主图图注 + Extended Data 图注（Nature 文章 HTML）✅
  - **Reporting Summary（MOESM1）✅**——统计设计、样本量政策（2–3 批次 × 3–6 只/组、≥4 重复、
    伪随机分组、基因型/条件盲法、排除标准=病毒脱靶）、软件栈（Zeiss LSM880/ZEN、
    Neurophotometrics FP3002/Bonsai、FreezeFrame、IMARIS、Prism、R+PMCMRplus、
    DeepLabCut、GuPPy、sklearn、自研 Python 脚本过滤 cellpose 小面积标签）
  - **Source Data MOESM7–16 ✅**（10 个 xlsx，多工作表图级原始数据，本地已验多表结构）
  - **补充视频 MOESM2–6 ✅**（5 个 mp4，共 ~173MB）
  - Zenodo 10.5281/zenodo.18976529 ✅：`Liu et al Nature Neuroscience 2026.xlsx`（413KB 图级源数据）
    + `Microglia_Engram_Analyis_2026.rar`（5.2MB，**cellpose 标签过滤与数据处理的自研 Python 脚本**
    ——Zenodo 官方描述定性；本地无 rar 解压工具，脚本文件级清单未展开，如实标注）
  - **主文正文（Results/Discussion/Methods 叙述）：仍未获得**（付费墙；无 PMCID；无预印本）。
    后续合法渠道：作者接受稿申请（通讯 Paul W. Frankland, paul.frankland@sickkids.ca）/
    馆际互借——已列为待办，**在拿到 Methods 前不对实验条件与可复现性下确定性结论**。
- **阅读覆盖**：摘要逐字、6 主图图注逐条、Extended Data 图注、Reporting Summary 逐段、
  参考文献列表；主文叙述段未读（如实标注）。

## 1. 研究问题（摘要逐字）
恐惧记忆的**消退学习**中，除神经元机制外，小胶质细胞是否、如何参与 engram 的沉默与重塑？

## 2. 核心答案（摘要+图注+Reporting Summary 事实）
1. 消退期间小胶质被**经验与活动依赖地**募集到 DG 区恐惧 engram 神经元的胞体与树突
   （Fig.1 消退募集；Fig.2 经验/活动依赖性）。
2. **两种相互作用、两种后果**：胞体接触 → engram 神经元**瞬时沉默**（抑制募集 ⇒
   engram 反应性下降减弱、消退变慢，Fig.3）；树突接触 → **补体信号标记的突触吞噬与
   engram 重塑**（阻断 engram 内补体信号 ⇒ 重塑阻止、消退变慢，Fig.4）。
3. **Kv2.1 通道**是小胶质-神经元接触结构的聚集位点（Fig.5：DG 区 Kv2.1 功能操作）。
4. Fig.6 = 作者的整体机制模型。
5. 方法级事实（Reporting Summary）：行为数据 FreezeFrame + 盲法评分；钙光纤记录
   Neurophotometrics + GuPPy 分析；图像 IMARIS 三维重建 + 自研 Python 过滤
   cellpose 标签；多批次重复 + 组间盲法。

## 3. 方法设计经验
- **同一募集事件、两个亚细胞位点、两种可分离后果**（沉默 vs 重塑）——用位点特异干预解耦。
- **标记限定在承载记忆的载体内**（engram 特异补体操作，非全局免疫操作）——
  干预必须限定在机制载体上。
- 消退（新记忆抑制旧记忆表达）与遗忘（旧记忆痕迹被改写）在设计中显式区分。

## 4. 对 H6 的可迁移机制（推论/新假设）
- **【静默 vs 重塑的两级动作】** 胞体沉默 = 可逆、不动结构；树突吞噬 = 有补体标记才执行的
  结构性重塑。映射：H6 统计量维护的两级形态——低证据时**静默保持**（可逆、不破坏统计量），
  高证据（慢状态×当前位移）时才**结构性更新**。C10 的凸组合正是这个两级结构
  （a_c≈0 = 静默保持，a_c→α = 结构更新）。
- **【补体 = 更新的"标记"必要条件】** 吞噬需要先被补体标记——对应：结构性统计更新前
  需要"该类统计量已失真"的显式标记（z_c 迹），标记是必要条件而非触发即执行。
- **【Kv2.1 位点】** 接触结构聚集在特定分子位点——对应：维护操作应有明确的插入点
  （我们的 `_adapt_routed` 统计维护层），而不是弥散地作用于所有路径。
- **【不可迁移】** 免疫/吞噬细节、DG 解剖无参数对应。
