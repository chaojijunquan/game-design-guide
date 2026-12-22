"""`prescribe` & `route` subcommands: Cross-repo bridge from game-playtest-guide / design scores to theory-grounded prescriptions & 5-repo routing."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .schema import (
    ALL_DIMS,
    as_float,
    load_rules_json,
    normalize_genre,
    round_half_up,
)
from .scorer import score_design, synthesize_evidence_from_playtest

SYN01_COUPLING_KEYWORDS: Tuple[str, ...] = (
    "强耦合",
    "移瞄耦合",
    "朝向耦合",
    "朝向锁",
    "锁死",
    "无法风筝",
    "不能风筝",
    "风筝死锁",
    "coupled",
    "aim lock",
    "cannot kite",
)

CLOSED_STATUSES = {"closed", "resolved", "fixed", "closed_verified", "wontfix", "rejected", "duplicate"}

WAVE_1 = "Wave 1: 核心循环与体验止血"
WAVE_2 = "Wave 2: 有趣决策与构筑变奏"
WAVE_3 = "Wave 3: 心流曲线与长线留存"
WAVE_ORDER = (WAVE_1, WAVE_2, WAVE_3)

DESIGN_WAVES: Dict[str, str] = {
    "F1": WAVE_1,
    "F2": WAVE_1,
    "F3": WAVE_1,
    "F4": WAVE_2,
    "F5": WAVE_3,
    "F6": WAVE_2,
    "F7": WAVE_2,
    "F8": WAVE_3,
}

DESIGN_SKILL_ROUTES: Dict[str, str] = {
    "F1": "game-design-brief -> game-design-loop",
    "F2": "game-design-loop",
    "F3": "game-design-brief -> game-design-loop",
    "F4": "game-design-loop",
    "F5": "game-design-balance",
    "F6": "game-design-loop",
    "F7": "game-design-loop",
    "F8": "game-design-balance",
}

PLAYTEST_TO_DESIGN: Dict[str, List[str]] = {
    "D1": ["F1", "F2"],
    "D4": ["F2"],
    "D5": ["F5"],
    "D6": ["F3", "F4"],
    "D7": ["F6"],
    "D8": ["F7"],
    "D9": ["F5"],
    "D10": ["F8"],
}

# Rich, genre-aware design prescription playbooks for F1-F8
DESIGN_PLAYBOOK: Dict[str, Dict[str, Any]] = {
    "F1": {
        "title": "重构核心循环与首 30 秒正反馈钩子",
        "playtest_dims": ["D1"],
        "redlines": ["DR-06"],
        "strategic_direction": "以 Koster 原子动词闭环与 Schell 开场兴趣钩子为纲，先把首 15 秒微循环打通成「进场即玩、秒获反馈、1 秒重开」的正反馈飞轮。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "加 Feature Flag 关闭开场长说明弹窗与前奏动画，把首个必达微目标前置到开场 5–8 秒出生视野内，独立验证首杀/首分节拍。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "在核心循环状态机建立 `HookStage -> CoreLoop -> InstantRestart` 三态，确保核心动词（移动/闪避/反击）的收益直接写入同一能量或经验池，死亡后 0.5–1.0s 一键重置。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "调校首个微目标血量/门槛使新手 P50 在 6–12s 内完成首杀（卡牌/经营 <= 25s），单拍反馈周期锁定 2–5s，首波刷怪密度降至常规波的 55–65%。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "给首个微目标加高对比瞄准/高亮脉冲与首次得分递增音高音效；首次阵亡弹窗只展示「1 句死因 + 1 句解法 + Enter 1 秒重开」按钮。",
            },
        ],
        "lenses": [
            ("Koster", "用「观察→决策→行动→即时反馈」原子动词建立第一条可学习的模式回路"),
            ("Schell", "开场 15 秒内给玩家一个高辨识度的微型胜利与情绪钩子（Lens of Interest Curve）"),
        ],
        "changes": {
            "action": [
                "将首个可击杀/可得分微目标前置至开场 5-10 秒，进场直接可操作，删除前置长弹窗",
                "把核心动词（移动/冲刺/攻击）绑上同一正反馈环（如擦弹即充能、命中即掉落经验球）",
                "首次失败时给出 1 句因果提示（死因 + 下一次解法）并提供一键 1 秒重开",
            ],
            "platformer": [
                "开场 10 秒内给一条安全必达跳跃/收集引路线（金币/光点弧线直指落点），零弹窗即上手",
                "立即可用 80-120ms 土狼时间（Coyote Time）、100-140ms 跳跃缓冲与可变跳高，确保第一跳就利落",
                "首次失误掉落后 0.5 秒无黑屏回弹至最近安全平台，保住流畅试错冲动",
            ],
            "shooter": [
                "开场 8-12 秒内安排首个低甲靶标与明确爆头/击杀反馈，进场即可开火换弹",
                "将核心射击闭环（瞄准→点射→掩体换弹→击杀补给）在首战 30 秒内跑通，删除前置长过场",
                "把受击方向指示与低弹匣音效前置到第一场交火，让攻防信息即时闭环",
            ],
            "card-rpg": [
                "首回合手牌固定为 1 组低门槛协同牌，60 秒内完成首次破防/斩杀正反馈",
                "用战场高亮和敌人明确攻击意图替代规则文字说明，确保首战建立「打牌→收益」闭环",
            ],
            "tower-defense": [
                "首波前 20 秒给 1 个高辨识度路口建造位与足够资金，落塔即刻可见射程圈与首杀收益",
                "为首波设计明确行进路径虚线与「提前开波领金币」按钮，消除开局干等感",
            ],
            "management": [
                "开局直接给一个 30 秒内可闭合的微产出循环（建造→产出→即时到账升级）",
                "前置首个里程碑奖励并清晰标示下一步最高杠杆操作，避免开局空等资源",
            ],
            "survival-crafting": [
                "开场 25 秒内把首堆采集物与首个可合成工具放在出生视野内，完成「采集→合成→提效」首闭环",
                "开局直接给首个庇护所微目标与昼夜倒计时锚点，避免出生迷茫无事可做",
            ],
            "puzzle": [
                "第一关仅验证单一核心规则且无需试错猜谜，10 秒内触发首次「Aha!」顿悟反馈",
                "把教学嵌进关内地形约束，零弹窗直接开玩",
            ],
            "narrative": [
                "前 30 秒直接抛入首个戏剧冲突或悬念钩子，并给出 1 次立刻影响角色反应的有感交互抉择",
                "删除开场长达 2 分钟的背景设定百科播报，把世界观切碎融进角色对白与现场物件交互",
            ],
            "pvp-party": [
                "把对局开场 15 秒内设计为必发生首次交火/抢点或合作配合，进场即有击退/抢分即时反馈",
                "局内倒地/出局后用短复活或观战互动填平空窗，结算后 3 秒内一键再来一局",
            ],
        },
        "numeric_band": "首正反馈耗时 P50 <= 15s（动作/解谜）或 <= 30s（卡牌/经营）；原子循环单拍 2-5s",
        "guardrails": [
            "切勿为了提速把所有后期系统一次性塞进前 30 秒，防止触发 DR-04 认知过载",
            "保留高手可跳过的节奏通道，避免二周目反复被迫看引导",
        ],
        "experiment": {
            "duration_min": 30,
            "setup": "灰盒移除开场说明弹窗，在开场 8 秒处放置首个必达反馈微目标",
            "action": "让 3 名未接触过本项目的新手或新手画像脚本连续盲玩 5 局",
            "metric": "first_success_p50_s 与首 30 秒主动交互率",
            "pass_threshold": "first_success_p50_s <= 15s（卡牌/经营 <= 30s）且零迷路卡死",
        },
    },
    "F2": {
        "title": "压缩认知负荷与补齐可预测前摇（做中学四步教学）",
        "playtest_dims": ["D1", "D4"],
        "redlines": ["DR-04"],
        "strategic_direction": "遵循 Hodent 30 秒工作记忆 <=3 概念上限与任天堂四步做中学，用可预测前摇和场景示能替代文字墙与突袭暴毙。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "拆分前 90 秒新机制开关，按「安全引入 → 变奏 → 测验 → 综合」四步分窗投放，并强制把屏幕边缘刷怪点外移至安全预警距离。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "为所有敌方攻击/刷怪节点在数据表补充 `telegraph_ms`、`telegraph_type` 与 `safe_spawn_radius` 字段，攻击状态机统一增加 `Windup(Telegraph) -> Active -> Recovery` 前摇态。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "致死攻击与贴边刷怪前摇锁定 `500–900ms`，刷怪距玩家最小半径 `>= 180px`（或 2.5 倍身位），每 30s 新概念数 `<= 3`、单步提示 `<= 45` 字，目标不公平死占比 `<= 5%`。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "按敌种区分预警图形与色相（冲锋=红箭头、重装=橙裂地圈、远程=紫瞄准线）并避让 HUD 安全区，叠加 0.3s 提前量专属提示音。",
            },
        ],
        "lenses": [
            ("Hodent", "工作记忆 30 秒窗口仅承载 <=3 个未组块新概念；改文字墙为做中学与视觉示能"),
            ("Koster", "按「安全引入→变奏→测验→综合」四步将新机制组块为直觉模式"),
        ],
        "changes": {
            "action": [
                "将所有致死攻击前摇统一拉长至 0.5-0.9s，配地面警示圈/蓄力闪光与独特前摇音",
                "拆分前 90 秒新概念：每 30 秒最多引入 2 个未组块机制，删减单步超过 45 字的文本",
                "对屏幕外突袭或高速弹幕加边缘方向指示器，消除无预兆暴毙",
            ],
            "platformer": [
                "按任天堂四步做中学设计每一段新地形（安全演示→无死亡风险尝试→组合障碍→综合冲刺）",
                "区分致命尖刺、可踩平台与背景装饰的明度/轮廓对比，并对掉落陷阱/移动机关加 0.5s 启动前摇",
                "银河城锁钥门在地图与现场门框用统一图标示能（标明所需能力），消除迷路与假死路挫败",
            ],
            "shooter": [
                "为高伤狙击/手雷/近战突袭配置清晰激光瞄准线、落点警告圈与空间音效方位提示，杜绝无征兆秒杀",
                "前两场交火分批引入瞄准、掩体与战术装备（每 30 秒 ≤ 2 个新键位），用靶场实操替代按键说明书",
                "统一命中反馈准星、护甲碎裂与受击方向弧，确保玩家 0.3 秒内读懂威胁来源",
            ],
            "card-rpg": [
                "敌方下回合完整意图（伤害/防御/异常）覆盖率拉到 >=95%，大招提前 1 回合蓄力预警",
                "首战仅展示基础攻防与费用，词条关键词用悬停短卡分批解锁",
            ],
            "tower-defense": [
                "波前清晰预览下波敌种、抗性（护甲/魔抗/飞行/隐身）与行进路线，杜绝无预告偷家崩盘",
                "前 3 波只投放 2-3 种基础塔与 2 种基础怪，用悬停克制图标替代长段数值说明",
            ],
            "management": [
                "资源缺口、危机与维护费提前 1-2 个周期预警并附因果链路高亮",
                "面板信息分级折叠，30 秒内只暴露当前决策必需的 3 个核心指标",
            ],
            "survival-crafting": [
                "按工作台阶梯渐进解锁配方，初期制作栏仅显示当前可采集原料对应的 3-5 个必需配方",
                "饥饿/体温/夜袭等致命生存阈值提前 1 个昼夜周期分级预警并附直观解法提示，避免莫名暴毙",
            ],
            "puzzle": [
                "违规或死局即时用高亮连线指出冲突源，而不是沉默失败",
                "每引入一条新规则先给 1 关无干扰安全练习关，再与旧规则合流",
            ],
            "narrative": [
                "前 3 分钟控制新登场人物与专有名词在 3 个以内，用角色立绘/表情与行动展露性格而非设定墙",
                "关键线索与人物关系用轻量档案/关键词高亮随查随看，确保抉择前玩家清晰掌握利害背景",
            ],
            "pvp-party": [
                "用 30 秒交互热身或场地地面光圈示能核心胜负规则，不靠开局文字弹窗讲解规则",
                "敌我技能颜色/轮廓严格区分阵营，大招与环境灾害统一给 0.6-1.0s 视听前摇防混乱暴毙",
            ],
        },
        "numeric_band": "30s 窗口未组块概念 <= 3；单步说明 <= 45 字；伤害前摇 0.5-0.9s；不公平死亡 <= 5%",
        "guardrails": [
            "拉长前摇后需同步核对高手局胜率，避免动作游戏变得过于迟缓",
            "前摇特效颜色须与可拾取增益物强区分，防止视觉混淆",
        ],
        "experiment": {
            "duration_min": 45,
            "setup": "在灰盒中把关键敌人前摇调至 0.7s 并拆掉长文本弹窗，改为关内两步触发",
            "action": "回放 20 次死亡前 1 秒录像并记录盲玩新概念理解耗时",
            "metric": "unfair_death_ratio 与 30s 窗口未组块概念数",
            "pass_threshold": "unfair_death_ratio <= 5%，30s 未组块概念 <= 3",
        },
    },
    "F3": {
        "title": "修复 MDA 情感自相矛盾与提升规则优雅度",
        "playtest_dims": ["D6"],
        "redlines": ["DR-01"],
        "strategic_direction": "从 MDA 目标美学反推核心机制并践行 Sylvester 规则优雅度，切除违背立项核心体验的反直觉耦合（如移瞄锁死）与特例惩罚。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "用运行时开关隔离冲突机制（如解耦移动向量与瞄准向量：支持鼠标/右摇杆独立瞄准或自动锁定最近威胁 + 手动覆写），在灰盒 10 分钟内对比玩家核心动态。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "重构角色控制数据结构，将 `move_dir` 与 `aim_dir` 拆分为两个正交字段；合并孤立特例规则进统一交互表，使主副 MDA 靶心收敛至 `<= 3` 项且 `DR-01 = 0`。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "用「边退边打（风筝）有效命中率」与「规则优雅度 = 涌现交互 / 核心规则 >= 1.5」作为量化标尺，将核心机制参数调整至不靠特例补丁即可自然涌现目标情绪。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "明确分离移动朝向（尾焰/脚步）与瞄准朝向（准星/炮口激光线），在目标核心动态（如风筝命中/擦弹充能）触发时给即时连击光效与音阶上扬反馈。",
            },
        ],
        "lenses": [
            ("MDA", "从目标美学（Aesthetics）反推动态（Dynamics）与机制（Mechanics），切除对抗性规则"),
            ("Sylvester", "追求规则优雅度 Elegance = 涌现深度 / 规则复杂度，用统一机制替代特例补丁"),
        ],
        "changes": {
            "action": [
                "把主副 MDA 乐趣靶心收敛至 <=3 项，删除与核心体验相悖的惩罚或强制打断机制",
                "将孤立机制合并进核心循环（如把回血/输出/充能统一到主动进攻或擦弹风险动作上）",
                "开工改数值前先完成证据三态评审（confirmed/assumed/unknown），避免治标不治本",
            ],
            "platformer": [
                "用 3-4 个核心移动动词（跑/跳/冲/抓墙）在地形与敌人间一物多用，优雅度 >= 1.8，砍掉一次性杂技机关",
                "校验银河城锁钥拓扑图零软锁（任何钥匙不可置于其对应门之后），并让回溯路径自带新捷径爽感",
            ],
            "shooter": [
                "统一 TTK、机动性与掩体设计服务同一 MDA（快节奏街机移动射击 vs 硬核战术架枪），消除规则撕裂",
                "删减违背核心射击爽感的冗余惩罚（如无意义超长跑图或惩罚主动进攻的强制硬直）",
            ],
            "card-rpg": [
                "检查费用、过牌与构筑主题是否服务同一核心乐趣，砍掉拖慢节奏的纯杂牌与无意义过渡战",
                "让同一核心关键词同时作用于攻防与资源循环，提升规则优雅度至 >= 1.8",
            ],
            "tower-defense": [
                "让塔位拓扑、路径阻挡与技能触发统一服务策略阵地美学，删除与布防思考冲突的纯手速微操负担",
                "精简重叠定位防御塔，使每座塔在克制矩阵中承担唯一清晰角色（优雅度 >= 1.6）",
            ],
            "management": [
                "剥离与核心经营幻想冲突的纯手工重复点击惩罚，明确「策略取舍」还是「轻松建造」主轴",
                "让同一核心资源同时牵动扩张与维护两张系统，减少孤立特例规则",
            ],
            "survival-crafting": [
                "把采集、建造、探索与生存压力统一进「基地庇护 ↔ 远征冒险」单一大环，砍掉与冒险割裂的纯家务数值条",
                "用可升级自动化设施逐步替代中期重复手工操作，防止生存幻想退化为繁琐打工",
            ],
            "puzzle": [
                "砍掉破坏逻辑推导纯粹性的随机运气要素或无意义计时压迫",
                "优先复用 3-4 条基础规则的组合边界来生成新谜题，优雅度 >= 2.0",
            ],
            "narrative": [
                "确保交互机制直接服务目标情绪（悬疑推理/情感羁绊/道德两难），删除打断沉浸感的硬塞小游戏",
                "把分支状态变量收敛到 3-5 条核心关系/立场轴，让每次选择都能在后续场景自然回响",
            ],
            "pvp-party": [
                "明确「严肃竞技深度」或「派对混乱喜剧」主轴，禁止在同一主模式内混入相互拆台的随机秒杀与硬核惩罚",
                "让地图机关、道具与角色能力围绕核心对抗目标产生可读交互（优雅度 >= 1.6）",
            ],
        },
        "numeric_band": "MDA 主副靶心 <= 3 项；MDA 冲突数 = 0；规则优雅度 >= 1.5（卡牌 >= 1.8，解谜 >= 2.0）",
        "guardrails": [
            "切勿在未验证核心矛盾是否消除前继续堆叠新系统或新数值",
            "保护已验证的高分亮点（L 发现），精简规则时不误删核心爽点",
        ],
        "experiment": {
            "duration_min": 45,
            "setup": "列出全部核心规则与冲突机制，在灰盒开关中关闭 1-2 条反向惩罚规则",
            "action": "对比开关前后 10 局玩家行为轨迹与主观感受记录",
            "metric": "MDA 目标行为触发率与结构性 P0 复现次数",
            "pass_threshold": "DR-01 矛盾清零，目标核心动态触发率提升 >= 30%",
        },
    },
    "F4": {
        "title": "消除支配策略与建立风险回报三角（有趣决策）",
        "playtest_dims": ["D6"],
        "redlines": ["DR-02"],
        "strategic_direction": "以 Sid Meier 有趣决策与 Schell 风险回报三角性为核心，打破单一安全解法，让玩家每 10–20 秒在「高风险高收益 vs 稳健保命」间做可辨识且可整合的取舍。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "在灰盒原型加入 1 个主动战术动作（如短 CD 冲刺/爆发清弹）与 1 个反绕边风险回报激励（如近距离/中心区高倍率充能），验证玩家是否主动切入危险区。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "为每个战术动作与决策选项建立结构化契约 `{cost_or_risk, upside, situational_edge, cooldown_s}`，确保无严格支配选项（`dominated_by = null`）且选项彼此形成三角克制。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "以 `choice-audit` 监控选项分布：单一策略占比压至 `<= 65%`（红线 `<= 80%`）、香农归一化熵 `H_norm >= 0.75`，近距高风险收益倍率起步设 `1.5x–1.8x` 并按 10–15% 步长微调。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "为高风险高回报区域与冲刺无敌帧加清晰光环/残影与倍率跳字，让玩家即时看懂「为什么冒险值了」以及「为什么贪刀吃亏」。",
            },
        ],
        "lenses": [
            ("Sid Meier", "好游戏是一连串有趣决策：消除单一无脑最优解，让玩家因局势而改变策略"),
            ("Schell", "应用风险回报三角性（Triangularity）：安全低收益 vs 高风险高回报各具明确代价"),
            ("Salen-Zimmerman", "每个选择必须同时可辨识（即时看出差异）且可整合（实质改变后续战局）"),
        ],
        "changes": {
            "action": [
                "打破边缘绕圈/单一安全解法：引入迫近压力机制（场地收缩、远程封走位或贴脸高倍率奖励）",
                "为每个选项补齐「明确代价 + 情境优势」，削弱使用率 >80% 的支配招式并拉抬冷门战术",
                "确保每 10-20 秒出现一次「贪输出/贪资源 vs 保生存」的风险回报三角抉择",
            ],
            "platformer": [
                "在主路径外铺设「稳健低收益主路 vs 高风险高回报捷径/隐藏收集」双轨地形，制造实时走位权衡",
                "给冲刺/格挡/蓄力跳赋予明确代价（冷却/落地硬直/资源消耗），避免单一无敌招通吃全关",
            ],
            "shooter": [
                "建立「正面掩体架枪 vs 侧翼包抄高风险高回报 vs 道具压制」空间三角，杜绝单一蹲点通解",
                "拉开枪械交战距离、伤害衰减、换弹窗口与弹药成本的权衡，把单把武器选取率压至 <= 65%",
            ],
            "card-rpg": [
                "压缩全能万金油强卡，用费用/手牌上限制造每回合「至少两张都想打但只能打一张」的取舍",
                "按敌方意图差异化弱点（高甲/高频/召唤），让不同出牌顺序产生显著收益差",
            ],
            "tower-defense": [
                "建立清晰克制矩阵（单体破甲 vs 群伤溅射 vs 对空防空 vs 减速控制），消除全能万金油唯一最优塔",
                "引入「即时造塔稳守 vs 留钱吃利息贪后期」的经济风险回报三角，并给不同出怪口制造布防取舍",
            ],
            "management": [
                "为投资路线设定差异化回本周期与维护风险（短平快低上限 vs 长周期高风险高爆发）",
                "收紧关键瓶颈资源（人力/地块/电力），杜绝「全都要」消除假选择",
            ],
            "survival-crafting": [
                "用背包负重/时间窗口制造「继续深入高危区贪稀缺资源 vs 见好就收安全带回基地」的经典冒险权衡",
                "让基地选址与建造资源存在互斥取舍（防御易守 vs 资源富集 vs 交通便利），消除唯一最优开局",
            ],
            "puzzle": [
                "移除可暴力穷举或固定套路通解的冗余操作，给每步有限资源/步数制造权衡",
                "确保核心解具备清晰逻辑推演锚点，避免猜测式假决策",
            ],
            "narrative": [
                "消除「无论选哪个都回到同一句台词」的假分支串珠：每个关键抉择须带来可辨识的关系/信息/资源后果",
                "用价值观两难或资源有限（时间/信任/秘密）替代「明显好人 vs 明显坏人」的无脑支配选项",
            ],
            "pvp-party": [
                "建立「快攻压制 → 运营发育 → 稳守反打」或角色/装备循环克制三角，削弱版本唯一解（选取率 <= 65%）",
                "在局内设置高价值中立目标或风险道具，迫使双方围绕争夺与反蹲持续做动态博弈",
            ],
        },
        "numeric_band": "单一策略占比 <= 65%（红线 <= 80%）；香农归一化熵 >= 0.70；决策节奏 10-20s/次",
        "guardrails": [
            "削弱支配策略时同步增强替代策略的正反馈，避免玩家觉得「全都变弱变憋屈」",
            "每次仅调 1-2 个关键杠杆（10-20% 步长），防止引发新的单一支配解法",
        ],
        "experiment": {
            "duration_min": 45,
            "setup": "在灰盒加入反绕边压力源（如中心高收益区 + 贴脸奖励 x1.8）并记录选项使用率",
            "action": "跑 20 局对比策略分布，计算香农归一化熵与拿掉主招后的胜率变化",
            "metric": "dominant_strategy_share 与 normalized_entropy",
            "pass_threshold": "dominant_strategy_share <= 65%，normalized_entropy >= 0.75",
        },
    },
    "F5": {
        "title": "校准锯齿兴趣曲线、喘息谷与四画像心流通道",
        "playtest_dims": ["D5", "D9"],
        "redlines": ["DR-06"],
        "strategic_direction": "按 Csikszentmihalyi 心流走廊与 Schell 锯齿兴趣曲线重排波次节拍，用「加压峰 + 15–25% 喘息谷」拉开四画像胜率梯度并消除 20–40s 断崖团灭。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "把单调递增的刷怪计时器替换为分段波次脚本：每 25–45s 高压波后插入 6–12s 喘息谷（清怪缓冲 + 拾取/三选一），先在灰盒测通 60s 生存通关链路。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "接入节拍器导演类（参考 `PacingEconomyDirector`），维护 `phase ∈ {hook, pressure, peak, relief, boss}` 状态机、场内敌群威胁预算上限与死因遥测埋点。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "按 10–15% 步长回调陡坡波次的追兵速度与刷怪间隔，使喘息谷占比落在 `15%–25%`、空等 `< 10%`、单一死因 `< 50%`，四画像通关率严格满足 `novice(0-15%) < mid(5-30%) < skilled(45-85%)`。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "高压峰到喘息谷切换时给明确波次横幅、环境色温/BGM 强度缓降与补给掉落光柱，让玩家听见并看见「扛过一波、该喘息变强了」。",
            },
        ],
        "lenses": [
            ("Csikszentmihalyi", "动态对齐挑战强度与玩家技能成长，防止陡坡焦虑或长平坦无聊"),
            ("Schell", "构建锯齿兴趣曲线：开场钩子→波浪加压峰与 15-25% 喘息谷交替→终局高潮"),
        ],
        "changes": {
            "action": [
                "将连续超过 120 秒的高压波拆分为 45-70 秒加压段 + 10-18 秒喘息谷（选遗物/捡补给/整备）",
                "清理空等刷怪间隔（dead_wait 压到 <10%），允许提前触发下一波或填充可选微操作",
                "小步微调陡坡波次参数（每次 10-15%），使中档首通率落在 5-30%、高手 45-85%",
            ],
            "platformer": [
                "将连续高难度跳跃段控制在 60-90 秒内，段尾必设安全平台/存档点与风景收集喘息谷（占比 15-28%）",
                "压缩死亡后重生跑图时间至 <= 2 秒，禁止把重复跑空路当作难度惩罚",
            ],
            "shooter": [
                "按「接敌侦察 → 高强度交火峰 → 战后搜刮/换弹/转移喘息谷（15-25%）」编排关卡与波次",
                "用动态刷怪导演或目标推进压缩空旷跑图空等（dead_wait < 10%），保持 TTK 与掩体节奏张弛有度",
            ],
            "card-rpg": [
                "在精英/Boss 节点前稳定配置 1 个休整/强化喘息节点，避免连续高压连战致死",
                "加快结算动画与跳过冗余过场，将无效等待压至 <10%",
            ],
            "tower-defense": [
                "将波间布防/卖塔/升科技喘息窗维持在 18-32%，同时提供「提前开波」与倍速键压缩垃圾等待",
                "每 3-4 波常规压力波后安排 1 波精英/特性高峰波，避免后期沦为无聊站桩看戏",
            ],
            "management": [
                "用可选微操作、事件预览或倍速调节填平等待产出空档（dead_wait <10%）",
                "在中后期引入周期性外部压力峰（审查/旺季/灾害），打破中盘无挑战平缓期",
            ],
            "survival-crafting": [
                "校准「白天远征/采集探索（加压）↔ 基地修建/烹饪整备（20-35% 喘息谷）↔ 周期夜袭/灾变（高峰）」锯齿节拍",
                "用快速旅行/传送点与批量制造压缩中后期纯跑图和读条等待（dead_wait < 10%）",
            ],
            "puzzle": [
                "重排关卡曲线：每 3-4 个烧脑难关后穿插 1 个爽快低摩擦「喘息演示关」",
                "平滑难度跃迁，保证首关通过率 >=85% 且后续不出现断崖跳级",
            ],
            "narrative": [
                "按「钩子事件 → 悬念升温 → 情感高潮 → 20-35% 舒缓日常/角色消化谷」编排章节张力曲线",
                "支持快进已读、打字机加速与回看对话日志，杜绝不可跳过的拖沓演出造成垃圾等待",
            ],
            "pvp-party": [
                "设计清晰的局内阶段加速（开局争夺 → 中期资源高潮 → 终局缩圈/加时赛），将回合间等待压至 12-25%",
                "用小回合快结算与平滑匹配梯度确保新手有高光时刻、高手凭操作与配合拉开稳定胜率差",
            ],
        },
        "numeric_band": "喘息谷占比 15-25%；连续高压 <= 120s；空等 < 10%；单次调参步长 10-15%",
        "guardrails": [
            "喘息谷不是空白等待，必须承载构筑抉择、补给或预期建立",
            "不可为照顾新手而削平高手胜率梯度（保持 novice < mid < skilled）",
        ],
        "experiment": {
            "duration_min": 40,
            "setup": "按锯齿曲线重排 5 分钟波次表（每 55s 加压 + 15s 选遗物喘息）并清除 0 敌空档",
            "action": "运行 pacing-curve 审计与四画像各 5 局采样，核对胜率梯度与死因集中度",
            "metric": "relief_ratio、max_continuous_high_pressure_s、dead_wait_ratio 与四画像胜率",
            "pass_threshold": "relief_ratio 在 15-25%，连续高压 <= 120s，空等 < 10%，单一死因 < 50%",
        },
    },
    "F6": {
        "title": "引入旧机制组合变奏，防止过早 Grokking 与数值海绵",
        "playtest_dims": ["D7"],
        "redlines": ["DR-05"],
        "strategic_direction": "运用 Koster 模式变奏原理与 Schell 变化透镜，把第 3 类威胁与机制组合变奏前置到 20–35s 主游玩窗口内，用行为正交替代纯刷怪加密和加血海绵。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "将后期才解锁的第 3 类敌型/环境事件前移到首分钟中段（如 25–30s），在灰盒用 3 种基础行为模型（追击逼位 / 重装冲撞 / 远程封线）拼出 4 组组合波。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "以数据驱动的 `wave_composer` 编排规则替代硬编码刷怪间隔，给每波配置 `enemy_mix`、`formation` 与 `arena_modifier`，强制相邻两波至少变化 1 个战术变量。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "锁定前 5 分钟每 `20–45s` 出现 1 次新威胁变奏（纯重复段 `< 60s`）；削减无意义血量膨胀系数（后期小怪 HP 倍率 `<= 1.6x`），改为组合数量与弹幕角度变化。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "新敌型/新变奏首次登场时给 1 秒高亮轮廓剪影与独特进场音效，让玩家无需读字就能瞬间识别新规则威胁。",
            },
        ],
        "lenses": [
            ("Koster", "一旦玩家完全看穿模式（Grokking），纯加血加攻只会制造数值海绵枯燥；须用模式变奏续命"),
            ("Schell", "用有限机制的交叉组合与空间约束变化创造新挑战（Lens of Variety）"),
        ],
        "changes": {
            "action": [
                "用 2-3 种行为正交敌型（冲锋逼位 + 远程封线 + 分裂控场）做组合波次，而非同怪换色加血",
                "前 5 分钟每 45-60 秒引入一个新威胁变奏或地形环境变量，消除 >=60s 纯重复段",
                "降低后期小怪无意义血量膨胀，改为提升弹幕模式复杂度与协同配合",
            ],
            "platformer": [
                "每个区域只引入 1 个新地形/移动机制，并在后半段强制与旧移动动词发生组合变奏（如风场+冲刺/弹簧+抓墙）",
                "用机关节奏和空间排布替代纯堆刺与纯拉长血条的重复房间",
            ],
            "shooter": [
                "用敌兵战术分工（盾兵压进 + 侧翼包抄 + 狙击封线）与可破坏掩体/高低差组合新战局，而非后期单纯变血牛",
                "每场遭遇战至少改变 1 个空间或视野变量（垂直落差/光照/狭窄通道），防套路固化",
            ],
            "card-rpg": [
                "每章设计 >=3 种逼迫不同打法的敌方意图模型（爆发/反伤/污染牌库），打破固定出牌顺序",
                "在路线事件中加入改变局内规则的非战斗变奏节点",
            ],
            "tower-defense": [
                "用护甲/飞行/分身/免疫控制/绕路拆塔等行为正交敌型做组合波次，取代后期纯 HP 倍增海绵波",
                "引入分岔路线开关、地形高台变化或随机词条波，迫使玩家中途调整阵型",
            ],
            "management": [
                "每阶段切换一次核心瓶颈或市场需求规则，防止中期套路固定后机械挂机",
                "引入可叠加的季节/政策修正器，迫使玩家重构布局",
            ],
            "survival-crafting": [
                "为每个新生态群落配专属环境约束（严寒/毒雾/黑暗）与独特资源循环，而非仅把怪物数值翻倍",
                "让中期新蓝图解锁全新探索方式（滑翔/载具/传送门），刷新旧区域交互价值",
            ],
            "puzzle": [
                "每个章节引入 1 个新交互元件，并在后半段强制与旧元件发生化学反应",
                "剔除仅靠扩大棋盘尺寸重复同一解法的注水关卡",
            ],
            "narrative": [
                "随章节推进改变叙事视角、信息不对称度或推理交互方式，避免全篇单一线性点对话疲劳",
                "在关键转折引入反转信息重构前期线索含义，持续刷新玩家心智模型",
            ],
            "pvp-party": [
                "用轮换地图机制、动态缩圈/事件词条与差异化英雄池制造对局变奏，防止每局开局套路完全一致",
                "定期引入可互动场地元素（加速带/高地视野/随机道具箱）打破僵持局与固定背板",
            ],
        },
        "numeric_band": "前 5 分钟新变奏间隔 <= 60s；纯重复段 < 60s；核心行为模型 >= 3 类",
        "guardrails": [
            "新变奏优先复用现有规则组合，避免美术与工程量爆炸",
            "每次仅叠加 1 个新变量，确保玩家能看懂失败原因",
        ],
        "experiment": {
            "duration_min": 45,
            "setup": "在灰盒用 3 种基础敌型拼出 4 组不同波次组合，砍掉纯 +50% 血量重复波",
            "action": "记录前 5 分钟事件时间线与玩家操作模式变化",
            "metric": "最大纯重复段时长与策略切换次数",
            "pass_threshold": "无 >=60s 纯重复段，玩家在 3 个波次内发生 >=2 次走位/策略切换",
        },
    },
    "F7": {
        "title": "提升质变 Keystone 升级占比与构筑协同图谱连通度",
        "playtest_dims": ["D8"],
        "redlines": ["DR-05"],
        "strategic_direction": "遵循 Sylvester 质变决策空间原则，快速补齐局内波次三选一 Keystone 质变升级与跨词条协同标签，彻底告别零成长白板循环。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "先在灰盒接入最小「波次结束 / 经验满触发三选一」升级弹窗，首批放入 6 个改变子弹/走位形态的 Keystone（如散射、穿透反弹、击杀爆炸、冲刺留雷、擦弹充能、环绕护盾）。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "设计组件化 `UpgradeSpec {id, kind: keystone|utility|stat_filler, tags[], synergy_targets[], hooks}` 与 `build_counts` 遥测字段，让事件总线（`on_fire`/`on_hit`/`on_kill`/`on_dash`）可叠加组合触发。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "控制 `keystone_ratio >= 35%`（纯数值填充 `<= 40%`）、协同连通度 `>= 70%`；对同标签升级给 `1.3x` 权重倾斜同时保留兜底保底项，并给叠加乘区设上限防止秒杀崩盘。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "每个 Keystone 改变弹道颜色/形状/发射音效，三选一卡片标注协同标签徽章与「已有协同高亮」，让玩家一眼看见构筑联动。",
            },
        ],
        "lenses": [
            ("Sylvester", "好的构筑词条改变玩家的决策空间与动作价值，而非悄悄把伤害乘以 1.05"),
            ("Sid Meier", "让流派之间产生清晰互补与联动高光，激发玩家主动追逐下一局新构筑"),
        ],
        "changes": {
            "action": [
                "将 +5%/+10% 纯数值填充升级压缩至 <=40%，把 Keystone 质变遗物占比提升至 >=35%",
                "每个核心遗物绑定 2 个协同标签（如 擦弹+雷电 / 冲刺+引爆），确保构筑图谱连通度 >=70%",
                "保证至少 2-3 套差异化流派均可稳定通关，给冷门流派一个鲜明高光时刻",
            ],
            "platformer": [
                "用质变能力解锁（二段跳/抓钩/空中冲刺/下劈弹跳）重塑旧地图可达性，替代单纯加血加攻护符",
                "徽章/装备槽位围绕机动与战斗交互做跨轴联动（如冲刺残影+弹反回能），Keystone 占比 >= 35%",
            ],
            "shooter": [
                "枪械配件与技能专精须改变开火形态或战术定位（爆裂弹/热成像/穿墙/机动滑铲），压低纯 +5% 伤害填充",
                "围绕「武器特性 × 战术技能 × 团队/装备协同」建立至少 3 套差异化配装流派",
            ],
            "card-rpg": [
                "围绕 3 条清晰构筑轴设计质变核心牌（Keystone 占比 >=40%），奖励池按当前卡组适度倾斜",
                "删除无协同价值的白板数值牌，增加「改变出牌规则/费用循环」的引擎牌",
            ],
            "tower-defense": [
                "高级塔升级改为互斥质变分支（如单体狙击破甲 vs 链式感电控场，Keystone >= 35%）而非单纯 +15% 攻速",
                "加入跨塔羁绊/光环/地形协同（减速塔+溅射塔、破甲塔+连射塔），构筑图谱连通度 >= 70%",
            ],
            "management": [
                "科技树分支提供互斥专精路线（改变生产拓扑而非统一 +10% 效率）",
                "增加跨设施相邻加成或产业链联动，使布局本身成为构筑表达",
            ],
            "survival-crafting": [
                "高阶装备与设施提供质变能力（自动化采集/电力物流/特殊地形通行），把纯数值换皮武器压至 <= 40%",
                "让营地建筑布局、食物配方与装备套装产生跨系统联动增益",
            ],
            "puzzle": [
                "若含能力/道具选择，确保每项能力打开全新解谜维度而非缩短冷却",
                "提供多解激励或挑战变体，鼓励玩家探索不同通关策略",
            ],
            "narrative": [
                "若为混合叙事 RPG，请将构筑/养成词条直接挂钩剧情检定与对话解锁（非混合纯视觉小说可标 F7 为 N/A）",
                "用差异化性格特质/线索组合触发专属桥段，避免纯刷好感度数值面板",
            ],
            "pvp-party": [
                "为角色/英雄/技能组合提供改变团队打法的质变分支（开团/拉扯/反制/阵地），Keystone >= 35%",
                "确保不同角色配合可涌现 1+1>2 的连携高光，同时封顶极端连招防止零交互秒杀",
            ],
        },
        "numeric_band": "Keystone 质变占比 >= 35%（卡牌 >= 40%）；纯数值填充 <= 40%；协同连通度 >= 70%",
        "guardrails": [
            "质变词条叠加时须跑 economy-sim / 数值边界检查，防止乘区爆炸秒杀 Boss",
            "保留 1-2 个通用兜底遗物，防止脸黑玩家构筑彻底断链",
        ],
        "experiment": {
            "duration_min": 60,
            "setup": "将升级池中 4 个 +10% 数值项替换为改变机制形态的 Keystone 遗物并标注协同标签",
            "action": "运行 choice-audit 并用 2 套不同流派各试玩 5 局记录胜率与体验差异",
            "metric": "keystone_ratio、synergy_connectivity 与双流派通关率",
            "pass_threshold": "keystone_ratio >= 35%，synergy_connectivity >= 0.70，>=2 套流派可通关",
        },
    },
    "F8": {
        "title": "建立 Machinations 负反馈阻尼与横向长线重开动机",
        "playtest_dims": ["D10"],
        "redlines": ["DR-03"],
        "strategic_direction": "以 Adams-Dormans Machinations 正负反馈阻尼稳定局内资源流，并以 Near-Miss 目标差距、暂停/设置易用性与横向解锁驱动玩家主动再来一局。",
        "implementation_steps": [
            {
                "step": 1,
                "layer": "灰盒机制开关 / 原型层",
                "detail": "在结算页立即补齐「本局 vs 历史最佳 / 距 60s 通关还差 X 秒（Near-Miss）」与 1 秒重开按钮，并接入战斗内 `Esc/P` 暂停与可访问性开关（减震/减闪）。",
            },
            {
                "step": 2,
                "layer": "核心状态机 / 规则 / 数据结构细节",
                "detail": "建立局内资源池（血量/充能/拾取物）与局部正反馈 + 宏观负反馈边（递增消耗漏 + 低血保底补给），并将历史最佳、构筑图鉴与横向解锁进度持久化到 `localStorage`/存档。",
            },
            {
                "step": 3,
                "layer": "数值公式 / 曲线 / 权重调校细节",
                "detail": "用 `economy-sim`（200 runs 固定种子）验证死锁率 `<= 5%`、终局通胀比 `<= 5.0x`、套利环 `= 0`；横向玩法解锁（新武器/新遗物池）占比 `>= 70%`，纵向数值加成封顶。",
            },
            {
                "step": 4,
                "layer": "玩家视觉 / 音效示能与反馈钩子",
                "detail": "结算进度条用动画高亮「距离下一解锁 / 最佳纪录仅差 1 步」并配清脆解锁音效，低血保底触发时给心跳低频与边缘柔和提示。",
            },
        ],
        "lenses": [
            ("Adams-Dormans", "用 Machinations 建模源/池/漏/转换器：正反馈造爽感，负反馈阻尼防死锁防通胀"),
            ("Schell", "用横向玩法解锁（新角色/新流派/新契约）与 Near-Miss 差距反馈驱动主动重开"),
        ],
        "changes": {
            "action": [
                "为局内资源（金币/充能/血量）配齐随存量递增的消耗漏（重随成本递增、高收益高消耗转换），防后期通胀 >5x",
                "加低存量保底负反馈（如低血/低能加速回复或保底补给），将经济死锁率压至 <5%",
                "结算页展示「本局 vs 最佳 / 距下一横向解锁进度 / 死因复盘」与 1 秒重开按钮",
            ],
            "platformer": [
                "用速通计时分段、隐藏收集率（Near-Miss 差 1 枚）、B 面挑战关与新能力路线驱动重玩，替代纯刷金币",
                "若含局内货币/生命经济，设置安全回收与上限阻尼，防止中期货币溢出无处可花",
            ],
            "shooter": [
                "校准弹药/护甲/局内经济源漏：低弹药/低血给战术保底补给防死锁，高连杀配高维护/悬赏漏防滚雪球",
                "局外推进优先横向解锁新武器原型、地图战术玩法与赛季挑战，避免数值碾压破坏平衡",
            ],
            "card-rpg": [
                "设置商店删牌/升级递增费用漏与后期事件消耗，杜绝金币溢出失控",
                "局外解锁优先投放新卡池/新遗物/进阶难度（横向扩张），减少纯数值永久加血（纵向膨胀）",
            ],
            "tower-defense": [
                "给利息上限封顶并配置合理卖塔折损（如 70–80% 返还）与高阶升级递增漏，将通胀压至 <= 4.0x 且杜绝套利环",
                "用无尽模式、多路线挑战词条与横向塔型解锁提供清晰长线重玩动力",
            ],
            "management": [
                "引入随规模递增的维护/拥堵/税收负反馈边，并用 economy-sim 验证 30 周期稳态与零套利环",
                "设定阶段性大工程目标与沙盒/挑战双驱动，提供清晰长线追求",
            ],
            "survival-crafting": [
                "平衡资源再生速率、设施耐久维护漏与高阶消耗转换器，防止后期仓库无限溢出或开局饥饿死锁",
                "用跨群落科技阶梯、宏大建造里程碑与蓝图图鉴驱动中长线探索留存",
            ],
            "puzzle": [
                "结算页展示步数星级差距（Near-Miss）与下一关预告，提供无痛重开与每日种子挑战",
                "用隐藏机制/进阶变体关替代数值体力锁，保持纯粹长线回流动力",
            ],
            "narrative": [
                "提供章节流程图、分支解锁进度与二周目隐藏视角/真结局钩子驱动复玩（纯线性无经济叙事可标 F8 为 N/A）",
                "若含日程/好感/资金管理，须验证无关键路线经济死锁并给清晰 Near-Miss 结局提示",
            ],
            "pvp-party": [
                "建立反滚雪球负反馈（领先方悬赏赏金、落后方追赶经验/道具倾斜），将单局经济通胀压至 <= 4.0x 保留翻盘悬念",
                "结算页突出高光数据、团队贡献与差一点翻盘的 Near-Miss 反馈，配合横向外观/段位/模式解锁促成再来一局",
            ],
        },
        "numeric_band": "经济死锁率 <= 5%（红线 <= 15%）；终局通胀比 <= 5.0x（经营 <= 4.0x）；套利环 = 0；主动重开 >= 2/3",
        "guardrails": [
            "负反馈阻尼不可强到让玩家感觉「变强没意义」（保留适度正反馈爽感）",
            "局外纵向数值加成须封顶，避免破坏新手/高手核心平衡带",
        ],
        "experiment": {
            "duration_min": 45,
            "setup": "在 economy-graph 中加入递增消耗漏与低存量补给边，并在结算页补齐差距条与一键重开",
            "action": "运行 economy-sim（200 runs）验证稳态，并做 3 人真人试玩记录主动开第二局比例",
            "metric": "deadlock_rate、max_inflation_ratio、arbitrage_loops 与主动重开率",
            "pass_threshold": "deadlock_rate < 10%，inflation <= 5.0x，0 套利环，>=2/3 真人主动重开",
        },
    },
}


def _owner_of(code: str, routing: Mapping[str, Any]) -> Optional[str]:
    """规则 JSON 的 owns_findings 里登记了这个编号的仓（E1–E8、V1–V8、L1–L8、vfx 等）。"""
    return next((repo for repo, meta in routing.items() if code in {str(x).upper() for x in meta.get("owns_findings") or []}), None)


def route_five_repos(
    *,
    dims: Optional[Sequence[str]] = None,
    finding_type: Optional[str] = None,
    keywords: Optional[Sequence[str]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministically route symptoms/dimensions/findings to the sibling repositories. `matched` is False when nothing hit."""
    r = rules or load_rules_json()
    routing = r.get("five_repo_routing") if isinstance(r.get("five_repo_routing"), Mapping) else {}

    norm_dims = [str(d).strip().upper() for d in (dims or []) if str(d).strip()]
    ftype = str(finding_type or "").strip().upper()
    kw_blob = " ".join(str(k).strip().lower() for k in (keywords or []) if str(k).strip())

    scores: Dict[str, int] = {repo: 0 for repo in routing}
    reasons: Dict[str, List[str]] = {repo: [] for repo in routing}

    for d in norm_dims:
        if d in ("D3",) or d.startswith("E1") or d.startswith("E2") or d.startswith("E3") or d.startswith("E4") or d.startswith("E5") or d.startswith("E7"):
            scores["game-hit-feel-guide"] += 10
            reasons["game-hit-feel-guide"].append(f"命中打击感维度/指标 {d}")
        elif d in ("D11A.A5", "A5"):
            scores["game-ui-guide"] += 10
            reasons["game-ui-guide"].append(f"命中界面子锚点 {d}")
        elif d in ("D11A.A1", "D11A.A2", "D11A.A3", "D11A.A6"):
            scores["game-aesthetics-guide"] += 10
            reasons["game-aesthetics-guide"].append(f"命中美术子锚点 {d}")
        elif d == "D11A.A4":
            scores["game-hit-feel-guide"] += 10
            reasons["game-hit-feel-guide"].append(f"命中动效子锚点 {d}")
        elif d in ("D2", "D12"):
            scores["game-dev-guide"] += 10
            reasons["game-dev-guide"].append(f"命中工程/输入稳定维度 {d}")
        elif d in ("D11A", "D11B"):
            scores["game-playtest-guide"] += 8
            reasons["game-playtest-guide"].append(f"命中美术/视听采证维度 {d}")
        elif d in PLAYTEST_TO_DESIGN or d in ALL_DIMS:
            scores["game-design-guide"] += 10
            reasons["game-design-guide"].append(f"命中好玩度/系统设计维度 {d}")
        elif owner := _owner_of(d, routing):
            scores[owner] += 10
            reasons[owner].append(f"命中该仓登记的发现 {d}")

    if ftype == "P0":
        scores["game-design-guide"] += 8
        reasons["game-design-guide"].append("P0 结构性体验矛盾归属玩法系统设计评审")
    elif ftype == "B":
        scores["game-dev-guide"] += 8
        reasons["game-dev-guide"].append("B 类功能/崩溃缺陷归属工程排障")
    elif owner := _owner_of(ftype, routing):
        scores[owner] += 8
        reasons[owner].append(f"命中该仓登记的发现 {ftype}")

    if kw_blob:
        for repo, meta in routing.items():
            hits = [kw for kw in (meta.get("keywords") or []) if str(kw).lower() in kw_blob]
            if hits:
                scores[repo] += 4 * len(hits)
                reasons[repo].append(f"命中关键词：{', '.join(hits[:5])}")

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    primary_repo = ranked[0][0] if ranked and ranked[0][1] > 0 else "game-design-guide"
    secondary = [repo for repo, sc in ranked[1:] if sc > 0]

    def _repo_entry(repo_name: str) -> Dict[str, Any]:
        meta = routing.get(repo_name, {})
        return {
            "repo": repo_name,
            "role": meta.get("role", ""),
            "target_skills": list(meta.get("target_skills") or []),
            "score": scores.get(repo_name, 0),
            "reasons": reasons.get(repo_name, []),
            "boundary": meta.get("boundary", ""),
        }

    return {
        "subcommand": "route",
        "matched": ranked[0][1] > 0,
        "primary_repo": primary_repo,
        "primary": _repo_entry(primary_repo),
        "secondary_repos": [_repo_entry(sr) for sr in secondary],
        "reverify_loop": {
            "repo": "game-playtest-guide",
            "target_skill": "game-playtest-run -> game-playtest-eval",
            "note": "所有设计/手感/UI/工程改动完成后，均须回到 game-playtest-guide 同口径复测闭环。",
        },
    }


