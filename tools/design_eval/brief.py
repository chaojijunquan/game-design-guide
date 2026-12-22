"""`brief` subcommand: MDA 8-aesthetics check, atomic verbs, concentric loops, elegance & DR-01."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from .schema import (
    MDA_AESTHETICS,
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)

REQUIRED_CONCENTRIC_KEYS = ("micro_30s", "meso_3m", "macro_30m")
REQUIRED_VERB_FIELDS = ("verb", "prep", "action", "outcome", "feedback")

# 只用 game-playtest-brief 手感五组词表里的词
MDA_TO_FEEL: Dict[str, str] = {
    "Sensation": "有分量",
    "Challenge": "利落",
    "Expression": "释放感",
    "Discovery": "有预兆",
    "Fantasy": "蓄力感",
    "Narrative": "流畅",
    "Fellowship": "跟手",
    "Submission": "流畅",
}


def export_playtest_brief(
    brief_doc: Mapping[str, Any],
    *,
    round_name: Optional[str] = None,
    tier: Optional[str] = None,
    locked_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Export a `game-playtest-guide` compatible `brief.json` from a 0->1 `design-brief.json`."""
    genre = normalize_genre(brief_doc.get("genre"))
    mda = brief_doc.get("mda") if isinstance(brief_doc.get("mda"), Mapping) else {}
    primary = [str(x).strip() for x in (mda.get("primary") or []) if str(x).strip()]
    secondary = [str(x).strip() for x in (mda.get("secondary") or []) if str(x).strip()]

    raw_feel = brief_doc.get("target_feel")
    if isinstance(raw_feel, list) and any(str(x).strip() for x in raw_feel):
        target_feel = [str(x).strip() for x in raw_feel if str(x).strip()]
    else:
        target_feel = []
        for aes in primary + secondary:
            word = MDA_TO_FEEL.get(aes)
            if word and word not in target_feel:
                target_feel.append(word)
        if "有预兆" not in target_feel and len(target_feel) < 3:
            target_feel.append("有预兆")
        if not target_feel:
            target_feel = ["利落", "有分量", "有预兆"]

    core_exp = (
        str(brief_doc.get("core_experience") or "").strip()
        or str(brief_doc.get("core_fantasy") or "").strip()
        or str(brief_doc.get("title") or "Untitled Game").strip()
    )
    ts = (
        locked_at
        or str(brief_doc.get("locked_at") or "").strip()
        or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )

    return {
        "game": str(brief_doc.get("title") or brief_doc.get("game") or "Untitled Game").strip(),
        "round": str(round_name or brief_doc.get("round") or "r1").strip(),
        "tier": str(tier or brief_doc.get("tier") or "L1").strip(),
        "genre_profile": genre,
        "core_experience": core_exp,
        "target_feel": target_feel,
        "mda_primary": primary,
        "mda_secondary": secondary,
        "personas": list(brief_doc.get("personas") or ["novice", "mid", "serious", "learning"]),
        "locked_at": ts,
        "exported_from": "game-design-brief",
    }


