# Machinations 内部经济建模与正负反馈模拟参考

## 1. 六大建模基元与状态反馈边

游戏内一切可定量消耗与转化的资源（金币、能量、HP、弹药、行动点、原料、手牌）都可用 Machinations 有向图建模：

| 节点 / 边 | 模板字段 | 职责与建模要点 |
| --- | --- | --- |
| **Pool（资源池）** | `pools[]` | 记录 `initial / min / max` 与 `critical_for_action`（耗尽即无法行动的关键池） |
| **Source（水龙头）** | `sources[]` | 按 `rate ± variance` 与 `active_every` 注入资源 |
| **Drain（水槽）** | `drains[]` | 永久移出资源防通胀；`required: true` 表示刚性维护或必付行动成本 |
| **Converter（转换器）** | `converters[]` | 消耗 `from` 产出 `to`（受 `cost / output / rate_limit` 约束） |
| **Feedback Edge（状态反馈边）** | `feedback_edges[]` | 按 `source_pool` 相对 `threshold` 的偏离度，用 `polarity`（`positive`/`negative`）与 `gain` 动态调制目标节点流速 |

## 2. 黄金耦合：局部正反馈 + 宏观负反馈阻尼

- **短期正反馈**：让玩家感受“投资立刻见效、滚雪球破局”的爽感，并推动单局收敛结束。
- **宏观负反馈阻尼**：通过递增水槽（如刷新费用递增、高阶维护税）抑制通胀，并在关键池低于下限阈值时提供适度低谷补给（Catch-up）防止破产死锁；严禁“玩家越强暗中越削弱”的橡皮筋挫败感。
- **刚性维护护栏**：前期刚性消耗应控制在保底产出的 `≤ 60%–70%`。

## 3. `economy-sim` 确定性蒙特卡洛与 `DR-03`（P0 阻断）

运行示例：
```bash
python -B scripts/design_eval_cli.py economy-sim economy-graph.json --require-pass --turns 30 --runs 200 --seed 42 --out out/economy.json
```

| 检核项 | 默认阈值 | 触发 `DR-03`（P0 阻断）说明 |
| --- | --- | --- |
| 死锁率 `deadlock_rate` | `≤ 15%`（设计标杆 `≤ 2%`） | 关键行动池反复触底耗尽且无法支付 `required` 消耗 |
| 通胀倍比 `max_inflation_ratio` | `≤ 5.0×`（卡牌 `≤ 4.5×`、经营 `≤ 4.0×`、解谜 `≤ 3.5×`） | 水龙头净产出长期大于水槽，后期货币彻底失值；初值为 0 的池算不出比值，会告警，要检查就给非零初值 |
| 通缩底线 `min_deflation_ratio` | `≥ 0.15` | 关键行动池（`critical_for_action`）期末 P50 不足初值 15% 时阻断，其他池只告警 |
| 无约束套利环 `arbitrage_loops` | `0` 条 | 转换器闭环 $A \to B \to \dots \to A$ 净增益 `> 1.0`，玩家可无限刷资源 |

`to`、`from`、`source_pool`、`target_node` 写错名字时命令直接报错退出 `1`，不出结果。

## 4. 随机掉落保底规范

- 对高频核心产出优先采用 **7-Bag 无放回洗牌袋**或 **渐进伪随机（PRD）**；
- 对关键构筑 Keystone 设立 **硬保底计数器（Hard Pity ≤ 2.0×–2.5× 期望周期）**，杜绝 1%–5% 玩家整局连黑崩心态。
