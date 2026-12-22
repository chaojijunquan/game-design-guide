"""`pacing-curve` subcommand: Interest curve, relief ratio, dead-wait/high-pressure DR-06, 4-persona flow & zero-dep SVG."""

from __future__ import annotations

import html
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .schema import (
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)

HIGH_PRESSURE_PHASES = {"pressure", "peak", "boss"}
PHASES = ("hook", "pressure", "peak", "boss", "relief", "dead_wait")
PERSONAS = ("novice", "mid", "skilled", "learner")
# game-playtest-* 的画像名
PERSONA_ALIASES = {"serious": "skilled", "learning": "learner"}


def analyze_pacing(
    timeline: Mapping[str, Any],
    *,
    config: Optional[Mapping[str, Any]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Analyze opening hook, sawtooth tension/relief balance, dead wait, and 4-persona flow gradient."""
    r = rules or load_rules_json()
    cfg = config or {}
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), Mapping) else {}
    genre = normalize_genre(timeline.get("genre") or cfg.get("genre"))
    genre_spec = (r.get("genres") or {}).get(genre, {})
    dr06 = (r.get("redlines") or {}).get("DR-06", {})

    max_hook_s = float(thresholds.get("max_hook_s", genre_spec.get("hook_max_s", dr06.get("max_hook_s", 15.0))))
    relief_band = genre_spec.get("relief_ratio_band") or [0.15, 0.25]
    relief_min = float(thresholds.get("relief_ratio_min", relief_band[0]))
    relief_max = float(thresholds.get("relief_ratio_max", relief_band[1]))
    max_hp_s = float(
        thresholds.get(
            "max_continuous_high_pressure_s",
            genre_spec.get("max_continuous_high_pressure_s", dr06.get("max_continuous_high_pressure_s", 120.0)),
        )
    )
    max_dead_wait = float(thresholds.get("max_dead_wait_ratio", dr06.get("max_dead_wait_ratio", 0.15)))

    raw_segments = [s for s in (timeline.get("segments") or []) if isinstance(s, Mapping)]
    untimed = [
        f"segments[{i}]"
        for i, s in enumerate(raw_segments)
        if float(as_float(s.get("end_s")) or 0.0) <= float(as_float(s.get("start_s")) or 0.0)
    ]
    unknown_phases = sorted({str(s.get("phase") or "pressure").strip().lower() for s in raw_segments} - set(PHASES))
    segments = sorted(raw_segments, key=lambda s: float(as_float(s.get("start_s")) or 0.0))

    total_s = as_float(timeline.get("total_duration_s"))
    if total_s is None or total_s <= 0.0:
        total_s = max((float(as_float(s.get("end_s")) or 0.0) for s in segments), default=0.0)

    relief_s = 0.0
    dead_wait_s = 0.0
    peak_count = 0
    relief_count = 0
    cur_hp = 0.0
    max_cont_hp = 0.0

    for seg in segments:
        st = float(as_float(seg.get("start_s")) or 0.0)
        en = float(as_float(seg.get("end_s")) or st)
        dur = max(0.0, en - st)
        phase = str(seg.get("phase") or "pressure").strip().lower()
        intensity = float(as_float(seg.get("intensity")) or 0.0)

        if phase == "relief":
            relief_s += dur
            relief_count += 1
            cur_hp = 0.0
        elif phase == "dead_wait":
            dead_wait_s += dur
            cur_hp = 0.0
        elif phase == "hook":
            cur_hp = 0.0
        else:
            if phase in ("peak", "boss"):
                peak_count += 1
            if phase in HIGH_PRESSURE_PHASES or intensity >= 65.0:
                cur_hp += dur
                if cur_hp > max_cont_hp:
                    max_cont_hp = cur_hp
            else:
                cur_hp = 0.0

    relief_ratio = round_half_up(relief_s / total_s, 4) if total_s > 0.0 else 0.0
    dead_wait_ratio = round_half_up(dead_wait_s / total_s, 4) if total_s > 0.0 else 0.0
    hook_s = as_float(timeline.get("first_feedback_hook_s"))

    redlines: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if hook_s is not None and hook_s > max_hook_s:
        redlines.append(
            make_redline(
                "DR-06",
                f"开场首个正反馈钩子耗时 {hook_s}s，超过 {genre} 上限 <= {max_hook_s}s，前 30 秒流失风险高。",
                r,
            )
        )
    if max_cont_hp > max_hp_s:
        redlines.append(
            make_redline(
                "DR-06",
                f"连续高压段达 {max_cont_hp:.1f}s，超过上限 {max_hp_s:.0f}s 且缺少喘息谷，易导致玩家疲惫麻木。",
                r,
            )
        )
    if dead_wait_ratio >= max_dead_wait:
        redlines.append(
            make_redline(
                "DR-06",
                f"垃圾等待（dead_wait）占比 {dead_wait_ratio * 100:.1f}% >= {max_dead_wait * 100:.0f}%，必须压缩空等或注入微交互。",
                r,
            )
        )
    if total_s >= 90.0:
        if relief_ratio < relief_min:
            redlines.append(
                make_redline(
                    "DR-06",
                    f"喘息谷占比仅 {relief_ratio * 100:.1f}%，低于建议区间 {relief_min * 100:.0f}%-{relief_max * 100:.0f}%。",
                    r,
                )
            )
        elif relief_ratio > relief_max:
            warnings.append(
                f"喘息谷占比 {relief_ratio * 100:.1f}% 高于建议区间上限 {relief_max * 100:.0f}%，可能导致节奏松散。"
            )
    elif 45.0 <= total_s < 90.0 and peak_count > 0:
        if relief_count == 0 or relief_ratio < 0.08:
            warnings.append(
                f"短期快节奏对局（{total_s:.1f}s）含 {peak_count} 个高压峰，但喘息谷占比仅 {relief_ratio * 100:.1f}%（< 8% 或无喘息谷），建议安排波间 3-6s 轻量喘息窗。"
            )
    if peak_count > 0 and relief_count == 0 and total_s >= 90.0:
        warnings.append("整局未安排喘息谷，缺少锯齿兴趣曲线交替。")

    if untimed:
        warnings.append(f"{'、'.join(untimed)} 没有有效的 start_s / end_s，时长按 0 算。")
    if unknown_phases:
        warnings.append(f"不认识的阶段名 {', '.join(unknown_phases)}，只按 intensity >= 65 判高压；可用 {' / '.join(PHASES)}。")

    # 4-persona flow gradient check
    personas_in = dict(timeline["personas"]) if isinstance(timeline.get("personas"), Mapping) else {}
    for other, ours in PERSONA_ALIASES.items():
        if other in personas_in:
            personas_in.setdefault(ours, personas_in.pop(other))
    unknown_personas = sorted(set(personas_in) - set(PERSONAS))
    if unknown_personas:
        warnings.append(f"不认识的画像名 {', '.join(unknown_personas)}，没有参与胜率检查；可用 {' / '.join(PERSONAS)}。")
    bands = cfg.get("persona_win_rate_bands") or genre_spec.get("persona_win_rate_bands") or {}
    persona_rates: Dict[str, Optional[float]] = {}
    band_deviations: List[Dict[str, Any]] = []
    for pname in PERSONAS:
        node = personas_in.get(pname)
        wr = as_float(node.get("win_rate") if isinstance(node, Mapping) else node)
        persona_rates[pname] = wr
        if wr is not None and pname in bands and isinstance(bands[pname], list) and len(bands[pname]) == 2:
            lo, hi = float(bands[pname][0]), float(bands[pname][1])
            if wr < lo or wr > hi:
                band_deviations.append({"persona": pname, "win_rate": wr, "target_band": [lo, hi]})
                warnings.append(
                    f"画像 {pname} 胜率 {wr * 100:.1f}% 偏离 {genre} 心流目标带 [{lo * 100:.0f}%, {hi * 100:.0f}%]。"
                )

    monotonic_ok = True
    nov, mid, skl = persona_rates.get("novice"), persona_rates.get("mid"), persona_rates.get("skilled")
    upper_ref = skl

    if nov is not None and skl is not None and nov > skl + 1e-9:
        monotonic_ok = False
        warnings.append(f"胜率梯度倒挂：novice ({nov:.2f}) > skilled ({skl:.2f})，技巧表达失效。")
    if mid is not None and skl is not None and mid > skl + 1e-9:
        monotonic_ok = False
        warnings.append(f"胜率梯度倒挂：mid ({mid:.2f}) > skilled ({skl:.2f})，高手回报不足。")
    if nov is not None and mid is not None and nov > mid + 0.05:
        monotonic_ok = False
        warnings.append(f"胜率梯度异常：novice ({nov:.2f}) 显著高于 mid ({mid:.2f})。")

    upper_ceiling_saturated = bool(
        mid is not None and upper_ref is not None and mid >= 0.95 and upper_ref >= 0.95
    )
    if upper_ceiling_saturated:
        warnings.append(
            f"上端难度封顶饱和：mid ({mid * 100:.1f}%) 与 skilled ({upper_ref * 100:.1f}%) 胜率均 >= 95%，"
            "中高端区分度消失，建议在终局波增设精英机制或高风险倍率拉开 mid 40-75% 与 skilled 75-95% 梯度。"
        )

    blocking = [x for x in redlines if x.get("blocking")]
    status = "fail" if blocking else ("warning" if (redlines or warnings) else "pass")
    if len(untimed) == len(segments):
        status = "untested"
        warnings.append("没有带时长的 segments，喘息、高压与空等都没检查。")

    return {
        "subcommand": "pacing-curve",
        "title": str(timeline.get("title") or "Untitled Pacing Analysis"),
        "genre": genre,
        "status": status,
        "first_feedback_hook_s": hook_s,
        "max_hook_s": max_hook_s,
        "total_duration_s": round_half_up(total_s, 2),
        "relief_ratio": relief_ratio,
        "relief_target_band": [relief_min, relief_max],
        "dead_wait_ratio": dead_wait_ratio,
        "max_continuous_high_pressure_s": round_half_up(max_cont_hp, 2) or 0.0,
        "max_allowed_high_pressure_s": max_hp_s,
        "peak_count": peak_count,
        "relief_count": relief_count,
        "persona_gradient": {
            "win_rates": persona_rates,
            "monotonic_ok": monotonic_ok,
            "upper_ceiling_saturated": upper_ceiling_saturated,
            "band_deviations": band_deviations,
        },
        "redlines": redlines,
        "blocking_redlines": blocking,
        "warnings": warnings,
    }


def render_pacing_svg(timeline: Mapping[str, Any], analysis: Mapping[str, Any]) -> str:
    """Render a standalone zero-dependency SVG interest curve chart."""
    w, h = 760, 320
    pad_l, pad_r, pad_t, pad_b = 58, 28, 44, 52
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    raw_segments = [s for s in (timeline.get("segments") or []) if isinstance(s, Mapping)]
    segments = sorted(raw_segments, key=lambda s: float(as_float(s.get("start_s")) or 0.0))
    total_s = max(1.0, float(as_float(analysis.get("total_duration_s")) or 300.0))

    def sx(t: float) -> float:
        return pad_l + (max(0.0, min(total_s, t)) / total_s) * plot_w

    def sy(intensity: float) -> float:
        v = max(0.0, min(100.0, intensity))
        return pad_t + plot_h - (v / 100.0) * plot_h

    rects: List[str] = []
    points: List[Tuple[float, float]] = []
    for seg in segments:
        st = float(as_float(seg.get("start_s")) or 0.0)
        en = float(as_float(seg.get("end_s")) or st)
        phase = str(seg.get("phase") or "pressure").lower()
        intensity = float(as_float(seg.get("intensity")) or 0.0)
        x1, x2 = sx(st), sx(en)
        if phase == "relief":
            rects.append(
                f'<rect x="{x1:.1f}" y="{pad_t}" width="{max(1.0, x2 - x1):.1f}" height="{plot_h}" fill="#22c55e" fill-opacity="0.16" />'
            )
        elif phase == "dead_wait":
            rects.append(
                f'<rect x="{x1:.1f}" y="{pad_t}" width="{max(1.0, x2 - x1):.1f}" height="{plot_h}" fill="#ef4444" fill-opacity="0.22" />'
            )
        elif phase == "boss":
            rects.append(
                f'<rect x="{x1:.1f}" y="{pad_t}" width="{max(1.0, x2 - x1):.1f}" height="{plot_h}" fill="#f59e0b" fill-opacity="0.16" />'
            )
        mid_t = (st + en) / 2.0
        points.append((sx(st), sy(intensity)))
        points.append((sx(mid_t), sy(intensity)))
        points.append((sx(en), sy(intensity)))

    poly_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    title = html.escape(str(analysis.get("title") or "Pacing & Interest Curve"))
    hook_s = as_float(analysis.get("first_feedback_hook_s"))
    hook_line = ""
    if hook_s is not None:
        hx = sx(hook_s)
        hook_line = (
            f'<line x1="{hx:.1f}" y1="{pad_t}" x2="{hx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="4,3" />'
            f'<text x="{hx + 4:.1f}" y="{pad_t + 14}" fill="#38bdf8" font-size="11">Hook {hook_s:g}s</text>'
        )

    subtitle = html.escape(
        f"Genre: {analysis.get('genre')} | Relief: {(analysis.get('relief_ratio') or 0)*100:.1f}% | "
        f"Max HP: {analysis.get('max_continuous_high_pressure_s')}s | DeadWait: {(analysis.get('dead_wait_ratio') or 0)*100:.1f}%"
    )

    grid_lines: List[str] = []
    for pct in (0, 25, 50, 75, 100):
        gy = sy(float(pct))
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{pad_l + plot_w}" y2="{gy:.1f}" stroke="#334155" stroke-width="1" />'
        )
        grid_lines.append(
            f'<text x="{pad_l - 8}" y="{gy + 4:.1f}" text-anchor="end" fill="#94a3b8" font-size="11">{pct}</text>'
        )

    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
            '  <rect width="100%" height="100%" fill="#0f172a" />',
            f'  <text x="{pad_l}" y="22" fill="#f8fafc" font-size="15" font-weight="bold">{title}</text>',
            f'  <text x="{pad_l}" y="38" fill="#94a3b8" font-size="11">{subtitle}</text>',
            "  " + "\n  ".join(grid_lines),
            "  " + "\n  ".join(rects),
            f'  <polyline fill="none" stroke="#60a5fa" stroke-width="2.5" points="{poly_str}" />',
            f"  {hook_line}" if hook_line else "",
            f'  <text x="{pad_l}" y="{h - 14}" fill="#94a3b8" font-size="11">0s</text>',
            f'  <text x="{pad_l + plot_w}" y="{h - 14}" text-anchor="end" fill="#94a3b8" font-size="11">{total_s:.0f}s</text>',
            "</svg>",
        ]
    ) + "\n"
