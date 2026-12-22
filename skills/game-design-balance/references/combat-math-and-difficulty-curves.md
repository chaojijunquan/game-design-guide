# 多维度战斗数值与难度曲线设计指南（N1–N6 模型与 `DR-07`）

> 本参考面向 `game-design-balance` 技能，提供写战斗数值表与刷怪波次前必须校准的六维数学模型（N1–N6）、红线阈值（`DR-07`）以及与 `game-hit-feel-add` 四档打击感预算的联动契约。

## 1. 六维数值设计模型（N1–N6）

### N1 · 分层敌群击杀颗粒度（HTK / TTK 与双层 EHP）

不要只看连续 DPS，玩家实际体感由**离散击杀刀数（Hits-to-Kill, HTK）**决定：

- **比率护甲**：`eff_dmg = raw_dmg * K / (K + armor)`（推荐 `K = 100`，防高甲归零失控）；模板写 `"armor_model": {"type": "ratio", "k": 100}`
- **减法护甲**：`eff_dmg = max(min_dmg, atk - def)`（适合低数值卡牌/像素动作，需防刮痧 1 血死局）；模板写 `"armor_model": {"type": "flat", "min_dmg": 1}`
- **护盾 + 本体双层 EHP**：`EHP = shield * (dmg / eff_shield_dmg) + hp * (dmg / eff_body_dmg)`
- **离散刀数与预期 TTK**：
  - `HTK_body = ceil(EHP / dmg)`
  - `expected_TTK = first_hit_s + (HTK - 1) * cycle_time / hit_prob`

`tier` 写 `fodder` / `elite` / `boss`（`minion`、`miniboss`、`final_boss` 等别名自动归一），认不出的写法直接报错。

这张表是设计期目标带。真人试玩另有一把尺：`game-playtest-eval` 看实测，小怪超过 10 刀或海绵占比 ≥25% 就记病灶。两边不一致时以实测为准，回来改数值。

| 敌群层级 | 健康 HTK 目标带 | 体感甜点 | 风险与 `DR-07` 触发线 |
| --- | --- | --- | --- |
| **小怪（Fodder）** | `2–6` 下 | `3–4` 下 | `> 6` 告警刮痧；`> 15` **阻断级海绵**；非割草 `HTK = 1` 占比 `> 80%` 触发一碰即碎 `DR-07` |
| **精英（Elite）** | `8–18` 下 | `10–14` 下 | `< 8` 缺存在感；`> 36` 沦为刮痧靶 |
| **Boss** | `35–120` 下（分阶段） | 多阶段 + 破防窗口 | `phases >= 2` 时必须配置有效破防窗口（`duration_s > 0`, `dmg_mult > 1.0`） |

### N2 · 弱点倍率与升级断点有效率

- **弱点必跨断点**：小怪躯干 `3–4` 下时，弱点必须压缩至 `1–2` 下（`HTK_weak < HTK_body` 且 `HTK_weak <= 2`）。若 `1.1x` 弱点倍率导致 `HTK_weak == HTK_body`，即判定为**假弱点**并触发 `DR-07`。
- **升级有效断点率（防 `+10%` 陷阱）**：计算玩家升级序列中每一步是否让主要目标的 `HTK_body` 至少减少 `1` 刀。有效断点率 `< 50%` 触发 `DR-07`——请按离散 HTK 断点反推增幅（如 4 刀 → 3 刀至少需 `+34%`，而非连续三次 `+10%`）。

### N3 · 玩家容错 TTD / Mistakes-to-Die

- **小怪容错**：`5–9` 下失误空间，允许走位调整与回血反打。
- **精英重击容错**：`2–4` 下，且必须配备 `telegraph_s >= 0.5s` 的可读前摇。
- **阻断级红线**：无预警 `1` 击必杀（`mistakes_to_die <= 1` 且前摇不足）或 `< 1.0s` 瞬融直接触发**阻断级 `DR-07`**。

### N4 · 兰彻斯特并发威胁与锯齿难度曲线

并发敌群不是线性叠加，需按兰彻斯特幂律估算真实压迫力：

- `challenge_power = sum(power_unit * count ^ lanchester_alpha)`
  - 近战围攻：`alpha ≈ 1.15`（受接触面积限制）
  - 远程集火：`alpha ≈ 1.35`（全员可同时输出，人数翻倍压迫剧增）
- `pressure_index = challenge_power / player_power`
- **锯齿结构要求**：
  - 精英压迫峰之后必须安排**赋能回落验货波**（`empowerment_drop >= 12%`），让玩家用新升级/构筑享受爽感回报。
  - 单波压力跳变 `> +45%` 触发 `DR-07` 陡墙告警，`> +70%` 触发**阻断级 `DR-07`**。
  - 连续 `>= 4` 波单调硬拉无回落触发 `DR-07`。

### N5 · 快慢节奏对比度

- 小怪快杀 `expected_TTK <= 2.0s`，精英慢拆 `5–10s`（精英/小怪 TTK 对比度建议 `>= 2.5x`），波间喘息窗 `3–6s`。

### N6 · 数值 × 打击感四档耦合（`FeedbackDirector`）

- **顿帧总预算**：`attacks_per_s * hitstop_ms <= 300ms/s`。高攻速流派超过 `300ms/s` 会触发 `DR-07`（卡顿眩晕），必须压缩轻击顿帧并将重量感集中到破盾/弱点/终结。
- **四档映射（联动 `game-hit-feel-add`）**：

| 档位 | 数值触发条件 | 建议顿帧 | 闪白 | Trauma | 交接技能 |
| --- | --- | ---: | :---: | ---: | --- |
| **小（Light）** | 常规躯干命中 / 小怪削血 | `25–45ms` | `1-2f` | `0.14` | `game-hit-feel-add` |
| **中（Medium）** | 破盾 / 暴击 / 连击收尾 | `50–75ms` | `2f` | `0.30` | `game-hit-feel-add` |
| **重（Heavy）** | 弱点命中 / 精英破防 / 降刀断点 | `80–110ms` | `2-3f` | `0.55` | `game-hit-feel-add` |
| **终结（Finisher）** | 精英击杀 / Boss 转阶段 / 致死终结 | `110–140ms`（超过 120ms 要在试玩评测的 `--manual` 里声明顿帧预算） | `3f` | `0.80` | `game-hit-feel-add` |

## 2. 10 大品类适配与 `narrative` 豁免

- `narrative`（视觉小说/剧情冒险）在规则单源中默认 `combat_applicable: false`，自动豁免战斗 TTK/HTK/TTD 子项（返回 `status: "not_applicable"`）。
- 其余 9 大品类各有专属目标带，已内置在 CLI 里，按 `genre` 自动取（如 `platformer` 小怪 1–4 下、`card-rpg` 取消实时前摇秒数要求、`shooter` 远程兰彻斯特指数上调至 `1.40`）。

## 3. CLI 校验与闭环命令

```bash
python -B scripts/design_eval_cli.py balance-curve balance-curve.json --require-pass --svg out/balance.svg --out out/balance.json
# 总评在 game-design-review 做：证据表模板 design-evidence.example.json 在那个技能里
python -B scripts/design_eval_cli.py score design-evidence.json --balance out/balance.json --out out/score.json
```
