# GitHub 开源游戏设计 Skills 与资料库深度横评及超越架构

> 本文为 `game-design-guide` v1.0 核心研究底稿（第 0 篇 / 共 7 篇），面向游戏系统策划、制作人与 AI 编程助手，系统拆解 5 个具有代表性的 GitHub 开源游戏设计技能与理论仓库，定位现有开源方案的工程盲区，并确立本仓库「经典理论量化校验 × 确定性蒙特卡洛模拟 × 试玩评测闭环处方」的超越架构。
> 配套阅读：[乐趣理论与认知组块](01-theory-of-fun-and-cognitive-chunking.md) · [MDA 四元组与情绪工程](02-mda-tetrad-and-emotion-engineering.md) · [试玩到设计改造处方矩阵](06-playtest-to-design-prescription-matrix.md)

---

## 1. 调研样本全景与定位矩阵

在设计 `game-design-guide` 之前，我们对社区高频引用的 5 类开源项目进行了源码级拆解（涵盖透镜启发式 Skill、通用策划工作流 Skill、多智能体游戏工作室编排框架、经典设计理论阅读索引以及开放 GDD/Postmortem 资料库）：

| 编号 | 开源仓库 | 类型与定位 | 核心内容规模与组织方式 | 理论底座 | 是否有可执行量化工具 |
|---:|---|---|---|---|---|
| 1 | `threeaus/schell-game-design` | 单一方法论早期概念教练 Skill | 单文件 `SKILL.md`（108 行）+ 1 张 SVG 流程图，按 5 阶段对话推进 | Jesse Schell《The Art of Game Design》经验/四元素/核心循环/动机透镜 | 无（纯 Prompt 引导） |
| 2 | `setcodes/gamedev-skills`（`skills/game-designer`） | 跨引擎独立策划与文档评审 Skill | 主 `SKILL.md`（69 行）+ 3 份按需参考（`system-design.md` / `playtesting.md` / `teaching-feedback.md`） | 决策论、状态迁移表、假设驱动试玩、教学反馈规范 | 无（含 3D/引擎验证脚本，策划子技能无计算器） |
| 3 | `Donchitos/Claude-Code-Game-Studios` | 全职能多 Agent 工作室编排框架 | 49 个角色 Agent + 70+ 工作流 Skill（含 `balance-check`、`design-review`、`playtest-report`、`map-systems`）+ 11 道 Director Gate + `entities.yaml` 实体注册表 | MDA、SDT、心流、Bartle/Quantic Foundry、Sirlin 退化策略、Sink/Faucet 模型 | 仅限结构与哈希脚本（`gdd-structure-check.sh`、`review-receipts.sh`），数值分析仍靠 LLM 口算 |
| 4 | `cool8jay/Theory-of-Fun-for-Game-Design` | 经典理论章节索引与阅读笔记 | 12 章阅读结构与图解整理（涵盖大脑模式识别、组块、乐趣本质与学习曲线） | Raph Koster《A Theory of Fun for Game Design》 | 无（纯理论学习材料） |
| 5 | `Roobyx/awesome-game-design` | 开放游戏设计 GDD、Postmortem 与学术导航库 | 精选数百份历史名作 GDD、Pitch、GDC 演讲、DiGRA/Game Studies 论文与工具链接 | 跨学派大百科（MDA、Machinations、Lost Garden、The Gamer's Brain 等） | 无（资料导航目录） |

> 此外，我们也交叉比对了社区主流垂直品类设计技能（如 `roguelike`、`card-game`、`rpg`、`puzzle`、`tower-defense`、`survival-crafting`、`level-design`），用于检验四大品类基线的参数覆盖度。

---

## 2. 逐项深度拆解：可吸收的工程精华

### 2.1 `schell-game-design`：严守「感受先行」与诚实否定文化

该 Skill 虽仅有百余行，但在概念阶段立住了三条极有价值的防走偏护栏：

1. **体验倒推禁令（Experience First）**：Stage 1 强制禁止在明确「玩家应产生何种情绪体验」之前讨论功能列表、引擎或美术；若开发者回答「打怪」「抽卡」等活动，必须反译为情绪词（绝望、机智、爽快、紧张、优雅）。
2. **四元素和谐度显性判别**：Stage 2 用 `strong / needs work / missing` 对 Mechanics / Story / Aesthetics / Technology 逐项定级，并专门检索**元素自相矛盾**（例如温馨种田题材配严苛实时倒计时）。这直接启发了本仓库的 `DR-01`（MDA 自相矛盾）硬红线。
3. **剥离外驱压力测试（Intrinsic Core Test）**：Stage 3–4 追问「剥掉剧情、美术、数值成长与进度条后，核心循环能否独立支撑 10 分钟游玩」，强制要求至少存在 1 条可信的内在动机，防止把「伪装成游戏的数值打卡」当成好玩法。