def _extract_findings(findings: Any) -> List[Mapping[str, Any]]:
    if isinstance(findings, Mapping) and isinstance(findings.get("items"), list):
        raw = findings["items"]
    elif isinstance(findings, list):
        raw = findings
    elif findings is None:
        return []
    else:
        raise ValueError("发现台账里没有 items 列表，没有被读到；形状见 game-playtest-run 的 templates/findings.example.json")
    out: List[Mapping[str, Any]] = []
    for f in raw:
        if not isinstance(f, Mapping):
            continue
        if str(f.get("status") or "active").lower() in CLOSED_STATUSES:
            continue
        out.append(f)
    return out


# 内置施工步骤、护栏与实验是按实时动作写的，只给这些品类用
REALTIME_GENRES = ("action", "shooter", "platformer", "survival-crafting", "pvp-party")

# 不归玩法设计的 P0：按试玩维度转给对应仓
P0_ROUTES: Dict[str, Tuple[str, str]] = {
    "D2": ("game-dev-guide", "game-dev-process"),
    "D12": ("game-dev-guide", "game-dev-process"),
    "D3": ("game-hit-feel-guide", "game-hit-feel-brief"),
    "D11A": ("game-aesthetics-guide", "game-aesthetics-eval"),
    "D11A.A4": ("game-hit-feel-guide", "game-hit-feel-brief"),
    "D11A.A5": ("game-ui-guide", "game-ui-eval"),
}

