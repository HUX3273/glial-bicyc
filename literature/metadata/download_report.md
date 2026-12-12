# Literature download report

Library root: `D:/Desktop/TWIBO-Astro/literature`

- Papers with a verified PDF and an official/community repository: **17 / 18**（#16 BEEF 的 PDF 未能取得，代码仓库已下载）
- Repositories cloned (full history unless noted): **16**
- PDFs are stored unmodified (sha256 in `literature_manifest.csv`); full text extracted to `text/` for reading.
- Venue evidence: landing page metadata (citation_*), OpenReview API (ICLR), Crossref (DOI) and the PDF's own first page.

## Per paper

| # | Title | Venue | PDF | Pages | Code | Repo (commit) | Status |
|---|---|---|---|---:|---|---|---|
| 1 | Two-Way is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning | ICLR 2026 | yes | 23 | official | BiCyc_ICLR2026 (`73c9717621`) | ok |
| 2 | Navigating Semantic Drift in Task-Agnostic Class-Incremental Learning | ICML 2025 | yes | 12 | official | MACIL (`5bb6bd0bb7`) | ok |
| 3 | Elastic Feature Consolidation For Cold Start Exemplar-Free Incremental Learning | ICLR 2024 | yes | 23 | official | EFC (`8c6b6eb66b`) | ok |
| 4 | EFC++: Elastic Feature Consolidation with Prototype Re-balancing for Cold Start Exemplar-free Incremental Learning | IJCV 2026 | yes | 24 | official | EFC (`8c6b6eb66b`) | ok |
| 5 | Exemplar-Free Generalized Analytic Continual Learning | NeurIPS 2024 | yes | 24 | official | GACL (`fc21369792`) | ok |
| 6 | DS-AL: A Dual-Stream Analytic Learning for Exemplar-Free Class-Incremental Learning | AAAI 2024 | yes | 9 | official | Analytic-continual-learning (`0afd6bf876`) | ok |
| 7 | Feature Calibration and Separation for Non-Exemplar Class Incremental Learning | CVPR 2024 | yes | 10 | official | FCS (`41a4175b03`) | ok |
| 8 | Exemplar-Free Class Incremental Learning via Preserving Class-Discriminative Structure | CVPR 2026 | yes | 10 | official | CDS (`a0db216866`) | ok |
| 9 | Class-Incremental Learning: A Survey | IEEE TPAMI 2024 | yes | 38 | official | CIL_Survey (`197fa86215`) | ok |
| 10 | iCaRL: Incremental Classifier and Representation Learning | CVPR 2017 | yes | 10 | official | iCaRL (`7a3d254da4`) | ok |
| 11 | Large Scale Incremental Learning | CVPR 2019 | yes | 9 | community | PyCIL (`f3509b8ca3`) | ok |
| 12 | Learning without Forgetting | ECCV 2016 | yes | 13 | official | LearningWithoutForgetting (`795176d490`) | ok |
| 13 | Prototype Augmentation and Self-Supervision for Incremental Learning | CVPR 2021 | yes | 10 | official | PASS (`8b799939e8`) | ok |
| 14 | ACIL: Analytic Class-Incremental Learning with Absolute Memorization and Privacy Protection | NeurIPS 2022 | yes | 13 | official | Analytic-continual-learning (`0afd6bf876`) | ok |
| 15 | FeTrIL: Feature Translation for Exemplar-Free Class-Incremental Learning | WACV 2023 | yes | 10 | official | FeTrIL (`e3b139ce84`) | ok |
| 16 | BEEF: Bi-Compatible Class-Incremental Learning via Energy-Based Expansion and Fusion | ICLR 2023 | **no** |  | official | BEEF (`2903601492`) | code-only(pdf failed): https://openreview.net/pdf?id=iP77_axu0h3 returned no PDF (403 challenge / TLS failure from this network) |
| 17 | A Model or 603 Exemplars: Towards Memory-Efficient Class-Incremental Learning | ICLR 2023 | yes | 35 | official | MEMO (`d261c11818`) | ok |
| 18 | Task-Adaptive Saliency Guidance for Exemplar-Free Class Incremental Learning | CVPR 2024 | yes | 10 | official | TASS (`8d727fff8e`) | ok |

