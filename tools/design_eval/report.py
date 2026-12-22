"""`report` subcommand: Fixed 8-section Markdown Game Design Review & Prescription Report."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from .schema import ALL_DIMS, as_float, round_half_up


def _fmt(val: Any) -> str:
    if val is None:
        return "未测"
    if isinstance(val, float):
        return f"{val:.2f}".rstrip("0").rstrip(".")
    return str(val)


def _fmt_delta(delta: Optional[float]) -> str:
    if delta is None:
        return "-"
    sign = "+" if delta > 0 else ""
    return f"{sign}{delta:.2f}"


def _render_evolution_section(
    *,
    design_score: Mapping[str, Any],
    prescriptions: Mapping[str, Any],
    previous_score: Optional[Mapping[str, Any]],
    previous_prescriptions: Optional[Mapping[str, Any]],
) -> List[str]:
    lines: List[str] = ["", "## 9. 跨轮设计演进对比（上轮 -> 本轮）", ""]

    if isinstance(previous_score, Mapping):
        prev_w = previous_score.get("weighted") if isinstance(previous_score.get("weighted"), Mapping) else {}
        cur_w = design_score.get("weighted") if isinstance(design_score.get("weighted"), Mapping) else {}
        p_tot = as_float(prev_w.get("total"))
        c_tot = as_float(cur_w.get("total"))
        p_part = as_float(prev_w.get("partial_renormalized"))
        c_part = as_float(cur_w.get("partial_renormalized"))

        tot_delta = round_half_up(c_tot - p_tot, 2) if (p_tot is not None and c_tot is not None) else None
        part_delta = round_half_up(c_part - p_part, 2) if (p_part is not None and c_part is not None) else None

        lines.append(
            f"- **加权总分演进**：`{_fmt(p_tot)}` -> `{_fmt(c_tot)}`（Delta `{_fmt_delta(tot_delta)}`）"
            + (
                f"；已测重归一参考分：`{_fmt(p_part)}` -> `{_fmt(c_part)}`（Delta `{_fmt_delta(part_delta)}`）"
                if (p_part is not None or c_part is not None)
                else ""
            )
        )
        lines.extend(
            [
                "",
                "### F1–F8 逐维分数演进",
                "",
                "| 维度 | 名称 | 上轮有效分 | 本轮有效分 | Delta | 演进状态 |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )

        prev_dims = previous_score.get("dimensions") if isinstance(previous_score.get("dimensions"), Mapping) else {}
        cur_dims = design_score.get("dimensions") if isinstance(design_score.get("dimensions"), Mapping) else {}
        regressions: List[str] = []

        for fd in ALL_DIMS:
            pe = prev_dims.get(fd) if isinstance(prev_dims.get(fd), Mapping) else {}
            ce = cur_dims.get(fd) if isinstance(cur_dims.get(fd), Mapping) else {}
            name = str(ce.get("name") or pe.get("name") or fd)
            pv = as_float(pe.get("effective_score"))
            cv = as_float(ce.get("effective_score"))
            delta = round_half_up(cv - pv, 2) if (pv is not None and cv is not None) else None
            if delta is None:
                tag = "数据不全"
            elif delta <= -0.5:
                tag = "⚠️ **退步告警**"
                regressions.append(f"`{fd}` {name}（{_fmt(pv)} -> {_fmt(cv)}，Delta `{_fmt_delta(delta)}`）")
            elif delta < 0:
                tag = "轻微回落"
            elif delta >= 0.5:
                tag = "显著提升"
            elif delta > 0:
                tag = "小幅提升"
            else:
                tag = "持平"
            lines.append(f"| {fd} | {name} | {_fmt(pv)} | {_fmt(cv)} | {_fmt_delta(delta)} | {tag} |")

        if regressions:
            lines.extend(
                [
                    "",
                    f"> **【退步告警】** 检测到单维退步 `>= 0.5`：{'；'.join(regressions)}。须立即核查是否触发「改 A 坏 B」，未复盘前不得关闭对应改造卡。",
                ]
            )

        # Redline diff
        prev_rls = {
            str(r.get("code")): str(r.get("title") or r.get("code"))
            for r in (previous_score.get("redlines") or [])
            if isinstance(r, Mapping) and r.get("code")
        }
        cur_rls = {
            str(r.get("code")): str(r.get("title") or r.get("code"))
            for r in (design_score.get("redlines") or [])
            if isinstance(r, Mapping) and r.get("code")
        }
        cleared = sorted(set(prev_rls) - set(cur_rls))
        added = sorted(set(cur_rls) - set(prev_rls))
        persisted = sorted(set(prev_rls) & set(cur_rls))
        lines.extend(
            [
                "",
                "### 红线消解清单（DR-01..DR-07）",
                "",
                "- **已消除**：" + (", ".join(f"`{c}` {prev_rls[c]}" for c in cleared) if cleared else "无"),
                "- **新增**：" + (", ".join(f"`{c}` {cur_rls[c]}" for c in added) if added else "无"),
                "- **存留**：" + (", ".join(f"`{c}` {cur_rls[c]}" for c in persisted) if persisted else "无"),
            ]
        )

    if isinstance(previous_prescriptions, Mapping):
        prev_syns = {
            str(s.get("id")): str(s.get("name") or s.get("id"))
            for s in (previous_prescriptions.get("syndromes") or [])
            if isinstance(s, Mapping) and s.get("id")
        }
        cur_syns = {
            str(s.get("id")): str(s.get("name") or s.get("id"))
            for s in (prescriptions.get("syndromes") or [])
            if isinstance(s, Mapping) and s.get("id")
        }
        cured = sorted(set(prev_syns) - set(cur_syns))
        still_active = sorted(set(prev_syns) & set(cur_syns))
        new_syns = sorted(set(cur_syns) - set(prev_syns))
        lines.extend(
            [
                "",
                "### 症候群闭环清单（SYN-*）",
                "",
                "- **已治愈**：" + (", ".join(f"`{sid}` {prev_syns[sid]}" for sid in cured) if cured else "无"),
                "- **仍活跃**：" + (", ".join(f"`{sid}` {cur_syns[sid]}" for sid in still_active) if still_active else "无"),
                "- **新增**：" + (", ".join(f"`{sid}` {cur_syns[sid]}" for sid in new_syns) if new_syns else "无"),
            ]
        )

    lines.append("")
    return lines


def generate_report(
    *,
    design_score: Optional[Mapping[str, Any]] = None,
    brief_audit: Optional[Mapping[str, Any]] = None,
    loop_audit: Optional[Mapping[str, Any]] = None,
    choice_audit: Optional[Mapping[str, Any]] = None,
    economy_sim: Optional[Mapping[str, Any]] = None,
    pacing_curve: Optional[Mapping[str, Any]] = None,
    balance_curve: Optional[Mapping[str, Any]] = None,
    prescriptions: Optional[Mapping[str, Any]] = None,
    previous_score: Optional[Mapping[str, Any]] = None,
    previous_prescriptions: Optional[Mapping[str, Any]] = None,
) -> str:
    """Render a fixed 8-section Markdown Game Design Review & Prescription Report."""
    ds = design_score or {}
    pr = prescriptions or {}
    title = str(ds.get("title") or (brief_audit or {}).get("title") or "游戏系统设计评审报告")
    genre = str(ds.get("genre") or pr.get("genre") or (brief_audit or {}).get("genre") or "action")
    weighted = ds.get("weighted") if isinstance(ds.get("weighted"), Mapping) else {}
    total_s = weighted.get("total")
    partial_s = weighted.get("partial_renormalized")
    status = str(ds.get("status") or "untested")
    calibrated = bool(ds.get("calibrated", False))

    applicable_w = weighted.get("applicable_weight", 100)
    na_dims = weighted.get("not_applicable_dims") or []
    na_suffix = f"；不适用维：{'、'.join(na_dims)}" if na_dims else ""
    lines: List[str] = [
        f"# 游戏设计评审与改造处方报告：{title}",
        "",
        "## 1. 评审结论与总览",
        "",
        f"- **品类**：`{genre}` | **评分版本**：`{ds.get('scoring_version', 'design-v1.0-fun-first')}` | **总体状态**：**{status}**",
        f"- **加权总分**：{_fmt(total_s)}（已测重归一参考分：{_fmt(partial_s)}；已测权重：{weighted.get('tested_weight', 0)}/{applicable_w}{na_suffix}）",
        f"- **真人校准状态**：{'已校准（解锁 5.0 满分）' if calibrated else '未校准（AI/工具评定硬封顶 4.5）'}",
        f"- **阻断红线数**：{len(ds.get('blocking_redlines') or [])} | **改造处方数**：{len(pr.get('prescriptions') or [])}",
        "",
        "## 2. F1–F8 八维好玩度与系统设计评分表",
        "",
        "| 维度 | 名称 | 权重 | 对应试玩维 | 证据等级 | 原始分 | 有效分 | 备注 / 封顶说明 |",
        "| --- | --- | ---: | --- | --- | ---: | ---: | --- |",
    ]

    dims = ds.get("dimensions") if isinstance(ds.get("dimensions"), Mapping) else {}
    for fd in ALL_DIMS:
        e = dims.get(fd) if isinstance(dims.get(fd), Mapping) else {}
        caps = "；".join(e.get("cap_reasons") or [])
        note = str(e.get("note") or "")
        remark = "；".join(x for x in (note, caps) if x) or "-"
        pt_dims = "/".join(e.get("playtest_dims") or []) or "-"
        is_na = bool(e.get("not_applicable", False))
        raw_disp = "N/A" if is_na else _fmt(e.get("raw_score"))
        eff_disp = "N/A" if is_na else _fmt(e.get("effective_score"))
        lines.append(
            f"| {fd} | {e.get('name', fd)} | {e.get('weight', '-')}% | {pt_dims} | {e.get('evidence_level', 'E0')} | {raw_disp} | {eff_disp} | {remark} |"
        )

    lines.extend(["", "## 3. 设计红线清单（DR-01..DR-07）", ""])
    redlines = ds.get("redlines") or []
    if redlines:
        for rl in redlines:
            flag = "阻断" if rl.get("blocking") else "警告"
            lines.append(
                f"- **{rl.get('code')} {rl.get('title')}**（`{rl.get('severity')}` / {flag}）：{rl.get('detail')}"
            )
    else:
        lines.append("- 本轮未检出 DR-01..DR-07 设计红线。")

    lines.extend(["", "## 4. MDA、核心循环与认知负荷审计", ""])
    if brief_audit:
        lines.append(
            f"- **MDA 简报审计（{brief_audit.get('status')}）**：主靶心 `{', '.join(brief_audit.get('mda_primary') or [])}`，"
            f"副靶心 `{', '.join(brief_audit.get('mda_secondary') or [])}`，同心循环完整=`{brief_audit.get('concentric_loops_complete')}`，"
            f"优雅度=`{_fmt(brief_audit.get('elegance_ratio'))}`。"
        )
    if loop_audit:
        lines.append(
            f"- **循环与认知负荷（{loop_audit.get('status')}）**：原子循环完整=`{loop_audit.get('atomic_loop_complete')}`，"
            f"30s 窗口最大未组块新概念=`{loop_audit.get('max_unchunked_concepts_30s')}`，"
            f"四步教学覆盖=`{_fmt((loop_audit.get('four_step_coverage') or 0) * 100)}%`。"
        )
    if not brief_audit and not loop_audit:
        lines.append("- 本轮未传入 `brief` 或 `loop-audit` 子报告。")

    lines.extend(["", "## 5. 决策质量、构筑协同与内部经济审计", ""])
    if choice_audit:
        ua = choice_audit.get("upgrade_audit") or {}
        lines.append(
            f"- **选择与构筑审计（{choice_audit.get('status')}）**：决策点数 `{len(choice_audit.get('decision_audits') or [])}`，"
            f"Keystone 占比 `{_fmt((ua.get('keystone_ratio') or 0) * 100)}%`，"
            f"协同连通度 `{_fmt((ua.get('synergy_connectivity') or 0) * 100)}%`。"
        )
    if economy_sim:
        lines.append(
            f"- **Machinations 经济模拟（{economy_sim.get('status')}）**：`{economy_sim.get('runs')}` 轮 × `{economy_sim.get('turns')}` 回合（seed=`{economy_sim.get('seed')}`），"
            f"死锁率 `{_fmt((economy_sim.get('deadlock_rate') or 0) * 100)}%`，"
            f"最大通胀比 `{_fmt(economy_sim.get('max_inflation_ratio'))}x`，套利环 `{len(economy_sim.get('arbitrage_loops') or [])}`。"
        )
    if not choice_audit and not economy_sim:
        lines.append("- 本轮未传入 `choice-audit` 或 `economy-sim` 子报告。")

    lines.extend(["", "## 6. 兴趣曲线、心流与四画像胜率梯度", ""])
    if pacing_curve:
        pg = pacing_curve.get("persona_gradient") or {}
        lines.append(
            f"- **节奏审计（{pacing_curve.get('status')}）**：首钩子 `{_fmt(pacing_curve.get('first_feedback_hook_s'))}s`，"
            f"喘息谷占比 `{_fmt((pacing_curve.get('relief_ratio') or 0) * 100)}%`，"
            f"最长连续高压 `{_fmt(pacing_curve.get('max_continuous_high_pressure_s'))}s`，"
            f"空等占比 `{_fmt((pacing_curve.get('dead_wait_ratio') or 0) * 100)}%`，"
            f"四画像单调梯度正常=`{pg.get('monotonic_ok')}`。"
        )
    if balance_curve:
        n1 = balance_curve.get("n1_enemy_tiers") or {}
        n2 = balance_curve.get("n2_breakpoints") or {}
        n4 = balance_curve.get("n4_difficulty_curve") or {}
        n6 = balance_curve.get("n6_hitfeel_coupling") or {}
        eff = n2.get("upgrade_breakpoint_efficiency")
        eff_disp = f"{_fmt(eff * 100)}%" if eff is not None else "未提供"
        lines.append(
            f"- **战斗数值与难度曲线（{balance_curve.get('status')}）**："
            f"适用战斗=`{balance_curve.get('combat_applicable')}`，海绵敌数=`{n1.get('sponge_count', 0)}`，"
            f"小怪 1 击死占比=`{_fmt((n1.get('trivial_oneshot_ratio') or 0) * 100)}%`，"
            f"升级有效 HTK 断点率=`{eff_disp}`，"
            f"最大单波跳变=`+{_fmt((n4.get('max_wave_spike_ratio') or 0) * 100)}%`，"
            f"顿帧负载=`{_fmt(n6.get('hitstop_ms_per_s'))}/{_fmt(n6.get('max_hitstop_ms_per_s'))}ms/s`。"
        )
    if not pacing_curve and not balance_curve:
        lines.append("- 本轮未传入 `pacing-curve` 或 `balance-curve` 子报告。")

    lines.extend(["", "## 7. 优先改造处方与姊妹仓正交分流", ""])
    syndromes = pr.get("syndromes") or []
    if syndromes:
        lines.append("### 联合症候群诊断")
        for syn in syndromes:
            lines.append(
                f"- **{syn.get('id')} [{syn.get('severity')}] {syn.get('name')}**（`{', '.join(syn.get('triggered_dims') or [])}`）：{syn.get('leverage_fix')}"
            )
        lines.append("")
    items = pr.get("prescriptions") or []
    if items:
        for it in items:
            rt = it.get("five_repo_route") or {}
            exp = it.get("minimal_greybox_experiment") or {}
            wave = it.get("iteration_wave") or ""
            wave_tag = f" / `{wave.split(':', 1)[0]}`" if wave else ""
            lines.append(
                f"- **{it.get('id')} [{it.get('priority')}] {it.get('title')}**（归属 `{rt.get('repo')}` / `{rt.get('target_skill')}`{wave_tag}）："
                f"方向={it.get('strategic_direction', '')}；起步带 `{it.get('numeric_starting_band')}`；最小实验通过线：`{exp.get('pass_threshold')}`。"
            )
    else:
        lines.append("- 暂无高优改造处方。")

    lines.extend(
        [
            "",
            "## 8. 诚实边界与下一步闭环",
            "",
            f"- {ds.get('honest_note') or 'AI 与静态/模拟工具最高给到 4.5 分；真正好不好玩须通过真人试玩校准验证。'}",
            "- 所有涉及规则与数值的处方须先完成 30-60 分钟最小灰盒实验，再交回 `game-playtest-guide` 做同口径复测闭环。",
            "",
        ]
    )
    if previous_score is not None or previous_prescriptions is not None:
        lines.extend(
            _render_evolution_section(
                design_score=ds,
                prescriptions=pr,
                previous_score=previous_score,
                previous_prescriptions=previous_prescriptions,
            )
        )
    return "\n".join(lines)
