#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TDD test suite for v1.3 multi-dimensional combat balance & difficulty curve engine (N1-N6 + DR-07)."""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
DATA_DIR = REPO_ROOT / "data"
TEMPLATES_DIR = REPO_ROOT / "templates"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


def _healthy_action_spec() -> dict:
    """Return a known-good action combat spec satisfying N1-N6 with zero DR-07."""
    return {
        "title": "Healthy Action Balance Spec",
        "genre": "action",
        "horde_mode": False,
        "armor_model": {"type": "ratio", "k": 100.0, "min_dmg": 1.0},
        "player": {
            "hp": 100.0,
            "shield": 0.0,
            "armor": 0.0,
            "base_damage": 25.0,
            "attack_rate": 2.5,
            "first_hit_s": 0.15,
            "hit_prob": 0.9,
            "weakpoint_mult": 2.0,
            "hitstop_ms": 60.0,
        },
        "enemies": [
            {
                "id": "grunt",
                "name": "杂兵",
                "tier": "fodder",
                "hp": 80.0,
                "shield": 0.0,
                "armor": 0.0,
                "weakpoint_mult": 2.0,
                "enemy_damage": 15.0,
                "attack_rate": 0.75,
                "telegraph_s": 0.45,
                "attack_type": "melee",
                "power_unit": 15.0,
            },
            {
                "id": "archer",
                "name": "弓手",
                "tier": "fodder",
                "hp": 70.0,
                "shield": 0.0,
                "armor": 0.0,
                "weakpoint_mult": 2.0,
                "enemy_damage": 14.0,
                "attack_rate": 0.65,
                "telegraph_s": 0.55,
                "attack_type": "ranged",
                "power_unit": 16.0,
            },
            {
                "id": "knight",
                "name": "重装精英",
                "tier": "elite",
                "hp": 220.0,
                "shield": 50.0,
                "armor": 25.0,
                "shield_armor": 0.0,
                "weakpoint_mult": 1.8,
                "enemy_damage": 35.0,
                "attack_rate": 0.5,
                "telegraph_s": 0.7,
                "attack_type": "melee",
                "power_unit": 45.0,
            },
            {
                "id": "warden",
                "name": "守墓领主",
                "tier": "boss",
                "hp": 1200.0,
                "shield": 200.0,
                "armor": 25.0,
                "shield_armor": 0.0,
                "weakpoint_mult": 1.75,
                "enemy_damage": 40.0,
                "attack_rate": 0.45,
                "telegraph_s": 0.85,
                "attack_type": "melee",
                "power_unit": 110.0,
                "phases": 2,
                "break_windows": [
                    {"phase": 1, "duration_s": 4.0, "dmg_mult": 1.8},
                    {"phase": 2, "duration_s": 5.0, "dmg_mult": 2.0},
                ],
            },
        ],
        "upgrades": [
            {"id": "u1", "name": "淬火 I", "damage_mult": 1.25},
            {"id": "u2", "name": "淬火 II", "damage_mult": 1.70},
            {"id": "u3", "name": "淬火 III", "damage_mult": 2.40},
        ],
        "waves": [
            {
                "wave": 1,
                "label": "W1 开场试探",
                "player_power": 100.0,
                "respite_s": 4.0,
                "spawns": [{"enemy_id": "grunt", "count": 4}],
            },
            {
                "wave": 2,
                "label": "W2 远近混编",
                "player_power": 115.0,
                "respite_s": 4.5,
                "spawns": [
                    {"enemy_id": "grunt", "count": 3},
                    {"enemy_id": "archer", "count": 2},
                ],
            },
            {
                "wave": 3,
                "label": "W3 精英压迫峰",
                "player_power": 130.0,
                "respite_s": 5.0,
                "is_elite_peak": True,
                "spawns": [
                    {"enemy_id": "knight", "count": 2},
                    {"enemy_id": "grunt", "count": 3},
                ],
            },
            {
                "wave": 4,
                "label": "W4 赋能回落验证波",
                "player_power": 175.0,
                "respite_s": 4.5,
                "spawns": [
                    {"enemy_id": "grunt", "count": 5},
                    {"enemy_id": "archer", "count": 2},
                ],
            },
            {
                "wave": 5,
                "label": "W5 领主终战",
                "player_power": 195.0,
                "respite_s": 5.0,
                "is_elite_peak": True,
                "spawns": [
                    {"enemy_id": "warden", "count": 1},
                    {"enemy_id": "archer", "count": 2},
                ],
            },
        ],
    }