def audit_brief(
    brief: Mapping[str, Any],
    *,
    config: Optional[Mapping[str, Any]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Validate a design brief against MDA alignment, atomic verbs, concentric loops, and elegance."""
    r = rules or load_rules_json()
    cfg = config or {}
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), Mapping) else {}

    genre = normalize_genre(brief.get("genre") or cfg.get("genre"))
    genre_spec = (r.get("genres") or {}).get(genre, {})

    max_mda_targets = int(thresholds.get("max_mda_targets", 3))
    min_elegance = float(
        thresholds.get("min_elegance_ratio", genre_spec.get("elegance_ratio_min", 1.5))
    )

    redlines: List[Dict[str, Any]] = []
    warnings: List[str] = []

    # 1. MDA 8-aesthetics target check & contradiction check (DR-01)
    mda = brief.get("mda") if isinstance(brief.get("mda"), Mapping) else {}
    primary = [str(x).strip() for x in (mda.get("primary") or []) if str(x).strip()]
    secondary = [str(x).strip() for x in (mda.get("secondary") or []) if str(x).strip()]
    all_targets: List[str] = []
    for item in primary + secondary:
        if item not in all_targets:
            all_targets.append(item)

    valid_set = set(MDA_AESTHETICS)
    unknown_aesthetics = [a for a in all_targets if a not in valid_set]
    if unknown_aesthetics:
        redlines.append(
            make_redline(
                "DR-01",
                f"声明了非标准 MDA 美学标签：{', '.join(unknown_aesthetics)}（须取自 MDA 8 类标准乐趣）。",
                r,
            )
        )
    if not primary:
        redlines.append(
            make_redline("DR-01", "未声明任何主 MDA 乐趣靶心（primary 不能为空）。", r)
        )
    if len(all_targets) > max_mda_targets:
        redlines.append(
            make_redline(
                "DR-01",
                f"主副 MDA 乐趣靶心共 {len(all_targets)} 项（{', '.join(all_targets)}），超过上限 <= {max_mda_targets} 项导致体验失焦。",
                r,
            )
        )

    explicit_sep = bool(mda.get("explicit_mode_separation", False))
    for pair_spec in r.get("mda_conflict_pairs") or []:
        pair = pair_spec.get("pair") or []
        if len(pair) == 2 and pair[0] in primary and pair[1] in primary and not explicit_sep:
            redlines.append(
                make_redline(
                    "DR-01",
                    f"主 MDA 靶心存在内在冲突对 {pair[0]} + {pair[1]} 且未隔离模式：{pair_spec.get('reason', '')}",
                    r,
                )
            )

    # Check mechanic-to-aesthetic mappings for explicit contradictions
    mappings = mda.get("mechanics_to_aesthetics") or []
    contradictions: List[Dict[str, Any]] = []
    for entry in mappings:
        if not isinstance(entry, Mapping):
            continue
        mech = str(entry.get("mechanic") or "未命名机制")
        aes = str(entry.get("aesthetic") or "").strip()
        supports = entry.get("supports_target", True)
        conflicts_with = [str(x).strip() for x in (entry.get("conflicts_with") or []) if str(x).strip()]
        target_conflicts = [c for c in conflicts_with if c in all_targets]
        if supports is False or target_conflicts:
            contradictions.append(
                {
                    "mechanic": mech,
                    "aesthetic": aes,
                    "conflicts_with": target_conflicts or conflicts_with,
                }
            )
            redlines.append(
                make_redline(
                    "DR-01",
                    f"机制「{mech}」与主副 MDA 目标自相矛盾（冲突目标：{', '.join(target_conflicts or conflicts_with or ['supports_target=false'])}）。",
                    r,
                )
            )
        elif aes and aes not in all_targets and all_targets:
            warnings.append(f"机制「{mech}」指向非目标美学 {aes}，请确认是否为必要辅料。")

    # 2. Atomic verbs check (Koster Game Grammar: prep -> action -> outcome -> feedback)
    verbs = brief.get("atomic_verbs") or []
    incomplete_verbs: List[Dict[str, Any]] = []
    if not verbs:
        warnings.append("未声明任何核心原子动词（atomic_verbs 为空）。")
    for idx, v in enumerate(verbs, start=1):
        if not isinstance(v, Mapping):
            incomplete_verbs.append({"index": idx, "missing": list(REQUIRED_VERB_FIELDS)})
            continue
        missing_f = [f for f in REQUIRED_VERB_FIELDS if not str(v.get(f) or "").strip()]
        if missing_f:
            incomplete_verbs.append({"verb": str(v.get("verb") or f"verb-{idx}"), "missing": missing_f})
    if incomplete_verbs:
        warnings.append(f"存在 {len(incomplete_verbs)} 个原子动词缺少完整四拍（准备/行动/结果/反馈）。")

    # 3. Concentric loops check (30s / 3m / 30m)
    loops = brief.get("concentric_loops") if isinstance(brief.get("concentric_loops"), Mapping) else {}
    missing_loops: List[str] = []
    for lk in REQUIRED_CONCENTRIC_KEYS:
        node = loops.get(lk)
        if not isinstance(node, Mapping):
            missing_loops.append(lk)
            continue
        if any(not str(node.get(k) or "").strip() for k in ("goal", "action", "reward", "feeds_next")):
            missing_loops.append(lk)
    concentric_complete = len(missing_loops) == 0
    if not concentric_complete:
        warnings.append(f"同心循环不完整，缺失或未写明衔接字段：{', '.join(missing_loops)}。")

    # 4. Elegance ratio (Sylvester: emergent_interactions / core_rules)
    elegance = brief.get("elegance") if isinstance(brief.get("elegance"), Mapping) else {}
    core_rules = as_float(elegance.get("core_rules_count"))
    emergent = as_float(elegance.get("emergent_interactions_count"))
    elegance_ratio: Optional[float] = None
    if core_rules is not None and core_rules > 0 and emergent is not None:
        elegance_ratio = round_half_up(emergent / core_rules, 2)
        if elegance_ratio is not None and elegance_ratio < min_elegance:
            warnings.append(
                f"规则优雅度 {elegance_ratio} 低于 {genre} 建议下限 {min_elegance}（规则多而涌现交互少）。"
            )
    else:
        warnings.append("未提供 core_rules_count / emergent_interactions_count，无法计算规则优雅度。")

    blocking = [x for x in redlines if x.get("blocking")]
    status = "fail" if blocking else ("warning" if (redlines or warnings) else "pass")

    return {
        "subcommand": "brief",
        "title": str(brief.get("title") or "Untitled Design Brief"),
        "genre": genre,
        "status": status,
        "mda_primary": primary,
        "mda_secondary": secondary,
        "mda_target_count": len(all_targets),
        "mda_contradictions": contradictions,
        "atomic_verbs_count": len(verbs),
        "incomplete_verbs": incomplete_verbs,
        "concentric_loops_complete": concentric_complete,
        "missing_concentric_loops": missing_loops,
        "elegance_ratio": elegance_ratio,
        "elegance_min": min_elegance,
        "redlines": redlines,
        "blocking_redlines": blocking,
        "warnings": warnings,
    }
