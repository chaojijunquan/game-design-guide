---
name: game-design-balance
description: >-
  数值、难度曲线、节奏与经济仿真：「难度断崖」「怪太肉 / 被秒」「节奏太平」「通胀」「经济死锁」时用，出战斗曲线、兴趣曲线与蒙特卡洛经济审计。循环与选择归 game-design-loop。
  回合制结算公式归 game-combat-rules，生存经营账本实现归 game-economy-survival，命中反馈施工归 game-hit-feel-add，立项归 game-design-brief，评测后总评归 game-design-review。
---

# 心流节奏、N1–N6 战斗数值曲线与 Machinations 内部经济平衡

在写业务代码前，用确定性仿真与数值曲线审计拦住经济崩盘（`DR-03`）、窒息高压/空等（`DR-06`）与刮痧海绵/假弱点/瞬融/断崖波次（`DR-07`）。

下文的 `scripts/` `references/` `templates/` `configs/` 都指本技能目录里的；命令在项目根目录跑，产物写进项目的 `out/`。

## 步骤

1. 读 `references/flow-and-interest-curves.md`：按 10 大主干品类核对首反馈（`15–30s`）、喘息谷（`12%–35%`）、连续高压（`90–180s`）、空等 `< 15%` 与四画像胜率梯度。
2. 读 `references/combat-math-and-difficulty-curves.md`：按 N1–N6 六维模型校准小怪 `HTK ∈ [2, 6]`（甜点 `3-4`）、弱点必跨断点、升级有效断点率 `≥ 50%`、玩家容错（无 `< 1.0s` 瞬融）、兰彻斯特并发锯齿（单波跳变 `≤ +45%`、峰后赋能回落 `≥ 12%`）及 `attacks_per_s * hitstop_ms ≤ 300ms/s` 四档打击感预算（`narrative` 默认豁免战斗 TTK）。
3. 读 `references/machinations-economy.md`：用 Pool / Source / Drain / Converter / Feedback Edge 建模资源流，靠局部正反馈 + 宏观负反馈阻尼防死锁与通胀。
4. 把 `templates/` 里的 `balance-curve`、`pacing-timeline`、`economy-graph` 三个示例复制到项目里填本游戏数据，`genre` 写对，阈值按它取；要改阈值时才写一份只含 `thresholds` 的 JSON 用 `--config` 传入，键名见 `configs/genre-<品类>.yaml`。
5. 跑三项审计并出图，三条都要退出码 `0`；`2` 表示触发阻断红线或没有可检查的数据：
   - `python -B scripts/design_eval_cli.py balance-curve balance-curve.json --require-pass --svg out/balance.svg --out out/balance.json`
   - `python -B scripts/design_eval_cli.py pacing-curve pacing-timeline.json --require-pass --svg out/pacing.svg --out out/pacing.json`
   - `python -B scripts/design_eval_cli.py economy-sim economy-graph.json --require-pass --turns 30 --runs 200 --seed 42 --out out/economy.json`
6. 落地引擎侧节拍器与阻尼控制器参考 `examples/`；四档打击感（小/中/重/终结）`FeedbackDirector` 施工移交 `game-hit-feel-add`。

## 交回

- `balance-curve`（含双面板 SVG）、`pacing-curve` 与 `economy-sim` 确定性审计结果
- 三条命令的退出码与 `warnings`（`DR-03` / `DR-07` 零阻断，`DR-06` 逐条说明），以及 N6 四档打击感预算交接单（联动 `game-hit-feel-add`）
- 横向元循环与 `≤ 3s` Near-Miss 重开设计清单