# ---------------------------------------------------------------------------
# 1. Rules Schema & 10-Genre Balance Targets + DR-07
# ---------------------------------------------------------------------------


def test_rules_define_dr07_and_10_genre_balance_targets() -> None:
    from design_eval.schema import GENRES, REDLINE_IDS, load_rules_json, validate_rules_integrity

    rules = load_rules_json()
    validate_rules_integrity(rules)

    assert "DR-07" in REDLINE_IDS
    assert "DR-07" in rules["redlines"]
    dr07 = rules["redlines"]["DR-07"]
    assert dr07["severity"] == "P1"
    assert dr07["blocking"] is False
    assert set(dr07["dimensions"]) == {"F4", "F5", "F6"}

    for g in GENRES:
        bt = rules["genres"][g].get("balance_targets")
        assert isinstance(bt, dict), f"missing balance_targets for genre {g}"
        assert "combat_applicable" in bt
        if g == "narrative":
            assert bt["combat_applicable"] is False
        else:
            assert bt["combat_applicable"] is True
            assert len(bt["fodder_htk_band"]) == 2
            assert len(bt["elite_htk_band"]) == 2


# ---------------------------------------------------------------------------
# 2. N1: Tiered Enemy HTK, Armor Models, Dual-Layer EHP, Sponge & Trivial 1-Hit
# ---------------------------------------------------------------------------


def test_n1_ratio_flat_armor_dual_ehp_and_healthy_tiers() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    spec = _healthy_action_spec()
    res = analyze_balance_curve(spec)
    assert res["subcommand"] == "balance-curve"
    assert res["status"] == "pass"
    assert res["redlines"] == []

    by_id = {e["id"]: e for e in res["n1_enemy_tiers"]["enemies"]}
    # Grunt: HP 80, armor 0, dmg 25 -> HTK_body = ceil(80/25) = 4
    # expected_TTK = 0.15 + (4 - 1) * (1/2.5) / 0.9 = 0.15 + 3 * 0.4 / 0.9 = 1.4833s
    grunt = by_id["grunt"]
    assert grunt["htk_body"] == 4
    assert grunt["ehp_body"] == pytest.approx(80.0, abs=0.01)
    assert grunt["expected_ttk_s"] == pytest.approx(0.15 + 3 * 0.4 / 0.9, abs=0.01)

    # Knight: shield 50 (armor 0), body 220 (ratio armor 25, K=100 -> mult 0.8 -> body_ehp=275)
    # Total EHP = 325 -> HTK_body = ceil(325 / 25) = 13 (healthy elite 8-18)
    knight = by_id["knight"]
    assert knight["ehp_body"] == pytest.approx(325.0, abs=0.01)
    assert knight["htk_body"] == 13
    assert 8 <= knight["htk_body"] <= 18

    # Boss multi-phase break windows validated
    warden = by_id["warden"]
    assert warden["boss_phases_ok"] is True

    # Flat armor formula: max(min_dmg, atk - def)
    flat_spec = _healthy_action_spec()
    flat_spec["armor_model"] = {"type": "flat", "min_dmg": 2.0}
    flat_spec["enemies"][0]["armor"] = 10.0  # eff_dmg = max(2, 25 - 10) = 15; ceil(80 / 15) = 6
    flat_spec["enemies"][0]["hp"] = 80.0
    flat_res = analyze_balance_curve(flat_spec)
    flat_grunt = {e["id"]: e for e in flat_res["n1_enemy_tiers"]["enemies"]}["grunt"]
    assert flat_grunt["effective_damage_body"] == pytest.approx(15.0, abs=0.01)
    assert flat_grunt["htk_body"] == 6