### 2.2 `setcodes/gamedev-skills`（`game-designer`）：证据分层与最小假设实验

该 Skill 在文档工程和试玩认识论上克制且精准，最值得继承四点：

1. **四态认知边界**：强制区分 `confirmed decisions`（已拍板）、`observed behavior`（实测现象）、`proposals`（提议）与 `assumptions`（假设），禁止把「纸面推导」或「未测方案」写成已验证事实。
2. **明确区分「动作序列」与「有趣决策」**：指出「可重复的循环」本身不等于深度与乐趣；系统设计必须显性列出可用选项、已知信息、取舍代价与后果，专门排查假选择（看似不同实则同解）与强制苦差事。
3. **假设驱动的试玩协议**：要求把不确定性改写为可证伪的最小原型测试——声明前提、受众、观察项、以及**事前判定规则（Decision Rule）**，同时点出「纯伤害总量无法证明蓄力攻击是有趣决策，必须观察玩家何时在快攻与蓄力间切换及主动取消」。
4. **轻量文档映射**：按任务匹配产物（Concept / Vision / GDD / Feature Spec / Pitch），严禁为了改一个小机制强行写全套大部头文档。

### 2.3 `Claude-Code-Game-Studios`（CCGS）：跨文档单一真源与诚实 `NOT ASSESSED`

CCGS 是目前最接近工业化工作室流程的多 Agent 体系，其四项制度创新极具参考价值：

1. **跨系统实体注册表（`design/registry/entities.yaml`）**：把跨 GDD 共享的常数、公式、道具价值与产出区间沉淀到唯一注册表，任何子系统 GDD 不得暗自改写注册值，解决大型项目多文档数值打架顽疾。
2. **强制公式四件套与三类调参旋钮**：`systems-designer` 强制要求每条公式带齐「符号表达式 + 变量表（类型/范围/单位）+ 值域边界（含除零与负值防护）+ 算例」；`game-designer` 将数值参数划分为 **Feel Knobs（手感旋钮）**、**Curve Knobs（曲线旋钮）**、**Gate Knobs（节奏门控旋钮）**，避免乱调参数牵一发而动全身。
3. **`NOT ASSESSED — NO DATA` 反假绿原则**：`balance-check` 明确声明「没有证据不等于没有问题（Absence of evidence is never evidence of absence）」，输入缺失时必须返回 `NOT ASSESSED` 而非凭空编造 `HEALTHY`，这与 `game-playtest-guide` 的 `E0 = untested` 理念高度同频。
4. **文档新鲜度回执与反局部复审**：`design-review` 用文件哈希校验防止对未改文档重复收费，同时禁止在核心规则变动后只做「增量抽读」，防止漏检跨章节逻辑冲突。

### 2.4 垂直品类开源技能（`roguelike` / `card-game` 等）的实战启发

垂直品类技能把抽象原则落到了具体数学检查上，例如：
- `roguelike` 给出能量调度器离散速度比（`50/100/200` 避开 `110` 导致的莫名额外回合）、出生安全半径（`6–8` 格无怪）、以及**横向解锁优先于纵向纯数值通胀**的元成长原则；
- `card-game` 给出牌库稀释超几何计算（10 张牌抽 5 张单卡上手率 `50%`，20 张降至 `25%`）、卡组循环周期（Cycle Time = 牌库数 / 每回合抽牌数）、以及基于基准资源预算（1 费 = 6 伤或 5 格挡）的卡牌定价与无限触发深度封顶。

---

## 3. 现有开源方案的五大结构性盲区

尽管上述仓库在 Prompt 规范与角色分工上已经相当成熟，但放到真实游戏开发与「试玩评分 → 系统重构」的工程闭环中，存在五处致命短板：

