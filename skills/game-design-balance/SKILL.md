---
name: game-design-balance
description: >-
  心流通道、Schell 锯齿兴趣曲线与 Machinations 内部经济平衡：确定性蒙特卡洛检测死锁/通胀/套利环（DR-03）、
  审计喘息谷 15-25% 与连续高压 ≤120s（DR-06）、横向元循环与 Near-Miss 重开钩子，附三引擎零依赖参考代码。
  调心流与经济用本技能；立项用 game-design-brief；循环与选择用 game-design-loop；总评与处方用 game-design-review。
---

# 心流节奏与 Machinations 内部经济平衡

通过确定性蒙特卡洛经济仿真与兴趣曲线分析，在写业务代码前拦住经济死锁、滚雪球崩盘（`DR-03`）与窒息高压/空等（`DR-06`）。

## 步骤

1. 读 `references/flow-and-interest-curves.md`：按 10 大主干品类核对开场首反馈（`15–30s`）、喘息谷占比（`12%–35%`）、连续高压上限（`90–180s`）、空等 `< 15%`、四画像胜率梯度与横向元成长占比 `≥ 70%`。
2. 读 `references/machinations-economy.md`：用 Pool / Source / Drain / Converter / Feedback Edge 建模资源流，用局部正反馈 + 宏观负反馈阻尼防死锁与恶性通胀。
3. 选定 10 大品类配置 `configs/genre-*.yaml`（兼容 60+ 子类型别名），填写 `templates/pacing-timeline.example.json` 与 `templates/economy-graph.example.json`。
4. 在本技能目录运行仿真与曲线审计：
   - `python -B scripts/design_eval_cli.py pacing-curve templates/pacing-timeline.example.json --config configs/genre-action.yaml --svg out/pacing.svg`
   - `python -B scripts/design_eval_cli.py economy-sim templates/economy-graph.example.json --turns 30 --runs 200 --seed 42 --config configs/genre-action.yaml`
5. 落地引擎侧节拍器与阻尼控制器时，按项目引擎参考 `examples/godot/pacing_economy_director.gd`、`examples/phaser/pacing-economy-director.js` 或 `examples/unity/PacingEconomyDirector.cs`。

## 交回

- `pacing-curve` 审计结果与 SVG 曲线图、`economy-sim` 确定性种子与分位轨迹统计
- `DR-03` / `DR-06` 零阻断确认或负反馈阻尼调整方案
- 横向元循环与 `≤ 3s` Near-Miss 重开设计清单