def test_n1_sponge_fodder_triggers_blocking_dr07() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    spec = _healthy_action_spec()
    # Fodder HTK = 25 (HP=625, dmg=25) -> extreme sponge (> 15 -> blocking DR-07)
    spec["enemies"][0]["hp"] = 625.0
    res = analyze_balance_curve(spec)
    assert res["status"] == "fail"
    dr07s = [r for r in res["redlines"] if r["code"] == "DR-07"]
    assert dr07s and any(r["blocking"] for r in dr07s)
    assert any(r["code"] == "DR-07" for r in res["blocking_redlines"])


def test_n1_trivial_oneshot_fodder_non_horde_triggers_dr07_and_horde_exempt() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    spec = _healthy_action_spec()
    # All fodder enemies die in 1 hit (100% > 80%)
    spec["enemies"][0]["hp"] = 20.0
    spec["enemies"][1]["hp"] = 18.0
    res = analyze_balance_curve(spec)
    assert res["n1_enemy_tiers"]["trivial_oneshot_ratio"] > 0.80
    assert any(r["code"] == "DR-07" for r in res["redlines"])

    # In horde_mode, 1-hit fodder is intentional and should not trigger trivial-oneshot DR-07
    spec["horde_mode"] = True
    res_horde = analyze_balance_curve(spec)
    assert not any("一碰即碎" in r["detail"] for r in res_horde["redlines"])


# ---------------------------------------------------------------------------
# 3. N2: Weakpoint Breakpoints & Upgrade Breakpoint Efficiency
# ---------------------------------------------------------------------------


def test_n2_fake_weakpoint_and_ineffective_upgrade_trap_trigger_dr07() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    # Case A: Fake weakpoint 1.1x -> dmg 27.5 on 80 HP -> ceil(80/27.5)=3 vs body ceil(80/25)=4?
    # Use HP=76: body ceil(76/25)=4, weak 1.1x (27.5) -> ceil(76/27.5)=3; use HP=82: body ceil(82/25)=4, weak ceil(82/27.5)=3;
    # Use HP=90, dmg=25 -> body HTK=4; weak 1.1x (27.5) -> ceil(90/27.5)=4 (identical HTK_weak == HTK_body!)
    spec_fake = _healthy_action_spec()
    spec_fake["enemies"][0]["hp"] = 90.0
    spec_fake["enemies"][0]["weakpoint_mult"] = 1.1
    res_fake = analyze_balance_curve(spec_fake)
    grunt_n2 = {e["id"]: e for e in res_fake["n2_breakpoints"]["weakpoints"]}["grunt"]
    assert grunt_n2["htk_body"] == 4
    assert grunt_n2["htk_weak"] == 4
    assert grunt_n2["fake_weakpoint"] is True
    assert any(r["code"] == "DR-07" for r in res_fake["redlines"])

    # Case B: Ineffective +10% upgrade trap (< 50% steps change HTK on fodder)
    spec_trap = _healthy_action_spec()
    spec_trap["enemies"] = [spec_trap["enemies"][0]]  # 80 HP, dmg 25 -> HTK=4
    spec_trap["waves"] = [spec_trap["waves"][0]]
    # dmg=25 (HTK 4) -> 26 (HTK 4, useless) -> 26.5 (HTK 4, useless) -> 27 (HTK 3, 1/4=25% < 50%) -> 27.5 (HTK 3, useless)
    spec_trap["upgrades"] = [
        {"id": "t1", "name": "+4% 攻击", "damage_mult": 1.04},
        {"id": "t2", "name": "+6% 攻击", "damage_mult": 1.06},
        {"id": "t3", "name": "+8% 攻击", "damage_mult": 1.08},
        {"id": "t4", "name": "+10% 攻击", "damage_mult": 1.10},
    ]
    res_trap = analyze_balance_curve(spec_trap)
    assert res_trap["n2_breakpoints"]["upgrade_breakpoint_efficiency"] < 0.50
    assert any(r["code"] == "DR-07" for r in res_trap["redlines"])