## Repositories

| Repo | URL | Papers | Clone | Commits | HEAD date |
|---|---|---|---|---:|---|
| Analytic-continual-learning | https://github.com/ZHUANGHP/Analytic-continual-learning | #6,#14 | full | 38 | 2024-12-09T21:20:38+08:00 |
| BEEF | https://github.com/G-U-N/ICLR23-BEEF | #16 | full | 4 | 2023-05-25T11:34:54+08:00 |
| BiCyc_ICLR2026 | https://github.com/HXuSz11/BiCyc_ICLR2026 | #1 | full | 6 | 2026-06-23T21:42:04-04:00 |
| CDS | https://github.com/lambor9973/cds | #8 | full | 1 | 2026-03-10T22:07:32+08:00 |
| CIL_Survey | https://github.com/LAMDA-CL/CIL_Survey | #9 | full | 14 | 2024-11-07T10:00:57+08:00 |
| EFC | https://github.com/simomagi/elastic_feature_consolidation | #3,#4 | full | 41 | 2026-09-29T09:14:41+02:00 |
| FCS | https://github.com/zhoujiahuan1991/CVPR2024-FCS | #7 | full | 6 | 2025-04-18T19:38:06+08:00 |
| FeTrIL | https://github.com/GregoirePetit/FeTrIL | #15 | full | 24 | 2023-06-05T15:04:58+02:00 |
| GACL | https://github.com/CHEN-YIZHU/GACL | #5 | full | 12 | 2024-11-05T19:40:07+08:00 |
| LearningWithoutForgetting | https://github.com/lizhitwo/LearningWithoutForgetting | #12 | full | 3 | 2020-03-28T23:44:26-05:00 |
| MACIL | https://github.com/fwu11/MACIL | #2 | full | 4 | 2025-08-08T11:24:21+08:00 |
| MEMO | https://github.com/wangkiw/ICLR23-MEMO | #17 | full | 10 | 2023-03-21T19:47:02+08:00 |
| PASS | https://github.com/Impression2805/CVPR21_PASS | #13 | full | 26 | 2023-05-13T16:07:39+08:00 |
| PyCIL | https://github.com/LAMDA-CL/PyCIL | #11 | full | 161 | 2026-01-29T12:40:21+08:00 |
| TASS | https://github.com/scok30/tass | #18 | full | 11 | 2025-02-18T11:23:33+08:00 |
| iCaRL | https://github.com/srebuffi/iCaRL | #10 | full | 17 | 2021-09-29T22:32:16+02:00 |

## Deviations and failure records

- **#2 ICML**: first pass used https://proceedings.mlr.press/v267/wu25f/wu25f.pdf (connection failed)
- **#7 CVPR**: first pass used a URL built from an incomplete title (wrong paper href, rejected and deleted); exact href taken from the CVPR2024 index page
- **#11 CVPR**: The list points to PyCIL, a community re-implementation (LAMDA, Nanjing University) that includes BiC; it is NOT the BiC authors' code. Official BiC code exists at https://github.com/wuyuebupt/LargeScaleIncrementalLearning (not on the list, not downloaded).
- **#16 ICLR**: https://openreview.net/pdf?id=iP77_axu0h3 returned no PDF (403 challenge / TLS failure from this network) | arXiv 2210.02212 was tried and rejected (unrelated astronomy paper, title verified through the arXiv API, file deleted)
- **#17 ICLR**: https://openreview.net/pdf?id=S07feAlQHgM returned no PDF (403 challenge); arXiv author version used (title verified through the arXiv API) | arXiv 2205.13260 was tried and rejected (unrelated mathematics paper, title verified through the arXiv API, file deleted)
- **#18 CVPR**: first pass used a URL with the wrong capitalisation (Exemplar-Free vs Exemplar-free); exact href taken from the CVPR2024 index page

## Not downloaded on purpose

- Supplementary material, slides, posters and project pages beyond the list.
- Official BiC code (wuyuebupt/LargeScaleIncrementalLearning): not on the list; PyCIL is recorded as community implementation.