# F2、F6 的起步带、通过线与指标默认按实时战斗写（前摇、走位）；其余品类用这里的说法
NON_REALTIME_TARGETS: Dict[str, Tuple[str, str, str]] = {
    "F2": (
        "30s 窗口未组块概念 <= 3；单步说明 <= 45 字（边玩边看 <= 90 字）",
        "30s 未组块概念 <= 3，且没有超字数的说明",
        "30s 窗口未组块概念数与单步说明字数",
    ),
    "F6": (
        "前 5 分钟新变奏间隔 <= 60s；纯重复段 < 60s；核心行为模型 >= 3 类",
        "无 >=60s 纯重复段，玩家主动换过 >=2 次做法",
        "最大纯重复段时长与做法切换次数",
    ),
}


def _genre_targets(fdim: str, pb: Mapping[str, Any], gs: Mapping[str, Any], genre: str) -> Tuple[str, str, str]:
    """(数值起步带, 通过线, 指标)：阈值从规则 JSON 的品类参数取，不抄死动作品类的数。"""
    hook = float(gs.get("hook_max_s", 15.0))
    lo, hi = (float(x) * 100 for x in (gs.get("relief_ratio_band") or (0.15, 0.25)))
    pressure = float(gs.get("max_continuous_high_pressure_s", 120.0))
    keystone = float(gs.get("keystone_ratio_min", 0.35)) * 100
    elegance = float(gs.get("elegance_ratio_min", 1.5))
    inflation = float(gs.get("economy_inflation_max", 5.0))
    cadence = gs.get("choice_cadence_s") or (10, 20)
    band, passed, metric = pb["numeric_band"], pb["experiment"]["pass_threshold"], pb["experiment"]["metric"]
    if genre not in REALTIME_GENRES:
        band, passed, metric = NON_REALTIME_TARGETS.get(fdim, (band, passed, metric))
    if fdim == "F1":
        band = f"首正反馈耗时 P50 <= {hook:g}s；原子循环单拍 2-5s"
        passed = f"first_success_p50_s <= {hook:g}s 且零迷路卡死"
    elif fdim == "F3":
        band = f"MDA 主副靶心 <= 3 项；MDA 冲突数 = 0；规则优雅度 >= {elegance:g}"
    elif fdim == "F4":
        band = f"单一策略占比 <= 65%（红线 <= 80%）；香农归一化熵 >= 0.70；决策节奏 {cadence[0]:g}-{cadence[1]:g}s/次"
    elif fdim == "F5":
        band = f"喘息谷占比 {lo:.0f}-{hi:.0f}%；连续高压 <= {pressure:g}s；空等 < 10%；单次调参步长 10-15%"
        passed = f"relief_ratio 在 {lo:.0f}-{hi:.0f}%，连续高压 <= {pressure:g}s，空等 < 10%，单一死因 < 50%"
    elif fdim == "F7":
        band = f"Keystone 质变占比 >= {keystone:.0f}%；纯数值填充 <= 40%；协同连通度 >= 70%"
        passed = f"keystone_ratio >= {keystone:.0f}%，synergy_connectivity >= 0.70，>=2 套流派可通关"
    elif fdim == "F8":
        band = f"经济死锁率 <= 5%（红线 <= 15%）；终局通胀比 <= {inflation:g}x；套利环 = 0；主动重开 >= 2/3"
        passed = f"deadlock_rate < 10%，inflation <= {inflation:g}x，0 套利环，>=2/3 真人主动重开"
    return band, passed, metric


