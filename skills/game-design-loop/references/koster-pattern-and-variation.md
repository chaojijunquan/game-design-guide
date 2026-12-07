# Koster 模式学习、组块走廊与防过早看穿参考

## 1. 乐趣的认知三区模型

乐趣来源于大脑在安全空间内不断识别并压缩新模式（Pattern Chunking）：

- **噪声焦虑区（Noise）**：信息密度过高或前摇不可读 → 挫败流失（对应 `DR-04`）。
- **模式学习心流区（Learning Corridor）**：在已内化组块上叠加 1 个可预测的新变量 → 持续“Aha!”顿悟与掌控感。
- **过早看穿区（Grokking / Mastery Saturation）**：最优解被完全压缩，后续只剩重复点击或敌方血量倍增 → 枯燥弃坑（对应 `DR-05`）。

## 2. `loop-audit` 五拍完整性检查

`templates/loop-spec.example.json` 中的 `atomic_loop` 必须填齐五拍，缺一拍即触发结构不完整告警：

1. `observe`（观察）：敌方前摇、意图图标、地形与资源槽清晰可见；
2. `decide`（决策）：当下存在明确的风险/资源权衡，而非唯一无脑解；
3. `act`（行动）：输入即时响应，操作承诺清晰；
4. `feedback`（反馈）：视觉/听觉/数值状态改变同步抵达；
5. `pattern_update`（模式更新）：玩家从本拍结果修正心智模型，为下一拍更优决策蓄能。

## 3. 防过早看穿（`DR-05`）的五条低成本变奏杠杆

在不堆积海量新美术资产的前提下，按每 `60–90s`（或每 `3–4` 关）引入 1 次模式变奏：

1. **正交机制组合**：旧怪 A（追击压迫）+ 旧怪 B（区域封路）迫使走位彻底重构；
2. **规则约束扭转（Twist）**：阶段性环境词缀或反转条件，让既有固定解法失效；
3. **生态位分工**：同屏区分压迫者（Flusher）、封位者（Zoner）、保护者（Protector）、惩罚贪刀者（Punisher）；
4. **节拍变速扰动**：在保持公平前摇的前提下引入快-慢变奏攻击打破纯肌肉惯性；
5. **工具反制升级**：让玩家获得新质变能力后能以全新方式反利用旧敌人或地形。

## 4. `loop-audit` 机检红线速查

- `first_feedback_hook_s`：`action/puzzle ≤ 15s`，`card-rpg/management ≤ 30s`。
- `max_unchunked_concepts_30s`：`≤ 3`（超过即触发 `DR-04`）；单步 `tutorial_words ≤ 45`。
- `four_step_onboarding`：`safe_intro / twist / mastery_test / synthesis` 四步覆盖率力争 `100%`。
- `elegance_ratio`：`action/management ≥ 1.5`，`card-rpg ≥ 1.8`，`puzzle ≥ 2.0`。
