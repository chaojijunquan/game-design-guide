"""`score` subcommand: F1-F8 weighted design scoring, E0-E3 evidence caps, AI 4.5 cap, DR-01..DR-07 aggregation & honest untested renormalization."""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .schema import (
    AI_CAP,
    ALL_DIMS,
    CORE_DESIGN_DIMS,
    DESIGN_WEIGHTS,
    EVIDENCE_CAPS,
    SCORING_VERSION,
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)

_CLOSED_STATUSES = {"closed", "resolved", "fixed", "closed_verified", "wontfix", "rejected", "duplicate"}
_NA_TOKENS = {"N/A", "NA", "NOT_APPLICABLE"}


def _is_na_token(val: Any) -> bool:
    return str(val or "").strip().upper() in _NA_TOKENS


def _is_entry_na(entry: Mapping[str, Any]) -> bool:
    if bool(entry.get("not_applicable", False)):
        return True
    if str(entry.get("status") or "").strip().lower() == "not_applicable":
        return True
    return _is_na_token(entry.get("evidence")) or _is_na_token(entry.get("evidence_level"))


def _norm_entropy(counts: Iterable[float]) -> Optional[float]:
    vals = [float(x) for x in counts if float(x) > 0.0]
    if len(vals) < 2:
        return None
    total = sum(vals)
    if total <= 0.0:
        return None
    h = -sum((v / total) * math.log2(v / total) for v in vals)
    return round_half_up(h / math.log2(len(vals)), 4)


def _pick_evidence_level(levels: Iterable[str], *, has_metrics: bool = False) -> str:
    clean = [str(lv or "").strip().upper() for lv in levels if str(lv or "").strip()]
    valid = [lv for lv in clean if lv in ("E1", "E2", "E3")]
    if not valid:
        return "E2" if has_metrics else "E0"
    if all(lv == "E3" for lv in valid):
        return "E3"
    if any(lv in ("E2", "E3") for lv in valid):
        return "E2"
    return "E1"


def _extract_persona_wr(personas: Mapping[str, Any], *names: str) -> Optional[float]:
    for name in names:
        node = personas.get(name)
        if node is None:
            continue
        wr = as_float(node.get("win_rate") if isinstance(node, Mapping) else node)
        if wr is not None:
            return wr
    return None


