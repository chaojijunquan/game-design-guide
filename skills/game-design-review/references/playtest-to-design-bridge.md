# 试玩评测到设计改造处方桥接参考

## 1. 分流规则（同一问题只进一个施工仓）

| 目标仓库 | 承接输入 | 对应技能 / 动作 |
| --- | --- | --- |
| **`game-design-guide`（本仓）** | `D1, D4(规则/前摇时长), D5, D6, D7, D8, D9, D10` 低分 + `P0` 结构性矛盾 / 假选择 | `game-design-brief` / `loop` / `balance` / `review` |
| **`game-hit-feel-guide`** | `D3` 扣分、`E1–E8` 打击感分卡低分（顿帧/闪白/震屏/击退/音画同步） | `game-hit-feel-brief` / `game-hit-feel-add` / `game-hit-feel-eval` |
| **`game-ui-guide`** | `D11A·A5` 扣分、HUD 占屏/字号/对比度/安全区/焦点死角 | `game-ui-brief` / `game-ui-layout` / `game-ui-add` / `game-ui-eval` |
| **`game-dev-guide`** | `D2`（底层吞键/延迟）、`D12`（崩溃/报错/低帧/丢档）、工程 Bug | `game-dev-process` |
| **`game-aesthetics-guide`** | `D11A` 的 A1、A2、A3、A6 扣分，画面丑、风格不统一 | `game-aesthetics-eval` / `game-aesthetics-fix` |
| **`game-vfx-guide`** | three.js 3D 特效糊屏、过曝、超预算 | `game-vfx-eval` / `game-vfx-add` |
| **`game-painterly-chibi-3d-guide`** | 只管 3D 绘本 Q 版这一种画风的跑偏 | `painterly-chibi-3d-eval` |
| **`game-playtest-guide`** | 复测采样、匿名复评、真人校准与七档平台放行门禁 | `game-playtest-brief` / `run` / `eval` / `gate` |

- **`D4` 二次分诊**：前摇时长不足或缺少敌方意图规则归设计仓；前摇已存在但特效对比度低或图标过小转 UI/打击感仓。
- **`D1` 二次分诊**：循环启动慢/文字墙归设计仓；首屏卡死报错或按钮溢出转开发/UI 仓。

## 2. `prescribe` → `tasks` → `report` 闭环命令

第二轮换 `out/r2/`，旧目录里的卡不会被覆盖。

```bash
# 1. 消费 game-playtest-guide 产物开具设计处方
python -B scripts/design_eval_cli.py prescribe \
  --playtest-scores merged.json \
  --playtest-metrics metrics.json \
  --playtest-findings findings.json \
  --playtest-video video-score.json \
  --auto-design-score \
  --genre <品类> \
  --out-dir out/r1/prescribe

# 2. 生成 GD01.md..GDnn.md 施工设计卡（含证据三态与最小灰盒实验）
python -B scripts/design_eval_cli.py tasks out/r1/prescribe/design-prescriptions.json --out out/r1/tasks

# 3. 合成设计分、路由检查与八节总报告
python -B scripts/design_eval_cli.py score --from-playtest-scores merged.json --from-playtest-metrics metrics.json --out out/r1/design-score.json
python -B scripts/design_eval_cli.py route --dims D3,D6,D11A.A5 --finding-type P0
python -B scripts/design_eval_cli.py report --design-score out/r1/design-score.json --prescriptions out/r1/prescribe/design-prescriptions.json --out out/r1/design-report.md
```

## 3. 证据三态与最小灰盒实验纪律

- **`confirmed`**：已有试玩局号、视频帧号或仿真复现支撑的缺陷（不可无复验直接关闭）。
- **`assumed`**：基于理论透镜提出的改造机制与起步数值带（必须先走最小灰盒验证实验，绝不直接宣称已变好玩）。
- **`unknown`**：未采样数据（`E0`）或真人主观乐趣反馈（必须排期补测或真人校准）。
- 每张 `GDxx.md` 施工卡须包含：**实验载体（≤1 天灰盒）+ 受试样本 + 量化观测指标 + 事前判定规则（采纳或回滚线）+ 保护现有 `L` 亮点护栏**。
- 改完落地后，务必用 `game-playtest-run` 做新构建同口径复测，检查轮次 Delta 严防「改 A 坏 B」。