| 盲区编号 | 现有开源方案的普遍短板 | 真实工程后果 |
|---|---|---|
| **G1 · 纯文本口算，缺乏可执行量化引擎** | 几乎所有设计评审与平衡检查（含 `schell-game-design`、`gamedev-skills`、CCGS `balance-check`）全靠大模型在对话里口头推理「有无支配策略」「经济是否通胀」 | LLM 在多轮复合增长、条件概率、状态反馈环中极易算错或产生幻觉；同一份配置今天审出“健康”、明天审出“失衡”，无法纳入 CI 回归 |
| **G2 · 缺乏统一的「好玩度」定量标尺与硬红线** | 要么只有定性口号（`APPROVE / CONCERNS / REJECT`），要么维度零散，无法回答「核心循环、认知负荷、决策熵、心流节奏、经济稳态各自得几分、哪条是阻断级硬伤」 | 团队在评审会上陷入“我觉得挺好玩 / 我觉得有点无聊”的主观拉锯，无法排列改动优先级 |
| **G3 · 经济系统停留在静态公式，无动态蒙特卡洛仿真** | 停留在列出 Faucet/Sink 表格或单一路径估算，无法捕捉 Machinations 正/负反馈耦合下的随机死锁、滚雪球发散与套利环 | 纸面看似收支平衡的经济，实跑 50 回合后 30% 玩家破产死锁、20% 玩家无限刷钱崩溃 |
| **G4 · 与真实试玩数据断链（没有“低分 → 设计处方”桥接）** | 试玩报告只停留在自由文本汇总（`Pain points / Confusion points`），未与客观试玩指标（如 `D1/D4/D5/D6/D7/D8/D9/D10`、四画像胜率梯度、不公平死亡率）建立确定性映射 | 试玩测出 `D6 = 2.0` 或 `D9 = 2.5` 后，策划仍靠拍脑袋“把怪血量调低 20%”，治标不治本，甚至改 A 坏 B |
| **G5 · 边界不清，设计、手感、UI 与代码施工混作一团** | 把打击感顿帧、HUD 字号对比度、架构 bug 和玩法规则缺陷混进同一份评审意见，缺乏正交路由 | 改了半天玩法数值，实际扣分来自 `D3` 打击感缺失或 `A5` UI 不可读；反之亦然 |

---

## 4. `game-design-guide` 的五大超越点与架构锚定

针对上述五大盲区，`game-design-guide` 从立项之初就确立了「**理论严谨、数学可算、模拟可复现、试玩可闭环、五仓严格正交**」的工程范式：

| 超越维度 | 开源基线常见做法 | `game-design-guide` v1.0 工程超越方案 | 对应工具 / 产物 |
|---|---|---|---|
| **1. 单源定量标尺 (`F1–F8` + `DR-01..DR-06`)** | 纯定性清单 + 主观三档判定 | 建立权重和严格为 `100` 的 **`F1–F8` 八维好玩度标尺** + **6 条可机检设计红线 `DR-01..DR-06`**；沿用 `E0–E3` 证据封顶与 `AI ≤ 4.5` 硬封顶（`5.0` 须真人校准），杜绝「纸上 5 分假绿」 | `data/design-rules.v1.0.json` · `score` 子命令 |
| **2. 零依赖结构化静态审计（认知/选择/节奏）** | 人工阅读 GDD 靠经验感觉找问题 | 纯 Python 3.9+ 标准库 CLI 直接量化：① `loop-audit` 检查原子循环四拍与 30 秒窗口未组块概念 `≤ 3`（`DR-04`）；② `choice-audit` 计算香农归一化熵 $H_{\text{norm}} = H / \log_2(N)$、检出 `>65%` 告警 / `>80%` `DR-02` 支配策略、核查 Keystone 质变占比与三角性；③ `pacing-curve` 量化首反馈 `≤15s`、喘息谷占比 `15%–25%`、连续高压超时 `>120s` 与空等占比 `≥15%`（`DR-06`），并输出零依赖 SVG 兴趣曲线 | `brief` / `loop-audit` / `choice-audit` / `pacing-curve` |
| **3. 确定性种子 Machinations 蒙特卡洛模拟器** | 静态 Excel 收支表或 LLM 估算 | 内置可复现随机种子的图论经济仿真器（支持 `pools`、`sources`、`drains`、`converters`、`feedback_edges` 正/负反馈），一次跑 `100–1000` 局统计**死锁率、通胀倍比、套利环与 P10/P50/P90 轨迹**，自动触发 `DR-03` | `economy-sim` 子命令 |
| **4. 试玩评测 → 经典理论设计处方闭环** | 试玩日志和策划改案两张皮 | 新增 `prescribe` 跨仓桥接器：直接消费 `game-playtest-guide` 的 `merged.json`、`metrics.json`、`findings.json`、`video-score.json`，按 `action / card-rpg / management / puzzle` 四品类输出带**经典理论透镜引证 + 机制改造方案 + 数值起步带 + 副作用护栏 + 最小灰盒验证实验**的处方与 `GD01..GDnn` 施工卡 | `prescribe` / `tasks` / `report` 子命令 |
| **5. 五仓正交分流协议** | 所有问题塞进同一设计/研发对话 | 严格锁定五仓职责边界：`game-design-guide` 专治**玩法规则、乐趣结构、经济与节奏设计**；打击感入 `game-hit-feel-guide`；界面可读入 `game-ui-guide`；系统实现入 `game-dev-guide`；只读取证与放行入 `game-playtest-guide` | 五仓正交路由表（详见第 6 篇） |