def _genre_plan(pb: Mapping[str, Any], genre: str, changes: List[str], band: str, passed: str, metric: str) -> Dict[str, Any]:
    """方向、步骤、护栏与灰盒实验。非实时动作品类没有内置步骤，由该品类的改法拼出来，不套射击波次方案。"""
    if genre in REALTIME_GENRES:
        return {
            "strategic_direction": pb["strategic_direction"],
            "implementation_steps": [dict(s) for s in pb["implementation_steps"]],
            "side_effect_guardrails": list(pb["guardrails"]),
            "minimal_greybox_experiment": {**pb["experiment"], "pass_threshold": passed},
        }
    layers = [s["layer"] for s in pb["implementation_steps"]]
    details = [
        f"先把这条改法做成可开关的灰盒版本：{changes[0]}",
        f"开关对比有效后落进规则与数据表：{changes[1] if len(changes) > 1 else changes[0]}",
        f"数值从起步带开始调，一次只动一个量：{band}",
        "给改动补一个玩家看得见或听得见的结果提示，再按灰盒实验的通过线复测。",
    ]
    return {
        "strategic_direction": f"{pb['title']}。{genre} 品类没有内置施工步骤，下面由该品类的改法拼出，施工前按项目细化。",
        "implementation_steps": [
            {"step": i, "layer": layer, "detail": detail} for i, (layer, detail) in enumerate(zip(layers, details), start=1)
        ],
        "side_effect_guardrails": ["一次只改 1–2 个关键杠杆（步长 10–20%）", "保护已验证的 L 亮点，改完用同口径复测，防止改 A 坏 B"],
        "minimal_greybox_experiment": {
            "duration_min": pb["experiment"]["duration_min"],
            "setup": f"灰盒里只开关这一条改法：{changes[0]}",
            "action": "开关前后各跑 5 局或 5 段同口径试玩，记录下列指标",
            "metric": metric,
            "pass_threshold": passed,
        },
    }


def _handoff_card(fid: str, title: str, reason: str, dims: List[str], repo: str, skill: str, status: str, rules: Mapping[str, Any]) -> Dict[str, Any]:
    """P0 不对应任何玩法维时的转派卡：只写交给谁，不编施工方案。"""
    return {
        "id": "",
        "priority": "P0",
        "iteration_wave": WAVE_1,
        "title": f"转派 P0：{title or fid}（{skill}）",
        "source_dims": dims,
        "design_dims": [],
        "redlines": [],
        "evidence_status": status,
        "strategic_direction": f"这条 P0 不是玩法规则问题，交给 `{skill}` 定方案；修好前不做玩法调参。",
        "implementation_steps": [
            {"step": 1, "layer": "复现", "detail": "按发现里的证据引用复现一次，锁定版本、分辨率与操作步骤。"},
            {"step": 2, "layer": "转派", "detail": f"把发现原文、证据引用和复现步骤交给 `{skill}`。"},
            {"step": 3, "layer": "修复", "detail": "由接手技能给出改法和验收线并施工。"},
            {"step": 4, "layer": "复测", "detail": "用 game-playtest-run 同口径复测，确认该 P0 关闭且没有新增 P0。"},
        ],
        "root_cause": f"发现 {fid}（P0）：{title}" + (f"（{reason}）" if reason else ""),
        "theory_lenses": _lens_objs([("Hodent", "先排除可用性与技术缺陷，再谈玩法调优")], rules),
        "mechanism_changes": [f"由 `{skill}` 给出，本卡不代写"],
        "numeric_starting_band": "以接手技能的验收线为准",
        "side_effect_guardrails": ["修复期间不同时改玩法数值，避免混淆归因"],
        "minimal_greybox_experiment": {
            "duration_min": 30,
            "setup": "修复前后的同一版本与同一操作步骤",
            "action": "各复现 3 次",
            "metric": f"发现 {fid} 是否还能复现",
            "pass_threshold": "3 次都不再复现，且没有新增 P0",
        },
        "five_repo_route": {"repo": repo, "target_skill": skill, "handoff_note": "P0 转派，修好后回试玩仓复测。"},
    }


