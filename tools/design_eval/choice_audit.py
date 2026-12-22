"""`choice-audit` subcommand: Shannon normalized entropy, dominant strategy (DR-02), triangularity, Keystone vs stat filler (DR-05) & build synergy."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Set

from .balance_curve import _pick
from .schema import (
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)


UPGRADE_KINDS: Dict[str, str] = {k: k for k in ("keystone", "utility", "stat_filler")}


def _shannon_normalized_entropy(weights: List[float]) -> Optional[float]:
    positive = [w for w in weights if w > 0.0]
    n = len(weights)
    if n < 2 or not positive:
        return None
    total = sum(positive)
    if total <= 0.0:
        return None
    h = 0.0
    for w in positive:
        p = w / total
        h -= p * math.log2(p)
    max_h = math.log2(n)
    if max_h <= 0.0:
        return None
    return round_half_up(h / max_h, 4)


def audit_choices(
    table: Mapping[str, Any],
    *,
    config: Optional[Mapping[str, Any]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Audit decision points for Shannon entropy, dominant strategies, triangularity, and upgrade synergies."""
    r = rules or load_rules_json()
    cfg = config or {}
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), Mapping) else {}
    genre = normalize_genre(table.get("genre") or cfg.get("genre"))
    genre_spec = (r.get("genres") or {}).get(genre, {})

    dr02 = (r.get("redlines") or {}).get("DR-02", {})
    dr05 = (r.get("redlines") or {}).get("DR-05", {})

    warn_share = float(thresholds.get("dominant_warn_share", dr02.get("warn_share", 0.65)))
    block_share = float(thresholds.get("dominant_block_share", dr02.get("block_share", 0.80)))
    min_entropy = float(
        thresholds.get("min_normalized_entropy", dr02.get("min_normalized_entropy", 0.70))
    )
    block_entropy = float(
        thresholds.get("block_normalized_entropy", dr02.get("block_normalized_entropy", 0.50))
    )
    min_keystone = float(
        thresholds.get(
            "min_keystone_ratio",
            genre_spec.get("keystone_ratio_min", dr05.get("min_keystone_ratio", 0.30)),
        )
    )
    max_stat_filler = float(
        thresholds.get("max_stat_filler_ratio", dr05.get("max_stat_filler_ratio", 0.70))
    )

    redlines: List[Dict[str, Any]] = []
    warnings: List[str] = []
    decision_audits: List[Dict[str, Any]] = []

    for idx, dp in enumerate(table.get("decision_points") or [], start=1):
        if not isinstance(dp, Mapping):
            continue
        dp_id = str(dp.get("id") or f"DP-{idx:02d}")
        dp_name = str(dp.get("name") or dp_id)
        options = [o for o in (dp.get("options") or []) if isinstance(o, Mapping)]
        if len(options) < 2:
            redlines.append(
                make_redline("DR-02", f"决策点 {dp_id}（{dp_name}）少于 2 个有效选项，属于假选择。", r)
            )
            decision_audits.append(
                {
                    "id": dp_id,
                    "name": dp_name,
                    "option_count": len(options),
                    "normalized_entropy": None,
                    "max_pick_share": None,
                    "dominant_option": None,
                    "triangularity_ok": False,
                    "dominated_options": [],
                }
            )
            continue

        raw_picks = [max(0.0, as_float(o.get("pick_rate")) or 0.0) for o in options]
        pick_sum = sum(raw_picks)
        shares = [p / pick_sum for p in raw_picks] if pick_sum > 0 else []
        norm_h = _shannon_normalized_entropy(shares) if shares else None

        max_share: Optional[float] = None
        dom_opt: Optional[str] = None
        if shares:
            best_idx = max(range(len(shares)), key=lambda i: shares[i])
            max_share = round_half_up(shares[best_idx], 4)
            dom_opt = str(options[best_idx].get("id") or options[best_idx].get("name") or f"opt-{best_idx}")
            if max_share is not None and max_share > block_share:
                redlines.append(
                    make_redline(
                        "DR-02",
                        f"决策点 {dp_id}（{dp_name}）存在支配策略：{dom_opt} 选择占比 {max_share * 100:.1f}% > {block_share * 100:.0f}%。",
                        r,
                    )
                )
            elif max_share is not None and max_share > warn_share:
                warnings.append(
                    f"决策点 {dp_id}（{dp_name}）存在支配策略倾向：{dom_opt} 选择占比 {max_share * 100:.1f}% > {warn_share * 100:.0f}%（预警线）。"
                )

        if norm_h is None:
            warnings.append(f"决策点 {dp_id}（{dp_name}）没有 pick_rate，选取率与熵没有检查（DR-02 未测）。")
        elif norm_h < block_entropy and (max_share or 0.0) <= block_share:
            redlines.append(
                make_redline(
                    "DR-02",
                    f"决策点 {dp_id}（{dp_name}）香农归一化熵 {norm_h} < {block_entropy}，选择几乎固定。",
                    r,
                )
            )
        elif norm_h < min_entropy:
            warnings.append(
                f"决策点 {dp_id}（{dp_name}）香农归一化熵 {norm_h} < {min_entropy}，选项分布偏斜。"
            )

        # Triangularity & dominated option check
        missing_tradeoff: List[str] = []
        dominated_opts: List[str] = []
        for o in options:
            oid = str(o.get("id") or o.get("name") or "option")
            cost = str(o.get("cost_or_risk") or "").strip()
            upside = str(o.get("upside") or "").strip()
            edge = str(o.get("situational_edge") or "").strip()
            if not cost or not upside or not edge:
                missing_tradeoff.append(oid)
            if str(o.get("dominated_by") or "").strip():
                dominated_opts.append(oid)

        triangularity_ok = (len(missing_tradeoff) == 0) and (len(dominated_opts) == 0)
        if dominated_opts:
            redlines.append(
                make_redline(
                    "DR-02",
                    f"决策点 {dp_id}（{dp_name}）存在被严格支配的假选项：{', '.join(dominated_opts)}。",
                    r,
                )
            )
        elif missing_tradeoff:
            warnings.append(
                f"决策点 {dp_id}（{dp_name}）未满足风险回报三角性，缺少代价/收益/情境优势说明：{', '.join(missing_tradeoff)}。"
            )

        decision_audits.append(
            {
                "id": dp_id,
                "name": dp_name,
                "option_count": len(options),
                "normalized_entropy": norm_h,
                "max_pick_share": max_share,
                "dominant_option": dom_opt,
                "triangularity_ok": triangularity_ok,
                "missing_tradeoff_options": missing_tradeoff,
                "dominated_options": dominated_opts,
            }
        )

    # Upgrade pool audit: Keystone qualitative ratio vs +X% stat filler & synergy graph connectivity
    upgrades = [u for u in (table.get("upgrades") or []) if isinstance(u, Mapping)]
    total_up = len(upgrades)
    keystone_count = 0
    filler_count = 0
    utility_count = 0

    up_ids: Set[str] = set()
    for idx, u in enumerate(upgrades, start=1):
        uid = str(u.get("id") or f"UP-{idx:02d}")
        up_ids.add(uid)
        kind = _pick(u["kind"], "", UPGRADE_KINDS, f"upgrades[{idx - 1}].kind") if u.get("kind") else ""
        alters = bool(u.get("alters_decision_space", False))
        if kind == "keystone" or (not kind and alters):
            keystone_count += 1
        elif kind == "stat_filler" or (not kind and not alters):
            filler_count += 1
        else:
            utility_count += 1

    keystone_ratio: Optional[float] = None
    filler_ratio: Optional[float] = None
    synergy_connectivity: Optional[float] = None
    isolated_upgrades: List[str] = []

    if total_up > 0:
        keystone_ratio = round_half_up(keystone_count / total_up, 4)
        filler_ratio = round_half_up(filler_count / total_up, 4)

        # Build undirected adjacency for synergy connectivity
        adj: Dict[str, Set[str]] = {uid: set() for uid in up_ids}
        tag_groups: Dict[str, List[str]] = {}
        for idx, u in enumerate(upgrades, start=1):
            uid = str(u.get("id") or f"UP-{idx:02d}")
            for target in u.get("synergy_targets") or []:
                tid = str(target).strip()
                if tid not in adj:
                    raise ValueError(f"upgrades[{idx - 1}].synergy_targets 里的 {tid!r} 不在 upgrades 里；可用 {' / '.join(sorted(adj))}")
                if tid != uid:
                    adj[uid].add(tid)
                    adj[tid].add(uid)
            for tag in u.get("tags") or []:
                tk = str(tag).strip().lower()
                if tk:
                    tag_groups.setdefault(tk, []).append(uid)

        # Fallback: if no explicit synergy_targets provided anywhere, infer from shared tags
        if all(len(v) == 0 for v in adj.values()):
            for members in tag_groups.values():
                if len(members) >= 2:
                    for m in members:
                        for other in members:
                            if m != other:
                                adj[m].add(other)

        connected = [uid for uid, neigh in adj.items() if len(neigh) > 0]
        isolated_upgrades = sorted(uid for uid, neigh in adj.items() if len(neigh) == 0)
        synergy_connectivity = round_half_up(len(connected) / total_up, 4)

        if keystone_ratio is not None and keystone_ratio < min_keystone:
            redlines.append(
                make_redline(
                    "DR-05",
                    f"Keystone 质变升级占比仅 {keystone_ratio * 100:.1f}%（{keystone_count}/{total_up}），低于 {genre} 下限 {min_keystone * 100:.0f}%，易陷入过早看穿与数值海绵。",
                    r,
                )
            )
        if filler_ratio is not None and filler_ratio > max_stat_filler:
            redlines.append(
                make_redline(
                    "DR-05",
                    f"纯 +X% 数值填充升级占比高达 {filler_ratio * 100:.1f}%（>{max_stat_filler * 100:.0f}%），请压缩数值填充并增加改变打法的质变词条。",
                    r,
                )
            )
        if synergy_connectivity is not None and synergy_connectivity < 0.50:
            warnings.append(
                f"构筑协同图谱连通度仅 {synergy_connectivity * 100:.1f}%，存在过多孤立升级（{', '.join(isolated_upgrades[:5])}）。"
            )

    blocking = [x for x in redlines if x.get("blocking")]
    status = "fail" if blocking else ("warning" if (redlines or warnings) else "pass")
    if not decision_audits and total_up == 0:
        status = "untested"
        warnings.append("没有 decision_points 也没有 upgrades，什么都没检查。")

    return {
        "subcommand": "choice-audit",
        "title": str(table.get("title") or "Untitled Choice Audit"),
        "genre": genre,
        "status": status,
        "decision_audits": decision_audits,
        "upgrade_audit": {
            "total_upgrades": total_up,
            "keystone_count": keystone_count,
            "utility_count": utility_count,
            "stat_filler_count": filler_count,
            "keystone_ratio": keystone_ratio,
            "stat_filler_ratio": filler_ratio,
            "synergy_connectivity": synergy_connectivity,
            "isolated_upgrades": isolated_upgrades,
        },
        "redlines": redlines,
        "blocking_redlines": blocking,
        "warnings": warnings,
    }