# ---------------------------------------------------------------------------
# 4. N3: Player Tolerance TTD / Mistakes-to-Die
# ---------------------------------------------------------------------------


def test_n3_player_tolerance_and_instant_melt_blocking_dr07() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    # Healthy baseline: grunt 15 dmg vs 100 HP -> 7 hits (in [5, 9]); knight 35 dmg -> 3 hits (in [2, 4]), telegraph 0.7s >= 0.5s
    ok = analyze_balance_curve(_healthy_action_spec())
    ttd_map = {e["id"]: e for e in ok["n3_player_ttd"]["enemies"]}
    assert 5 <= ttd_map["grunt"]["mistakes_to_die"] <= 9
    assert 2 <= ttd_map["knight"]["mistakes_to_die"] <= 4
    assert ttd_map["knight"]["telegraph_ok"] is True

    # Untelegraphed 1-hit kill -> blocking DR-07
    spec_oneshot = _healthy_action_spec()
    spec_oneshot["enemies"][2]["enemy_damage"] = 120.0
    spec_oneshot["enemies"][2]["telegraph_s"] = 0.15
    res_os = analyze_balance_curve(spec_oneshot)
    assert res_os["status"] == "fail"
    assert any(r["code"] == "DR-07" and r["blocking"] for r in res_os["redlines"])

    # Instant melt < 1.0s (fast multi-hit beam: 40 dmg at 5 hits/s, telegraph 0.1s -> 3 hits in 0.5s < 1.0s)
    spec_melt = _healthy_action_spec()
    spec_melt["enemies"][1]["enemy_damage"] = 40.0
    spec_melt["enemies"][1]["attack_rate"] = 5.0
    spec_melt["enemies"][1]["telegraph_s"] = 0.1
    res_melt = analyze_balance_curve(spec_melt)
    assert res_melt["status"] == "fail"
    assert any(r["code"] == "DR-07" and r["blocking"] for r in res_melt["redlines"])


# ---------------------------------------------------------------------------
# 5. N4: Lanchester Concurrent Threat & Sawtooth Difficulty Curve
# ---------------------------------------------------------------------------


def test_n4_lanchester_sawtooth_steep_wall_and_monotonic_grind() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    # Verify Lanchester exponent difference: ranged (~1.35) scales faster than melee (~1.15)
    ok = analyze_balance_curve(_healthy_action_spec())
    n4 = ok["n4_difficulty_curve"]
    assert n4["has_empowerment_drop"] is True
    assert n4["max_empowerment_drop"] >= 0.12
    assert n4["max_wave_spike_ratio"] <= 0.45
    assert n4["max_monotonic_streak"] < 4

    # Steep wall (+55% jump -> warning DR-07; +85% jump -> blocking DR-07)
    spec_wall = _healthy_action_spec()
    spec_wall["waves"] = [
        {"wave": 1, "player_power": 100.0, "respite_s": 4.0, "spawns": [{"enemy_id": "grunt", "count": 3}]},
        {"wave": 2, "player_power": 100.0, "respite_s": 4.0, "spawns": [{"enemy_id": "grunt", "count": 5}]},  # ~+80%
    ]
    res_wall = analyze_balance_curve(spec_wall)
    assert res_wall["n4_difficulty_curve"]["max_wave_spike_ratio"] > 0.70
    assert any(r["code"] == "DR-07" and r["blocking"] for r in res_wall["redlines"])

    # Monotonic grind: >= 4 consecutive rising waves without relief
    spec_mono = _healthy_action_spec()
    spec_mono["waves"] = [
        {"wave": 1, "player_power": 100.0, "respite_s": 4.0, "spawns": [{"enemy_id": "grunt", "count": 3}]},
        {"wave": 2, "player_power": 100.0, "respite_s": 4.0, "spawns": [{"enemy_id": "grunt", "count": 4}]},
        {"wave": 3, "player_power": 100.0, "respite_s": 4.0, "spawns": [{"enemy_id": "grunt", "count": 5}]},
        {"wave": 4, "player_power": 100.0, "respite_s": 4.0, "spawns": [{"enemy_id": "grunt", "count": 6}]},
    ]
    res_mono = analyze_balance_curve(spec_mono)
    assert res_mono["n4_difficulty_curve"]["max_monotonic_streak"] >= 4
    assert any(r["code"] == "DR-07" for r in res_mono["redlines"])