def _lens_objs(lens_pairs: Sequence[Tuple[str, str]], rules: Mapping[str, Any]) -> List[Dict[str, str]]:
    catalog = rules.get("theory_lenses") if isinstance(rules.get("theory_lenses"), Mapping) else {}
    res: List[Dict[str, str]] = []
    for name, app in lens_pairs:
        meta = catalog.get(name, {})
        res.append(
            {
                "name": name,
                "author": str(meta.get("author") or name),
                "work": str(meta.get("work") or ""),
                "core_principle": str(meta.get("core_principle") or ""),
                "application": app,
            }
        )
    return res


def _extract_intent_anchor(
    playtest_brief: Optional[Mapping[str, Any]] = None,
    design_brief: Optional[Mapping[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Extract core experience, target feel & primary MDA from playtest/design briefs to prevent drift."""
    pb = playtest_brief if isinstance(playtest_brief, Mapping) else {}
    db = design_brief if isinstance(design_brief, Mapping) else {}
    if not pb and not db:
        return None

    mda = db.get("mda") if isinstance(db.get("mda"), Mapping) else {}
    mda_primary = [
        str(x).strip()
        for x in (mda.get("primary") or pb.get("mda_primary") or [])
        if str(x).strip()
    ]
    raw_feel = pb.get("target_feel") or db.get("target_feel") or []
    target_feel = [str(x).strip() for x in raw_feel if str(x).strip()] if isinstance(raw_feel, list) else []
    core_exp = (
        str(pb.get("core_experience") or "").strip()
        or str(db.get("core_experience") or "").strip()
        or str(db.get("core_fantasy") or "").strip()
    )
    game_name = str(pb.get("game") or db.get("title") or db.get("game") or "").strip()
    sources = []
    if pb:
        sources.append("playtest-brief")
    if db:
        sources.append("design-brief")

    return {
        "game": game_name or "Untitled Game",
        "core_experience": core_exp,
        "target_feel": target_feel,
        "mda_primary": mda_primary,
        "source": "+".join(sources),
        "guardrail_note": "所有设计改造必须放大上述立项初心与目标手感，严禁为修单指标而把游戏改偏。",
    }


def diagnose_syndromes(
    *,
    playtest_scores: Optional[Mapping[str, Any]] = None,
    playtest_metrics: Optional[Mapping[str, Any]] = None,
    playtest_findings: Optional[Any] = None,
    design_score: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Detect cross-dimensional compound design syndromes (SYN-01..SYN-05)."""
    pt_dims = (
        playtest_scores.get("dimensions")
        if isinstance(playtest_scores, Mapping) and isinstance(playtest_scores.get("dimensions"), Mapping)
        else {}
    )
    ds_dims = (
        design_score.get("dimensions")
        if isinstance(design_score, Mapping) and isinstance(design_score.get("dimensions"), Mapping)
        else {}
    )

    def _is_na(ent: Any) -> bool:
        if not isinstance(ent, Mapping):
            return False
        if bool(ent.get("not_applicable", False)):
            return True
        if str(ent.get("status") or "").strip().lower() == "not_applicable":
            return True
        ev = str(ent.get("evidence_level") or ent.get("evidence") or "").strip().upper()
        return ev in ("N/A", "NA", "NOT_APPLICABLE")

    def _d(dim: str) -> Optional[float]:
        ent = pt_dims.get(dim)
        if not isinstance(ent, Mapping) or _is_na(ent):
            return None
        return as_float(ent.get("effective_score", ent.get("score")))

    def _f(dim: str) -> Optional[float]:
        ent = ds_dims.get(dim)
        if not isinstance(ent, Mapping) or _is_na(ent):
            return None
        return as_float(ent.get("effective_score", ent.get("score")))

    d1, d2, d4, d5 = _d("D1"), _d("D2"), _d("D4"), _d("D5")
    d6, d7, d8, d9, d10 = _d("D6"), _d("D7"), _d("D8"), _d("D9"), _d("D10")
    f3, f4, f5 = _f("F3"), _f("F4"), _f("F5")

    active_findings = _extract_findings(playtest_findings)
    coupling_hits: List[str] = []
    for f in active_findings:
        if str(f.get("type") or "").upper() == "L":
            continue
        blob = " ".join(
            str(f.get(k) or "") for k in ("title", "fact", "reason")
        ).lower()
        for kw in SYN01_COUPLING_KEYWORDS:
            if kw in blob:
                fid = str(f.get("id") or kw)
                tag = f"finding:{fid}"
                if tag not in coupling_hits:
                    coupling_hits.append(tag)
                break

    syndromes: List[Dict[str, Any]] = []

    # SYN-01 (disambiguated): requires D2 < 3.5 AND substantial coupling evidence:
    # (1) D6 < 3.5, OR (2) F3 < 3.5 or F4 < 3.5, OR (3) active finding matches coupling keywords.
    has_d6_low = d6 is not None and d6 < 3.5
    has_f34_low = (f3 is not None and f3 < 3.5) or (f4 is not None and f4 < 3.5)
    has_coupling_finding = bool(coupling_hits)
    if d2 is not None and d2 < 3.5 and (has_d6_low or has_f34_low or has_coupling_finding):
        trig = [f"D2={d2}"]
        if has_d6_low:
            trig.append(f"D6={d6}")
        if f3 is not None and f3 < 3.5:
            trig.append(f"F3={f3}")
        if f4 is not None and f4 < 3.5:
            trig.append(f"F4={f4}")
        if d5 is not None and d5 < 3.5:
            trig.append(f"D5={d5}")
        for tag in coupling_hits[:2]:
            trig.append(tag)
        syndromes.append(
            {
                "id": "SYN-01",
                "name": "移瞄耦合/操控锁死致风筝死锁",
                "severity": "P0",
                "triggered_dims": trig,
                "related_design_dims": ["F3", "F4", "F5"],
                "recommended_wave": WAVE_1,
                "diagnosis": "操控约束（如移动与射击朝向锁死）导致玩家无法边退边打，直接连锁压垮战术决策空间（D6/F3/F4）与中段生存曲线（D5），单纯调怪数值治标不治本。",
                "leverage_fix": "Wave 1 优先解耦移动向量与瞄准向量（独立瞄准或智能锁定最近威胁 + 主动冲刺），一次性释放风筝走位与四画像技巧差。",
            }
        )

    # SYN-02: D7 < 3.5 and D8 < 3.5 (amplified / accompanied by D10 < 3.5)
    if d7 is not None and d7 < 3.5 and d8 is not None and d8 < 3.5:
        trig = [f"D7={d7}", f"D8={d8}"]
        d10_low = d10 is not None and d10 < 3.5
        if d10_low:
            trig.append(f"D10={d10}")
        syndromes.append(
            {
                "id": "SYN-02",
                "name": "过早 Grokking 与白板数值海绵",
                "severity": "P0" if d10_low else "P1",
                "triggered_dims": trig,
                "related_design_dims": ["F6", "F7", "F8"],
                "recommended_wave": WAVE_2,
                "diagnosis": "局内缺乏模式变奏（D7）与质变构筑成长（D8），玩家 30 秒内即可看穿全部规则，叠加缺乏目标差距与横向解锁（D10）导致重开粘性坍塌。",
                "leverage_fix": "Wave 2 前置第 3 类行为正交威胁并接入波次三选一 Keystone 质变升级池（Keystone >= 35%），Wave 3 补齐结算 Near-Miss 与横向解锁。",
            }
        )

    # SYN-03: D1 < 3.5 and D4 < 3.5
    if d1 is not None and d1 < 3.5 and d4 is not None and d4 < 3.5:
        syndromes.append(
            {
                "id": "SYN-03",
                "name": "开局认知过载与无预兆暴毙",
                "severity": "P0",
                "triggered_dims": [f"D1={d1}", f"D4={d4}"],
                "related_design_dims": ["F1", "F2"],
                "recommended_wave": WAVE_1,
                "diagnosis": "首 30 秒上手钩子不稳（D1）叠加预警缺失/不公平暴毙（D4），新手还没建立「观察→行动→正反馈」模式就被无预兆伤害劝退。",
                "leverage_fix": "Wave 1 优先拉齐 0.5–0.9s 敌种区分前摇与安全刷怪半径，并用四步做中学替代文字墙，把首正反馈压进 15 秒内。",
            }
        )

    # SYN-04: D5 < 3.5 and (D9 < 3.5 or D10 < 3.5)
    if d5 is not None and d5 < 3.5 and ((d9 is not None and d9 < 3.5) or (d10 is not None and d10 < 3.5)):
        trig = [f"D5={d5}"]
        if d9 is not None and d9 < 3.5:
            trig.append(f"D9={d9}")
        if d10 is not None and d10 < 3.5:
            trig.append(f"D10={d10}")
        syndromes.append(
            {
                "id": "SYN-04",
                "name": "高压窒息与正负反馈失衡",
                "severity": "P0",
                "triggered_dims": trig,
                "related_design_dims": ["F5", "F8"],
                "recommended_wave": WAVE_3,
                "diagnosis": "难度曲线陡升无喘息谷（D5/D9）叠加缺乏保底负反馈与重开钩子（D10），所有水平画像被同一高压墙团灭，既无心流走廊也无再来一局的盼头。",
                "leverage_fix": "Wave 3 用锯齿波次（45–70s 加压 + 15–25% 喘息谷）与 Machinations 负反馈阻尼拉出四画像胜率梯度，并给结算页补齐 Near-Miss 差距反馈。",
            }
        )

    # SYN-05: Upper ceiling saturation / high overall win rate AND threat concentration / balance alert
    pt_m = playtest_metrics if isinstance(playtest_metrics, Mapping) else {}
    ms = pt_m.get("summary") if isinstance(pt_m.get("summary"), Mapping) else {}
    personas = pt_m.get("personas") if isinstance(pt_m.get("personas"), Mapping) else {}

    def _p_wr(*keys: str) -> Tuple[Optional[float], str]:
        for k in keys:
            node = personas.get(k)
            if node is None:
                continue
            wr = as_float(node.get("win_rate") if isinstance(node, Mapping) else node)
            if wr is not None:
                return wr, k
        return None, ""

    mid_wr, _ = _p_wr("mid")
    upper_wr, upper_key = _p_wr("serious", "skilled")
    overall_wr = as_float(
        ms.get("overall_win_rate")
        if ms.get("overall_win_rate") is not None
        else (pt_m.get("overall_win_rate") if pt_m.get("overall_win_rate") is not None else ms.get("win_rate"))
    )
    max_death_share = as_float(
        ms.get("max_death_cause_share")
        if ms.get("max_death_cause_share") is not None
        else pt_m.get("max_death_cause_share")
    )
    if max_death_share is None:
        dc = ms.get("death_causes") if isinstance(ms.get("death_causes"), Mapping) else pt_m.get("death_causes")
        if isinstance(dc, Mapping) and dc:
            vals = [float(v) for v in (as_float(x) for x in dc.values()) if v is not None and v >= 0]
            tot = sum(vals)
            if tot > 0:
                max_death_share = round_half_up(max(vals) / tot, 4)

    upper_saturated = (
        mid_wr is not None
        and upper_wr is not None
        and mid_wr >= 0.85
        and upper_wr >= 0.85
        and abs(upper_wr - mid_wr) < 0.10
    )
    high_overall_wr = overall_wr is not None and overall_wr >= 0.55
    threat_or_balance_alert = (
        (d5 is not None and d5 < 3.5)
        or (max_death_share is not None and max_death_share >= 0.65)
        or (f5 is not None and f5 < 3.5)
    )
    if (upper_saturated or high_overall_wr) and threat_or_balance_alert:
        trig5: List[str] = []
        if upper_saturated:
            trig5.append(f"mid_wr={mid_wr}")
            trig5.append(f"{upper_key}_wr={upper_wr}")
        if high_overall_wr:
            trig5.append(f"overall_win_rate={overall_wr}")
        if d5 is not None and d5 < 3.5:
            trig5.append(f"D5={d5}")
        if max_death_share is not None and max_death_share >= 0.65:
            trig5.append(f"max_death_cause_share={max_death_share}")
        if f5 is not None and f5 < 3.5:
            trig5.append(f"F5={f5}")
        syndromes.append(
            {
                "id": "SYN-05",
                "name": "上端难度封顶与单一威胁致死集中",
                "severity": "P1",
                "triggered_dims": trig5,
                "related_design_dims": ["F5", "F6"],
                "recommended_wave": WAVE_3,
                "diagnosis": "中高端画像（mid 与 serious/skilled）胜率双双触顶且区分度塌缩，同时下端或局部败局高度集中于单一杀手威胁，呈现「高手嫌太简单、新手被单一招秒杀」的割裂平衡态。",
                "leverage_fix": "Wave 3 同步双向校准：下调新手单一杀手前摇/弹速释放下端存活空间，同时在终局波增设精英机制或高风险倍率拉开 mid 40-75% 与 serious 75-95% 区分度。",
            }
        )

    return syndromes


def build_prescriptions(
    *,
    playtest_scores: Optional[Mapping[str, Any]] = None,
    playtest_metrics: Optional[Mapping[str, Any]] = None,
    playtest_findings: Optional[Any] = None,
    playtest_video: Optional[Mapping[str, Any]] = None,
    playtest_brief: Optional[Mapping[str, Any]] = None,
    design_brief: Optional[Mapping[str, Any]] = None,
    design_score: Optional[Mapping[str, Any]] = None,
    balance_curve: Optional[Mapping[str, Any]] = None,
    auto_design_score: bool = False,
    genre: Optional[str] = None,
    quality_bar: float = 4.0,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Bridge playtest outputs and/or design scores into theory-backed design prescriptions + 5-repo routes."""
    r = rules or load_rules_json()
    inferred_genre = (
        genre
        or (design_score or {}).get("genre")
        or (design_brief or {}).get("genre")
        or (playtest_brief or {}).get("genre_profile")
        or (playtest_scores or {}).get("genre")
        or (playtest_metrics or {}).get("genre")
        or "action"
    )
    g = normalize_genre(inferred_genre)
    genre_spec = (r.get("genres") or {}).get(g, {})
    hook_max_s = float(as_float(genre_spec.get("hook_max_s")) or 15.0)

    synthesized_design_score: Optional[Dict[str, Any]] = None
    effective_design_score = design_score
    if auto_design_score and effective_design_score is None and (playtest_scores is not None or playtest_metrics is not None):
        ev_auto = synthesize_evidence_from_playtest(
            playtest_scores,
            playtest_metrics=playtest_metrics,
            playtest_findings=playtest_findings,
            playtest_brief=playtest_brief,
            genre=g,
            rules=r,
        )
        synthesized_design_score = score_design(ev_auto, genre=g, rules=r)
        effective_design_score = synthesized_design_score

    # Collect not_applicable dimensions from design_score & playtest_scores so prescriptions never fire on N/A dims
    def _entry_is_na(ent: Any) -> bool:
        if not isinstance(ent, Mapping):
            return False
        if bool(ent.get("not_applicable", False)):
            return True
        if str(ent.get("status") or "").strip().lower() == "not_applicable":
            return True
        ev = str(ent.get("evidence_level") or ent.get("evidence") or "").strip().upper()
        return ev in ("N/A", "NA", "NOT_APPLICABLE")

    na_design_dims: set[str] = set()
    na_playtest_dims: set[str] = set()
    if isinstance(effective_design_score, Mapping):
        ds_w = effective_design_score.get("weighted") if isinstance(effective_design_score.get("weighted"), Mapping) else {}
        for x in (ds_w.get("not_applicable_dims") or []):
            tok = str(x or "").strip().upper()
            if tok in ALL_DIMS:
                na_design_dims.add(tok)
        ds_d = effective_design_score.get("dimensions") if isinstance(effective_design_score.get("dimensions"), Mapping) else {}
        for fd in ALL_DIMS:
            if _entry_is_na(ds_d.get(fd)):
                na_design_dims.add(fd)
    if isinstance(playtest_scores, Mapping):
        for x in (playtest_scores.get("not_applicable") or []):
            tok = str(x or "").strip().upper()
            if tok:
                na_playtest_dims.add(tok)
        pt_w = playtest_scores.get("weighted") if isinstance(playtest_scores.get("weighted"), Mapping) else {}
        for x in [*(pt_w.get("not_applicable_dims") or []), *(pt_w.get("not_applicable") or [])]:
            tok = str(x or "").strip().upper()
            if tok:
                na_playtest_dims.add(tok)
        pt_d_map = playtest_scores.get("dimensions") if isinstance(playtest_scores.get("dimensions"), Mapping) else {}
        for pd, ent in pt_d_map.items():
            if _entry_is_na(ent):
                na_playtest_dims.add(str(pd).strip().upper())
        for pd in na_playtest_dims:
            for fd in PLAYTEST_TO_DESIGN.get(pd, ()):
                na_design_dims.add(fd)
    # 品类默认不适用的维（如纯叙事的 F7/F8）：没有设计评分实测时不开卡
    measured = (effective_design_score or {}).get("dimensions") if isinstance(effective_design_score, Mapping) else None
    for fd in genre_spec.get("default_not_applicable") or []:
        entry = measured.get(fd) if isinstance(measured, Mapping) else None
        if not (isinstance(entry, Mapping) and as_float(entry.get("effective_score")) is not None):
            na_design_dims.add(fd)

    intent_anchor = _extract_intent_anchor(playtest_brief=playtest_brief, design_brief=design_brief)
    syndromes = diagnose_syndromes(
        playtest_scores=playtest_scores,
        playtest_metrics=playtest_metrics,
        playtest_findings=playtest_findings,
        design_score=effective_design_score,
    )

    active_findings = _extract_findings(playtest_findings)
    keep_highlights = [
        {
            "id": str(f.get("id") or ""),
            "title": str(f.get("title") or ""),
            "reason": str(f.get("reason") or ""),
        }
        for f in active_findings
        if str(f.get("type") or "").upper() == "L"
    ]

    metrics_summary = (
        playtest_metrics.get("summary")
        if isinstance(playtest_metrics, Mapping) and isinstance(playtest_metrics.get("summary"), Mapping)
        else {}
    )

    # Track weak design dims F1-F8 with evidence & triggers
    weak_design: Dict[str, Dict[str, Any]] = {}

    def _register_design_issue(
        f_dim: str,
        *,
        source_dim: str,
        score_val: Optional[float],
        evidence_txt: str,
        evidence_status: str,
        priority: str,
        redline: Optional[str] = None,
    ) -> None:
        if f_dim in na_design_dims:
            return
        bucket = weak_design.setdefault(
            f_dim,
            {
                "source_dims": [],
                "scores": [],
                "evidences": [],
                "evidence_statuses": set(),
                "priorities": [],
                "redlines": [],
            },
        )
        if source_dim not in bucket["source_dims"]:
            bucket["source_dims"].append(source_dim)
        if score_val is not None:
            bucket["scores"].append(score_val)
        if evidence_txt and evidence_txt not in bucket["evidences"]:
            bucket["evidences"].append(evidence_txt)
        bucket["evidence_statuses"].add(evidence_status)
        bucket["priorities"].append(priority)
        if redline and redline not in bucket["redlines"]:
            bucket["redlines"].append(redline)

    # 1. Inspect design_score (F1-F8)
    if isinstance(effective_design_score, Mapping):
        d_dims = (
            effective_design_score.get("dimensions")
            if isinstance(effective_design_score.get("dimensions"), Mapping)
            else {}
        )
        for fdim in ALL_DIMS:
            entry = d_dims.get(fdim) if isinstance(d_dims.get(fdim), Mapping) else {}
            sc = as_float(entry.get("effective_score"))
            ev_lv = str(entry.get("evidence_level") or "E0").upper()
            note = str(entry.get("note") or "").strip()
            if sc is not None and sc < quality_bar:
                prio = "P0" if sc < 3.0 else "P1"
                status = "confirmed" if ev_lv in ("E2", "E3") else "assumed"
                _register_design_issue(
                    fdim,
                    source_dim=fdim,
                    score_val=sc,
                    evidence_txt=f"{fdim} 实评 {sc}/{quality_bar}" + (f"（{note}）" if note else ""),
                    evidence_status=status,
                    priority=prio,
                )
        for rl in effective_design_score.get("redlines") or []:
            if not isinstance(rl, Mapping):
                continue
            code = str(rl.get("code") or "")
            detail = str(rl.get("detail") or "")
            prio = "P0" if rl.get("blocking") else "P1"
            for fdim in rl.get("dimensions") or []:
                if fdim in ALL_DIMS:
                    _register_design_issue(
                        fdim,
                        source_dim=fdim,
                        score_val=None,
                        evidence_txt=f"命中设计红线 {code}：{detail}",
                        evidence_status="confirmed",
                        priority=prio,
                        redline=code,
                    )

    # 2. Inspect playtest_scores (D1..D12)
    cross_repo_items: List[Dict[str, Any]] = []
    pt_dims = (
        playtest_scores.get("dimensions")
        if isinstance(playtest_scores, Mapping) and isinstance(playtest_scores.get("dimensions"), Mapping)
        else {}
    )
    for pdim, entry in pt_dims.items():
        if not isinstance(entry, Mapping):
            continue
        if str(pdim).strip().upper() in na_playtest_dims or _entry_is_na(entry):
            continue
        sc = as_float(entry.get("effective_score", entry.get("score")))
        ev_lv = str(entry.get("evidence_level") or "E2").upper()
        note = str(entry.get("deduction_note") or entry.get("note") or "").strip()
        ev_status = "confirmed" if ev_lv in ("E2", "E3") else "assumed"

        if pdim in PLAYTEST_TO_DESIGN and sc is not None and sc < quality_bar:
            prio = "P0" if sc < 3.0 else "P1"
            for fdim in PLAYTEST_TO_DESIGN[pdim]:
                _register_design_issue(
                    fdim,
                    source_dim=pdim,
                    score_val=sc,
                    evidence_txt=f"试玩 {pdim} 得分 {sc}/{quality_bar}" + (f"（{note}）" if note else ""),
                    evidence_status=ev_status,
                    priority=prio,
                )

        # Orthogonal cross-repo routing for D3 (hit-feel), D11A.A5 (UI), D2/D12 (dev)
        if pdim == "D3" and sc is not None and sc < quality_bar:
            video_notes: List[str] = []
            if isinstance(playtest_video, Mapping):
                hf = playtest_video.get("hit_feel_scorecard")
                if isinstance(hf, Mapping) and isinstance(hf.get("items"), Mapping):
                    for k, v in hf["items"].items():
                        if isinstance(v, Mapping) and (as_float(v.get("score")) or 5.0) < 3.5:
                            video_notes.append(f"{k}={v.get('score')}（{v.get('note', '')}）")
            cross_repo_items.append(
                {
                    "priority": "P1",
                    "iteration_wave": WAVE_2,
                    "title": "转交打击感专项仓：补齐命中四拍与视听反馈分级（D3）",
                    "source_dims": ["D3"],
                    "design_dims": [],
                    "redlines": [],
                    "evidence_status": ev_status,
                    "strategic_direction": "将帧级命中反馈正交移交 `game-hit-feel-guide`，用轻/中/重/终结四档顿帧、闪白、trauma 震屏与分层音效拉开重量梯度。",
                    "implementation_steps": [
                        {
                            "step": 1,
                            "layer": "灰盒机制开关 / 原型层",
                            "detail": "调用 `game-hit-feel-brief` 锁定四档反馈预算表（轻击/重击/击杀/受击），在测试场接入可开关的减震/减闪选项。",
                        },
                        {
                            "step": 2,
                            "layer": "核心状态机 / 规则 / 数据结构细节",
                            "detail": "由 `game-hit-feel-add` 落地统一 `FeedbackDirector`，解耦命中事件广播与渲染帧更新，确保震屏仅作用于世界摄像机不带动 HUD。",
                        },
                        {
                            "step": 3,
                            "layer": "数值公式 / 曲线 / 权重调校细节",
                            "detail": "轻击 1–2 帧闪白 + 2–3 帧顿帧；重击/击杀 4–6 帧顿帧（<=120ms）+ 4–8px 二次衰减震屏，音画偏差 <= 1 帧。",
                        },
                        {
                            "step": 4,
                            "layer": "玩家视觉 / 音效示能与反馈钩子",
                            "detail": "补充带声 60fps 录屏并运行 `game-hit-feel-eval` 核验 E1–E8，同时在设置项提供减震/关闭全屏红闪无障碍开关。",
                        },
                    ],
                    "root_cause": f"试玩 D3 得分 {sc}/{quality_bar}"
                    + (f"；{note}" if note else "")
                    + (f"；视频取证：{'; '.join(video_notes)}" if video_notes else ""),
                    "theory_lenses": _lens_objs(
                        [("Schell", "打击感属于感官反馈执行层，应按正交分流交由专项反馈管线而非改玩法规则")],
                        r,
                    ),
                    "mechanism_changes": [
                        "先在 game-hit-feel-brief 制定轻/中/重/终结四档顿帧、闪白、震屏与分层音效预算",
                        "由 game-hit-feel-add 接入 FeedbackDirector 并与命中帧严格对齐（偏差 <= 1 帧）",
                    ],
                    "numeric_starting_band": "轻击 1-2 帧闪白 + 2-3 帧顿帧；重击 4-6 帧顿帧（<=120ms）+ 4-8px 震屏",
                    "side_effect_guardrails": ["震屏不可带动 HUD 抖动，提供减震/减闪无障碍开关"],
                    "minimal_greybox_experiment": {
                        "duration_min": 30,
                        "setup": "录制 60fps 带声战斗片段",
                        "action": "运行 game-hit-feel-eval 逐帧检查 E1-E8",
                        "metric": "E1-E5 与 E7 评分",
                        "pass_threshold": "E1-E5、E7 均 >= 3.5，零顿帧超限红线",
                    },
                    "five_repo_route": {
                        "repo": "game-hit-feel-guide",
                        "target_skill": "game-hit-feel-brief -> game-hit-feel-add -> game-hit-feel-eval",
                        "handoff_note": "属于帧级视听反馈领域，不归属 game-design-guide 规则层。",
                    },
                }
            )
        elif pdim == "D11A":
            subs = entry.get("subanchors") if isinstance(entry.get("subanchors"), Mapping) else {}
            a5 = subs.get("A5") if isinstance(subs.get("A5"), Mapping) else {}
            a5_sc = as_float(a5.get("effective_score", a5.get("score")))
            if a5_sc is not None and a5_sc < quality_bar:
                cross_repo_items.append(
                    {
                        "priority": "P1",
                        "iteration_wave": WAVE_2,
                        "title": "转交游戏 UI 专项仓：修复 HUD 占屏、对比度与界面一致性（D11A·A5）",
                        "source_dims": ["D11A.A5"],
                        "design_dims": [],
                        "redlines": [],
                        "evidence_status": ev_status,
                        "strategic_direction": "将 HUD 布局、安全区、多端适配与对比度正交交由 `game-ui-guide`，消除预警与文字重叠并提升竖屏可读性。",
                        "implementation_steps": [
                            {
                                "step": 1,
                                "layer": "灰盒机制开关 / 原型层",
                                "detail": "调用 `game-ui-brief` 与 `game-ui-layout` 生成非对称安全区与 0 重叠 HUD 蓝图（覆盖 16:9 横屏与 9:19.5 竖屏）。",
                            },
                            {
                                "step": 2,
                                "layer": "核心状态机 / 规则 / 数据结构细节",
                                "detail": "由 `game-ui-add` 拆分战斗 HUD / 暂停菜单 / 结算面板状态机与输入焦点闭环，补充语言切换与设置面板节点。",
                            },
                            {
                                "step": 3,
                                "layer": "数值公式 / 曲线 / 权重调校细节",
                                "detail": "锁定 HUD 占屏 `<= 18%`、最小字号 `>= 12px`、对比度 `>= 4.5:1`、触控热区 `>= 44px`，边缘预警圈避开顶栏安全区。",
                            },
                            {
                                "step": 4,
                                "layer": "玩家视觉 / 音效示能与反馈钩子",
                                "detail": "在 720p/1080p 与竖屏双分辨率截图并用 `game-ui-eval` 核验零遮挡重叠与交互反馈态。",
                            },
                        ],
                        "root_cause": f"试玩 D11A·A5 得分 {a5_sc}/{quality_bar}，界面视觉层级与可读性拖累体验。",
                        "theory_lenses": _lens_objs(
                            [("Hodent", "清晰的 HUD 视觉层级与对比度是降低感知负荷的前提，布局施工交由 UI 专项仓")],
                            r,
                        ),
                        "mechanism_changes": [
                            "由 game-ui-brief / game-ui-layout 校准 HUD 占屏比（<=18%）、非对称安全区与 WCAG >=4.5:1 对比度",
                            "由 game-ui-add 落地组件态（悬停/按下/禁用）与焦点闭环",
                        ],
                        "numeric_starting_band": "HUD 占屏 <= 18%；最小字号 >= 12px；文字对比度 >= 4.5:1；触控热区 >= 44px",
                        "side_effect_guardrails": ["缩小 HUD 时确保核心血量/充能关键状态仍可在余光内辨识"],
                        "minimal_greybox_experiment": {
                            "duration_min": 30,
                            "setup": "在 720p 与 1080p 双分辨率下截图实机 HUD",
                            "action": "使用 game-ui-eval 核查安全区、重叠与对比度",
                            "metric": "D11A·A5 评分与 HUD 占屏比",
                            "pass_threshold": "D11A·A5 >= 4.0，0 遮挡重叠",
                        },
                        "five_repo_route": {
                            "repo": "game-ui-guide",
                            "target_skill": "game-ui-brief -> game-ui-layout -> game-ui-add -> game-ui-eval",
                            "handoff_note": "属于界面布局与视觉层级领域，正交分流至 game-ui-guide。",
                        },
                    }
                )
        elif pdim in ("D2", "D12") and sc is not None and sc < quality_bar:
            cross_repo_items.append(
                {
                    "priority": "P0" if pdim == "D12" and sc < 3.5 else "P1",
                    "iteration_wave": WAVE_1,
                    "title": f"转交工程架构仓：修复操控输入或稳定性问题（{pdim}）",
                    "source_dims": [pdim],
                    "design_dims": [],
                    "redlines": [],
                    "evidence_status": ev_status,
                    "strategic_direction": f"先在工程层排除 {pdim} 输入管线/帧时间稳定性缺陷，再做玩法数值调优，避免把工程问题误诊成设计问题。",
                    "implementation_steps": [
                        {
                            "step": 1,
                            "layer": "灰盒机制开关 / 原型层",
                            "detail": "按 `game-dev-process` 的先复现再修流程锁定最小复现脚本（输入响应、帧时间 P95 或冻帧场景）并写出先红后绿回归用例。",
                        },
                        {
                            "step": 2,
                            "layer": "核心状态机 / 规则 / 数据结构细节",
                            "detail": "在输入模块补齐帧首采样、100–150ms 输入缓冲与独立瞄准/移动输入通道；补齐 `telemetry_frame_time_p95_ms` 遥测字段。",
                        },
                        {
                            "step": 3,
                            "layer": "数值公式 / 曲线 / 权重调校细节",
                            "detail": "将输入到首帧反馈压至 `P95 <= 2 帧`、正常负载报错 `= 0`、帧时间 `P95 <= 16.7ms` 且消除非待机冻帧。",
                        },
                        {
                            "step": 4,
                            "layer": "玩家视觉 / 音效示能与反馈钩子",
                            "detail": "确保按键/瞄准/射击首帧即时给炮口火花或位移反馈，并区分标题待机态与战斗运行态的遥测标记。",
                        },
                    ],
                    "root_cause": f"试玩 {pdim} 得分 {sc}/{quality_bar}" + (f"（{note}）" if note else ""),
                    "theory_lenses": _lens_objs(
                        [("Hodent", "输入延迟或报错会直接打断操控心流，应优先走工程排障")],
                        r,
                    ),
                    "mechanism_changes": [
                        "先复现报错栈或输入帧延迟，按 TDD 先红后绿补齐回归测试",
                        "优化帧首输入采样、100-150ms 输入缓冲与帧时间 P95 <= 16.7ms",
                    ],
                    "numeric_starting_band": "输入到首帧反馈 P95 <= 2 帧；正常负载报错 = 0；帧时间 P95 <= 16.7ms",
                    "side_effect_guardrails": ["不得以牺牲核心物理判定精度来掩盖报错"],
                    "minimal_greybox_experiment": {
                        "duration_min": 30,
                        "setup": "按复现脚本回放问题场景",
                        "action": "运行回归单测与性能采样",
                        "metric": "errors_under_normal_load 与 input_to_feedback_p95_frames",
                        "pass_threshold": "报错 = 0 且输入响应 <= 2 帧",
                    },
                    "five_repo_route": {
                        "repo": "game-dev-guide",
                        "target_skill": "game-dev-process",
                        "handoff_note": "属于工程稳定性与输入管线领域，分流至 game-dev-guide。",
                    },
                }
            )

    # 3. Enrich from playtest_metrics summary
    first_s = as_float(metrics_summary.get("first_success_p50_s"))
    if first_s is not None and first_s > hook_max_s:
        _register_design_issue(
            "F1",
            source_dim="D1",
            score_val=None,
            evidence_txt=f"遥测首正反馈 P50 = {first_s}s（> {hook_max_s:g}s）",
            evidence_status="confirmed",
            priority="P0" if first_s > max(30.0, hook_max_s * 1.5) else "P1",
            redline="DR-06",
        )
    unfair = as_float(metrics_summary.get("unfair_death_ratio"))
    if unfair is not None and unfair > 0.05:
        _register_design_issue(
            "F2",
            source_dim="D4",
            score_val=None,
            evidence_txt=f"遥测不公平死亡占比 {unfair * 100:.1f}%（> 5%）",
            evidence_status="confirmed",
            priority="P0" if unfair > 0.15 else "P1",
        )
    dom_share = as_float(metrics_summary.get("dominant_strategy_share"))
    if dom_share is not None and dom_share > 0.65:
        _register_design_issue(
            "F4",
            source_dim="D6",
            score_val=None,
            evidence_txt=f"遥测单一策略占比 {dom_share * 100:.1f}%（> 65%）",
            evidence_status="confirmed",
            priority="P0" if dom_share > 0.80 else "P1",
            redline="DR-02" if dom_share > 0.80 else None,
        )
    dead_wait = as_float(metrics_summary.get("dead_wait_ratio"))
    if dead_wait is not None and dead_wait >= 0.15:
        _register_design_issue(
            "F5",
            source_dim="D9",
            score_val=None,
            evidence_txt=f"遥测空等占比 {dead_wait * 100:.1f}%（>= 15%）",
            evidence_status="confirmed",
            priority="P1",
            redline="DR-06",
        )

    # 3b. Collect DR-07 combat balance signals from design_score, balance_curve, and balance_telemetry
    dr07_evidences: List[str] = []
    dr07_blocking = False
    if isinstance(effective_design_score, Mapping):
        for rl in effective_design_score.get("redlines") or []:
            if isinstance(rl, Mapping) and str(rl.get("code") or "") == "DR-07":
                det = str(rl.get("detail") or "DR-07 战斗数值颗粒度断层")
                if det not in dr07_evidences:
                    dr07_evidences.append(det)
                if rl.get("blocking"):
                    dr07_blocking = True
    if isinstance(balance_curve, Mapping):
        for rl in balance_curve.get("redlines") or []:
            if isinstance(rl, Mapping) and str(rl.get("code") or "") == "DR-07":
                det = str(rl.get("detail") or "DR-07 战斗数值颗粒度断层")
                if det not in dr07_evidences:
                    dr07_evidences.append(det)
                if rl.get("blocking"):
                    dr07_blocking = True
    bal_tel_raw = metrics_summary.get("balance_telemetry")
    if not isinstance(bal_tel_raw, Mapping) and isinstance(playtest_metrics, Mapping):
        bal_tel_raw = playtest_metrics.get("balance_telemetry")
    bal_tel = bal_tel_raw if isinstance(bal_tel_raw, Mapping) else {}
    if bal_tel:
        f_htk = as_float(bal_tel.get("fodder_htk_p50"))
        w_htk = as_float(bal_tel.get("weakpoint_htk_p50"))
        sp_r = as_float(bal_tel.get("sponge_encounter_ratio"))
        tr_r = as_float(bal_tel.get("trivial_oneshot_ratio"))
        wv_s = as_float(bal_tel.get("wave_hazard_spike_max"))
        im_r = as_float(bal_tel.get("instant_melt_death_ratio"))
        hs_p = as_float(bal_tel.get("hitstop_ms_per_s_p95"))
        if f_htk is not None and f_htk > 6.0:
            dr07_evidences.append(f"小怪 P50 HTK={f_htk:g}（海绵刮痧，目标 2-6 下甜点 3-4 下）")
            if f_htk > 15.0:
                dr07_blocking = True
        if f_htk is not None and w_htk is not None and f_htk >= 2.0 and w_htk >= f_htk:
            dr07_evidences.append(f"假弱点：weakpoint_htk_p50={w_htk:g} >= fodder_htk_p50={f_htk:g}")
        if sp_r is not None and sp_r > 0.30:
            dr07_evidences.append(f"刮痧遭遇占比 {sp_r * 100:.1f}%")
            if sp_r > 0.60:
                dr07_blocking = True
        if tr_r is not None and tr_r > 0.80:
            dr07_evidences.append(f"非割草小怪 1 击死占比 {tr_r * 100:.1f}% > 80%")
        if wv_s is not None and wv_s > 0.45:
            dr07_evidences.append(f"波次单跳峰值 +{wv_s * 100:.1f}%（上限 +45%）")
            if wv_s > 0.70:
                dr07_blocking = True
        if im_r is not None and im_r > 0.0:
            dr07_evidences.append(f"无预警瞬融死亡占比 {im_r * 100:.1f}%")
            if im_r > 0.10:
                dr07_blocking = True
        if hs_p is not None and hs_p > 300.0:
            dr07_evidences.append(f"顿帧负载 P95={hs_p:g}ms/s > 300ms/s")

    # 4. Enrich from active P0 / P1 findings; P0s that map to no design dim are handed off, never dropped
    unrouted: List[Dict[str, Any]] = []

    def _hand_off(fid: str, title: str, reason: str, dims: List[str], status: str, skill: Optional[str] = None) -> None:
        repo, target = next(
            (P0_ROUTES[k] for d in dims for k in (d, d.partition(".")[0]) if k in P0_ROUTES),
            ("game-design-guide", "game-design-review"),
        )
        if skill:
            repo, target = next((v for v in P0_ROUTES.values() if skill.startswith(v[0][: -len("-guide")])), (repo, target))
        unrouted.append({"id": fid, "title": title, "dimensions": dims, "repo": repo, "target_skill": target})
        cross_repo_items.append(_handoff_card(fid, title, reason, dims, repo, target, status, r))

    for f in active_findings:
        ftype = str(f.get("type") or "").upper()
        if ftype not in ("P0", "P1"):
            continue
        fid = str(f.get("id") or "")
        ftitle = str(f.get("title") or "")
        freason = str(f.get("reason") or "")
        ev_st = str(f.get("evidence_status") or "confirmed").lower()
        if ev_st not in ("confirmed", "assumed", "unknown"):
            ev_st = "assumed"
        fdims = [str(d).upper() for d in (f.get("dimensions") or [])]
        for pd in fdims:
            if pd in PLAYTEST_TO_DESIGN:
                for fd in PLAYTEST_TO_DESIGN[pd]:
                    _register_design_issue(
                        fd,
                        source_dim=pd,
                        score_val=None,
                        evidence_txt=f"发现 {fid}（{ftype}）：{ftitle}（{freason}）",
                        evidence_status=ev_st,
                        priority=ftype,
                    )
        if ftype == "P0" and not any(fd not in na_design_dims for pd in fdims for fd in PLAYTEST_TO_DESIGN.get(pd, ())):
            _hand_off(fid, ftitle, freason, fdims, ev_st)
    for d in (playtest_video or {}).get("findings_drafts") or []:
        if isinstance(d, Mapping) and d.get("blocking"):
            dims = [x for x in re.split(r"[/,\s]+", str(d.get("dimension") or "").upper()) if x]
            _hand_off(
                str(d.get("code") or "VIDEO"), str(d.get("title") or ""), str(d.get("evidence_ref") or ""), dims, "confirmed",
                str(d.get("remediation_bridge") or ""),
            )

    # 5. Materialize design prescriptions in priority order
    prescriptions: List[Dict[str, Any]] = []
    prio_rank = {"P0": 0, "P1": 1, "P2": 2}

    ordered_fdims = sorted(
        weak_design.keys(),
        key=lambda fd: (
            min(prio_rank.get(p, 2) for p in weak_design[fd]["priorities"]),
            min(weak_design[fd]["scores"]) if weak_design[fd]["scores"] else 3.5,
            ALL_DIMS.index(fd),
        ),
    )

    for fdim in ordered_fdims:
        info = weak_design[fdim]
        pb = DESIGN_PLAYBOOK[fdim]
        top_prio = min(info["priorities"], key=lambda p: prio_rank.get(p, 2))
        ev_set = info["evidence_statuses"]
        ev_status = "confirmed" if "confirmed" in ev_set else ("assumed" if "assumed" in ev_set else "unknown")
        changes = list(pb["changes"].get(g) or pb["changes"]["action"])
        band, passed, metric = _genre_targets(fdim, pb, genre_spec, g)
        plan = _genre_plan(pb, g, changes, band, passed, metric)
        target_skill = DESIGN_SKILL_ROUTES.get(fdim, "game-design-review")
        prescriptions.append(
            {
                "id": "",
                "priority": top_prio,
                "iteration_wave": DESIGN_WAVES.get(fdim, WAVE_2),
                "title": f"[{fdim}] {pb['title']}",
                "source_dims": info["source_dims"],
                "design_dims": [fdim],
                "redlines": list(dict.fromkeys(info["redlines"])),
                "related_redlines": list(pb["redlines"]),
                "evidence_status": ev_status,
                "strategic_direction": plan["strategic_direction"],
                "implementation_steps": plan["implementation_steps"],
                "root_cause": "；".join(info["evidences"]),
                "theory_lenses": _lens_objs(pb["lenses"], r),
                "mechanism_changes": changes,
                "numeric_starting_band": band,
                "side_effect_guardrails": plan["side_effect_guardrails"],
                "minimal_greybox_experiment": plan["minimal_greybox_experiment"],
                "five_repo_route": {
                    "repo": "game-design-guide",
                    "target_skill": target_skill,
                    "handoff_note": f"先按 `{target_skill}` 做最小灰盒验证实验，通过后再合入正式分支并回到 game-playtest-guide 复测。",
                },
            }
        )

    # Append dedicated DR-07 quantitative combat balance & hit-feel prescription when triggered
    if dr07_evidences:
        prescriptions.append(
            {
                "id": "",
                "priority": "P0" if dr07_blocking else "P1",
                "iteration_wave": WAVE_2,
                "title": "[DR-07] 重构战斗数值颗粒度、兰彻斯特锯齿波次与四档打击感耦合",
                "source_dims": ["F4", "F5", "F6"],
                "design_dims": ["F4", "F5", "F6"],
                "redlines": ["DR-07"],
                "evidence_status": "confirmed",
                "strategic_direction": (
                    "用离散击杀刀数 HTK_body = ceil(EHP / dmg) 与兰彻斯特并发公式 count^alpha 取代线性堆血，"
                    "修复海绵刮痧/假弱点/无预警瞬融/陡墙断崖，并按 attacks_per_s * hitstop_ms <= 300ms/s 联动 game-hit-feel-add 落地四档 FeedbackDirector。"
                ),
                "implementation_steps": [
                    {
                        "step": 1,
                        "layer": "灰盒机制开关 / 原型层",
                        "detail": "在测试场建立「小怪/精英/Boss」分层标靶与波次沙盘，锁定比率护甲 `dmg * K / (K + armor)` 或减法护甲 `max(min_dmg, atk - def)` 双层 EHP 计算器，实测离散 HTK 断点。",
                    },
                    {
                        "step": 2,
                        "layer": "核心状态机 / 规则 / 数据结构细节",
                        "detail": "将精英/Boss 强击绑定 `telegraph_s >= 0.5s` 前摇与多阶段破防窗口，按 `game-hit-feel-add` 接入四档 `FeedbackDirector`（小=常规命中 / 中=破盾 / 重=弱点破防 / 终结=致死转阶段）。",
                    },
                    {
                        "step": 3,
                        "layer": "数值公式 / 曲线 / 权重调校细节",
                        "detail": (
                            "按公式校准：小怪 `HTK_body ∈ [2, 6]`（甜点 3-4 下）、弱点 `HTK_weak ∈ [1, 2]` 且 `< HTK_body`、"
                            "升级有效降刀断点率 `>= 50%`、玩家容错小怪 `5-9` 下/精英 `2-4` 下（无 `<1.0s` 瞬融）；"
                            "波次按 `count^alpha`（近战 1.15 / 远程 1.35）控单波跳变 `<= +45%` 且精英峰后设 `>= 12%` 赋能回落波；"
                            "严格约束 `attacks_per_s * hitstop_ms <= 300ms/s`。"
                        ),
                    },
                    {
                        "step": 4,
                        "layer": "玩家视觉 / 音效示能与反馈钩子",
                        "detail": "用 `balance-curve --svg` 复核双面板曲线并把四档反馈预算交 `game-hit-feel-add` 落地，确保弱点降刀与破防窗口有高辨识度视听差异，回传试玩复核 `balance_telemetry`。",
                    },
                ],
                "root_cause": "；".join(dr07_evidences),
                "theory_lenses": _lens_objs(
                    [
                        ("Csikszentmihalyi", "以兰彻斯特并发压力指数与锯齿赋能回落保持技能-挑战走廊稳定"),
                        ("Sid Meier", "确保弱点瞄准与升级节点能真正跨过离散 HTK 断点，产生可感知的风险回报"),
                        ("Schell", "通过小怪快杀 (<2s) 与精英慢拆 (5-10s) 及四档打击感预算拉开战斗节奏对比"),
                    ],
                    r,
                ),
                "mechanism_changes": [
                    "将小怪 EHP 校准到 HTK_body = ceil(EHP / dmg) ∈ [3, 4]（区间 2-6），消除 HTK > 15 海绵或非割草 >80% 一击死",
                    "将弱点倍率提升至必跨 HTK 断点（小怪弱点 1-2 下）并重构升级数值使 >=50% 升级节点真实减刀",
                    "按 Lanchester count^alpha（近战 1.15 / 远程 1.35）削平 >+45% 单波陡墙，精英峰后插入 >=12% 赋能回落波",
                    "将高攻速轻击顿帧压进 attacks_per_s * hitstop_ms <= 300ms/s，并联动 game-hit-feel-add 区分小/中/重/终结四档反馈",
                ],
                "numeric_starting_band": (
                    "小怪 HTK 3-4 下（弱点 1-2 下）；精英 HTK 8-18 下；玩家容错小怪 5-9 下/精英 2-4 下（前摇 >=0.5s，TTD >=1.0s）；"
                    "单波跳变 <= +45% 且峰后回落 >= 12%；顿帧预算 attacks_per_s * hitstop_ms <= 300ms/s"
                ),
                "side_effect_guardrails": [
                    "下调小怪血量避免海绵时须防止非割草模式下 1 击死占比超过 80%",
                    "压低轻击顿帧以满足 300ms/s 预算时，须保留重击（弱点/破防）与终结档的清晰顿帧与低频冲击音（交 game-hit-feel-add）",
                ],
                "minimal_greybox_experiment": {
                    "duration_min": 45,
                    "setup": "在灰盒战斗场景配置 5 波兰彻斯特锯齿刷怪与分层标靶（小怪/精英/Boss）",
                    "action": "运行 balance-curve 校验并实打 3 轮采集 balance_telemetry 与 60fps 打击感录屏",
                    "metric": "fodder_htk_p50、weakpoint_htk_p50、wave_hazard_spike_max、instant_melt_death_ratio、hitstop_ms_per_s_p95",
                    "pass_threshold": "DR-07 清零：小怪 HTK 3-4、弱点 < 躯干、单波跳变 <=45%、无 <1s 瞬融、顿帧 <=300ms/s",
                },
                "five_repo_route": {
                    "repo": "game-design-guide",
                    "target_skill": "game-design-balance -> game-hit-feel-add",
                    "handoff_note": "先在 game-design-balance 校准 N1-N6 数值曲线并通过 balance-curve 复核，再将四档反馈预算交 game-hit-feel-add 落地 FeedbackDirector。",
                },
            }
        )

    # Append orthogonal cross-repo items
    for item in cross_repo_items:
        item["id"] = ""
        prescriptions.append(item)

    # Sort all prescriptions by priority (P0 first, game-design-guide before cross-repo within same priority)
    prescriptions.sort(
        key=lambda it: (
            prio_rank.get(it["priority"], 2),
            0 if it["five_repo_route"]["repo"] == "game-design-guide" else 1,
        )
    )
    for idx, it in enumerate(prescriptions, start=1):
        it["id"] = f"GD{idx:02d}"

    route_counts: Dict[str, int] = {}
    for it in prescriptions:
        repo = it["five_repo_route"]["repo"]
        route_counts[repo] = route_counts.get(repo, 0) + 1

    out_doc: Dict[str, Any] = {
        "subcommand": "prescribe",
        "genre": g,
        "quality_bar": quality_bar,
        "not_applicable_dims": sorted(na_design_dims, key=lambda d: ALL_DIMS.index(d)),
        "intent_anchor": intent_anchor,
        "syndromes": syndromes,
        "prescription_count": len(prescriptions),
        "five_repo_summary": route_counts,
        "prescriptions": prescriptions,
        "unrouted_findings": unrouted,
        "keep_highlights": keep_highlights,
        "honest_note": "处方按经典设计理论透镜与试玩证据自动生成；实施任何大改前须先完成 30-60 分钟最小灰盒验证实验，并回传 game-playtest-guide 复测闭环。",
    }
    if synthesized_design_score is not None:
        out_doc["synthesized_design_score"] = synthesized_design_score
    return out_doc


def render_advice_markdown(doc: Mapping[str, Any]) -> str:
    """Render `design-advice.md` from `build_prescriptions` output."""
    items = [x for x in (doc.get("prescriptions") or []) if isinstance(x, Mapping)]
    syndromes = [x for x in (doc.get("syndromes") or []) if isinstance(x, Mapping)]
    anchor = doc.get("intent_anchor") if isinstance(doc.get("intent_anchor"), Mapping) else None

    lines: List[str] = [
        "# 游戏设计诊断与改造处方",
        "",
        f"- **品类**：`{doc.get('genre')}` | **质量基准线**：`{doc.get('quality_bar')}` | **处方总数**：`{len(items)}` | **联合症候群**：`{len(syndromes)}`",
        f"- **姊妹仓正交分流汇总**：{', '.join(f'`{k}` × {v}' for k, v in (doc.get('five_repo_summary') or {}).items()) or '无'}",
        "",
    ]

    if anchor:
        feel_str = " / ".join(anchor.get("target_feel") or []) or "未声明"
        mda_str = " / ".join(anchor.get("mda_primary") or []) or "未声明"
        lines.extend(
            [
                "## 立项初心锚定（防改偏护栏）",
                "",
                f"- **项目**：`{anchor.get('game', '')}`（来源：`{anchor.get('source', '')}`）",
                f"- **核心体验**：{anchor.get('core_experience') or '未声明'}",
                f"- **目标手感**：`{feel_str}` | **主 MDA 靶心**：`{mda_str}`",
                f"- **防改偏红线**：{anchor.get('guardrail_note', '')}",
                "",
            ]
        )

    lines.extend(["## 1. 联合症候群诊断（Cross-Dimensional Syndromes）", ""])
    if syndromes:
        for syn in syndromes:
            dims_s = ", ".join(syn.get("triggered_dims") or [])
            rel_s = "/".join(syn.get("related_design_dims") or [])
            lines.extend(
                [
                    f"### {syn.get('id')} [{syn.get('severity')}] {syn.get('name')}",
                    "",
                    f"- **触发证据**：`{dims_s}` | **关联设计维**：`{rel_s}` | **建议解耦波次**：`{syn.get('recommended_wave')}`",
                    f"- **复合病根**：{syn.get('diagnosis')}",
                    f"- **最高杠杆解法**：{syn.get('leverage_fix')}",
                    "",
                ]
            )
    else:
        lines.extend(["- 本轮未检出跨维复合症候群，按单维优先级队列推进即可。", ""])

    lines.extend(["## 2. Wave 1–3 三波次迭代路线图", ""])
    for wave_label in WAVE_ORDER:
        wave_items = [it for it in items if it.get("iteration_wave") == wave_label]
        lines.append(f"### {wave_label}")
        lines.append("")
        if wave_items:
            for it in wave_items:
                rt = it.get("five_repo_route") or {}
                lines.append(
                    f"- **{it.get('id')} [{it.get('priority')}] {it.get('title')}** "
                    f"（`{rt.get('repo')}` -> `{rt.get('target_skill')}`）：{it.get('strategic_direction', '')}"
                )
        else:
            lines.append("- 本波次暂无待办处方。")
        lines.append("")

    lines.extend(
        [
            "## 3. 优先改造队列总览",
            "",
            "| 编号 | 波次 | 优先级 | 处方标题 | 对应维度 | 证据态 | 归属仓库 / 目标 Skill |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for it in items:
        dims_str = "/".join(list(it.get("source_dims") or []) + list(it.get("design_dims") or []))
        rt = it.get("five_repo_route") or {}
        wave_short = str(it.get("iteration_wave") or "").split(":", 1)[0] or "Wave 2"
        lines.append(
            f"| {it.get('id')} | `{wave_short}` | **{it.get('priority')}** | {it.get('title')} | {dims_str} | `{it.get('evidence_status')}` | `{rt.get('repo')}` ({rt.get('target_skill')}) |"
        )
    lines.append("")

    lines.extend(["## 4. 逐项设计处方（改进大方向 + Step 1..4 详细步骤 + 理论透镜 + 灰盒实验）", ""])
    for it in items:
        rt = it.get("five_repo_route") or {}
        exp = it.get("minimal_greybox_experiment") or {}
        lines.extend(
            [
                f"### {it.get('id')} [{it.get('priority')}] {it.get('title')}",
                "",
                f"- **迭代波次**：`{it.get('iteration_wave', WAVE_2)}`",
                f"- **改进大方向**：{it.get('strategic_direction', '')}",
                f"- **根因与证据（`{it.get('evidence_status')}`）**：{it.get('root_cause')}",
                f"- **命中红线**：{', '.join(it.get('redlines') or []) or '无'}"
                + (f"（改动时顺带核对：{', '.join(it['related_redlines'])}）" if it.get("related_redlines") and not it.get("redlines") else ""),
                "- **理论透镜引证**：",
            ]
        )
        for lens in it.get("theory_lenses") or []:
            lines.append(
                f"  - **{lens.get('name')}**（{lens.get('author')}《{lens.get('work')}》）：{lens.get('application')}"
            )
        lines.append("- **四层施工阶梯（Step 1..4 详细步骤细节）**：")
        for st in it.get("implementation_steps") or []:
            if isinstance(st, Mapping):
                lines.append(f"  - **Step {st.get('step')}（{st.get('layer')}）**：{st.get('detail')}")
            else:
                lines.append(f"  - {st}")
        lines.append("- **品类定向机制改法**：")
        for idx, ch in enumerate(it.get("mechanism_changes") or [], start=1):
            lines.append(f"  {idx}. {ch}")
        lines.append(f"- **数值起步带**：{it.get('numeric_starting_band')}")
        lines.append("- **副作用护栏**：" + "；".join(it.get("side_effect_guardrails") or []))
        lines.append(
            f"- **最小灰盒验证实验（{exp.get('duration_min', 30)} 分钟）**："
            f"搭建={exp.get('setup')}；执行={exp.get('action')}；指标={exp.get('metric')}；通过线={exp.get('pass_threshold')}"
        )
        lines.append(f"- **姊妹仓分流**：`{rt.get('repo')}` -> `{rt.get('target_skill')}`（{rt.get('handoff_note')}）")
        lines.append("")

    keeps = doc.get("keep_highlights") or []
    lines.extend(["## 5. 必须保护的 L 亮点（严禁改坏）", ""])
    if keeps:
        for k in keeps:
            lines.append(f"- `{k.get('id')}` **{k.get('title')}**：{k.get('reason')}")
    else:
        lines.append("- 保持现有高分维度与已验证核心手感不回退。")
    lines.append("")

    lines.extend(
        [
            "## 6. 闭环复测验收线（防「改 A 坏 B」）",
            "",
            "- 每完成一个波次的灰盒验证并合入新构建后，必须回到 `game-playtest-guide` 使用**同口径脚本与四画像**复测并生成轮次对比报告（`playtest_eval_cli.py` 在 `game-playtest-eval` 技能的 `scripts/` 里）：",
            "  ```bash",
            "  python -B playtest_eval_cli.py report r2/metrics.json r2/primary.json r2/merged.json r2/gate-internal.json --previous-merged r1/merged.json --findings r2/findings.json --video r2/video-score.json --out r2/report.md",
            "  ```",
            "- **防回退硬线**：目标修复维度实测拉升达到质量线，且任意既有高分维度或 L 亮点指标（帧率、0 报错、输入 P95 <= 2 帧、首杀速度）不得出现 `>= 0.5` 分回退；真正好不好玩最终须经真人试玩校准。",
            "",
            f"> {doc.get('honest_note', '')}",
            "",
        ]
    )
    return "\n".join(lines)
