# 源研究底稿、单源表生成与离线视觉管线（`source-notes/`）

本目录存放游戏设计理论工程化研究底稿、单源规则表生成器、交互实验室数据构建与自测脚本、离线图解与确定性动图渲染管线，以及全仓发布门禁脚本，用于保证全仓文档、实验室与视觉资产可复算、可复现、零漂移。

## 一、深度研究底稿（`research/`）

全部 7 篇研究底稿仅引用书名、作者与公开学术概念，并转化为可执行工程规范，零原书照抄：

| 文件 | 主题与工程转化 |
| --- | --- |
| [`research/00-github-skills-benchmark.md`](research/00-github-skills-benchmark.md) | 5 个 GitHub 开源游戏设计技能与资料库深度横评、五大盲区与本仓超越架构 |
| [`research/01-theory-of-fun-and-cognitive-chunking.md`](research/01-theory-of-fun-and-cognitive-chunking.md) | Koster 模式学习与原子动词四拍 × Hodent 30 秒认知预算 `≤ 3` × 任天堂四步做中学（`DR-04 / DR-05`） |
| [`research/02-mda-tetrad-and-emotion-engineering.md`](research/02-mda-tetrad-and-emotion-engineering.md) | MDA 八类乐趣 × Schell 元素四元组与十大透镜 × Sylvester 优雅度引擎与 `DR-01` 排查 |
| [`research/03-concentric-loops-pacing-and-flow.md`](research/03-concentric-loops-pacing-and-flow.md) | 30s/3m/30m 同心循环 × Csikszentmihalyi 心流走廊 × Schell 锯齿兴趣曲线与 `DR-06` × 横向元成长 |
| [`research/04-interesting-decisions-and-synergy.md`](research/04-interesting-decisions-and-synergy.md) | Sid Meier 有趣决策 × Salen-Zimmerman 双条件 × 香农熵 `DR-02` × 风险回报三角 × Keystone 协同图谱 |
| [`research/05-machinations-economy-and-feedback-loops.md`](research/05-machinations-economy-and-feedback-loops.md) | Adams-Dormans Machinations 源/池/漏/转换器/状态反馈边与确定性蒙特卡洛 `DR-03` 仿真 |
| [`research/06-playtest-to-design-prescription-matrix.md`](research/06-playtest-to-design-prescription-matrix.md) | 五仓正交分流 × 试玩 `D1/D4–D10/P0` 到 `F1–F8` 四品类处方矩阵、证据三态与最小灰盒实验 |

## 二、脚本与渲染工具清单

| 路径 | 用途 |
| --- | --- |
| [`gen_guide_tables.py`](gen_guide_tables.py) | 从 [`../data/design-rules.v1.0.json`](../data/design-rules.v1.0.json) 自动回填并校验 `README.md` 与 `游戏设计指南.md` 中的 3 张单源表（`f1-f8-weights`、`design-redlines`、`five-repo-bridge`） |
| [`build_lab_data.py`](build_lab_data.py) | 从规则真源与脱敏样例生成并校验 [`../demo/engine/design_rules_data.js`](../demo/engine/design_rules_data.js) |
| [`lab_selftest.py`](lab_selftest.py) | [`../demo/design-lab.html`](../demo/design-lab.html) 离线 Playwright 自测（0 外网请求、0 报错、6 页签双主题遍历及 JS/Python 内核对拍） |
| [`diagrams.html`](diagrams.html) | 数据驱动双主题高清信息图源码（直接读取本地 `design_rules_data.js`） |
| [`render_diagrams.py`](render_diagrams.py) | 离线渲染 8 组浅/深双主题 2× 高清图解 PNG（共 16 张，宽度 `≥ 1800px`，单张 `≤ 250 KB`） |
| [`scenes.html`](scenes.html) | 6 个确定性 GIF 实机演示舞台（同步步进，零外网资源） |
| [`record_gifs.py`](record_gifs.py) | 离线录制 6 张确定性 GIF 与双主题实验室全页截图，含 `--check-determinism` 与 `--check-budget` 校验 |
| [`verify_repo.py`](verify_repo.py) | 全仓发布门禁（编码、隐私、Skills 门禁、规则与表格一致、Python 单测与自检、死链与视觉预算） |

## 三、视觉资产产出汇总（`images/`）

- **6 张 GIF**（[`images/gif00-hero-design-lab.gif`](../images/gif00-hero-design-lab.gif) … [`images/gif05-machinations-economy-sim.gif`](../images/gif05-machinations-economy-sim.gif)）：`gif00` 体积预算 `≤ 3 MB`，其余 5 张 `≤ 1.5 MB`，全部通过前 30 帧双跑逐字节确定性校验；
- **2 幅双主题实验室全页截图**（[`images/lab-screenshot.png`](../images/lab-screenshot.png) 与 [`images/lab-screenshot-light.png`](../images/lab-screenshot-light.png)）：深/浅主题各一，单幅 `≤ 450 KB`；
- **8 张图解**（浅/深双主题共 16 张 2× PNG，分别位于 `images/diagrams/light/` 与 `images/diagrams/dark/`：`fig01-five-repo-ecosystem.png` … `fig08-playtest-to-design-prescription.png`）。

## 四、常用本地复现命令

```bash
python -B source-notes/gen_guide_tables.py --check --files 游戏设计指南.md README.md
python -B source-notes/build_lab_data.py --check
python -B source-notes/render_diagrams.py
python -B source-notes/record_gifs.py --check-determinism --check-budget
python -B source-notes/lab_selftest.py
python -B tools/design_eval_cli.py --self-test
python -B source-notes/verify_repo.py
```