# ---------------------------------------------------------------------------
# 6. N5 Fast/Slow Rhythm Contrast & N6 Hitstop Budget + FeedbackDirector 4 Tiers
# ---------------------------------------------------------------------------


def test_n5_rhythm_contrast_and_n6_hitstop_budget_and_four_tiers() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    ok = analyze_balance_curve(_healthy_action_spec())
    n5 = ok["n5_rhythm_contrast"]
    assert n5["fodder_ttk_p50_s"] <= 2.0
    assert 5.0 <= n5["elite_ttk_p50_s"] <= 10.0
    assert n5["contrast_ratio"] >= 2.5

    n6 = ok["n6_hitfeel_coupling"]
    assert n6["hitstop_ms_per_s"] == pytest.approx(2.5 * 60.0, abs=0.1)
    assert n6["within_budget"] is True
    tiers = n6["feedback_director_mapping"]
    assert [t["tier"] for t in tiers] == ["light", "medium", "heavy", "finisher"]
    assert any("弱点" in t["label"] or "破防" in t["label"] for t in tiers)
    assert any("终结" in t["label"] for t in tiers)

    # Exceeding 300ms/s hitstop budget (e.g. 6 attacks/s * 70ms = 420ms/s > 300ms/s) triggers DR-07
    spec_hs = _healthy_action_spec()
    spec_hs["player"]["attack_rate"] = 6.0
    spec_hs["player"]["hitstop_ms"] = 70.0
    res_hs = analyze_balance_curve(spec_hs)
    assert res_hs["n6_hitfeel_coupling"]["hitstop_ms_per_s"] == pytest.approx(420.0, abs=0.1)
    assert res_hs["n6_hitfeel_coupling"]["within_budget"] is False
    assert any(r["code"] == "DR-07" for r in res_hs["redlines"])


# ---------------------------------------------------------------------------
# 7. Narrative Exemption & SVG Rendering & CLI Full-Chain Integration
# ---------------------------------------------------------------------------


def test_narrative_genre_exempts_combat_ttk_checks() -> None:
    from design_eval.balance_curve import analyze_balance_curve

    res = analyze_balance_curve({"title": "Visual Novel", "genre": "narrative", "enemies": [], "waves": []})
    assert res["genre"] == "narrative"
    assert res["combat_applicable"] is False
    assert res["status"] == "not_applicable"
    assert res["redlines"] == []


