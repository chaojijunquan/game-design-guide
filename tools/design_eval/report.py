"""`report` subcommand: Fixed 8-section Markdown Game Design Review & Prescription Report."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from .schema import ALL_DIMS


def _fmt(val: Any) -> str:
    if val is None:
        return "未测"
    if isinstance(val, float):
        return f"{val:.2f}".rstrip("0").rstrip(".")
    return str(val)


def generate_report(
    *,
    design_score: Optional[Mapping[str, Any]] = None,
    brief_audit: Optional[Mapping[str, Any]] = None,
    loop_audit: Optional[Mapping[str, Any]] = None,
    choice_audit: Optional[Mapping[str, Any]] = None,
    economy_sim: Optional[Mapping[str, Any]] = None,
    pacing_curve: Optional[Mapping[str, Any]] = None,
    prescriptions: Optional[Mapping[str, Any]] = None,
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

    lines: List[str] = [
        f"# 游戏设计评审与改造处方报告：{title}",
        "",
        "## 1. 评审结论与总览",
        "",
        f"- **品类**：`{genre}` | **评分版本**：`{ds.get('scoring_version', 'design-v1.0-fun-first')}` | **总体状态**：**{status}**",
        f"- **加权总分**：{_fmt(total_s)}（已测重归一参考分：{_fmt(partial_s)}；已测权重：{weighted.get('tested_weight', 0)}/100）",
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
        lines.append(
            f"| {fd} | {e.get('name', fd)} | {e.get('weight', '-')}% | {pt_dims} | {e.get('evidence_level', 'E0')} | {_fmt(e.get('raw_score'))} | {_fmt(e.get('effective_score'))} | {remark} |"
        )

    lines.extend(["", "## 3. 设计红线清单（DR-01..DR-06）", ""])
    redlines = ds.get("redlines") or []
    if redlines:
        for rl in redlines:
            flag = "阻断" if rl.get("blocking") else "警告"
            lines.append(
                f"- **{rl.get('code')} {rl.get('title')}**（`{rl.get('severity')}` / {flag}）：{rl.get('detail')}"
            )
    else:
        lines.append("- 本轮未检出 DR-01..DR-06 设计红线。")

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
    else:
        lines.append("- 本轮未传入 `pacing-curve` 子报告。")

    lines.extend(["", "## 7. 优先改造处方与五仓正交分流", ""])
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
    return "\n".join(lines)
