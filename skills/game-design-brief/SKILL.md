---
name: game-design-brief
description: >-
  0→1 新做游戏立项定魂与玩法简报审计：锁定 MDA 八类乐趣靶心（≤3 项）、原子动词、30s/3m/30m 同心循环、
  Sylvester 优雅度预算与 Hodent 工作记忆 ≤3 规则，拦截 DR-01/DR-04，并一键导出 game-playtest-guide 兼容 brief.json。
  新游定魂用本技能；循环与决策用 game-design-loop；心流与经济用 game-design-balance；评测后改进与八维处方用 game-design-review。
---

# 游戏设计立项简报（0→1 新游定魂与简报互通）

面向 **0→1 新做游戏** 锁定目标情绪、核心循环、优雅度与认知上手边界，并向下游试玩仓导出同口径立项简报。不写业务代码，不代替试玩放行。

## 步骤

1. 读 `references/mda-and-core-loops.md`：先锁定 `1` 主 + `≤ 2` 副 MDA 乐趣靶心（总数 `≤ 3`），反推核心原子动词（准备 → 行动 → 结果 → 反馈）与 `30s / 3m / 30m` 三层同心循环，并核算 Sylvester 优雅度比率（`涌现交互 / 核心规则 ≥ 1.5`）。
2. 读 `references/cognitive-onboarding.md`：按 Hodent 认知上限约束任意 30 秒窗口未组块新概念 `≤ 3` 个、单步文字 `≤ 45` 字，规划任天堂四步做中学（起-承-转-合）与首 15 秒正反馈钩子。
3. 复制并填写 `templates/design-brief.example.json`，选定 10 大主干品类之一（`action/platformer/shooter/card-rpg/tower-defense/management/survival-crafting/puzzle/narrative/pvp-party`，兼容 60+ 子类型别名），明确 `non_goals`（反目标）并排查 `DR-01`（MDA 自相矛盾）。
4. 在本技能目录运行校验并一键导出 `game-playtest-guide` 兼容的 `brief.json`（含 `game/round/tier/genre_profile/core_experience/target_feel/mda_primary/locked_at`）：
   `python -B scripts/design_eval_cli.py brief templates/design-brief.example.json --config configs/design-default.yaml --require-pass --export-playtest-brief out/playtest-brief.json`
5. 若返回退出码 `2`（触发 `DR-01` 阻断），必须在设计层裁决「改目标情绪」还是「改规则激励」，禁止和稀泥或直接进代码调数值。

## 交回

- 填好的 `design-brief.json`（含 MDA 靶心、原子动词、同心循环、优雅度与反目标）
- `brief` 审计 JSON 与退出码（确认零 `DR-01` 阻断）以及导出的 `playtest-brief.json`
- 首 90 秒分窗概念投放计划与四步做中学清单