def test_cli_balance_curve_score_playtest_telemetry_prescribe_and_report(tmp_path: Path) -> None:
    from design_eval.cli import main as cli_main

    # 1. balance-curve CLI with --svg and --out
    bad_spec = _healthy_action_spec()
    bad_spec["enemies"][0]["hp"] = 625.0  # sponge -> blocking DR-07
    bad_spec["player"]["attack_rate"] = 6.0
    bad_spec["player"]["hitstop_ms"] = 70.0  # hitstop overflow -> DR-07
    spec_path = tmp_path / "bal_spec.json"
    bal_out = tmp_path / "bal_out.json"
    svg_out = tmp_path / "bal_out.svg"
    spec_path.write_text(json.dumps(bad_spec, ensure_ascii=False), encoding="utf-8")

    rc = cli_main(["balance-curve", str(spec_path), "--svg", str(svg_out), "--out", str(bal_out)])
    assert rc == 0
    bal_doc = json.loads(bal_out.read_text(encoding="utf-8"))
    svg_text = svg_out.read_text(encoding="utf-8")
    assert bal_doc["subcommand"] == "balance-curve"
    assert any(r["code"] == "DR-07" for r in bal_doc["redlines"])
    assert "<svg" in svg_text and "</svg>" in svg_text and "HTK" in svg_text

    # 2. score --balance <bal.json>
    ev_path = TEMPLATES_DIR / "design-evidence.example.json"
    score_out = tmp_path / "score_bal.json"
    rc = cli_main(["score", str(ev_path), "--balance", str(bal_out), "--out", str(score_out)])
    assert rc == 0
    score_doc = json.loads(score_out.read_text(encoding="utf-8"))
    assert score_doc["status"] == "fail"
    assert any(r["code"] == "DR-07" for r in score_doc["redlines"])
    assert any(r["code"] == "DR-07" for r in score_doc["blocking_redlines"])

    # 3. score --from-playtest-metrics reading balance_telemetry & auto-attaching DR-07
    pt_metrics = {
        "genre": "action",
        "summary": {
            "first_success_p50_s": 8.0,
            "balance_telemetry": {
                "fodder_htk_p50": 18.0,
                "weakpoint_htk_p50": 18.0,
                "sponge_encounter_ratio": 0.65,
                "trivial_oneshot_ratio": 0.05,
                "wave_hazard_spike_max": 0.78,
                "instant_melt_death_ratio": 0.22,
                "hitstop_ms_per_s_p95": 380.0,
            },
        },
    }
    pt_metrics_path = tmp_path / "pt_metrics.json"
    pt_metrics_path.write_text(json.dumps(pt_metrics, ensure_ascii=False), encoding="utf-8")
    pt_score_out = tmp_path / "pt_score.json"
    rc = cli_main(["score", "--from-playtest-metrics", str(pt_metrics_path), "--out", str(pt_score_out)])
    assert rc == 0
    pt_score_doc = json.loads(pt_score_out.read_text(encoding="utf-8"))
    dr07_from_pt = [r for r in pt_score_doc["redlines"] if r["code"] == "DR-07"]
    assert dr07_from_pt and any(r["blocking"] for r in dr07_from_pt)

    # 4. prescribe generating quantitative DR-07 formulas + game-hit-feel-add linkage
    rx_dir = tmp_path / "rx"
    rc = cli_main([
        "prescribe",
        "--design-score", str(score_out),
        "--playtest-metrics", str(pt_metrics_path),
        "--out-dir", str(rx_dir),
    ])
    assert rc == 0
    rx_doc = json.loads((rx_dir / "design-prescriptions.json").read_text(encoding="utf-8"))
    advice_md = (rx_dir / "design-advice.md").read_text(encoding="utf-8")
    dr07_rxs = [p for p in rx_doc["prescriptions"] if "DR-07" in (p.get("redlines") or [])]
    assert dr07_rxs, "prescribe must emit at least one prescription tagged with DR-07"
    combined_txt = json.dumps(dr07_rxs, ensure_ascii=False) + "\n" + advice_md
    assert "game-hit-feel-add" in combined_txt
    assert "HTK" in combined_txt and "300" in combined_txt

    # 5. report --balance <bal.json>
    rep_out = tmp_path / "report.md"
    rc = cli_main([
        "report",
        "--design-score", str(score_out),
        "--balance", str(bal_out),
        "--prescriptions", str(rx_dir / "design-prescriptions.json"),
        "--out", str(rep_out),
    ])
    assert rc == 0
    rep_md = rep_out.read_text(encoding="utf-8")
    assert "DR-07" in rep_md and "HTK" in rep_md
