---
name: game-design-balance
description: >-
  心流通道、Schell 锯齿兴趣曲线、N1–N6 战斗数值与难度曲线（DR-07）及 Machinations 内部经济平衡：确定性蒙特卡洛检
  死锁/通胀/套利环（DR-03）、审计喘息谷与连续高压（DR-06）、分层 HTK/弱点断点/兰彻斯特锯齿波次与四档打击感预算。
  调数值、心流与经济用本技能；立项用 game-design-brief；循环与选择用 game-design-loop；总评与处方用 game-design-review。
---

# 心流节奏、N1–N6 战斗数值曲线与 Machinations 内部经济平衡

在写业务代码前，用确定性仿真与数值曲线审计拦住经济崩盘（`DR-03`）、窒息高压/空等（`DR-06`）与刮痧海绵/假弱点/瞬融/断崖波次（`DR-07`）。

## 步骤

1. 读 `references/flow-and-interest-curves.md`：按 10 大主干品类核对首反馈（`15–30s`）、喘息谷（`12%–35%`）、连续高压（`90–180s`）、空等 `< 15%` 与四画像胜率梯度。
2. 读 `references/combat-math-and-difficulty-curves.md`：按 N1–N6 六维模型校准小怪 `HTK ∈ [2, 6]`（甜点 `3-4`）、弱点必跨断点、升级有效断点率 `≥ 50%`、玩家容错（无 `< 1.0s` 瞬融）、兰彻斯特并发锯齿（单波跳变 `≤ +45%`、峰后赋能回落 `≥ 12%`）及 `attacks_per_s * hitstop_ms ≤ 300ms/s` 四档打击感预算（`narrative` 默认豁免战斗 TTK）。
3. 读 `references/machinations-economy.md`：用 Pool / Source / Drain / Converter / Feedback Edge 建模资源流，靠局部正反馈 + 宏观负反馈阻尼防死锁与通胀。
4. 选定 `configs/genre-*.yaml`，填写 `templates/pacing-timeline.example.json`、`templates/balance-curve.example.json` 与 `templates/economy-graph.example.json`。
5. 在本技能目录运行三项审计与双面板出图：
   - `python -B scripts/design_eval_cli.py balance-curve templates/balance-curve.example.json --config configs/genre-action.yaml --svg out/balance.svg --out out/balance.json`
   - `python -B scripts/design_eval_cli.py pacing-curve templates/pacing-timeline.example.json --config configs/genre-action.yaml --svg out/pacing.svg`
   - `python -B scripts/design_eval_cli.py economy-sim templates/economy-graph.example.json --turns 30 --runs 200 --seed 42 --config configs/genre-action.yaml`
6. 落地引擎侧节拍器与阻尼控制器参考 `examples/`；四档打击感（小/中/重/终结）`FeedbackDirector` 施工移交 `game-hit-feel-add`。

## 交回

- `balance-curve`（含双面板 SVG）、`pacing-curve` 与 `economy-sim` 确定性审计结果
- `DR-03` / `DR-06` / `DR-07` 零阻断确认，以及 N6 四档打击感预算交接单（联动 `game-hit-feel-add`）
- 横向元循环与 `≤ 3s` Near-Miss 重开设计清单