---

## 5. 五大设计理论体系与 `F1–F8` 标尺映射总览

为避免理论堆砌而不落地，本系列后续 6 篇研究底稿将 8 位公认大师的经典著作全部锚定到 `F1–F8` 标尺与 `DR-01..DR-06` 红线上：

| 维度 | 权重 | 对应 `game-playtest-guide` 维度 | 理论源头与核心模型 | 对应研究底稿 | 对应红线 / 机检命令 |
|---|---:|---|---|---|---|
| **F1 · 核心循环与首 30 秒钩子** | 15 | `D1` | Koster 原子动词四拍、Schell 核心循环压力测试、首 15s 钩子法则 | 第 1、3 篇 | `brief` / `loop-audit` / `pacing-curve` |
| **F2 · 模式学习与认知负荷** | 15 | `D1`, `D4` | Koster 组块学习、Hodent 工作记忆 `≤3` 窗口、任天堂四步做中学 | 第 1 篇 | `DR-04` · `loop-audit` |
| **F3 · MDA 情感一致性与规则优雅度** | 10 | `D6`（含 `P0`） | Hunicke/LeBlanc/Zubek MDA、Schell 四元组、Sylvester 优雅度比率 | 第 2 篇 | `DR-01` · `brief` |
| **F4 · 有趣决策与风险回报三角** | 15 | `D6` | Sid Meier 有趣决策、Salen & Zimmerman 有意义玩法、Schell 三角性、香农熵 | 第 4 篇 | `DR-02` · `choice-audit` |
| **F5 · 心流通道与兴趣曲线** | 15 | `D5`, `D9` | Csikszentmihalyi 心流走廊、Schell 锯齿兴趣曲线、四画像胜率梯度 | 第 3 篇 | `DR-06` · `pacing-curve` |
| **F6 · 模式变奏与防过早看穿** | 10 | `D7` | Koster Grokking 厌倦曲线、任天堂扭转（Twist）机制、组合变奏密度 | 第 1、3 篇 | `DR-05` · `loop-audit` / `pacing-curve` |
| **F7 · 构筑协同与涌现深度** | 10 | `D8` | Keystone 质变升级、构筑协同图连通度、正交机制乘数、公平前摇 | 第 4 篇 | `DR-02` · `choice-audit` |
| **F8 · 内部经济正负反馈与长线动机** | 10 | `D10` | Adams & Dormans Machinations、SDT 内在动机、横向元成长与 Near-Miss 钩子 | 第 3、5 篇 | `DR-03` · `economy-sim` |

---

## 参考与引用来源

1. `threeaus/schell-game-design` — 基于 Jesse Schell 透镜体系的早期概念评审 Skill（MIT/开源参考）
2. `setcodes/gamedev-skills`（`skills/game-designer`）— 面向跨引擎游戏策划的系统设计、假设试玩与文档分级 Skill（MIT）
3. `Donchitos/Claude-Code-Game-Studios` — 多角色游戏研发 Agent 编排、实体注册表与 `NOT ASSESSED` 审校工作流
4. `cool8jay/Theory-of-Fun-for-Game-Design` — Raph Koster《A Theory of Fun for Game Design》结构化章节学习索引
5. `Roobyx/awesome-game-design` — 开放游戏设计文档（GDD）、事后复盘（Postmortem）与学术文献索引库
6. `game-playtest-guide`（方案 A 十三维评分规则、证据封顶 `E0–E3` 与跨仓分流架构）
