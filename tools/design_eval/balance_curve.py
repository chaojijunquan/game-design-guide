"""`balance-curve` subcommand: Multi-dimensional combat numerical balance & difficulty curve engine (N1-N6 + DR-07 + dual-panel SVG)."""

from __future__ import annotations

import html
import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .schema import (
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)


# 与 game-playtest-* 遥测的敌人层级同一套叫法
TIER_ALIASES: Dict[str, str] = {
    **dict.fromkeys(("fodder", "minion", "small", "normal", "trash", "小怪", "杂兵"), "fodder"),
    **dict.fromkeys(("elite", "miniboss", "mini_boss", "mini-boss", "heavy", "champion", "lieutenant", "精英"), "elite"),
    **dict.fromkeys(("boss", "final_boss", "raid_boss", "首领"), "boss"),
}


def _pick(raw: Any, default: str, table: Mapping[str, str], where: str) -> str:
    token = str(raw or default).strip().lower()
    if token not in table:
        raise ValueError(f"{where}={raw!r} 不认识；可用 {' / '.join(dict.fromkeys(table.values()))}")
    return table[token]


ARMOR_TYPES: Dict[str, str] = {"ratio": "ratio", "flat": "flat"}
ATTACK_TYPES: Dict[str, str] = {"melee": "melee", "ranged": "ranged"}


def _median(vals: Sequence[float]) -> Optional[float]:
    clean = sorted(float(v) for v in vals if v is not None)
    if not clean:
        return None
    n = len(clean)
    mid = n // 2
    if n % 2 == 1:
        return clean[mid]
    return (clean[mid - 1] + clean[mid]) / 2.0


def _effective_damage(
    raw_dmg: float,
    armor: float,
    *,
    armor_type: str = "ratio",
    k: float = 100.0,
    min_dmg: float = 1.0,
) -> float:
    dmg = max(0.0, float(raw_dmg))
    arm = max(0.0, float(armor))
    if armor_type == "flat":
        return max(float(min_dmg), dmg - arm)
    kk = max(1e-6, float(k))
    return dmg * kk / (kk + arm)


def _dual_layer_ehp_and_htk(
    hp: float,
    shield: float,
    armor: float,
    shield_armor: float,
    raw_dmg: float,
    *,
    armor_type: str = "ratio",
    k: float = 100.0,
    min_dmg: float = 1.0,
) -> Tuple[float, float, int]:
    """Return (effective_body_dmg, total_ehp, discrete_htk)."""
    dmg = max(1e-6, float(raw_dmg))
    eff_body = max(1e-6, _effective_damage(dmg, armor, armor_type=armor_type, k=k, min_dmg=min_dmg))
    eff_shield = max(1e-6, _effective_damage(dmg, shield_armor, armor_type=armor_type, k=k, min_dmg=min_dmg))
    ehp_body = max(0.0, float(hp)) * (dmg / eff_body)
    ehp_shield = max(0.0, float(shield)) * (dmg / eff_shield)
    total_ehp = ehp_body + ehp_shield
    if total_ehp <= 0.0:
        return eff_body, 0.0, 0
    htk = max(1, int(math.ceil((total_ehp - 1e-9) / dmg)))
    return eff_body, total_ehp, htk


