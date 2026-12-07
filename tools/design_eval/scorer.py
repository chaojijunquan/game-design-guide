"""`score` subcommand: F1-F8 weighted design scoring, E0-E3 evidence caps, AI 4.5 cap, DR-01..DR-06 aggregation & honest untested renormalization."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .schema import (
    AI_CAP,
    ALL_DIMS,
    DESIGN_WEIGHTS,
    EVIDENCE_CAPS,
    SCORING_VERSION,
    as_float,
    load_rules_json,
    normalize_genre,
    round_half_up,
)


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

    calibrated = bool(evidence.get("calibrated", False))
    human_testers = int(as_float(evidence.get("human_playtesters")) or 0)
    dims_in = evidence.get("dimensions") if isinstance(evidence.get("dimensions"), Mapping) else {}

    dim_results: Dict[str, Dict[str, Any]] = {}
    tested_weight = 0
    weighted_sum = 0.0
    untested_dims: List[str] = []
    any_ai_capped = False

    for dim in ALL_DIMS:
        meta = dims_meta.get(dim, {})
        weight = int(meta.get("weight", DESIGN_WEIGHTS[dim]))
        entry = dims_in.get(dim) if isinstance(dims_in.get(dim), Mapping) else {}

        ev_level = str(entry.get("evidence") or entry.get("evidence_level") or "E0").strip().upper()
        if ev_level not in ev_caps_raw:
            ev_level = "E0"
        ev_cap = ev_caps_raw[ev_level]

        raw_score = as_float(entry.get("score", entry.get("raw_score")))
        cap_reasons: List[str] = []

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
    for rep in audit_reports or []:
        if isinstance(rep, Mapping) and isinstance(rep.get("redlines"), list):
            collected_redlines.extend(x for x in rep["redlines"] if isinstance(x, Mapping))

    redlines = _dedup_redlines(collected_redlines)
    blocking = [x for x in redlines if x.get("blocking")]

    complete = len(untested_dims) == 0 and tested_weight == 100
    partial_renorm = round_half_up(weighted_sum / tested_weight, 2) if tested_weight > 0 else None
    total_score = partial_renorm if complete else None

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
            "tested_weight": tested_weight,
            "untested_weight": 100 - tested_weight,
            "untested_dims": untested_dims,
        },
        "redlines": redlines,
        "blocking_redlines": blocking,
        "honest_note": (
            "已通过同轮真人试玩校准，允许解锁 5.0 满分。"
            if calibrated
            else f"当前未做同轮真人试玩校准，AI/工具评定单维与总分硬封顶 {ai_cap}；最终好玩度须真人试玩确认。"
        ),
    }