def synthesize_evidence_from_playtest(
    playtest_scores: Optional[Mapping[str, Any]],
    playtest_metrics: Optional[Mapping[str, Any]] = None,
    playtest_findings: Optional[Any] = None,
    playtest_brief: Optional[Mapping[str, Any]] = None,
    genre: Optional[str] = None,
    *,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Synthesize F1-F8 design evidence honestly from game-playtest-guide outputs.

    Always sets `calibrated=False` (strict AI 4.5 cap) and auto-attaches DR-06 / DR-02
    when telemetry proves slow opening hook or single-build dominance.
    """
    r = rules or load_rules_json()
    pt_s = playtest_scores if isinstance(playtest_scores, Mapping) else {}
    pt_m = playtest_metrics if isinstance(playtest_metrics, Mapping) else {}
    pt_b = playtest_brief if isinstance(playtest_brief, Mapping) else {}

    inferred_genre = (
        genre
        or pt_b.get("genre_profile")
        or pt_s.get("genre")
        or pt_m.get("genre")
        or "action"
    )
    g = normalize_genre(inferred_genre)
    genre_spec = (r.get("genres") or {}).get(g, {})
    hook_max_s = float(as_float(genre_spec.get("hook_max_s")) or 15.0)
    default_na = {str(x).strip().upper() for x in (genre_spec.get("default_not_applicable") or []) if str(x).strip()}

    pt_dims = pt_s.get("dimensions") if isinstance(pt_s.get("dimensions"), Mapping) else {}
    summary = pt_m.get("summary") if isinstance(pt_m.get("summary"), Mapping) else {}
    personas = pt_m.get("personas") if isinstance(pt_m.get("personas"), Mapping) else {}

    pt_na_dims: set[str] = set()
    for raw_na in (pt_s.get("not_applicable") or []):
        tok = str(raw_na or "").strip().upper()
        if tok:
            pt_na_dims.add(tok)
    pt_weighted = pt_s.get("weighted") if isinstance(pt_s.get("weighted"), Mapping) else {}
    for raw_na in (pt_weighted.get("not_applicable_dims") or []):
        tok = str(raw_na or "").strip().upper()
        if tok:
            pt_na_dims.add(tok)
    for k_dim, ent in pt_dims.items():
        if isinstance(ent, Mapping) and _is_entry_na(ent):
            pt_na_dims.add(str(k_dim).strip().upper())

    def _get_metric(key: str) -> Any:
        if key in summary and summary[key] is not None:
            return summary[key]
        return pt_m.get(key)

    def _pt(dim: str) -> Tuple[Optional[float], Optional[str], str]:
        if dim.upper() in pt_na_dims:
            return None, None, ""
        ent = pt_dims.get(dim)
        if not isinstance(ent, Mapping):
            return None, None, ""
        sc = as_float(ent.get("effective_score", ent.get("score")))
        lv = str(ent.get("evidence_level") or ent.get("evidence") or ("E2" if sc is not None else "E0")).strip().upper()
        nt = str(ent.get("deduction_note") or ent.get("note") or "").strip()
        return sc, (lv if sc is not None else None), nt

    raw_findings: List[Mapping[str, Any]] = []
    if isinstance(playtest_findings, Mapping) and isinstance(playtest_findings.get("items"), list):
        raw_findings = [x for x in playtest_findings["items"] if isinstance(x, Mapping)]
    elif isinstance(playtest_findings, list):
        raw_findings = [x for x in playtest_findings if isinstance(x, Mapping)]
    active_findings = [
        f for f in raw_findings if str(f.get("status") or "active").strip().lower() not in _CLOSED_STATUSES
    ]

    d1, d1_lv, _ = _pt("D1")
    d4, d4_lv, _ = _pt("D4")
    d5, d5_lv, _ = _pt("D5")
    d6, d6_lv, _ = _pt("D6")
    d7, d7_lv, _ = _pt("D7")
    d8, d8_lv, _ = _pt("D8")
    d9, d9_lv, _ = _pt("D9")
    d10, d10_lv, _ = _pt("D10")

    first_s = as_float(_get_metric("first_success_p50_s"))
    unfair = as_float(_get_metric("unfair_death_ratio"))
    dom_share = as_float(_get_metric("dominant_strategy_share"))
    enemy_raw = _get_metric("encountered_enemy_types")
    if isinstance(enemy_raw, (list, tuple, set)):
        enemy_types: Optional[int] = len(enemy_raw)
    else:
        ef = as_float(enemy_raw)
        enemy_types = int(ef) if ef else None  # 0 = 局记录没写敌种，不是「没有敌人」

    build_counts_raw = _get_metric("build_counts")
    build_total = 0
    build_max_share: Optional[float] = None
    build_top_name = ""
    build_vals: List[float] = []
    if isinstance(build_counts_raw, Mapping):
        for k, v in build_counts_raw.items():
            fv = as_float(v)
            if fv is not None and fv >= 0:
                build_vals.append(fv)
                build_total += int(round(fv))
                if build_max_share is None or fv > build_max_share:
                    build_max_share = fv
                    build_top_name = str(k)
        if build_total > 0 and build_max_share is not None:
            build_max_share = round_half_up(build_max_share / build_total, 4)
        else:
            build_max_share = None

    build_entropy = as_float(_get_metric("build_normalized_entropy"))
    if build_entropy is None and len(build_vals) >= 2:
        build_entropy = _norm_entropy(build_vals)

    nov_wr = _extract_persona_wr(personas, "novice")
    mid_wr = _extract_persona_wr(personas, "mid")
    upper_wr = _extract_persona_wr(personas, "skilled", "serious")

    redlines_detected: List[Dict[str, Any]] = []
    if first_s is not None and first_s > hook_max_s:
        redlines_detected.append(
            make_redline(
                "DR-06",
                f"由试玩遥测自动挂接：首正反馈耗时 first_success_p50_s={first_s}s > {hook_max_s:g}s。",
                r,
            )
        )
    if build_total >= 10 and build_max_share is not None and build_max_share > 0.80:
        redlines_detected.append(
            make_redline(
                "DR-02",
                f"由试玩遥测自动挂接：构筑统计共 {build_total} 局，单一构筑 `{build_top_name}` 占比 {build_max_share * 100:.1f}% > 80%。",
                r,
            )
        )

    # v1.3: Balance telemetry extraction & automatic DR-07 redline detection
    bal_tel_raw = _get_metric("balance_telemetry")
    bal_tel = bal_tel_raw if isinstance(bal_tel_raw, Mapping) else {}
    bt_cfg = genre_spec.get("balance_targets") if isinstance(genre_spec.get("balance_targets"), Mapping) else {}
    combat_ok = bool(bt_cfg.get("combat_applicable", True))

    def _bt_val(key: str) -> Optional[float]:
        v = as_float(bal_tel.get(key))
        if v is None:
            v = as_float(_get_metric(key))
        return v

    fodder_htk_p50 = _bt_val("fodder_htk_p50")
    weakpoint_htk_p50 = _bt_val("weakpoint_htk_p50")
    sponge_ratio = _bt_val("sponge_encounter_ratio")
    trivial_ratio = _bt_val("trivial_oneshot_ratio")
    wave_spike_max = _bt_val("wave_hazard_spike_max")
    instant_melt_ratio = _bt_val("instant_melt_death_ratio")
    hitstop_p95 = _bt_val("hitstop_ms_per_s_p95")
    horde_mode_tel = bool(bal_tel.get("horde_mode", _get_metric("horde_mode") or False))
    dr07_hit_count = 0
    dr07_blocking_hit = False

    if combat_ok:
        if fodder_htk_p50 is not None and fodder_htk_p50 > 15.0:
            dr07_hit_count += 1
            dr07_blocking_hit = True
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：小怪 P50 HTK={fodder_htk_p50:g}（> 15 极端海绵刮痧）。",
                    r,
                    blocking_override=True,
                )
            )
        elif fodder_htk_p50 is not None and fodder_htk_p50 > 6.0:
            dr07_hit_count += 1
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：小怪 P50 HTK={fodder_htk_p50:g}（> 6 刮痧偏高）。",
                    r,
                )
            )
        if (
            fodder_htk_p50 is not None
            and weakpoint_htk_p50 is not None
            and fodder_htk_p50 >= 2.0
            and weakpoint_htk_p50 >= fodder_htk_p50
        ):
            dr07_hit_count += 1
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：假弱点（weakpoint_htk_p50={weakpoint_htk_p50:g} >= fodder_htk_p50={fodder_htk_p50:g}）。",
                    r,
                )
            )
        if sponge_ratio is not None and sponge_ratio > 0.30:
            dr07_hit_count += 1
            blk = sponge_ratio > 0.60
            dr07_blocking_hit = dr07_blocking_hit or blk
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：刮痧遭遇占比 sponge_encounter_ratio={sponge_ratio * 100:.1f}%。",
                    r,
                    blocking_override=blk,
                )
            )
        if not horde_mode_tel and trivial_ratio is not None and trivial_ratio > 0.80:
            dr07_hit_count += 1
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：非割草一碰即碎占比 trivial_oneshot_ratio={trivial_ratio * 100:.1f}% > 80%。",
                    r,
                )
            )
        if wave_spike_max is not None and wave_spike_max > 0.45:
            dr07_hit_count += 1
            blk = wave_spike_max > 0.70
            dr07_blocking_hit = dr07_blocking_hit or blk
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：波次压力单跳峰值 wave_hazard_spike_max=+{wave_spike_max * 100:.1f}%。",
                    r,
                    blocking_override=blk,
                )
            )
        if instant_melt_ratio is not None and instant_melt_ratio > 0.0:
            dr07_hit_count += 1
            blk = instant_melt_ratio > 0.10
            dr07_blocking_hit = dr07_blocking_hit or blk
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：无预警瞬融死亡占比 instant_melt_death_ratio={instant_melt_ratio * 100:.1f}%。",
                    r,
                    blocking_override=blk,
                )
            )
        if hitstop_p95 is not None and hitstop_p95 > 300.0:
            dr07_hit_count += 1
            redlines_detected.append(
                make_redline(
                    "DR-07",
                    f"由试玩 balance_telemetry 自动挂接：顿帧负载 hitstop_ms_per_s_p95={hitstop_p95:g}ms/s > 300ms/s。",
                    r,
                )
            )

    dims_out: Dict[str, Dict[str, Any]] = {}

    def _emit(
        fd: str,
        score_val: Optional[float],
        levels: List[Optional[str]],
        refs: List[str],
        notes: List[str],
        *,
        has_metrics: bool = False,
    ) -> None:
        non_null_levels = [lv for lv in levels if lv]
        if score_val is None:
            dims_out[fd] = {
                "score": None,
                "evidence": "E0",
                "reference": ",".join(refs),
                "note": "试玩产物未提供该维支撑数据（自动记 E0 未测）。",
            }
            return
        ev_lv = _pick_evidence_level(non_null_levels, has_metrics=has_metrics)
        if ev_lv not in ("E2", "E3"):
            ev_lv = "E2"
        dims_out[fd] = {
            "score": round_half_up(max(1.0, min(5.0, float(score_val))), 2),
            "evidence": ev_lv,
            "reference": ",".join(refs) or f"playtest:{fd}",
            "note": "；".join(n for n in notes if n),
        }

    # F1: D1 / first_success_p50_s
    f1_refs: List[str] = []
    f1_notes: List[str] = []
    f1_sc: Optional[float] = d1
    if d1 is not None:
        f1_refs.append("playtest:D1")
        f1_notes.append(f"由试玩 D1={d1} 自动映射")
    if first_s is not None:
        f1_refs.append("metrics:first_success_p50_s")
        f1_notes.append(f"遥测首正反馈 P50={first_s}s")
        slow_s = max(30.0, hook_max_s * 1.5)
        metric_f1 = 4.2 if first_s <= hook_max_s else (3.0 if first_s <= slow_s else 2.2)
        if f1_sc is None:
            f1_sc = metric_f1
        elif first_s > slow_s:
            f1_sc = min(f1_sc, 2.8)
            f1_notes.append(f"首反馈 >{slow_s:g}s 触发诚实上限 2.8")
        elif first_s > hook_max_s:
            f1_sc = min(f1_sc, 3.5)
            f1_notes.append(f"首反馈 >{hook_max_s:g}s 触发 DR-06 与诚实上限 3.5")
    _emit("F1", f1_sc, [d1_lv], f1_refs, f1_notes, has_metrics=(first_s is not None))

    # F2: D1 + D4 / unfair_death_ratio
    f2_vals = [x for x in (d1, d4) if x is not None]
    f2_refs: List[str] = []
    f2_notes: List[str] = []
    if d1 is not None:
        f2_refs.append("playtest:D1")
    if d4 is not None:
        f2_refs.append("playtest:D4")
    f2_sc: Optional[float] = (sum(f2_vals) / len(f2_vals)) if f2_vals else None
    if f2_vals:
        f2_notes.append(
            "由试玩 " + "+".join(f"{k}={v}" for k, v in (("D1", d1), ("D4", d4)) if v is not None) + " 自动合成"
        )
    if unfair is not None:
        f2_refs.append("metrics:unfair_death_ratio")
        f2_notes.append(f"遥测不公平死亡占比 {unfair * 100:.1f}%")
        metric_f2 = 4.2 if unfair <= 0.05 else (3.2 if unfair <= 0.15 else 2.2)
        if f2_sc is None:
            f2_sc = metric_f2
        elif unfair > 0.15:
            f2_sc = min(f2_sc, 2.8)
        elif unfair > 0.05:
            f2_sc = min(f2_sc, 3.5)
    _emit("F2", f2_sc, [d1_lv, d4_lv], f2_refs, f2_notes, has_metrics=(unfair is not None))

    # F3: D6 (+ P0 findings context)
    f3_refs: List[str] = []
    f3_notes: List[str] = []
    f3_sc: Optional[float] = d6
    if d6 is not None:
        f3_refs.append("playtest:D6")
        f3_notes.append(f"由试玩 D6={d6} 自动映射 MDA/规则一致性")
    p0_d6 = [
        str(f.get("id") or f.get("title") or "P0")
        for f in active_findings
        if str(f.get("type") or "").upper() == "P0"
        and (not f.get("dimensions") or "D6" in [str(x).upper() for x in (f.get("dimensions") or [])])
    ]
    if p0_d6:
        f3_refs.append("findings:P0")
        f3_notes.append(f"关联活跃 P0 发现：{', '.join(p0_d6[:3])}")
        if f3_sc is not None:
            f3_sc = min(f3_sc, 3.0)
    _emit("F3", f3_sc, [d6_lv], f3_refs, f3_notes, has_metrics=False)

    # F4: D6 (+ dominant_strategy_share / build_counts)
    f4_refs: List[str] = []
    f4_notes: List[str] = []
    f4_sc: Optional[float] = d6
    if d6 is not None:
        f4_refs.append("playtest:D6")
        f4_notes.append(f"由试玩 D6={d6} 自动映射有趣决策空间")
    eff_dom = dom_share
    if build_total >= 10 and build_max_share is not None:
        f4_refs.append("metrics:build_counts")
        f4_notes.append(f"构筑集中度 {build_max_share * 100:.1f}%（n={build_total}）")
        eff_dom = max(eff_dom or 0.0, build_max_share)
    elif dom_share is not None:
        f4_refs.append("metrics:dominant_strategy_share")
        f4_notes.append(f"单一策略占比 {dom_share * 100:.1f}%")
    if eff_dom is not None:
        if f4_sc is None:
            f4_sc = 2.2 if eff_dom > 0.80 else (3.2 if eff_dom > 0.65 else 4.0)
        elif eff_dom > 0.80:
            f4_sc = min(f4_sc, 2.8)
        elif eff_dom > 0.65:
            f4_sc = min(f4_sc, 3.5)
    has_bal_f4 = combat_ok and (
        weakpoint_htk_p50 is not None or trivial_ratio is not None or (dr07_hit_count > 0)
    )
    if has_bal_f4:
        f4_refs.append("metrics:balance_telemetry")
        if dr07_blocking_hit:
            f4_sc = min(f4_sc, 2.6) if f4_sc is not None else 2.6
            f4_notes.append("balance_telemetry 命中阻断级 DR-07")
        elif dr07_hit_count > 0:
            f4_sc = min(f4_sc, 3.4) if f4_sc is not None else 3.4
            f4_notes.append("balance_telemetry 命中警告级 DR-07")
    _emit("F4", f4_sc, [d6_lv], f4_refs, f4_notes, has_metrics=(eff_dom is not None or has_bal_f4))

    # F5: D5 + D9 + persona_win_rates
    f5_vals = [x for x in (d5, d9) if x is not None]
    f5_refs: List[str] = []
    f5_notes: List[str] = []
    if d5 is not None:
        f5_refs.append("playtest:D5")
    if d9 is not None:
        f5_refs.append("playtest:D9")
    f5_sc: Optional[float] = (sum(f5_vals) / len(f5_vals)) if f5_vals else None
    if f5_vals:
        f5_notes.append(
            "由试玩 " + "+".join(f"{k}={v}" for k, v in (("D5", d5), ("D9", d9)) if v is not None) + " 自动合成"
        )
    has_persona = any(x is not None for x in (nov_wr, mid_wr, upper_wr))
    if has_persona:
        f5_refs.append("metrics:personas")
        p_desc = ", ".join(
            f"{k}={v * 100:.0f}%"
            for k, v in (("novice", nov_wr), ("mid", mid_wr), ("skilled", upper_wr))
            if v is not None
        )
        f5_notes.append(f"画像胜率({p_desc})")
        inverted = (
            (nov_wr is not None and upper_wr is not None and nov_wr > upper_wr + 1e-9)
            or (mid_wr is not None and upper_wr is not None and mid_wr > upper_wr + 1e-9)
        )
        saturated = (
            mid_wr is not None
            and upper_wr is not None
            and mid_wr >= 0.85
            and upper_wr >= 0.85
            and abs(upper_wr - mid_wr) < 0.10
        )
        if f5_sc is None:
            f5_sc = 2.5 if inverted else (3.2 if saturated else 3.8)
        elif inverted:
            f5_sc = min(f5_sc, 3.0)
            f5_notes.append("画像梯度倒挂")
        elif saturated:
            f5_sc = min(f5_sc, 3.5)
            f5_notes.append("上端胜率封顶饱和")
    has_bal_f5 = combat_ok and (
        wave_spike_max is not None or instant_melt_ratio is not None or hitstop_p95 is not None
    )
    if has_bal_f5:
        f5_refs.append("metrics:balance_telemetry")
        if (wave_spike_max is not None and wave_spike_max > 0.70) or (
            instant_melt_ratio is not None and instant_melt_ratio > 0.10
        ):
            f5_sc = min(f5_sc, 2.5) if f5_sc is not None else 2.5
            f5_notes.append("波次断崖或瞬融死亡触发 DR-07")
        elif (
            (wave_spike_max is not None and wave_spike_max > 0.45)
            or (instant_melt_ratio is not None and instant_melt_ratio > 0.0)
            or (hitstop_p95 is not None and hitstop_p95 > 300.0)
        ):
            f5_sc = min(f5_sc, 3.3) if f5_sc is not None else 3.3
            f5_notes.append("难度波次或顿帧预算告警")
        elif f5_sc is None:
            f5_sc = 4.0
    _emit("F5", f5_sc, [d5_lv, d9_lv], f5_refs, f5_notes, has_metrics=(has_persona or has_bal_f5))

    # F6: D7 + encountered_enemy_types
    f6_refs: List[str] = []
    f6_notes: List[str] = []
    f6_sc: Optional[float] = d7
    if d7 is not None:
        f6_refs.append("playtest:D7")
        f6_notes.append(f"由试玩 D7={d7} 自动映射模式变奏")
    if enemy_types is not None:
        f6_refs.append("metrics:encountered_enemy_types")
        f6_notes.append(f"实遇敌种数={enemy_types}")
        metric_f6 = 2.2 if enemy_types <= 1 else (3.0 if enemy_types == 2 else (3.8 if enemy_types == 3 else 4.2))
        if f6_sc is None:
            f6_sc = metric_f6
        elif enemy_types <= 1:
            f6_sc = min(f6_sc, 3.0)
    has_bal_f6 = combat_ok and (fodder_htk_p50 is not None or sponge_ratio is not None)
    if has_bal_f6:
        f6_refs.append("metrics:balance_telemetry")
        if (fodder_htk_p50 is not None and fodder_htk_p50 > 15.0) or (
            sponge_ratio is not None and sponge_ratio > 0.60
        ):
            f6_sc = min(f6_sc, 2.4) if f6_sc is not None else 2.4
            f6_notes.append("极端数值海绵触发 DR-07")
        elif (fodder_htk_p50 is not None and fodder_htk_p50 > 6.0) or (
            sponge_ratio is not None and sponge_ratio > 0.30
        ):
            f6_sc = min(f6_sc, 3.3) if f6_sc is not None else 3.3
            f6_notes.append("小怪 HTK 偏高出现刮痧感")
        elif f6_sc is None:
            f6_sc = 4.0
    _emit("F6", f6_sc, [d7_lv], f6_refs, f6_notes, has_metrics=(enemy_types is not None or has_bal_f6))

    # F7: D8 + build_normalized_entropy
    na_out: List[str] = []
    f7_refs: List[str] = []
    f7_notes: List[str] = []
    f7_sc: Optional[float] = d8
    if "D8" in pt_na_dims or ("F7" in default_na and d8 is None and build_entropy is None):
        na_out.append("F7")
        dims_out["F7"] = {
            "score": None,
            "evidence": "N/A",
            "not_applicable": True,
            "reference": "playtest:D8",
            "note": f"品类 `{g}` 或试玩产物标记 D8/F7 不适用（not_applicable，权重将自动重归一）。",
        }
    else:
        if d8 is not None:
            f7_refs.append("playtest:D8")
            f7_notes.append(f"由试玩 D8={d8} 自动映射构筑协同")
        if build_entropy is not None:
            f7_refs.append("metrics:build_normalized_entropy")
            f7_notes.append(f"构筑归一化熵 H_norm={build_entropy:.2f}")
            metric_f7 = 2.2 if build_entropy < 0.4 else (3.2 if build_entropy < 0.7 else 4.2)
            if f7_sc is None:
                f7_sc = metric_f7
            elif build_entropy < 0.5:
                f7_sc = min(f7_sc, 3.2)
        _emit("F7", f7_sc, [d8_lv], f7_refs, f7_notes, has_metrics=(build_entropy is not None))

    # F8: D9 + D10
    if "D10" in pt_na_dims or ("F8" in default_na and d10 is None):
        na_out.append("F8")
        dims_out["F8"] = {
            "score": None,
            "evidence": "N/A",
            "not_applicable": True,
            "reference": "playtest:D10",
            "note": f"品类 `{g}` 或试玩产物标记 D10/F8 不适用（not_applicable，权重将自动重归一）。",
        }
    else:
        f8_vals = [x for x in (d9, d10) if x is not None]
        f8_refs: List[str] = []
        f8_notes: List[str] = []
        if d9 is not None:
            f8_refs.append("playtest:D9")
        if d10 is not None:
            f8_refs.append("playtest:D10")
        f8_sc: Optional[float] = (sum(f8_vals) / len(f8_vals)) if f8_vals else None
        if f8_vals:
            f8_notes.append(
                "由试玩 " + "+".join(f"{k}={v}" for k, v in (("D9", d9), ("D10", d10)) if v is not None) + " 自动合成长线经济/动机"
            )
        _emit("F8", f8_sc, [d9_lv, d10_lv], f8_refs, f8_notes, has_metrics=False)

    title = str(pt_b.get("game") or pt_s.get("title") or "Playtest-Synthesized Design Evidence").strip()
    return {
        "title": title,
        "genre": g,
        "calibrated": False,
        "human_playtesters": 0,
        "synthesized_from_playtest": True,
        "not_applicable": na_out,
        "dimensions": dims_out,
        "redlines_detected": redlines_detected,
    }


def _dedup_redlines(items: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    seen: set[Tuple[str, str]] = set()
    out: List[Dict[str, Any]] = []
    for it in items:
        code = str(it.get("code") or "").strip()
        detail = str(it.get("detail") or "").strip()
        if not code:
            continue
        key = (code, detail)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "code": code,
                "title": str(it.get("title") or code),
                "severity": str(it.get("severity") or ("P0" if it.get("blocking") else "P1")),
                "blocking": bool(it.get("blocking", False)),
                "dimensions": list(it.get("dimensions") or []),
                "detail": detail,
            }
        )
    return out


def score_design(
    evidence: Mapping[str, Any],
    *,
    audit_reports: Optional[Iterable[Mapping[str, Any]]] = None,
    config: Optional[Mapping[str, Any]] = None,
    genre: Optional[str] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute F1-F8 design scores with evidence caps, AI 4.5 cap, redline aggregation, and honest untested handling."""
    r = rules or load_rules_json()
    cfg = config or {}
    g = normalize_genre(genre or evidence.get("genre") or cfg.get("genre"))

    ai_cap = float(as_float(r.get("ai_cap")) or AI_CAP)
    ev_caps_raw = r.get("evidence_caps") if isinstance(r.get("evidence_caps"), Mapping) else EVIDENCE_CAPS
    dims_meta = r.get("dimensions") if isinstance(r.get("dimensions"), Mapping) else {}
    core_dims = {str(x).strip().upper() for x in (r.get("core_design_dims") or CORE_DESIGN_DIMS)}
    genre_spec = (r.get("genres") or {}).get(g, {})

    calibrated = bool(evidence.get("calibrated", False))
    human_testers = int(as_float(evidence.get("human_playtesters")) or 0)
    dims_in = evidence.get("dimensions") if isinstance(evidence.get("dimensions"), Mapping) else {}

    explicit_na: set[str] = set()
    for src_list in (evidence.get("not_applicable"), cfg.get("not_applicable")):
        if isinstance(src_list, (list, tuple, set)):
            for item in src_list:
                tok = str(item or "").strip().upper()
                if tok in ALL_DIMS:
                    explicit_na.add(tok)
    for dim in ALL_DIMS:
        ent = dims_in.get(dim)
        if isinstance(ent, Mapping) and _is_entry_na(ent):
            explicit_na.add(dim)

    default_na: set[str] = set()
    for src_list in (genre_spec.get("default_not_applicable"), cfg.get("default_not_applicable")):
        if isinstance(src_list, (list, tuple, set)):
            for item in src_list:
                tok = str(item or "").strip().upper()
                if tok in ALL_DIMS:
                    default_na.add(tok)

    dim_results: Dict[str, Dict[str, Any]] = {}
    tested_weight = 0
    na_weight = 0
    weighted_sum = 0.0
    untested_dims: List[str] = []
    not_applicable_dims: List[str] = []
    rejected_not_applicable: List[str] = []
    any_ai_capped = False

    for dim in ALL_DIMS:
        meta = dims_meta.get(dim, {})
        weight = int(meta.get("weight", DESIGN_WEIGHTS[dim]))
        entry = dims_in.get(dim) if isinstance(dims_in.get(dim), Mapping) else {}

        raw_ev_str = str(entry.get("evidence") or entry.get("evidence_level") or "E0").strip().upper()
        ev_level = raw_ev_str if raw_ev_str in ev_caps_raw else "E0"
        ev_cap = ev_caps_raw[ev_level]
        raw_score = as_float(entry.get("score", entry.get("raw_score")))
        has_valid_explicit_score = (
            raw_score is not None
            and ev_level != "E0"
            and ev_cap is not None
            and not _is_entry_na(entry)
        )

        requested_na = (dim in explicit_na) or ((dim in default_na) and not has_valid_explicit_score)
        cap_reasons: List[str] = []

        if requested_na and dim in core_dims:
            rejected_not_applicable.append(dim)
            cap_reasons.append("核心维不可排除（not_applicable 已拒绝，保持正常计分/未测判定）")
            is_na = False
        elif requested_na:
            is_na = True
        else:
            is_na = False

        if is_na:
            not_applicable_dims.append(dim)
            na_weight += weight
            dim_results[dim] = {
                "name": str(meta.get("name") or dim),
                "weight": weight,
                "playtest_dims": list(meta.get("playtest_dims") or []),
                "not_applicable": True,
                "raw_score": None,
                "evidence_level": "N/A",
                "effective_score": None,
                "cap_reasons": ["该品类/配置标记此维不适用（not_applicable，权重已自动重归一）"],
                "note": str(entry.get("note") or "").strip(),
                "reference": str(entry.get("reference") or "").strip(),
            }
            continue

        if ev_level == "E0" or ev_cap is None or raw_score is None:
            effective: Optional[float] = None
            untested_dims.append(dim)
            cap_reasons.append("E0 未取证（记 untested，不记 0 分）")
        else:
            clamped = max(1.0, min(5.0, float(raw_score)))
            effective = clamped
            if effective > float(ev_cap):
                effective = float(ev_cap)
                cap_reasons.append(f"受证据等级 {ev_level} 封顶 {ev_cap}")
            if not calibrated and effective > ai_cap:
                effective = ai_cap
                any_ai_capped = True
                cap_reasons.append(f"未同轮真人试玩校准，受 AI 代评硬封顶 {ai_cap}")
            effective = round_half_up(effective, 2)
            tested_weight += weight
            weighted_sum += weight * float(effective)

        dim_results[dim] = {
            "name": str(meta.get("name") or dim),
            "weight": weight,
            "playtest_dims": list(meta.get("playtest_dims") or []),
            "not_applicable": False,
            "raw_score": round_half_up(raw_score, 2) if raw_score is not None else None,
            "evidence_level": ev_level,
            "effective_score": effective,
            "cap_reasons": cap_reasons,
            "note": str(entry.get("note") or "").strip(),
            "reference": str(entry.get("reference") or "").strip(),
        }

    # Aggregate redlines from evidence and audit reports
    collected_redlines: List[Mapping[str, Any]] = []
    if isinstance(evidence.get("redlines_detected"), list):
        collected_redlines.extend(x for x in evidence["redlines_detected"] if isinstance(x, Mapping))
    if isinstance(evidence.get("redlines"), list):
        collected_redlines.extend(x for x in evidence["redlines"] if isinstance(x, Mapping))
    balance_rep: Optional[Mapping[str, Any]] = None
    for rep in audit_reports or []:
        if isinstance(rep, Mapping):
            if rep.get("subcommand") == "balance-curve":
                balance_rep = rep
            if isinstance(rep.get("redlines"), list):
                collected_redlines.extend(x for x in rep["redlines"] if isinstance(x, Mapping))

    redlines = _dedup_redlines(collected_redlines)
    blocking = [x for x in redlines if x.get("blocking")]

    # Fuse balance-curve DR-07 annotations into F4/F5/F6 notes when attached
    if balance_rep is not None:
        bal_dr07 = [x for x in (balance_rep.get("redlines") or []) if isinstance(x, Mapping) and x.get("code") == "DR-07"]
        if bal_dr07:
            summary_note = f"关联 balance-curve 检出 {len(bal_dr07)} 条 DR-07 数值断层"
            for fd in ("F4", "F5", "F6"):
                if fd in dim_results and not dim_results[fd].get("not_applicable"):
                    old_n = dim_results[fd].get("note") or ""
                    dim_results[fd]["note"] = (f"{old_n}；{summary_note}" if old_n else summary_note)

    applicable_weight = 100 - na_weight
    complete = len(untested_dims) == 0 and applicable_weight > 0 and tested_weight == applicable_weight
    partial_renorm = round_half_up(weighted_sum / tested_weight, 2) if tested_weight > 0 else None
    total_score = round_half_up(weighted_sum / applicable_weight, 2) if complete else None

    if blocking:
        status = "fail"
    elif not complete:
        status = "untested"
    elif redlines:
        status = "warning"
    else:
        status = "pass"

    return {
        "subcommand": "score",
        "title": str(evidence.get("title") or "Untitled Design Score"),
        "genre": g,
        "scoring_version": SCORING_VERSION,
        "calibrated": calibrated,
        "human_playtesters": human_testers,
        "ai_cap": ai_cap,
        "ai_capped": any_ai_capped,
        "status": status,
        "dimensions": dim_results,
        "weighted": {
            "complete": complete,
            "total": total_score,
            "partial_renormalized": partial_renorm,
            "applicable_weight": applicable_weight,
            "tested_weight": tested_weight,
            "untested_weight": applicable_weight - tested_weight,
            "untested_dims": untested_dims,
            "not_applicable_dims": not_applicable_dims,
            "rejected_not_applicable": rejected_not_applicable,
        },
        "redlines": redlines,
        "blocking_redlines": blocking,
        "honest_note": (
            "已通过同轮真人试玩校准，允许解锁 5.0 满分。"
            if calibrated
            else f"当前未做同轮真人试玩校准，AI/工具评定单维与总分硬封顶 {ai_cap}；最终好玩度须真人试玩确认。"
        ),
    }