def _build_feedback_director_mapping(
    attacks_per_s: float,
    max_hitstop_ms_per_s: float,
    fb_cfg: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    rec_light = min(45.0, max(20.0, round_half_up(max_hitstop_ms_per_s / max(1.0, attacks_per_s) * 0.6, 1) or 35.0))
    light_ms = float(as_float(fb_cfg.get("light_hitstop_ms")) or rec_light)
    med_ms = float(as_float(fb_cfg.get("medium_hitstop_ms")) or 65.0)
    heavy_ms = float(as_float(fb_cfg.get("heavy_hitstop_ms")) or 95.0)
    fin_ms = float(as_float(fb_cfg.get("finisher_hitstop_ms")) or 125.0)
    return [
        {
            "tier": "light",
            "label": "小（常规命中）",
            "trigger": "普通身体命中 / 小怪削血",
            "hitstop_ms": round_half_up(light_ms, 1),
            "flash_frames": "1-2f",
            "trauma": 0.14,
            "sfx_layer": "light_impact_tick",
            "handoff_skill": "game-hit-feel-add",
        },
        {
            "tier": "medium",
            "label": "中（破盾/连击段）",
            "trigger": "护盾击碎 / 暴击 / 连击收尾",
            "hitstop_ms": round_half_up(med_ms, 1),
            "flash_frames": "2f",
            "trauma": 0.30,
            "sfx_layer": "medium_shield_crack",
            "handoff_skill": "game-hit-feel-add",
        },
        {
            "tier": "heavy",
            "label": "重（弱点/破防）",
            "trigger": "弱点命中 / 精英破防窗口 / 升级降刀断点",
            "hitstop_ms": round_half_up(heavy_ms, 1),
            "flash_frames": "2-3f",
            "trauma": 0.55,
            "sfx_layer": "heavy_weakpoint_crunch",
            "handoff_skill": "game-hit-feel-add",
        },
        {
            "tier": "finisher",
            "label": "终结（致死/转阶段）",
            "trigger": "精英击杀 / Boss 转阶段 / 致死终结",
            "hitstop_ms": round_half_up(fin_ms, 1),
            "flash_frames": "3f",
            "trauma": 0.80,
            "sfx_layer": "finisher_bass_boom",
            "handoff_skill": "game-hit-feel-add",
        },
    ]


def analyze_balance_curve(
    spec: Mapping[str, Any],
    *,
    config: Optional[Mapping[str, Any]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Audit N1-N6 combat numerical balance & sawtooth difficulty curve, emitting DR-07 and FeedbackDirector mapping."""
    r = rules or load_rules_json()
    cfg = config or {}
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), Mapping) else {}
    genre = normalize_genre(spec.get("genre") or cfg.get("genre"))
    genre_spec = (r.get("genres") or {}).get(genre, {})
    bt = genre_spec.get("balance_targets") if isinstance(genre_spec.get("balance_targets"), Mapping) else {}
    dr07 = (r.get("redlines") or {}).get("DR-07", {})

    explicit_combat = spec.get("combat_applicable")
    combat_applicable = bool(bt.get("combat_applicable", True)) if explicit_combat is None else bool(explicit_combat)
    title = str(spec.get("title") or "Untitled Balance Curve Analysis")

    if not combat_applicable:
        return {
            "subcommand": "balance-curve",
            "title": title,
            "genre": genre,
            "combat_applicable": False,
            "status": "not_applicable",
            "exemption_reason": str(
                bt.get("exemption_reason")
                or f"品类 `{genre}` 默认豁免战斗 TTK/HTK 数值颗粒度子项，改以叙事张力与抉择节拍评估。"
            ),
            "n1_enemy_tiers": {"enemies": [], "trivial_oneshot_ratio": 0.0, "sponge_count": 0},
            "n2_breakpoints": {"weakpoints": [], "upgrade_steps": [], "upgrade_breakpoint_efficiency": None},
            "n3_player_ttd": {"player_ehp": None, "enemies": [], "instant_melt_count": 0},
            "n4_difficulty_curve": {
                "waves": [],
                "max_wave_spike_ratio": 0.0,
                "has_empowerment_drop": False,
                "max_empowerment_drop": 0.0,
                "max_monotonic_streak": 0,
            },
            "n5_rhythm_contrast": {
                "fodder_ttk_p50_s": None,
                "elite_ttk_p50_s": None,
                "contrast_ratio": None,
                "respite_ok": True,
            },
            "n6_hitfeel_coupling": {
                "hitstop_ms_per_s": 0.0,
                "max_hitstop_ms_per_s": float(dr07.get("max_hitstop_ms_per_s", 300.0)),
                "within_budget": True,
                "feedback_director_mapping": [],
            },
            "redlines": [],
            "blocking_redlines": [],
            "warnings": [],
        }

    # Threshold resolution
    fodder_band = bt.get("fodder_htk_band") or dr07.get("fodder_htk_band") or [2, 6]
    fodder_min, fodder_max = int(fodder_band[0]), int(fodder_band[1])
    fodder_block = int(thresholds.get("fodder_htk_block", dr07.get("fodder_htk_block", 15)))
    elite_band = bt.get("elite_htk_band") or [8, 18]
    elite_min, elite_max = int(elite_band[0]), int(elite_band[1])
    boss_band = bt.get("boss_htk_band") or [35, 120]
    boss_min, boss_max = int(boss_band[0]), int(boss_band[1])
    weakpoint_htk_max = int(bt.get("weakpoint_htk_max", 2))
    trivial_max = float(thresholds.get("trivial_oneshot_max_ratio", dr07.get("trivial_oneshot_max_ratio", 0.80)))
    min_upg_eff = float(
        thresholds.get("min_upgrade_breakpoint_efficiency", dr07.get("min_upgrade_breakpoint_efficiency", 0.50))
    )
    player_fodder_band = bt.get("player_fodder_ttd_hits") or [5, 9]
    player_elite_band = bt.get("player_elite_ttd_hits") or [2, 4]
    min_heavy_telegraph = float(bt.get("min_heavy_telegraph_s", 0.5))
    min_melt_s = float(thresholds.get("min_instant_melt_ttd_s", dr07.get("min_instant_melt_ttd_s", 1.0)))
    alpha_melee = float(bt.get("lanchester_alpha_melee", 1.15))
    alpha_ranged = float(bt.get("lanchester_alpha_ranged", 1.35))
    max_spike = float(thresholds.get("max_wave_spike_ratio", bt.get("max_wave_spike_ratio", dr07.get("max_wave_spike_ratio", 0.45))))
    block_spike = float(thresholds.get("block_wave_spike_ratio", dr07.get("block_wave_spike_ratio", 0.70)))
    max_mono_waves = int(thresholds.get("max_monotonic_waves", dr07.get("max_monotonic_waves", 4)))
    min_emp_drop = float(thresholds.get("min_empowerment_drop", bt.get("min_empowerment_drop", dr07.get("min_empowerment_drop", 0.12))))
    fodder_ttk_max = float(bt.get("fodder_ttk_max_s", 2.0))
    elite_ttk_band = bt.get("elite_ttk_band_s") or [5.0, 10.0]
    respite_band = bt.get("respite_window_s") or [3.0, 6.0]
    max_hitstop = float(
        thresholds.get("max_hitstop_ms_per_s", bt.get("max_hitstop_ms_per_s", dr07.get("max_hitstop_ms_per_s", 300.0)))
    )

    horde_mode = bool(spec.get("horde_mode", False))
    armor_cfg = spec.get("armor_model") if isinstance(spec.get("armor_model"), Mapping) else {}
    def_armor_type = _pick(armor_cfg.get("type"), "ratio", ARMOR_TYPES, "armor_model.type")
    def_armor_k = float(as_float(armor_cfg.get("k")) or 100.0)
    def_min_dmg = float(as_float(armor_cfg.get("min_dmg")) or 1.0)

    player = spec.get("player") if isinstance(spec.get("player"), Mapping) else {}
    p_hp = float(as_float(player.get("hp")) or 100.0)
    p_shield = float(as_float(player.get("shield")) or 0.0)
    p_armor = float(as_float(player.get("armor")) or 0.0)
    p_shield_armor = float(as_float(player.get("shield_armor")) or 0.0)
    p_dmg = max(1e-6, float(as_float(player.get("base_damage")) or 25.0))
    p_atk_rate = float(as_float(player.get("attack_rate")) or 2.0)
    p_cycle = as_float(player.get("cycle_time_s"))
    if p_cycle is None or p_cycle <= 0.0:
        p_cycle = 1.0 / max(1e-6, p_atk_rate)
    else:
        p_atk_rate = 1.0 / p_cycle
    p_first_hit = max(0.0, float(as_float(player.get("first_hit_s")) or 0.15))
    p_hit_prob = max(0.05, min(1.0, float(as_float(player.get("hit_prob")) or 1.0)))
    p_wp_mult = float(as_float(player.get("weakpoint_mult")) or 1.5)
    p_hitstop_ms = float(as_float(player.get("hitstop_ms")) or 45.0)

    raw_enemies = [e for e in (spec.get("enemies") or []) if isinstance(e, Mapping)]

    redlines: List[Dict[str, Any]] = []
    warnings: List[str] = []

    # ---- N1 & N2 & N3 per enemy ----
    n1_rows: List[Dict[str, Any]] = []
    n2_weak_rows: List[Dict[str, Any]] = []
    n3_rows: List[Dict[str, Any]] = []
    enemy_lookup: Dict[str, Dict[str, Any]] = {}

    fodder_weights_total = 0.0
    fodder_oneshot_weight = 0.0
    sponge_count = 0
    instant_melt_count = 0
    fodder_ttks: List[float] = []
    elite_ttks: List[float] = []

    for idx, e in enumerate(raw_enemies):
        eid = str(e.get("id") or f"enemy_{idx + 1}")
        ename = str(e.get("name") or eid)
        tier = _pick(e.get("tier"), "fodder", TIER_ALIASES, f"enemies[{idx}].tier")
        hp = float(as_float(e.get("hp")) or 0.0)
        shield = float(as_float(e.get("shield")) or 0.0)
        if hp + shield <= 0.0:
            raise ValueError(f"enemies[{idx}]（{eid}）没有大于 0 的 hp 或 shield，算不出击杀刀数")
        armor = float(as_float(e.get("armor")) or 0.0)
        sh_armor = float(as_float(e.get("shield_armor")) or 0.0)
        a_type = _pick(e.get("armor_type"), def_armor_type, ARMOR_TYPES, f"enemies[{idx}].armor_type")
        a_k = float(as_float(e.get("armor_k")) or def_armor_k)
        a_min = float(as_float(e.get("min_dmg")) or def_min_dmg)
        wp_mult = float(as_float(e.get("weakpoint_mult")) or p_wp_mult)
        weight = max(0.0, float(as_float(e.get("weight")) or 1.0))

        eff_body_dmg, ehp_body, htk_body = _dual_layer_ehp_and_htk(
            hp, shield, armor, sh_armor, p_dmg, armor_type=a_type, k=a_k, min_dmg=a_min
        )
        expected_ttk = p_first_hit + max(0, htk_body - 1) * p_cycle / p_hit_prob

        # Weakpoint calc
        weak_raw_dmg = p_dmg * max(1.0, wp_mult)
        eff_weak_dmg, ehp_weak, htk_weak = _dual_layer_ehp_and_htk(
            hp, shield, armor, sh_armor, weak_raw_dmg, armor_type=a_type, k=a_k, min_dmg=a_min
        )
        fake_weakpoint = bool(wp_mult > 1.0 + 1e-6 and htk_body >= 2 and htk_weak >= htk_body)

        # Boss multi-phase break windows
        phases = int(as_float(e.get("phases")) or 1)
        break_windows = [bw for bw in (e.get("break_windows") or []) if isinstance(bw, Mapping)]
        boss_phases_ok = True
        if tier == "boss" and phases >= 2:
            valid_bws = [
                bw
                for bw in break_windows
                if (as_float(bw.get("duration_s")) or 0.0) > 0.0 and (as_float(bw.get("dmg_mult")) or 1.0) > 1.0
            ]
            if not valid_bws:
                boss_phases_ok = False
                warnings.append(f"Boss `{ename}` 含 {phases} 阶段但缺少有效破防输出窗口（duration_s>0 且 dmg_mult>1.0）。")

        tier_ok = True
        if tier == "fodder":
            fodder_weights_total += weight
            if htk_body <= 1:
                fodder_oneshot_weight += weight
            fodder_ttks.append(expected_ttk)
            if htk_body > fodder_block:
                tier_ok = False
                sponge_count += 1
                redlines.append(
                    make_redline(
                        "DR-07",
                        f"小怪 `{ename}` 躯干 HTK={htk_body}（> {fodder_block} 极端刮痧海绵），"
                        f"EHP={ehp_body:.1f} / 单击有效伤={eff_body_dmg:.1f}，预期 TTK={expected_ttk:.2f}s。",
                        r,
                        blocking_override=True,
                    )
                )
            elif htk_body > fodder_max:
                tier_ok = False
                sponge_count += 1
                redlines.append(
                    make_redline(
                        "DR-07",
                        f"小怪 `{ename}` 躯干 HTK={htk_body} 超出 {genre} 健康带 [{fodder_min}, {fodder_max}]，出现刮痧感。",
                        r,
                    )
                )
            elif htk_body < fodder_min and not horde_mode:
                tier_ok = False
        elif tier == "elite":
            elite_ttks.append(expected_ttk)
            if htk_body > elite_max * 2:
                tier_ok = False
                sponge_count += 1
                redlines.append(
                    make_redline(
                        "DR-07",
                        f"精英 `{ename}` HTK={htk_body} 远超目标带 [{elite_min}, {elite_max}]，沦为高血量刮痧靶。",
                        r,
                    )
                )
            elif htk_body > elite_max or htk_body < elite_min:
                tier_ok = False
                warnings.append(f"精英 `{ename}` HTK={htk_body} 偏离建议区间 [{elite_min}, {elite_max}]。")
        elif tier == "boss":
            if htk_body > boss_max or htk_body < boss_min:
                tier_ok = False
                warnings.append(f"Boss `{ename}` HTK={htk_body} 偏离建议区间 [{boss_min}, {boss_max}]。")

        if fake_weakpoint:
            redlines.append(
                make_redline(
                    "DR-07",
                    f"敌人 `{ename}` 存在假弱点：弱点倍率 {wp_mult:g}x 后 HTK_weak={htk_weak} == HTK_body={htk_body}，未减少击杀刀数。",
                    r,
                )
            )
        elif tier == "fodder" and wp_mult > 1.0 and htk_body >= 3 and htk_weak > weakpoint_htk_max:
            warnings.append(
                f"小怪 `{ename}` 弱点 HTK={htk_weak} > {weakpoint_htk_max}（躯干 {htk_body} 下），建议拉大弱点倍率使弱点 1-2 下击杀。"
            )

        n1_item = {
            "id": eid,
            "name": ename,
            "tier": tier,
            "armor_type": a_type,
            "effective_damage_body": round_half_up(eff_body_dmg, 2),
            "ehp_body": round_half_up(ehp_body, 2),
            "htk_body": htk_body,
            "expected_ttk_s": round_half_up(expected_ttk, 3),
            "tier_ok": tier_ok,
            "boss_phases_ok": boss_phases_ok,
        }
        n1_rows.append(n1_item)
        n2_weak_rows.append(
            {
                "id": eid,
                "name": ename,
                "tier": tier,
                "weakpoint_mult": round_half_up(wp_mult, 2),
                "htk_body": htk_body,
                "htk_weak": htk_weak,
                "htk_saved": max(0, htk_body - htk_weak),
                "fake_weakpoint": fake_weakpoint,
            }
        )

        # N3: Player TTD / Mistakes-to-Die
        edmg = float(as_float(e.get("enemy_damage")) or 0.0)
        erate = float(as_float(e.get("attack_rate")) or 0.8)
        etele = max(0.0, float(as_float(e.get("telegraph_s")) or 0.0))
        if edmg > 0.0:
            eff_p_taken, p_ehp_vs_e, mtd = _dual_layer_ehp_and_htk(
                p_hp, p_shield, p_armor, p_shield_armor, edmg, armor_type=def_armor_type, k=def_armor_k, min_dmg=def_min_dmg
            )
            p_ttd = etele + max(0, mtd - 1) / max(1e-6, erate)
            telegraph_ok = True
            if min_heavy_telegraph > 0.0:
                if mtd <= 1 and etele < min_heavy_telegraph:
                    telegraph_ok = False
                    instant_melt_count += 1
                    redlines.append(
                        make_redline(
                            "DR-07",
                            f"敌人 `{ename}` 对玩家造成无预警 1 击必杀（伤害={edmg:g}，前摇={etele:.2f}s < {min_heavy_telegraph:g}s）。",
                            r,
                            blocking_override=True,
                        )
                    )
                elif p_ttd < min_melt_s:
                    telegraph_ok = False
                    instant_melt_count += 1
                    redlines.append(
                        make_redline(
                            "DR-07",
                            f"敌人 `{ename}` 导致玩家瞬融（TTD={p_ttd:.2f}s < {min_melt_s:g}s，容错={mtd} 下，前摇={etele:.2f}s）。",
                            r,
                            blocking_override=True,
                        )
                    )
                elif tier in ("elite", "boss") and mtd <= 4 and etele < min_heavy_telegraph:
                    telegraph_ok = False
                    redlines.append(
                        make_redline(
                            "DR-07",
                            f"精英/Boss `{ename}` 重击容错仅 {mtd} 下但前摇={etele:.2f}s < {min_heavy_telegraph:g}s，读招窗口不足。",
                            r,
                        )
                    )
            if tier == "fodder" and not (int(player_fodder_band[0]) <= mtd <= int(player_fodder_band[1])):
                warnings.append(
                    f"小怪 `{ename}` 玩家容错 {mtd} 下，偏离建议带 [{player_fodder_band[0]}, {player_fodder_band[1]}] 下。"
                )
            elif tier == "elite" and not (int(player_elite_band[0]) <= mtd <= int(player_elite_band[1])):
                warnings.append(
                    f"精英 `{ename}` 玩家容错 {mtd} 下，偏离建议带 [{player_elite_band[0]}, {player_elite_band[1]}] 下。"
                )
            n3_rows.append(
                {
                    "id": eid,
                    "name": ename,
                    "tier": tier,
                    "enemy_damage": round_half_up(edmg, 2),
                    "effective_player_damage": round_half_up(eff_p_taken, 2),
                    "mistakes_to_die": mtd,
                    "telegraph_s": round_half_up(etele, 2),
                    "player_ttd_s": round_half_up(p_ttd, 2),
                    "telegraph_ok": telegraph_ok,
                }
            )

        # Save for N4 wave calculation
        raw_pu = as_float(e.get("power_unit"))
        default_pu = max(5.0, (htk_body * max(1.0, edmg * erate)) / 4.0)
        enemy_lookup[eid] = {
            "id": eid,
            "name": ename,
            "tier": tier,
            "attack_type": _pick(e.get("attack_type"), "melee", ATTACK_TYPES, f"enemies[{idx}].attack_type"),
            "power_unit": float(raw_pu) if raw_pu is not None else default_pu,
            "hp": hp,
            "shield": shield,
            "armor": armor,
            "shield_armor": sh_armor,
            "armor_type": a_type,
            "armor_k": a_k,
            "min_dmg": a_min,
            "htk_body": htk_body,
        }

    # Trivial 1-shot ratio check (N1)
    trivial_oneshot_ratio = (
        round_half_up(fodder_oneshot_weight / fodder_weights_total, 4) if fodder_weights_total > 0.0 else 0.0
    ) or 0.0
    if not horde_mode and fodder_weights_total > 0.0 and trivial_oneshot_ratio > trivial_max:
        redlines.append(
            make_redline(
                "DR-07",
                f"非割草模式下小怪一碰即碎（HTK=1）占比 {trivial_oneshot_ratio * 100:.1f}% > {trivial_max * 100:.0f}%，失去站位与连击博弈。",
                r,
            )
        )

    # ---- N2: Upgrade Breakpoint Efficiency ----
    raw_upgrades = [u for u in (spec.get("upgrades") or []) if isinstance(u, Mapping)]
    ref_enemies = [enemy_lookup[x["id"]] for x in n1_rows if x["tier"] == "fodder"] or list(enemy_lookup.values())
    upgrade_steps: List[Dict[str, Any]] = []
    if raw_upgrades and ref_enemies:
        cur_dmg = p_dmg
        prev_htks = [
            _dual_layer_ehp_and_htk(
                re_e["hp"],
                re_e["shield"],
                re_e["armor"],
                re_e["shield_armor"],
                cur_dmg,
                armor_type=re_e["armor_type"],
                k=re_e["armor_k"],
                min_dmg=re_e["min_dmg"],
            )[2]
            for re_e in ref_enemies
        ]
        effective_count = 0
        for uidx, upg in enumerate(raw_upgrades):
            uid = str(upg.get("id") or f"upg_{uidx + 1}")
            uname = str(upg.get("name") or uid)
            explicit_d = as_float(upg.get("damage"))
            d_mult = as_float(upg.get("damage_mult"))
            d_delta = as_float(upg.get("delta_mult"))
            if explicit_d is not None and explicit_d > 0.0:
                next_dmg = float(explicit_d)
            elif d_mult is not None and d_mult > 0.0:
                next_dmg = p_dmg * float(d_mult)
            elif d_delta is not None:
                next_dmg = cur_dmg * (1.0 + float(d_delta))
            else:
                next_dmg = cur_dmg
            next_htks = [
                _dual_layer_ehp_and_htk(
                    re_e["hp"],
                    re_e["shield"],
                    re_e["armor"],
                    re_e["shield_armor"],
                    next_dmg,
                    armor_type=re_e["armor_type"],
                    k=re_e["armor_k"],
                    min_dmg=re_e["min_dmg"],
                )[2]
                for re_e in ref_enemies
            ]
            changed = any(n_h < p_h for n_h, p_h in zip(next_htks, prev_htks))
            if changed:
                effective_count += 1
            upgrade_steps.append(
                {
                    "id": uid,
                    "name": uname,
                    "damage": round_half_up(next_dmg, 2),
                    "prev_htks": prev_htks,
                    "next_htks": next_htks,
                    "breakpoint_changed": changed,
                }
            )
            cur_dmg = next_dmg
            prev_htks = next_htks
        upg_eff: Optional[float] = round_half_up(effective_count / len(raw_upgrades), 4)
        if upg_eff is not None and upg_eff < min_upg_eff:
            redlines.append(
                make_redline(
                    "DR-07",
                    f"升级序列有效断点率仅 {upg_eff * 100:.1f}%（{effective_count}/{len(raw_upgrades)} 步降刀 < {min_upg_eff * 100:.0f}%），"
                    "陷入无效 +10% 升级陷阱，建议按 HTK 断点反推增幅。",
                    r,
                )
            )
    else:
        upg_eff = None

    # ---- N4: Lanchester Concurrent Threat & Sawtooth Difficulty Curve ----
    raw_waves = [w for w in (spec.get("waves") or []) if isinstance(w, Mapping)]
    wave_rows: List[Dict[str, Any]] = []
    max_spike_seen = 0.0
    max_emp_drop_seen = 0.0
    has_nonfinal_peak = False
    cur_mono_streak = 0
    max_mono_streak = 0
    respites: List[float] = []

    for widx, w in enumerate(raw_waves):
        wnum = int(as_float(w.get("wave")) or (widx + 1))
        wlabel = str(w.get("label") or f"W{wnum}")
        p_pow = max(1e-6, float(as_float(w.get("player_power")) or 100.0))
        respite_s = as_float(w.get("respite_s"))
        if respite_s is not None:
            respites.append(float(respite_s))

        explicit_cp = as_float(w.get("challenge_power"))
        spawns = [sp for sp in (w.get("spawns") or []) if isinstance(sp, Mapping)]
        has_elite_spawn = False
        if explicit_cp is not None:
            c_pow = float(explicit_cp)
        else:
            c_pow = 0.0
            for sp in spawns:
                cnt = max(0, int(as_float(sp.get("count")) or 0))
                if cnt <= 0:
                    continue
                eid = str(sp.get("enemy_id") or "")
                einfo = enemy_lookup.get(eid)
                atk_type = _pick(sp.get("attack_type"), einfo["attack_type"] if einfo else "melee", ATTACK_TYPES, f"waves[{widx}].spawns[].attack_type")
                sp_alpha = as_float(sp.get("lanchester_alpha"))
                if sp_alpha is None:
                    sp_alpha = alpha_ranged if atk_type == "ranged" else alpha_melee
                u_pow = as_float(sp.get("power_unit"))
                if u_pow is None:
                    if einfo is None:
                        raise ValueError(f"waves[{widx}] 的 enemy_id={eid!r} 不在 enemies 里，也没写 power_unit；可用 {' / '.join(enemy_lookup)}")
                    u_pow = einfo["power_unit"]
                if einfo and einfo["tier"] in ("elite", "boss"):
                    has_elite_spawn = True
                c_pow += float(u_pow) * (float(cnt) ** float(sp_alpha))

        p_idx = c_pow / p_pow
        is_peak = bool(w.get("is_elite_peak", has_elite_spawn))
        delta_ratio: Optional[float] = None
        if wave_rows:
            prev_p = float(wave_rows[-1]["pressure_index"])
            delta_ratio = (p_idx - prev_p) / max(1e-6, prev_p)
            if delta_ratio > max_spike_seen:
                max_spike_seen = delta_ratio
            if delta_ratio > block_spike:
                redlines.append(
                    make_redline(
                        "DR-07",
                        f"波次 {wlabel} 压力指数单波跳变 +{delta_ratio * 100:.1f}%（>{block_spike * 100:.0f}% 断崖陡墙，"
                        f"pressure {prev_p:.2f} -> {p_idx:.2f}）。",
                        r,
                        blocking_override=True,
                    )
                )
            elif delta_ratio > max_spike:
                redlines.append(
                    make_redline(
                        "DR-07",
                        f"波次 {wlabel} 压力指数单波跳变 +{delta_ratio * 100:.1f}%（>{max_spike * 100:.0f}% 陡墙警告，"
                        f"pressure {prev_p:.2f} -> {p_idx:.2f}）。",
                        r,
                    )
                )

            if wave_rows[-1]["is_elite_peak"]:
                has_nonfinal_peak = True
                drop_r = (prev_p - p_idx) / max(1e-6, prev_p)
                if drop_r > max_emp_drop_seen:
                    max_emp_drop_seen = drop_r

            if p_idx > prev_p * 1.005:
                cur_mono_streak += 1
            else:
                cur_mono_streak = 1
        else:
            cur_mono_streak = 1

        if cur_mono_streak > max_mono_streak:
            max_mono_streak = cur_mono_streak

        wave_rows.append(
            {
                "wave": wnum,
                "label": wlabel,
                "player_power": round_half_up(p_pow, 2),
                "challenge_power": round_half_up(c_pow, 2),
                "pressure_index": round_half_up(p_idx, 4),
                "delta_ratio": round_half_up(delta_ratio, 4) if delta_ratio is not None else None,
                "is_elite_peak": is_peak,
                "respite_s": round_half_up(respite_s, 2) if respite_s is not None else None,
            }
        )

    if max_mono_streak >= max_mono_waves:
        redlines.append(
            make_redline(
                "DR-07",
                f"难度曲线连续 {max_mono_streak} 波单调硬拉无回落（>= {max_mono_waves} 波），缺少锯齿赋能验货波。",
                r,
            )
        )
    has_emp_drop = max_emp_drop_seen >= min_emp_drop
    if has_nonfinal_peak and not has_emp_drop:
        warnings.append(
            f"精英压迫峰后最大赋能回落仅 {max_emp_drop_seen * 100:.1f}%（建议 >= {min_emp_drop * 100:.0f}%，安排 1 波低压力爽刷验货波）。"
        )

    # ---- N5: Fast/Slow Rhythm Contrast ----
    fodder_ttk_p50 = _median(fodder_ttks)
    elite_ttk_p50 = _median(elite_ttks)
    contrast_ratio: Optional[float] = None
    if fodder_ttk_p50 is not None and elite_ttk_p50 is not None and fodder_ttk_p50 > 0.0:
        contrast_ratio = round_half_up(elite_ttk_p50 / fodder_ttk_p50, 2)
        if contrast_ratio is not None and contrast_ratio < 2.0:
            warnings.append(
                f"快慢节奏对比不足：精英/小怪 TTK 比仅 {contrast_ratio:.2f}x（小怪 {fodder_ttk_p50:.2f}s vs 精英 {elite_ttk_p50:.2f}s，建议 >= 2.5x）。"
            )
    if fodder_ttk_p50 is not None and fodder_ttk_p50 > fodder_ttk_max:
        warnings.append(f"小怪 P50 预期击杀耗时 {fodder_ttk_p50:.2f}s 高于 {genre} 快杀上限 {fodder_ttk_max:g}s。")
    if elite_ttk_p50 is not None and not (float(elite_ttk_band[0]) <= elite_ttk_p50 <= float(elite_ttk_band[1])):
        warnings.append(
            f"精英 P50 预期拆解耗时 {elite_ttk_p50:.2f}s 偏离建议区间 [{elite_ttk_band[0]:g}s, {elite_ttk_band[1]:g}s]。"
        )
    respite_ok = True
    if respites:
        med_resp = _median(respites)
        if med_resp is not None and not (float(respite_band[0]) <= med_resp <= float(respite_band[1])):
            respite_ok = False
            warnings.append(
                f"波间喘息中位数 {med_resp:.1f}s 偏离建议带 [{respite_band[0]:g}s, {respite_band[1]:g}s]。"
            )

    # ---- N6: Numerical x Hit-Feel 4-Tier Coupling ----
    hitstop_ms_per_s = round_half_up(p_atk_rate * p_hitstop_ms, 2) or 0.0
    within_budget = hitstop_ms_per_s <= max_hitstop
    if not within_budget:
        redlines.append(
            make_redline(
                "DR-07",
                f"顿帧预算超限：attacks_per_s({p_atk_rate:g}) * hitstop_ms({p_hitstop_ms:g}) = {hitstop_ms_per_s:.1f}ms/s > {max_hitstop:g}ms/s，"
                "高攻速下会引发卡顿眩晕，请降轻击顿帧并转交 game-hit-feel-add 配置四档 FeedbackDirector。",
                r,
            )
        )
    fb_cfg = spec.get("feedback_tiers") if isinstance(spec.get("feedback_tiers"), Mapping) else {}
    fb_mapping = _build_feedback_director_mapping(p_atk_rate, max_hitstop, fb_cfg)

    blocking = [x for x in redlines if x.get("blocking")]
    status = "fail" if blocking else ("warning" if (redlines or warnings) else "pass")
    if not raw_enemies and not any(w["challenge_power"] for w in wave_rows):
        status = "untested"
        warnings.append("没有 enemies，waves 里也没有压力数值，战斗数值什么都没检查（只有 upgrades 算不出断点）。")

    _, player_ehp_ref, _ = _dual_layer_ehp_and_htk(
        p_hp, p_shield, p_armor, p_shield_armor, 20.0, armor_type=def_armor_type, k=def_armor_k, min_dmg=def_min_dmg
    )

    return {
        "subcommand": "balance-curve",
        "title": title,
        "genre": genre,
        "combat_applicable": True,
        "horde_mode": horde_mode,
        "status": status,
        "n1_enemy_tiers": {
            "enemies": n1_rows,
            "fodder_htk_band": [fodder_min, fodder_max],
            "elite_htk_band": [elite_min, elite_max],
            "trivial_oneshot_ratio": trivial_oneshot_ratio,
            "sponge_count": sponge_count,
        },
        "n2_breakpoints": {
            "weakpoints": n2_weak_rows,
            "upgrade_steps": upgrade_steps,
            "upgrade_breakpoint_efficiency": upg_eff,
        },
        "n3_player_ttd": {
            "player_ehp": round_half_up(player_ehp_ref, 2),
            "enemies": n3_rows,
            "instant_melt_count": instant_melt_count,
        },
        "n4_difficulty_curve": {
            "waves": wave_rows,
            "lanchester_alpha_melee": alpha_melee,
            "lanchester_alpha_ranged": alpha_ranged,
            "max_wave_spike_ratio": round_half_up(max_spike_seen, 4) or 0.0,
            "has_empowerment_drop": has_emp_drop,
            "max_empowerment_drop": round_half_up(max_emp_drop_seen, 4) or 0.0,
            "max_monotonic_streak": max_mono_streak,
        },
        "n5_rhythm_contrast": {
            "fodder_ttk_p50_s": round_half_up(fodder_ttk_p50, 3) if fodder_ttk_p50 is not None else None,
            "elite_ttk_p50_s": round_half_up(elite_ttk_p50, 3) if elite_ttk_p50 is not None else None,
            "contrast_ratio": contrast_ratio,
            "respite_ok": respite_ok,
        },
        "n6_hitfeel_coupling": {
            "attacks_per_s": round_half_up(p_atk_rate, 2),
            "hitstop_ms": round_half_up(p_hitstop_ms, 1),
            "hitstop_ms_per_s": hitstop_ms_per_s,
            "max_hitstop_ms_per_s": max_hitstop,
            "within_budget": within_budget,
            "feedback_director_mapping": fb_mapping,
        },
        "redlines": redlines,
        "blocking_redlines": blocking,
        "warnings": warnings,
    }


def render_balance_curve_svg(spec: Mapping[str, Any], analysis: Mapping[str, Any]) -> str:
    """Render a dual-panel standalone zero-dependency SVG chart (Wave Sawtooth Pressure + Tiered HTK & Hitstop)."""
    w, h = 880, 520
    pad_l, pad_r = 64, 34
    title = html.escape(str(analysis.get("title") or spec.get("title") or "Combat Balance & Difficulty Curve"))
    n4 = analysis.get("n4_difficulty_curve") if isinstance(analysis.get("n4_difficulty_curve"), Mapping) else {}
    n1 = analysis.get("n1_enemy_tiers") if isinstance(analysis.get("n1_enemy_tiers"), Mapping) else {}
    n2 = analysis.get("n2_breakpoints") if isinstance(analysis.get("n2_breakpoints"), Mapping) else {}
    n6 = analysis.get("n6_hitfeel_coupling") if isinstance(analysis.get("n6_hitfeel_coupling"), Mapping) else {}

    waves = [x for x in (n4.get("waves") or []) if isinstance(x, Mapping)]
    enemies = [x for x in (n1.get("enemies") or []) if isinstance(x, Mapping)]
    weak_map = {str(x.get("id")): x for x in (n2.get("weakpoints") or []) if isinstance(x, Mapping)}

    hs_val = float(as_float(n6.get("hitstop_ms_per_s")) or 0.0)
    hs_cap = float(as_float(n6.get("max_hitstop_ms_per_s")) or 300.0)
    sub = html.escape(
        f"Genre: {analysis.get('genre')} | Status: {analysis.get('status')} | "
        f"MaxSpike: {(float(as_float(n4.get('max_wave_spike_ratio')) or 0.0)*100):.1f}% | "
        f"Hitstop: {hs_val:.0f}/{hs_cap:.0f} ms/s"
    )

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '  <rect width="100%" height="100%" fill="#0f172a" />',
        f'  <text x="{pad_l}" y="24" fill="#f8fafc" font-size="16" font-weight="bold">{title}</text>',
        f'  <text x="{pad_l}" y="42" fill="#94a3b8" font-size="11">{sub}</text>',
    ]

    # ---- Panel 1: Sawtooth Wave Pressure Curve (y: 62..242) ----
    p1_t, p1_h = 64, 170
    plot_w = w - pad_l - pad_r
    parts.append(
        f'  <rect x="{pad_l}" y="{p1_t}" width="{plot_w}" height="{p1_h}" fill="#1e293b" stroke="#334155" rx="6" />'
    )
    parts.append(
        f'  <text x="{pad_l + 10}" y="{p1_t + 18}" fill="#e2e8f0" font-size="12" font-weight="bold">Panel 1: Lanchester Sawtooth Pressure Index (challenge_power / player_power)</text>'
    )
    if waves:
        max_p = max([1.6] + [float(as_float(wv.get("pressure_index")) or 0.0) for wv in waves]) * 1.15
        pts: List[str] = []
        n_w = len(waves)
        for i, wv in enumerate(waves):
            cx = pad_l + 36 + (plot_w - 72) * (i / max(1, n_w - 1)) if n_w > 1 else pad_l + plot_w / 2.0
            pv = float(as_float(wv.get("pressure_index")) or 0.0)
            cy = p1_t + p1_h - 24 - (pv / max_p) * (p1_h - 52)
            pts.append(f"{cx:.1f},{cy:.1f}")
            col = "#f59e0b" if wv.get("is_elite_peak") else "#38bdf8"
            parts.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{col}" stroke="#0f172a" stroke-width="1.5" />')
            parts.append(
                f'  <text x="{cx:.1f}" y="{cy - 9:.1f}" text-anchor="middle" fill="#f8fafc" font-size="10">{pv:.2f}</text>'
            )
            lbl = html.escape(str(wv.get("label") or f"W{wv.get('wave')}"))
            parts.append(
                f'  <text x="{cx:.1f}" y="{p1_t + p1_h - 7}" text-anchor="middle" fill="#94a3b8" font-size="10">{lbl[:12]}</text>'
            )
        if len(pts) >= 2:
            parts.append(
                f'  <polyline fill="none" stroke="#60a5fa" stroke-width="2.5" points="{" ".join(pts)}" />'
            )
    else:
        parts.append(
            f'  <text x="{pad_l + plot_w / 2:.1f}" y="{p1_t + p1_h / 2:.1f}" text-anchor="middle" fill="#94a3b8" font-size="12">No wave data</text>'
        )

    # ---- Panel 2: Tiered HTK Body vs Weakpoint & Hitstop Budget (y: 262..496) ----
    p2_t, p2_h = 260, 236
    parts.append(
        f'  <rect x="{pad_l}" y="{p2_t}" width="{plot_w}" height="{p2_h}" fill="#1e293b" stroke="#334155" rx="6" />'
    )
    parts.append(
        f'  <text x="{pad_l + 10}" y="{p2_t + 18}" fill="#e2e8f0" font-size="12" font-weight="bold">Panel 2: Tiered HTK (Body vs Weakpoint) &amp; N6 Hitstop Budget</text>'
    )

    left_w = int(plot_w * 0.62)
    if enemies:
        max_htk = max([10] + [int(e.get("htk_body") or 0) for e in enemies])
        bar_area_h = p2_h - 64
        slot_w = max(36.0, (left_w - 30) / max(1, len(enemies)))
        for idx, e in enumerate(enemies[:8]):
            eid = str(e.get("id") or "")
            htk_b = int(e.get("htk_body") or 0)
            htk_w = int((weak_map.get(eid) or {}).get("htk_weak") or htk_b)
            bx = pad_l + 18 + idx * slot_w
            bw = min(22.0, slot_w * 0.34)
            hb = (htk_b / max(1, max_htk)) * bar_area_h
            hw = (htk_w / max(1, max_htk)) * bar_area_h
            yb = p2_t + p2_h - 26 - hb
            yw = p2_t + p2_h - 26 - hw
            b_col = "#ef4444" if not e.get("tier_ok", True) else "#60a5fa"
            w_col = "#f59e0b" if (weak_map.get(eid) or {}).get("fake_weakpoint") else "#22c55e"
            parts.append(f'  <rect x="{bx:.1f}" y="{yb:.1f}" width="{bw:.1f}" height="{max(2.0, hb):.1f}" fill="{b_col}" rx="2" />')
            parts.append(f'  <rect x="{bx + bw + 3:.1f}" y="{yw:.1f}" width="{bw:.1f}" height="{max(2.0, hw):.1f}" fill="{w_col}" rx="2" />')
            parts.append(f'  <text x="{bx + bw/2:.1f}" y="{yb - 4:.1f}" text-anchor="middle" fill="#f8fafc" font-size="10">{htk_b}</text>')
            parts.append(f'  <text x="{bx + bw*1.5 + 3:.1f}" y="{yw - 4:.1f}" text-anchor="middle" fill="#cbd5e1" font-size="10">{htk_w}</text>')
            ename = html.escape(str(e.get("name") or eid)[:8])
            parts.append(f'  <text x="{bx + bw:.1f}" y="{p2_t + p2_h - 8}" text-anchor="middle" fill="#94a3b8" font-size="10">{ename}</text>')

    # Right sub-panel: Hitstop budget & 4 tiers
    rx0 = pad_l + left_w + 18
    rw = plot_w - left_w - 30
    pct = min(1.0, hs_val / max(1.0, hs_cap))
    hs_col = "#22c55e" if hs_val <= hs_cap else "#ef4444"
    parts.append(f'  <text x="{rx0}" y="{p2_t + 44}" fill="#cbd5e1" font-size="11" font-weight="bold">Hitstop Budget: {hs_val:.0f} / {hs_cap:.0f} ms/s</text>')
    parts.append(f'  <rect x="{rx0}" y="{p2_t + 54}" width="{rw}" height="14" fill="#0f172a" stroke="#334155" rx="4" />')
    parts.append(f'  <rect x="{rx0}" y="{p2_t + 54}" width="{max(2.0, rw * pct):.1f}" height="14" fill="{hs_col}" rx="4" />')
    tiers = [t for t in (n6.get("feedback_director_mapping") or []) if isinstance(t, Mapping)]
    for tidx, t in enumerate(tiers[:4]):
        ty = p2_t + 94 + tidx * 32
        tlbl = html.escape(f"{t.get('label', t.get('tier'))}: {t.get('hitstop_ms')}ms | {t.get('flash_frames')} | trauma {t.get('trauma')}")
        parts.append(f'  <rect x="{rx0}" y="{ty - 14}" width="{rw}" height="24" fill="#0f172a" stroke="#334155" rx="4" />')
        parts.append(f'  <text x="{rx0 + 8}" y="{ty + 2}" fill="#e2e8f0" font-size="10">{tlbl}</text>')

    parts.append("</svg>")
    return "\n".join(parts) + "\n"
