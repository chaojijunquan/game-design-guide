---
name: game-design-review
description: >-
  评测之后怎么改玩法：读试玩仓的 merged.json 等结果，给 F1–F8 好玩度评分、症候诊断、分三波的改进顺序与任务卡。「玩法怎么改更好玩」「出个玩法总评」时用。试玩打分归 game-playtest-eval。
  画面加玩法双轴总评归 game-aesthetics-verdict，新游立项归 game-design-brief，循环决策归 game-design-loop，数值经济归 game-design-balance。
---

# 游戏设计八维评审与 1→N 试玩改造处方

汇总 `F1–F8` 证据打分（AI 封顶 `4.5`，真人校准才解锁 `5.0`），并把试玩低分与 `P0` 发现转化为带立项初心锚定、跨维症候群诊断、`Wave 1–3` 迭代顺序与 `Step 1..4` 四层施工细节的可验证处方。

下文的 `scripts/` `references/` `templates/` `configs/` 都指本技能目录里的；命令在项目根目录跑，产物写进项目的 `out/`。

## 步骤

1. 读 `references/rubric-f1-f8-and-redlines.md`：核对 `F1–F8` 权重（总和 `100`）、`E0–E3` 证据封顶、`AI ≤ 4.5` 诚实上限、`DR-01..DR-07` 阻断判定与 `not_applicable` 权重重归一（核心维 `F1/F2/F3/F5` 不可排除，纯 `narrative` 默认排除 `F7/F8`；未测维一律记 `E0` 不得假绿）。
2. 读 `references/playtest-to-design-bridge.md`：按维度分流（`D3`→打击感、`D11A.A5`→界面、`D11A` 其余→审美、`D2/D12`→开发，`D1/D4–D10` 与结构性 `P0` 留在设计四技能）。不归玩法的 `P0` 会出转派卡并列进 `unrouted_findings`，不会丢。
3. 评测后改进游戏时，运行 `prescribe --playtest-brief`（可选 `--design-brief`、`--auto-design-score`，`--genre` 支持 10 大品类与 60+ 别名，自动跳过 `not_applicable` 维度）输出联合症候群诊断（`SYN-01..05`）、`Wave 1–3` 三波次方向与 `Step 1..4` 详细步骤：
   `python -B scripts/design_eval_cli.py prescribe --playtest-scores merged.json --playtest-metrics metrics.json --playtest-findings findings.json --playtest-video video-score.json --playtest-brief brief.json --auto-design-score --genre <品类> --out-dir out/r<轮次>/prescribe`
4. 运行 `score`（支持 `--from-playtest-scores`/`--from-playtest-metrics` 一键合成）、`tasks`、`report`（可选 `--previous-score`/`--previous-prescriptions` 跨轮对比）、`route` 生成报告与 `GD01.md..GDnn.md` 施工卡：
   - `python -B scripts/design_eval_cli.py score --from-playtest-scores merged.json --from-playtest-metrics metrics.json --out out/r<轮次>/design-score.json`
   - `python -B scripts/design_eval_cli.py tasks out/r<轮次>/prescribe/design-prescriptions.json --out out/r<轮次>/tasks`
   - `python -B scripts/design_eval_cli.py report --design-score out/r<轮次>/design-score.json --prescriptions out/r<轮次>/prescribe/design-prescriptions.json --out out/r<轮次>/design-report.md`
5. 每波次灰盒验证合入后，必须回到 `game-playtest-run` 与 `game-playtest-eval` 同口径复测并跑它的 `report r2/metrics.json r2/primary.json r2/merged.json r2/gate-internal.json --previous-merged r1/merged.json ...` 防「改 A 坏 B」；本技能不宣布平台放行。

## 交回

- `design-prescriptions.json`、`design-advice.md`（含初心锚定、联合症候群、`Wave 1–3` 与 `Step 1..4` 细节）与 `tasks/GD01.md..GDnn.md`
- `design-score.json`（含 `F1–F8` 有效分与红线）与八节评审报告 `design-report.md`
- 转派清单（`unrouted_findings` 与跨仓卡片，写明目标技能）
