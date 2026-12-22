<div align="center">

# 游戏设计指南（v1.3）

**Game Design Guide** · Koster × Hodent × MDA × Schell × Sylvester × Sid Meier × Machinations × Schreiber：把「为什么好玩、哪里不好玩、怎么系统改好玩」变成可计算、可模拟、可闭环的工程体系

[![License: MIT](https://img.shields.io/badge/License-MIT-7ef29d?style=flat-square)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python%203.9%2B-CLI%20%C2%B7%2011%20%E5%AD%90%E5%91%BD%E4%BB%A4%20%E9%9B%B6%E4%BE%9D%E8%B5%96-3776ab?style=flat-square)](tools/design_eval_cli.py)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-4%20%C2%B7%20brief%2Floop%2Fbalance%2Freview-f3c969?style=flat-square)](skills)
[![Version](https://img.shields.io/badge/%E7%89%88%E6%9C%AC-v1.3%20%C2%B7%2010%E5%93%81%E7%B1%BB%20%2B%20F1%E2%80%93F8%20%2B%20DR--01..07-8f5cf7?style=flat-square)](data/design-rules.v1.0.json)
[![Design Lab](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E4%BA%A4%E4%BA%92%E5%AE%9E%E9%AA%8C%E5%AE%A4-%E9%9B%B6%E5%A4%96%E9%83%A8%E4%BE%9D%E8%B5%96-5ce1e6?style=flat-square)](demo/design-lab.html)

[**▶ 在线实验室**](https://chaojijunquan.github.io/game-design-guide/) · [离线源码](demo/design-lab.html) · [13 章完整图文指南](游戏设计指南.md) · [Agent Skills 一键安装](#agent-skills-与一键安装) · [CLI 速查](#零依赖-cli-速查)

姊妹仓：[游戏试玩评测指南](https://github.com/chaojijunquan/game-playtest-guide)（[在线实验室](https://chaojijunquan.github.io/game-playtest-guide/)） · [游戏打击感指南](https://github.com/chaojijunquan/game-hit-feel-guide)（[在线实验室](https://chaojijunquan.github.io/game-hit-feel-guide/)） · [游戏 UI 指南](https://github.com/chaojijunquan/game-ui-guide)（[在线实验室](https://chaojijunquan.github.io/game-ui-guide/)） · [游戏开发指南](https://github.com/chaojijunquan/game-dev-guide)（[在线文档](https://chaojijunquan.github.io/game-dev-guide/)） · [游戏特效指南](https://github.com/chaojijunquan/game-vfx-guide)

<img src="images/gif00-hero-design-lab.gif" alt="游戏设计离线交互实验室总览：Koster 组块走廊、MDA 同心循环、Sid Meier 决策熵、Schell 锯齿曲线、Machinations 经济模拟与试玩处方工作台" width="100%">

<sub>全部画面零商业游戏录屏：6 张确定性 GIF 经前 30 帧双跑逐字节校验，8 组 16 张 2× 浅/深双主题图解 PNG 与双主题实验室截图经断网、零报错与体积预算门禁校验。</sub>

</div>

---

一份给独立游戏开发者、系统策划与 AI 编程助手的**游戏好玩度与系统设计工程实战手册**（v1.3 · 评分口径 `design-v1.0-fun-first`）：

- **从经典理论到可执行代码**：将 Koster 模式学习、Hodent 认知负荷、MDA 八类乐趣、Schell 四元组与锯齿兴趣曲线、Sylvester 优雅度引擎、Sid Meier 有趣决策、Adams-Dormans Machinations 经济图与 Schreiber 离散 HTK/难度曲线模型，全部转化为 `F1–F8` 八维量化标尺、7 条设计红线 `DR-01..DR-07` 与 11 子命令零依赖 Python CLI。
- **确定性蒙特卡洛与数值曲线替代纸面拍脑袋**：写业务代码之前，先用 `choice-audit` 算出香农归一化熵与支配策略（`DR-02`），用 `economy-sim` 跑 200 局确定性种子经济图揪出死锁、通胀与套利环（`DR-03`），用 `pacing-curve` 画出锯齿兴趣曲线揪出连续高压与空等（`DR-06`），用 `balance-curve`（v1.3 新增）算清分层敌群 HTK/弱点断点、兰彻斯特并发波次压力与打击感四档顿帧预算（`DR-07`）。
- **与 `game-playtest-guide` 原生闭环**：`prescribe` 直接读取试玩评测产出的 `merged.json` / `metrics.json` / `findings.json` / `video-score.json`，将 `D1/D4–D10` 低分与 `P0` 结构性矛盾按 **10 大主干品类**（兼容 60+ 子类型别名，支持 `not_applicable` 权重自动重归一）映射为带经典理论引证、起步数值带、副作用护栏与最小灰盒实验的设计处方与 `GD01..GDnn.md` 任务卡。
- **诚实边界一句话**：理论审计与蒙特卡洛模拟只能拦截已知结构性硬伤、**证明不了「好玩」**——未含同轮真人试玩校准时 AI 与工具评定硬封顶 **`4.5`**，`5.0` 满分与乐趣终审永远归于 `game-playtest-guide` 的真实玩家试玩校准。

---

## 在线交互实验室：6 大页签 × 快捷键 `1–6` × 离线即玩

点击下方截图直接进入 GitHub Pages 在线实验室（纯 JS 零外部依赖，也可双击本地 [`demo/design-lab.html`](demo/design-lab.html) 断网使用）：

<a href="https://chaojijunquan.github.io/game-design-guide/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/lab-screenshot.png">
    <source media="(prefers-color-scheme: light)" srcset="images/lab-screenshot-light.png">
    <img alt="游戏设计在线交互实验室：6 大页签与经典理论实时模拟沙盘" src="images/lab-screenshot-light.png" width="100%">
  </picture>
</a>

| 快捷键 | 页签 | 做什么 |
| :---: | --- | --- |
| `1` | ① 模式学习与组块走廊 `koster` | 调节新概念投放速率与变奏间隔，实时对比「噪声焦虑 / 四步心流 / 过早看穿」波形与 `DR-04 / DR-05` |
| `2` | ② MDA 靶心与同心循环 `mda` | 勾选 MDA 八类乐趣与机制规则，实时检出 `DR-01` 自相矛盾并核对 `30s/3m/30m` 循环与优雅度 |
| `3` | ③ 有趣决策与构筑协同 `choices` | 调节选项选取率、风险回报三角与 Keystone 比例，实时计算香农归一化熵 $H_{\text{norm}}$ 与 `DR-02` 告警 |
| `4` | ④ 心流通道与锯齿曲线 `pacing` | 调节开场钩子、加压峰与喘息谷比例，实时渲染 Schell 锯齿曲线、四画像胜率梯度（`DR-06`）与 **v1.3 N1–N6 战斗数值颗粒度/兰彻斯特锯齿波次仿真（`DR-07`）** |
| `5` | ⑤ Machinations 经济模拟 `economy` | 一键对比「无阻尼滚雪球崩盘 (`DR-03`)」vs「负反馈稳态平衡」，确定性跑 200 局画分位带 |
| `6` | ⑥ 试玩评测 → 设计处方工作台 `bridge` | 内置动作竞技场低分样板，并支持导入本地 `game-playtest-guide` 的 `merged.json` 一键生成 `F1–F8` 处方与姊妹仓分流 |

---

## 确定性 GIF 画廊（5 张专项实机演示动图）

全部动图由本仓程序化引擎确定性渲染，零商业游戏录屏，与上方 Hero 总览共同构成 `6` 张确定性 GIF 资产：

<table>
  <tr>
    <td width="50%" valign="top">
      <b>① Koster 模式组块走廊：噪声焦虑 vs 心流学习 vs 看穿无聊</b><br>
      <sub>任意 30 秒窗口未组块新概念超过 3 触发 DR-04；无变奏数值海绵触发 DR-05</sub><br><br>
      <img src="images/gif01-koster-chunking-flow.gif" alt="Koster 模式组块走廊与认知过载演示" width="100%">
    </td>
    <td width="50%" valign="top">
      <b>② MDA 靶心聚焦与 DR-01 自相矛盾实时诊断</b><br>
      <sub>乐趣靶心严格 ≤3 项；机制与目标美学冲突即刻标红 DR-01 阻断</sub><br><br>
      <img src="images/gif02-mda-loop-diagnosis.gif" alt="MDA 情感一致性与 DR-01 矛盾诊断演示" width="100%">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <b>③ Sid Meier 决策熵、支配策略（DR-02）与 Keystone 协同</b><br>
      <sub>单一选项 >80% 或 H_norm <0.50 阻断；用质变 Keystone 替换 +5% 数值填充</sub><br><br>
      <img src="images/gif03-meier-choice-synergy.gif" alt="Sid Meier 香农熵反支配策略与构筑协同演示" width="100%">
    </td>
    <td width="50%" valign="top">
      <b>④ Schell 锯齿兴趣曲线、喘息谷 15–25% 与四画像心流</b><br>
      <sub>开场钩子 ≤15s，连续高压 >120s 或空等 ≥15% 触发 DR-06</sub><br><br>
      <img src="images/gif04-schell-pacing-curve.gif" alt="Schell 锯齿兴趣曲线与心流节奏演示" width="100%">
    </td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <b>⑤ Machinations 经济确定性蒙特卡洛：无阻尼滚雪球（DR-03）vs 负反馈稳态</b><br>
      <sub>200 局确定性种子仿真对比死锁率、通胀倍比、套利环与 P10/P50/P90 分位轨迹</sub><br><br>
      <img src="images/gif05-machinations-economy-sim.gif" alt="Machinations 经济蒙特卡洛正负反馈稳态模拟演示" width="100%">
    </td>
  </tr>
</table>

---

## 姊妹仓正交闭环：同一问题只进一个施工仓

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig01-five-repo-ecosystem.png">
  <img alt="姊妹仓正交闭环：设计、试玩评测、打击感、UI、开发严格去重分流" src="images/diagrams/light/fig01-five-repo-ecosystem.png" width="100%">
</picture>

图里画的是最早的五个仓；现在的全部姊妹仓以下表为准。

下表由 `source-notes/gen_guide_tables.py` 从 [`data/design-rules.v1.0.json`](data/design-rules.v1.0.json) 自动回填，请勿手抄：

<!-- BEGIN:five-repo-bridge -->
| 仓库 | 定位与职责 | 承接试玩维度 | 承接发现类型 | 边界说明 |
| --- | --- | --- | --- | --- |
| **`game-design-guide`（本仓）** | 好玩度与系统设计规范（规则、循环、选择、经济、心流、结构性 P0 处方） | `D1、D4、D5、D6、D7、D8、D9、D10` | `P0、P1-design` | 负责玩法规则、系统设计与可验证设计处方；不直接承担代码工程重构、帧级打击感调参、HUD 视觉像素布局或试玩采证门禁。 |
| [`game-playtest-guide`](https://github.com/chaojijunquan/game-playtest-guide) | 试玩采证、匿名复评与平台放行门禁（四画像统计、录屏取证、真人校准） | `D11A、D11B` | `evidence、calibration、gate` | 负责客观取证、打分复评与发布放行；所有设计改动必须交回本仓做同口径复测闭环。 |
| [`game-hit-feel-guide`](https://github.com/chaojijunquan/game-hit-feel-guide) | 打击感与视听反馈调优（顿帧、闪白、震屏、击退、分层音效、音画同步） | `D3` | `hit-feel、E1、E2、E3、E4、E5、E6、E7、E8` | 负责帧级战斗与交互反馈调优；不重写核心玩法规则或数值经济。 |
| [`game-ui-guide`](https://github.com/chaojijunquan/game-ui-guide) | 游戏界面与 HUD 规范（安全区、层级、字号对比度、触控热区、焦点闭环） | `D11A.A5` | `A5、ui` | 负责界面布局、视觉层级与跨端适配；不修改核心玩法决策或系统经济。 |
| [`game-dev-guide`](https://github.com/chaojijunquan/game-dev-guide) | 工程架构与生产管线（输入延迟、稳定性、性能、Bug 修复与模块解耦） | `D2、D12` | `B、crash、perf` | 负责技术稳定性、输入管线与工程代码质量；不替代玩法设计评审。 |
| [`game-vfx-guide`](https://github.com/chaojijunquan/game-vfx-guide) | three.js 3D 特效（方案、接入、性能预算、录屏取证） | `—` | `vfx、V1、V2、V3、V4、V5、V6、V7、V8` | 负责 3D 特效的样子、接入与预算；顿帧震屏归打击感仓，2D 像素刀光归 game-action-*。 |
| `game-aesthetics-guide`（暂未公开） | 审美方向、诊断、对比与改法（L1–L8、一票否决、盲评） | `D11A.A1、D11A.A2、D11A.A3、D11A.A6` | `art、L1、L2、L3、L4、L5、L6、L7、L8` | 负责画面好不好看、差在哪、怎么改；界面实测归界面仓，玩法处方归本仓。该仓暂未公开，未安装时先回试玩仓的美术先行闸门。 |
| [`game-painterly-chibi-3d-guide`](https://github.com/chaojijunquan/game-painterly-chibi-3d-guide) | 3D 绘本手绘 Q 版画风（草海、哑光材质、战术弧线、移轴 HUD） | `—` | `painterly、P1-style` | 只管这一种画风的规格、渲染与验收；别的画风归审美仓，通用 3D 特效归特效仓。 |
<!-- END:five-repo-bridge -->

---

## F1–F8 八维好玩度标尺与 DR-01..DR-07 设计红线

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig02-koster-pattern-chunking-corridor.png">
        <img alt="Koster 模式组块与焦虑-心流-无聊走廊" src="images/diagrams/light/fig02-koster-pattern-chunking-corridor.png" width="100%">
      </picture>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig03-mda-and-sylvester-emotion-engine.png">
        <img alt="MDA 双向因果链与 Sylvester 优雅度引擎" src="images/diagrams/light/fig03-mda-and-sylvester-emotion-engine.png" width="100%">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig04-concentric-loops-30s-3m-30m.png">
        <img alt="30 秒微循环 × 3 分钟中循环 × 30 分钟宏循环" src="images/diagrams/light/fig04-concentric-loops-30s-3m-30m.png" width="100%">
      </picture>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig05-meier-triangularity-and-synergy.png">
        <img alt="Sid Meier 有趣决策三角与构筑涌现图谱" src="images/diagrams/light/fig05-meier-triangularity-and-synergy.png" width="100%">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig06-schell-interest-curve-and-pacing.png">
        <img alt="Schell 锯齿兴趣曲线与加压/喘息节拍" src="images/diagrams/light/fig06-schell-interest-curve-and-pacing.png" width="100%">
      </picture>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig07-machinations-economy-feedback.png">
        <img alt="Machinations 源/汇/池/转换器与正负反馈回路" src="images/diagrams/light/fig07-machinations-economy-feedback.png" width="100%">
      </picture>
    </td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="images/diagrams/dark/fig08-playtest-to-design-prescription.png">
        <img alt="从试玩 D1–D12 评分到 F1–F8 设计处方的跨仓桥接流水线" src="images/diagrams/light/fig08-playtest-to-design-prescription.png" width="100%">
      </picture>
    </td>
  </tr>
</table>

### F1–F8 八维权重表（单源自动生成）

<!-- BEGIN:f1-f8-weights -->
| 维度 | 名称 | 权重 | 对应试玩维 | 主诊断理论透镜 | 核心核查内容 |
| --- | --- | ---: | --- | --- | --- |
| **F1** | 核心循环与首 30 秒钩子 | 15 | `D1` | Koster / Schell | 原子动词闭环清晰度、30s/3m/30m 同心循环咬合度与开场 15-30 秒首个可感知正反馈钩子。 |
| **F2** | 模式学习与认知负荷 | 15 | `D1、D4` | Koster / Hodent | Koster 模式学习坡度、Hodent 30 秒窗口未组块新概念上限（<=3）、做中学四步教学与可预测前摇。 |
| **F3** | MDA 情感一致性与规则优雅度 | 10 | `D6（含 P0）` | MDA / Sylvester / Schell | 机制-动态-美学因果对齐、主副乐趣靶心聚焦（<=3）以及规则优雅度（涌现交互/核心规则）。 |
| **F4** | 有趣决策与风险回报三角 | 15 | `D6` | Sid Meier / Schell / Salen-Zimmerman | 无支配策略、可辨识且可整合的决策代价、风险回报三角性及健康选择熵。 |
| **F5** | 心流通道与兴趣曲线 | 15 | `D5、D9` | Csikszentmihalyi / Schell | 锯齿加压峰与 15-25% 喘息谷交替、零垃圾等待以及四画像胜率梯度心流走廊。 |
| **F6** | 模式变奏与防过早看穿 | 10 | `D7` | Koster / Schell | 旧机制组合新变奏而非纯换皮加血，防止玩家过早 Grokking 陷入数值海绵枯燥。 |
| **F7** | 构筑协同与涌现深度 | 10 | `D8` | Sylvester / Sid Meier | 质变型 Keystone 升级驱动打法分化、构筑词条图谱连通度与组合涌现。 |
| **F8** | 内部经济正负反馈与长线动机 | 10 | `D10` | Adams-Dormans / Schell | Machinations 源/池/漏/转换器稳态、正负反馈阻尼防死锁防滚雪球、横向局外目标与重开钩子。 |
| **合计** | 8 维加权总分（未校准 AI 硬封顶 `4.5`，真人校准解锁 `5.0`） | **100** | `D1, D4–D10 + P0` | 9 大理论透镜 | 证据封顶：`E3≤5.0 / E2≤4.5 / E1≤3.5 / E0=未测` |
<!-- END:f1-f8-weights -->

### DR-01..DR-07 七条设计红线（单源自动生成）

<!-- BEGIN:design-redlines -->
| 编号 | 红线名称 | 严重级 | 阻断 | 关联维度 | 量化阈值与说明 |
| --- | --- | :---: | :---: | --- | --- |
| **DR-01** | MDA 自相矛盾 | `P0` | 阻断 | `F3` | 主副 MDA 靶心 > 3 项，或核心机制与目标美学直接冲突（核心机制与声明的主副 MDA 情感靶心直接对抗，或主副乐趣靶心总数超过 3 项导致体验失焦。） |
| **DR-02** | 支配策略/假选择 | `P0` | 阻断 | `F4` | 单一选项选取率 > 65% 告警 / > 80% 阻断；归一化熵 < 0.7 告警 / < 0.5 阻断（单一选项使用率超过 80%、归一化熵低于 0.50 或存在严格劣势选项，导致玩家无需思考即可固定解法。） |
| **DR-03** | 经济死锁或滚雪球失控 | `P0` | 阻断 | `F8` | 死锁率 > 15%、通胀比 > 5.0×、关键资源池期末 < 初值的 15% 或存在套利环（蒙特卡洛经济模拟出现高死锁率、无限套利环、无负反馈阻尼的指数滚雪球，或关键资源池干涸到初值 15% 以下。） |
| **DR-04** | 认知过载文字墙 | `P1` | 警告 | `F2` | 30 秒窗口未组块新概念 > 3 个，或单步说明 > 45 字（边玩边看的交互说明 > 90 字）（30 秒窗口内灌输超过 3 个未组块新概念，或用文字墙替代做中学交互教学。） |
| **DR-05** | 过早 Grokking 数值海绵 | `P1` | 警告 | `F6、F7` | Keystone 占比 < 30%、纯数值填充 > 70% 或优雅度 < 1.5（升级与变奏被 +X% 数值填充主导，缺乏改变决策空间的质变机制与模式变奏。） |
| **DR-06** | 高压无喘息或垃圾等待 | `P1` | 警告 | `F5` | 首钩子、连续高压超过品类上限（动作 15.0s / 120.0s），喘息谷低于品类下限（动作 15%；高于上限只告警），或空等 ≥ 15%（开场首反馈过慢、连续高压超过 120 秒无喘息谷，或空等占比达到 15% 以上。） |
| **DR-07** | 战斗数值颗粒度与难度曲线断层 | `P1` | 警告 | `F4、F5、F6` | 小怪 HTK 不在 2–6（>15 阻断）、非割草 1 击死 > 80%、假弱点/升级有效断点 < 50%、无预警瞬融 < 1.0s、单波跳变 > +45%（>+70% 阻断）或顿帧 > 300.0ms/s（小怪刮痧海绵/一碰即碎、假弱点或无效升级断点、无预警瞬融、兰彻斯特并发断崖陡墙或顿帧预算超限，破坏风险回报与战斗心流。） |
<!-- END:design-redlines -->

### 10 大主干品类基线总表（单源自动生成，与 `game-playtest-guide` 100% 同名对齐）

支持 10 大主干品类与 60+ 子类型别名（如 `roguelite`、`metroidvania`、`fps`、`deckbuilder`、`td`、`tycoon`、`survival`、`match-3`、`visual-novel`、`moba`）。其中核心设计维 `F1/F2/F3/F5` 不可排除；纯 `narrative`（视觉小说/互动电影）默认将 `F7/F8` 记为 `not_applicable` 并自动将适用权重重归一至 `80`（混合叙事 RPG 若显式给出 `F7/F8` 分数则正常计入）：

<!-- BEGIN:genre-matrix -->
| 品类 ID | 涵盖子类型 | 首钩子上限 | 喘息谷带 | 连续高压上限 | Keystone 下限 | 优雅度下限 | 经济通胀上限 | 默认 N/A 维 |
| --- | --- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `action` | 动作 / 弹幕 / 竞技场肉鸽 | ≤ 15.0s | 15%–25% | ≤ 120.0s | ≥ 35% | ≥ 1.5 | ≤ 5.0× | `—` |
| `platformer` | 平台跳跃 / 银河城箱庭探索 | ≤ 15.0s | 15%–28% | ≤ 90.0s | ≥ 35% | ≥ 1.8 | ≤ 4.5× | `—` |
| `shooter` | 射击 / 战术对抗 | ≤ 15.0s | 15%–25% | ≤ 120.0s | ≥ 35% | ≥ 1.5 | ≤ 4.5× | `—` |
| `card-rpg` | 卡牌构筑 / 回合制 RPG / 策略战棋 | ≤ 30.0s | 15%–30% | ≤ 150.0s | ≥ 40% | ≥ 1.8 | ≤ 4.5× | `—` |
| `tower-defense` | 塔防 / 自走棋 / 阵地构建 | ≤ 25.0s | 18%–32% | ≤ 150.0s | ≥ 35% | ≥ 1.6 | ≤ 4.0× | `—` |
| `management` | 模拟经营 / 城市建造 / 自动化工厂 | ≤ 30.0s | 15%–30% | ≤ 180.0s | ≥ 30% | ≥ 1.5 | ≤ 4.0× | `—` |
| `survival-crafting` | 生存建造 / 沙盒探索 | ≤ 30.0s | 20%–35% | ≤ 180.0s | ≥ 30% | ≥ 1.5 | ≤ 4.5× | `—` |
| `puzzle` | 益智解谜 / 网格逻辑 / 消除物理 | ≤ 15.0s | 15%–28% | ≤ 150.0s | ≥ 45% | ≥ 2.0 | ≤ 3.5× | `—` |
| `narrative` | 剧情叙事 / 视觉小说 / 冒险互动 | ≤ 30.0s | 20%–35% | ≤ 180.0s | ≥ 25% | ≥ 1.4 | ≤ 4.0× | `F7、F8` |
| `pvp-party` | 多人竞技 / 合作派对 / 非对称对抗 | ≤ 15.0s | 12%–25% | ≤ 120.0s | ≥ 35% | ≥ 1.6 | ≤ 4.0× | `—` |
<!-- END:genre-matrix -->

---

## Agent Skills 与一键安装

四个自包含 Agent Skill（每个 `SKILL.md` 严格精简且自带 `scripts/design_eval_cli.py`、配置与模板副本）按「立项定魂 → 循环与决策 → 心流与经济 → 评审与试玩处方」顺序闭环：

| 顺序 | Skill | 职责 | 什么时候用 | 仓内路径 |
| :---: | --- | --- | --- | --- |
| **1** | **`game-design-brief`** | 立项定魂：MDA 八类乐趣 `≤3` 靶心、原子动词、`30s/3m/30m` 同心循环、Sylvester 优雅度与 Hodent 30s 认知上限 | 新立项、大改核心体验、排查 `DR-01 / DR-04` | [`skills/game-design-brief/`](skills/game-design-brief/) |
| **2** | **`game-design-loop`** | 循环、模式学习与有趣决策：Koster 组块与变奏、Sid Meier 香农熵反支配策略（`DR-02`）、三角性与 Keystone 协同图谱 | 玩家喊“无聊/假选择/全是+5%”、排查 `DR-02 / DR-05` | [`skills/game-design-loop/`](skills/game-design-loop/) |
| **3** | **`game-design-balance`** | 心流通道、N1–N6 战斗数值曲线与内部经济：Schell 锯齿曲线、分层 HTK/弱点断点/兰彻斯特锯齿波次（`DR-07`）、Machinations 蒙特卡洛（`DR-03`）、横向元循环与三引擎参考代码 | 调战斗数值与波次曲线、防海绵/瞬融/陡墙与经济崩盘、排查 `DR-03 / DR-06 / DR-07` | [`skills/game-design-balance/`](skills/game-design-balance/) |
| **4** | **`game-design-review`** | `F1–F8` 八维好玩度总评与**试玩评测→设计处方桥接**：直接消费 `game-playtest-guide` 产物跑 `prescribe`、出 `GDxx.md` 卡与八节报告 | 接试玩低分或 `P0` 发现出改造方案、阶段设计总审 | [`skills/game-design-review/`](skills/game-design-review/) |

### 双轨一键安装（无需 `git clone`）

#### 轨道 A：`npx skills`（适合已装 Node.js）

```bash
# 查看仓库提供的全部 4 个 Skill
npx skills add chaojijunquan/game-design-guide --list

# 安装全部 4 个 Skill
npx skills add chaojijunquan/game-design-guide \
  --skill game-design-brief --skill game-design-loop \
  --skill game-design-balance --skill game-design-review
```

#### 轨道 B：零 Node 依赖远程一行脚本（Windows / macOS / Linux）

```powershell
# Windows PowerShell
irm https://raw.githubusercontent.com/chaojijunquan/game-design-guide/main/scripts/install_skills.ps1 | iex
```

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/chaojijunquan/game-design-guide/main/scripts/install_skills.sh | bash
```

脚本自动安装到九个全局技能目录：Claude Code（`~/.claude/skills`）、Codex（`~/.codex/skills`）、通用 `~/.agents/skills`、Antigravity（`~/.gemini/config/skills`）、Gemini CLI（`~/.gemini/skills`）、Kimi Code（`~/.kimi-code/skills` 与 `~/.kimi/skills`）、Cursor（`~/.cursor/skills`）、Grok（`~/.grok/skills`）。已克隆仓库时可离线本地运行 `scripts/install_skills.ps1` 或 `bash scripts/install_skills.sh`，并支持传入自定义目标目录覆盖默认 9 端。

---

## 零依赖 CLI 速查

`tools/design_eval_cli.py` 是单文件自包含 CLI（Python 3.9+，**只用标准库**，内嵌 `data/design-rules.v1.0.json`）。全部 11 个子命令与 `--self-test` 均支持在仓库根目录或任一技能目录运行：

| 子命令 | 作用 |
| --- | --- |
| `brief` | 审计 MDA 八类乐趣靶心 `≤3`、原子动词、三层同心循环、优雅度与 `DR-01` 矛盾（`--require-pass` 失败退出码 `2`） |
| `loop-audit` | 审计 Koster 原子循环五拍、Hodent 30s 窗口未组块新概念 `≤3`（`DR-04`）、四步教学覆盖度与优雅度 |
| `choice-audit` | 计算香农归一化熵 $H_{\text{norm}}$、支配策略 `>65%` 告警 / `>80%` `DR-02`、三角性、Keystone 占比（`DR-05`）与协同连通度 |
| `economy-sim` | 确定性种子 Machinations 蒙特卡洛模拟器（`--turns/--runs/--seed`），检出死锁率、通胀比、通缩与套利环（`DR-03`） |
| `pacing-curve` | 审计首反馈钩子、喘息谷 `15–25%`（含 `45–90s` 短局 `<8%` 告警）、连续高压 `>120s` 与空等 `≥15%`（`DR-06`）、四画像梯度与上端饱和检测，支持 `--svg` 导出曲线图 |
| `balance-curve` | **v1.3 N1–N6 战斗数值与难度曲线引擎**：校验比率/减法护甲、护盾+本体双层 EHP、离散 `HTK_body` 与 `expected_TTK`、弱点与升级有效断点率（`<50%` 告警）、玩家容错 TTD（无预警秒杀/`<1s` 瞬融阻断）、兰彻斯特并发 `count^α` 锯齿波次（单波跳变 `>+45%`/`>+70%`、峰后赋能回落 `≥12%`）及 `attacks_per_s * hitstop_ms ≤ 300ms/s` 四档打击感预算（`DR-07`），支持 `--svg` 输出双面板矢量图（`narrative` 默认豁免） |
| `score` | 计算 `F1–F8` 八维加权分、`E0–E3` 与 AI `4.5` 硬封顶、未测诚实重归一及 `DR-01..DR-07` 汇总；支持 `--balance` 接入数值曲线与 `--from-playtest-*` 自动读取 `balance_telemetry` 挂接 `DR-07` |
| `prescribe` | 跨仓桥接：直接消费 `game-playtest-guide` 产物或 `--balance` 输出 `SYN-01..SYN-05` 消歧诊断、带定量数值公式与 `game-hit-feel-add` 四档联动的 `DR-07` 处方、`design-prescriptions.json` + `design-advice.md` |
| `tasks` | 由 `design-prescriptions.json` 写出 `tasks/GD01.md..GDnn.md` 施工设计卡（含 `confirmed/assumed/unknown` 三态与最小灰盒实验） |
| `report` | 汇总全部子审计（含 `--balance`）与处方，生成固定八节 Markdown 游戏设计评审报告；传入 `--previous-score` / `--previous-prescriptions` 时自动输出跨轮演进对比、红线/症候群闭环清单与 `≥ 0.5` 单维退步告警 |
| `route` | 按维度、发现类型或症状关键词输出姊妹仓正交分流路由与目标技能 |

核心示例：

```bash
# 自检（内置金样例对拍，含 7 红线 DR-01..DR-07、AI 4.5 封顶与真人 5.0 解锁断言）
python -B tools/design_eval_cli.py --self-test

# 立项定魂 + 循环/决策 + 经济/节奏/战斗数值前置验真
python -B tools/design_eval_cli.py brief templates/design-brief.example.json --require-pass
python -B tools/design_eval_cli.py loop-audit templates/loop-spec.example.json --require-pass
python -B tools/design_eval_cli.py choice-audit templates/choice-table.example.json --require-pass
python -B tools/design_eval_cli.py economy-sim templates/economy-graph.example.json --require-pass --turns 30 --runs 200 --seed 42
python -B tools/design_eval_cli.py pacing-curve templates/pacing-timeline.example.json --require-pass --svg out/pacing.svg
python -B tools/design_eval_cli.py balance-curve templates/balance-curve.example.json --require-pass --svg out/balance.svg --out out/balance.json

# 从试玩评测产物一键合成 F1-F8 参考设计分（仍严格保持 AI 4.5 硬封顶）
python -B tools/design_eval_cli.py score \
  --from-playtest-scores fixtures/arena-dodge-playtest-sample/merged.json \
  --from-playtest-metrics fixtures/arena-dodge-playtest-sample/metrics.json \
  --from-playtest-findings fixtures/arena-dodge-playtest-sample/findings.json \
  --out out/score.json

# 消费 game-playtest-guide 脱敏样例一键开具玩法改造处方与 GDxx.md 任务卡（可选 --auto-design-score）
python -B tools/design_eval_cli.py prescribe \
  --playtest-scores fixtures/arena-dodge-playtest-sample/merged.json \
  --playtest-metrics fixtures/arena-dodge-playtest-sample/metrics.json \
  --playtest-findings fixtures/arena-dodge-playtest-sample/findings.json \
  --playtest-video fixtures/arena-dodge-playtest-sample/video-score.json \
  --auto-design-score --genre action --out-dir out/prescribe
python -B tools/design_eval_cli.py tasks out/prescribe/design-prescriptions.json --out out/tasks
python -B tools/design_eval_cli.py report --design-score out/score.json --prescriptions out/prescribe/design-prescriptions.json --out out/report.md
# 跨轮演进对比（新增 F1-F8 Delta、红线/SYN-* 闭环与 >=0.5 退步告警）
python -B tools/design_eval_cli.py report --design-score r2/score.json --prescriptions r2/design-prescriptions.json --previous-score r1/score.json --previous-prescriptions r1/design-prescriptions.json --out r2/evolution-report.md
```

---

## 三引擎零依赖参考代码（`code/`）

均采用纯官方 API、零第三方库，逐字节镜像至 [`skills/game-design-balance/examples/`](skills/game-design-balance/examples/)，内置 Schell 锯齿节拍器（防 `DR-06`）、香农熵动态奖励权重（防 `DR-02`）与负反馈阻尼资源池（防 `DR-03`）：

| 引擎 | 路径 | 核心能力 |
| --- | --- | --- |
| **Godot 4 (GDScript)** | [`code/godot/pacing_economy_director.gd`](code/godot/pacing_economy_director.gd) | `PacingEconomyDirector` 节点、信号回调、120s 高压强制喘息阀、软多样性权重与双阈值负反馈池 |
| **Phaser 3 / 4 (ESM)** | [`code/phaser/pacing-economy-director.js`](code/phaser/pacing-economy-director.js) | `PacingEconomyDirector` 类、Scene 事件总线集成、实时熵监测与资源源汇阻尼 |
| **Unity (C#)** | [`code/unity/PacingEconomyDirector.cs`](code/unity/PacingEconomyDirector.cs) | `MonoBehaviour` Inspector 可调参数、强类型事件、`ChoiceHealth` 结构体与阻尼资源池 |

---

## 诚实边界声明

1. **理论与模拟证不了好玩**：`F1–F8` 静态审计与 Machinations 蒙特卡洛模拟只能证明「规则无已知结构矛盾、选择无数学垄断、经济无死锁套利」，**不能证明玩家真的开心**。
2. **AI 4.5 硬封顶，真人解锁 5.0**：任何未附同轮真人试玩校准（`calibrated: true`）的设计评估，单维与总分均硬封顶 `4.5`；所有设计改造落地灰盒后必须回到 `game-playtest-guide` 经真实玩家盲玩与复测确认。
3. **学术引用边界**：本仓库引述的 8 大经典著作与论文均只提炼公开理论框架、出处与原创工程转化，绝不照抄受版权保护的原书段落。

---

## 本地重新生成与全仓门禁

```bash
python -B tools/bundle_skill_cli.py --sync-skills          # 重新打包单文件 CLI 并同步到 4 个 Skills
python -B source-notes/gen_guide_tables.py                 # 从规则 JSON 回填 README 与指南的 3 张单源表
python -B source-notes/gen_guide_tables.py --check --files 游戏设计指南.md README.md
python -B source-notes/build_lab_data.py --check           # 校验离线实验室规则数据
python -B source-notes/render_diagrams.py                  # 渲染 8 组 16 张浅/深双主题 2× 图解 PNG
python -B source-notes/record_gifs.py --check-determinism --check-budget
python -B source-notes/lab_selftest.py                     # 离线实验室 6 页签双主题与双内核对拍
python -B -m pytest -p no:cacheprovider tests/test_design_eval.py -q
python -B tools/design_eval_cli.py --self-test             # CLI 金样例自检
python -B source-notes/verify_repo.py                      # 全仓发布门禁
```

---

## License

[MIT License](LICENSE)
