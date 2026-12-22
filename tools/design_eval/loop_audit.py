"""`loop-audit` subcommand: Koster atomic loop, Hodent 30s cognitive load (DR-04), 4-step onboarding & elegance."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from .schema import (
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)

ATOMIC_STAGES = ("observe", "decide", "act", "feedback", "pattern_update")
FOUR_STEPS = ("safe_intro", "twist", "mastery_test", "synthesis")


def audit_loop(
    spec: Mapping[str, Any],
    *,
    config: Optional[Mapping[str, Any]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Audit core loop completeness, cognitive load per 30s window, 4-step onboarding, and elegance."""
    r = rules or load_rules_json()
    cfg = config or {}
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), Mapping) else {}
    genre = normalize_genre(spec.get("genre") or cfg.get("genre"))
    genre_spec = (r.get("genres") or {}).get(genre, {})

    dr04_spec = (r.get("redlines") or {}).get("DR-04", {})
    max_concepts_30s = int(
        thresholds.get("max_unchunked_concepts_30s", dr04_spec.get("max_unchunked_concepts_30s", 3))
    )
    max_words_step = int(
        thresholds.get("max_tutorial_words_per_step", dr04_spec.get("max_tutorial_words_per_step", 45))
    )
    max_words_interactive = int(
        thresholds.get("max_interactive_words_per_step", dr04_spec.get("max_interactive_words_per_step", max_words_step * 2))
    )
    min_elegance = float(
        thresholds.get("min_elegance_ratio", genre_spec.get("elegance_ratio_min", 1.5))
    )
    max_hook_s = float(thresholds.get("max_hook_s", genre_spec.get("hook_max_s", 15.0)))

    redlines: List[Dict[str, Any]] = []
    warnings: List[str] = []

    # 1. Koster atomic loop 5-stage completeness
    atomic = spec.get("atomic_loop") if isinstance(spec.get("atomic_loop"), Mapping) else {}
    missing_stages: List[str] = []
    for st in ATOMIC_STAGES:
        val = atomic.get(st)
        if isinstance(val, bool):
            if not val:
                missing_stages.append(st)
        elif not str(val or "").strip():
            missing_stages.append(st)
    atomic_complete = len(missing_stages) == 0
    if not atomic_complete:
        warnings.append(f"Koster 原子循环缺失环节：{', '.join(missing_stages)}。")

    # 2. Hodent 30-second cognitive load windows & text-wall check (DR-04)
    windows = spec.get("onboarding_windows") or []
    window_audits: List[Dict[str, Any]] = []
    max_unchunked = 0
    text_wall_count = 0

    for idx, win in enumerate(windows, start=1):
        if not isinstance(win, Mapping):
            continue
        start_s = as_float(win.get("start_s")) or 0.0
        end_s = as_float(win.get("end_s")) or (start_s + 30.0)
        duration_s = max(1.0, end_s - start_s)
        new_concepts = [str(c).strip() for c in (win.get("new_concepts") or []) if str(c).strip()]
        chunked_from = {str(c).strip() for c in (win.get("chunked_from") or []) if str(c).strip()}
        unchunked = [c for c in new_concepts if c not in chunked_from]
        # Scale proportionally if a window is wider than 30s; if <= 30s use raw count
        unchunked_count = len(unchunked)
        effective_30s_load = (
            unchunked_count
            if duration_s <= 30.0
            else round_half_up(unchunked_count * (30.0 / duration_s), 2) or 0.0
        )
        if unchunked_count > max_unchunked:
            max_unchunked = unchunked_count

        words = int(as_float(win.get("tutorial_words")) or 0)
        interactive = bool(win.get("interactive", True))

        overload = (duration_s <= 30.0 and unchunked_count > max_concepts_30s) or (
            duration_s > 30.0 and effective_30s_load > max_concepts_30s
        )
        text_wall = (not interactive and words > max_words_step) or (words > max_words_interactive)

        if overload:
            redlines.append(
                make_redline(
                    "DR-04",
                    f"窗口 #{idx}（{start_s:.0f}s-{end_s:.0f}s）未组块新概念 {unchunked_count} 个（{', '.join(unchunked)}），超过 Hodent 30s 上限 <= {max_concepts_30s}。",
                    r,
                )
            )
        if text_wall:
            text_wall_count += 1
            redlines.append(
                make_redline(
                    "DR-04",
                    f"窗口 #{idx}（{start_s:.0f}s-{end_s:.0f}s）出现文字墙（interactive={interactive}, words={words} > {max_words_interactive if interactive else max_words_step}），应改为做中学交互引导。",
                    r,
                )
            )

        window_audits.append(
            {
                "window_index": idx,
                "start_s": start_s,
                "end_s": end_s,
                "unchunked_count": unchunked_count,
                "effective_30s_load": effective_30s_load,
                "tutorial_words": words,
                "interactive": interactive,
                "overload": overload,
                "text_wall": text_wall,
            }
        )

    # 3. Nintendo 4-step onboarding coverage
    four_step = spec.get("four_step_onboarding") if isinstance(spec.get("four_step_onboarding"), Mapping) else {}
    covered_steps: List[str] = []
    missing_steps: List[str] = []
    for step_k in FOUR_STEPS:
        val = four_step.get(step_k)
        ok = bool(val) if isinstance(val, bool) else bool(str(val or "").strip())
        if ok:
            covered_steps.append(step_k)
        else:
            missing_steps.append(step_k)
    four_step_coverage = round_half_up(len(covered_steps) / len(FOUR_STEPS), 2) or 0.0
    if missing_steps:
        warnings.append(f"任天堂四步做中学教学缺失：{', '.join(missing_steps)}。")

    # 4. First feedback hook check
    hook_s = as_float(spec.get("first_feedback_hook_s"))
    if hook_s is not None and hook_s > max_hook_s:
        warnings.append(f"首个有反馈成果耗时 {hook_s}s，超过 {genre} 目标 <= {max_hook_s}s。")

    # 5. Elegance ratio (DR-05 if severely below threshold)
    elegance = spec.get("elegance") if isinstance(spec.get("elegance"), Mapping) else {}
    core_rules = as_float(elegance.get("core_rules_count"))
    emergent = as_float(elegance.get("emergent_interactions_count"))
    elegance_ratio: Optional[float] = None
    if core_rules is not None and core_rules > 0 and emergent is not None:
        elegance_ratio = round_half_up(emergent / core_rules, 2)
        if elegance_ratio is not None and elegance_ratio < min_elegance:
            redlines.append(
                make_redline(
                    "DR-05",
                    f"规则优雅度 {elegance_ratio}（{emergent:g}/{core_rules:g}）低于下限 {min_elegance}，存在规则繁琐但模式浅薄风险。",
                    r,
                )
            )

    blocking = [x for x in redlines if x.get("blocking")]
    if not window_audits:
        warnings.append("没有 onboarding_windows，30 秒概念数与文字墙没有检查（DR-04 未测）。")
    status = "fail" if blocking else ("warning" if (redlines or warnings) else "pass")
    if not atomic and not window_audits and not four_step and not elegance:
        status = "untested"

    return {
        "subcommand": "loop-audit",
        "title": str(spec.get("title") or "Untitled Loop Audit"),
        "genre": genre,
        "status": status,
        "atomic_loop_complete": atomic_complete,
        "missing_atomic_stages": missing_stages,
        "max_unchunked_concepts_30s": max_unchunked,
        "max_allowed_unchunked_30s": max_concepts_30s,
        "text_wall_windows": text_wall_count,
        "window_audits": window_audits,
        "four_step_coverage": four_step_coverage,
        "missing_onboarding_steps": missing_steps,
        "first_feedback_hook_s": hook_s,
        "elegance_ratio": elegance_ratio,
        "redlines": redlines,
        "blocking_redlines": blocking,
        "warnings": warnings,
    }
