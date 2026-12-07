---
name: game-design-loop
description: >-
  核心循环、模式学习、有趣决策与构筑涌现审计：用 Koster 模式组块与变奏防过早看穿（DR-04/DR-05）、
  Sid Meier 香农熵反支配策略（DR-02）、Schell 风险回报三角与 Keystone 质变升级协同图谱。
  改循环与选择用本技能；立项定靶用 game-design-brief；心流与经济用 game-design-balance；总评与试玩处方用 game-design-review。
---

# 核心循环、决策深度与构筑协同

用可量化指标审计学习坡度、决策熵、三角性与构筑涌现，拦截假选择（`DR-02`）、文字墙（`DR-04`）与数值海绵（`DR-05`）。

## 步骤

1. 读 `references/koster-pattern-and-variation.md`：检查原子循环五拍完整性、每 30 秒窗口未组块新概念 `≤ 3`、四步做中学覆盖度与防过早 Grokking 变奏密度。
2. 读 `references/decisions-and-synergy.md`：检查每个核心决策点的香农归一化熵 `H_norm ≥ 0.70`、最大选取率 `p_max ≤ 65%`（`> 80%` 触发 `DR-02`）、风险回报三角性、Keystone 质变占比 `≥ 30%`（纯数值填充 `≤ 70%`）与协同图谱连通度。
3. 选择 10 大品类配置 `configs/genre-{action,platformer,shooter,card-rpg,tower-defense,management,survival-crafting,puzzle,narrative,pvp-party}.yaml`（兼容 60+ 别名，纯 `narrative` 默认 `F7/F8` 不适用自动重归一），按 `templates/loop-spec.example.json` 与 `templates/choice-table.example.json` 整理本游戏数据。
4. 在本技能目录运行双审计：
   - `python -B scripts/design_eval_cli.py loop-audit templates/loop-spec.example.json --config configs/genre-action.yaml`
   - `python -B scripts/design_eval_cli.py choice-audit templates/choice-table.example.json --config configs/genre-action.yaml`
5. 对告警项开出结构性改动（删假选项、加跨轴桥梁、用组合变奏替代 HP 倍增），严禁只靠微调 `±5%` 数值敷衍。

## 交回

- `loop-audit` 与 `choice-audit` JSON 输出及触发的红线/告警清单
- 决策熵与支配策略排查结论、Keystone 占比与协同桥梁改造方案
- 最小灰盒验证假设与事前判定规则
