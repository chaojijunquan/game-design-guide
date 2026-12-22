---
name: game-design-loop
description: >-
  核心循环与选择审计：「玩一会就腻」「选什么都一样」「有一招无脑最强」「流派没差别」时用，查学习坡度、支配策略、风险回报与构筑协同。数值、难度和经济归 game-design-balance。
  立项归 game-design-brief，评测后的总评与处方归 game-design-review，成长树怎么实现归 game-progression。
---

# 核心循环、决策深度与构筑协同

用可量化指标审计学习坡度、决策熵、三角性与构筑涌现，拦截假选择（`DR-02`）、文字墙（`DR-04`）与数值海绵（`DR-05`）。

下文的 `scripts/` `references/` `templates/` `configs/` 都指本技能目录里的；命令在项目根目录跑，产物写进项目的 `out/`。

## 步骤

1. 读 `references/koster-pattern-and-variation.md`：检查原子循环五拍完整性、每 30 秒窗口未组块新概念 `≤ 3`、四步做中学覆盖度与防过早 Grokking 变奏密度。
2. 读 `references/decisions-and-synergy.md`：检查每个核心决策点的香农归一化熵 `H_norm ≥ 0.70`、最大选取率 `p_max ≤ 65%`（`> 80%` 触发 `DR-02`）、风险回报三角性、Keystone 质变占比 `≥ 30%`（纯数值填充 `≤ 70%`）与协同图谱连通度。
3. 把 `templates/loop-spec.example.json` 与 `templates/choice-table.example.json` 复制到项目里填本游戏数据。`genre` 写 `action/platformer/shooter/card-rpg/tower-defense/management/survival-crafting/puzzle/narrative/pvp-party` 之一（别名自动归一），阈值按它取；要改阈值时才写一份只含 `thresholds` 的 JSON 用 `--config` 传入，键名见 `configs/genre-<品类>.yaml`。
4. 跑双审计，两条都要退出码 `0`；`2` 表示触发阻断红线或没有可检查的数据：
   - `python -B scripts/design_eval_cli.py loop-audit loop-spec.json --require-pass --out out/loop.json`
   - `python -B scripts/design_eval_cli.py choice-audit choice-table.json --require-pass --out out/choice.json`
5. 对告警项开出结构性改动（删假选项、加跨轴桥梁、用组合变奏替代 HP 倍增），严禁只靠微调 `±5%` 数值敷衍。

## 交回

- `loop-audit` 与 `choice-audit` JSON 输出及触发的红线/告警清单
- 决策熵与支配策略排查结论、Keystone 占比与协同桥梁改造方案
- 最小灰盒验证假设与事前判定规则
