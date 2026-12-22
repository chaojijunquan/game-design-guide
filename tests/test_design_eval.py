#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive TDD test suite for game-design-guide (`tools/design_eval`)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
DATA_DIR = REPO_ROOT / "data"
CONFIGS_DIR = REPO_ROOT / "configs"
TEMPLATES_DIR = REPO_ROOT / "templates"
FIXTURE_DIR = REPO_ROOT / "fixtures" / "arena-dodge-playtest-sample"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


# ---------------------------------------------------------------------------
# 1. Single-source Rules JSON & Schema Integrity (4 tests)
# ---------------------------------------------------------------------------


def test_rules_json_weights_and_structure() -> None:
    from design_eval.schema import (
        ALL_DIMS,
        DESIGN_WEIGHTS,
        EVIDENCE_CAPS,
        REDLINE_IDS,
        load_rules_json,
        validate_rules_integrity,
    )

    rules = load_rules_json()
    validate_rules_integrity(rules)

    assert rules["version"] == "1.0"
    assert rules["scoring_version"] == "design-v1.0-fun-first"
    assert rules["ai_cap"] == 4.5
    assert len(ALL_DIMS) == 8
    assert sum(DESIGN_WEIGHTS.values()) == 100
    assert DESIGN_WEIGHTS == {
        "F1": 15,
        "F2": 15,
        "F3": 10,
        "F4": 15,
        "F5": 15,
        "F6": 10,
        "F7": 10,
        "F8": 10,
    }
    assert rules["dimensions"]["F3"]["handles_p0"] is True
    assert EVIDENCE_CAPS == {"E3": 5.0, "E2": 4.5, "E1": 3.5, "E0": None}
    assert set(REDLINE_IDS) == {"DR-01", "DR-02", "DR-03", "DR-04", "DR-05", "DR-06", "DR-07"}
    assert set(rules["genres"].keys()) == {
        "action",
        "platformer",
        "shooter",
        "card-rpg",
        "tower-defense",
        "management",
        "survival-crafting",
        "puzzle",
        "narrative",
        "pvp-party",
    }
    assert set(rules["five_repo_routing"].keys()) == {
        "game-design-guide",
        "game-dev-guide",
        "game-hit-feel-guide",
        "game-ui-guide",
        "game-playtest-guide",
        "game-vfx-guide",
        "game-aesthetics-guide",
        "game-painterly-chibi-3d-guide",
    }


def test_round_half_up() -> None:
    from design_eval.schema import round_half_up

    assert round_half_up(2.675, 2) == 2.68
    assert round_half_up(4.445, 2) == 4.45
    assert round_half_up(3.5, 0) == 4.0
    assert round_half_up(None, 2) is None


def test_load_yaml_configs_with_extends() -> None:
    from design_eval.schema import load_config

    cfg = load_config(CONFIGS_DIR / "genre-card-rpg.yaml")
    assert cfg["genre"] == "card-rpg"
    assert cfg["ai_cap"] == 4.5
    assert cfg["thresholds"]["min_keystone_ratio"] == 0.40
    assert cfg["thresholds"]["dominant_block_share"] == 0.80


def test_template_files_are_valid_json() -> None:
    expected = [
        "design-brief.example.json",
        "loop-spec.example.json",
        "choice-table.example.json",
        "economy-graph.example.json",
        "pacing-timeline.example.json",
        "design-evidence.example.json",
    ]
    for name in expected:
        doc = json.loads((TEMPLATES_DIR / name).read_text(encoding="utf-8"))
        assert isinstance(doc, dict)


# ---------------------------------------------------------------------------
# 2. brief Subcommand & Module (5 tests)
# ---------------------------------------------------------------------------


def test_brief_valid_example_passes() -> None:
    from design_eval.brief import audit_brief

    doc = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    res = audit_brief(doc)
    assert res["status"] == "pass"
    assert res["blocking_redlines"] == []
    assert res["mda_target_count"] == 3
    assert res["elegance_ratio"] == 2.25
    assert res["concentric_loops_complete"] is True


def test_brief_mda_too_many_targets_triggers_dr01() -> None:
    from design_eval.brief import audit_brief

    doc = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    doc["mda"]["secondary"] = ["Expression", "Narrative"]
    res = audit_brief(doc)
    assert res["status"] == "fail"
    assert "DR-01" in [r["code"] for r in res["redlines"]]


def test_brief_mda_conflict_pair_triggers_dr01() -> None:
    from design_eval.brief import audit_brief

    doc = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    doc["mda"]["primary"] = ["Challenge", "Submission"]
    doc["mda"]["secondary"] = []
    doc["mda"]["explicit_mode_separation"] = False
    res = audit_brief(doc)
    assert res["status"] == "fail"
    assert "DR-01" in [r["code"] for r in res["redlines"]]


def test_brief_mechanic_contradiction_triggers_dr01() -> None:
    from design_eval.brief import audit_brief

    doc = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    doc["mda"]["mechanics_to_aesthetics"].append(
        {
            "mechanic": "强制 60 秒倒计时催促",
            "dynamic": "制造焦虑压迫",
            "aesthetic": "Challenge",
            "supports_target": False,
            "conflicts_with": ["Expression"],
        }
    )
    res = audit_brief(doc)
    assert res["status"] == "fail"
    assert "DR-01" in [r["code"] for r in res["redlines"]]


def test_brief_cli_require_pass_exit_code_2(tmp_path: Path) -> None:
    from design_eval.cli import main as cli_main

    bad_brief = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    bad_brief["mda"]["primary"] = ["Challenge", "Submission"]
    bad_path = tmp_path / "bad_brief.json"
    bad_path.write_text(json.dumps(bad_brief, ensure_ascii=False), encoding="utf-8")
    out_path = tmp_path / "out.json"

    rc_fail = cli_main(["brief", str(bad_path), "--require-pass", "--out", str(out_path)])
    assert rc_fail == 2
    assert json.loads(out_path.read_text(encoding="utf-8"))["status"] == "fail"

    rc_ok = cli_main(
        ["brief", str(TEMPLATES_DIR / "design-brief.example.json"), "--require-pass", "--out", str(out_path)]
    )
    assert rc_ok == 0


# ---------------------------------------------------------------------------
# 3. loop-audit Subcommand & Module (4 tests)
# ---------------------------------------------------------------------------


def test_loop_audit_valid_example_passes() -> None:
    from design_eval.loop_audit import audit_loop

    doc = json.loads((TEMPLATES_DIR / "loop-spec.example.json").read_text(encoding="utf-8"))
    res = audit_loop(doc)
    assert res["status"] == "pass"
    assert res["atomic_loop_complete"] is True
    assert res["max_unchunked_concepts_30s"] == 2
    assert res["four_step_coverage"] == 1.0
    assert res["elegance_ratio"] == 2.25
    assert res["redlines"] == []


def test_loop_audit_cognitive_overload_triggers_dr04() -> None:
    from design_eval.loop_audit import audit_loop

    doc = json.loads((TEMPLATES_DIR / "loop-spec.example.json").read_text(encoding="utf-8"))
    doc["onboarding_windows"][0]["new_concepts"] = ["移动", "冲刺", "格挡", "连击槽", "装备词条"]
    res = audit_loop(doc)
    assert "DR-04" in [r["code"] for r in res["redlines"]]
    assert res["max_unchunked_concepts_30s"] == 5


def test_loop_audit_text_wall_triggers_dr04() -> None:
    from design_eval.loop_audit import audit_loop

    doc = json.loads((TEMPLATES_DIR / "loop-spec.example.json").read_text(encoding="utf-8"))
    doc["onboarding_windows"][0]["interactive"] = False
    doc["onboarding_windows"][0]["tutorial_words"] = 120
    res = audit_loop(doc)
    assert "DR-04" in [r["code"] for r in res["redlines"]]


def test_loop_audit_incomplete_atomic_loop_and_low_elegance() -> None:
    from design_eval.loop_audit import audit_loop

    doc = json.loads((TEMPLATES_DIR / "loop-spec.example.json").read_text(encoding="utf-8"))
    doc["atomic_loop"]["feedback"] = ""
    doc["atomic_loop"]["pattern_update"] = ""
    doc["elegance"] = {"core_rules_count": 10, "emergent_interactions_count": 6}
    res = audit_loop(doc)
    assert res["atomic_loop_complete"] is False
    assert set(res["missing_atomic_stages"]) == {"feedback", "pattern_update"}
    assert res["elegance_ratio"] == 0.6
    assert "DR-05" in [r["code"] for r in res["redlines"]]


# ---------------------------------------------------------------------------
# 4. choice-audit Subcommand & Module (5 tests)
# ---------------------------------------------------------------------------


def test_choice_audit_valid_example_passes() -> None:
    from design_eval.choice_audit import audit_choices

    doc = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    res = audit_choices(doc)
    assert res["status"] == "pass"
    assert res["redlines"] == []
    assert res["decision_audits"][0]["normalized_entropy"] >= 0.95
    assert res["upgrade_audit"]["keystone_ratio"] >= 0.60
    assert res["upgrade_audit"]["synergy_connectivity"] > 0.5


def test_choice_audit_dominant_warn_65_to_80() -> None:
    from design_eval.choice_audit import audit_choices

    doc = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    opts = doc["decision_points"][0]["options"]
    opts[0]["pick_rate"] = 0.72
    opts[1]["pick_rate"] = 0.16
    opts[2]["pick_rate"] = 0.12
    res = audit_choices(doc)
    assert "DR-02" not in [r["code"] for r in res["redlines"]]
    assert any("支配" in w or "65%" in w for w in res["warnings"])


def test_choice_audit_dominant_block_over_80_triggers_dr02() -> None:
    from design_eval.choice_audit import audit_choices

    doc = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    opts = doc["decision_points"][0]["options"]
    opts[0]["pick_rate"] = 0.86
    opts[1]["pick_rate"] = 0.09
    opts[2]["pick_rate"] = 0.05
    res = audit_choices(doc)
    assert res["status"] == "fail"
    assert "DR-02" in [r["code"] for r in res["redlines"]]


def test_choice_audit_missing_triangularity_or_dominated_option() -> None:
    from design_eval.choice_audit import audit_choices

    doc = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    doc["decision_points"][0]["options"][2]["cost_or_risk"] = ""
    doc["decision_points"][0]["options"][2]["dominated_by"] = "OPT-GRAZE-NOVA"
    res = audit_choices(doc)
    assert "DR-02" in [r["code"] for r in res["redlines"]]
    assert res["decision_audits"][0]["triangularity_ok"] is False


def test_choice_audit_stat_filler_bloat_triggers_dr05() -> None:
    from design_eval.choice_audit import audit_choices

    doc = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    doc["upgrades"] = [
        {"id": f"S{i}", "name": f"攻击 +{i*5}%", "kind": "stat_filler", "tags": ["dmg"], "synergy_targets": [], "alters_decision_space": False}
        for i in range(1, 6)
    ] + [
        {"id": "K1", "name": "分裂箭", "kind": "keystone", "tags": ["split"], "synergy_targets": [], "alters_decision_space": True}
    ]
    res = audit_choices(doc)
    assert "DR-05" in [r["code"] for r in res["redlines"]]
    assert res["upgrade_audit"]["stat_filler_ratio"] > 0.70


# ---------------------------------------------------------------------------
# 5. economy-sim Subcommand & Module (5 tests)
# ---------------------------------------------------------------------------


def test_economy_sim_deterministic_seed() -> None:
    from design_eval.economy_sim import simulate_economy

    doc = json.loads((TEMPLATES_DIR / "economy-graph.example.json").read_text(encoding="utf-8"))
    r1 = simulate_economy(doc, turns=25, runs=80, seed=123)
    r2 = simulate_economy(doc, turns=25, runs=80, seed=123)
    assert r1 == r2


def test_economy_sim_healthy_example_passes() -> None:
    from design_eval.economy_sim import simulate_economy

    doc = json.loads((TEMPLATES_DIR / "economy-graph.example.json").read_text(encoding="utf-8"))
    res = simulate_economy(doc, turns=30, runs=120, seed=42)
    assert res["status"] == "pass"
    assert res["deadlock_rate"] < 0.15
    assert res["arbitrage_loops"] == []
    assert "energy" in res["pool_summaries"]
    assert len(res["pool_summaries"]["energy"]["p50_trajectory"]) == 31


def test_economy_sim_deadlock_triggers_dr03() -> None:
    from design_eval.economy_sim import simulate_economy

    graph = {
        "genre": "action",
        "pools": [{"id": "energy", "initial": 15.0, "min": 0.0, "max": 100.0, "critical_for_action": True}],
        "sources": [{"id": "s1", "to": "energy", "rate": 2.0, "variance": 0.5}],
        "drains": [{"id": "d1", "from": "energy", "rate": 12.0, "variance": 1.0, "required": True}],
        "converters": [],
        "feedback_edges": [],
    }
    res = simulate_economy(graph, turns=20, runs=60, seed=7)
    assert res["status"] == "fail"
    assert res["deadlock_rate"] >= 0.90
    assert "DR-03" in [r["code"] for r in res["redlines"]]


def test_economy_sim_runaway_snowball_triggers_dr03() -> None:
    from design_eval.economy_sim import simulate_economy

    graph = {
        "genre": "management",
        "pools": [{"id": "gold", "initial": 10.0, "min": 0.0, "max": 100000.0, "critical_for_action": True}],
        "sources": [{"id": "interest", "to": "gold", "rate": 10.0, "variance": 0.0}],
        "drains": [],
        "converters": [],
        "feedback_edges": [
            {"id": "snowball", "source_pool": "gold", "target_node": "interest", "polarity": "positive", "gain": 0.35, "threshold": 0.0}
        ],
    }
    res = simulate_economy(graph, turns=20, runs=50, seed=9)
    assert res["status"] == "fail"
    assert res["max_inflation_ratio"] > 5.0
    assert "DR-03" in [r["code"] for r in res["redlines"]]


def test_economy_sim_arbitrage_cycle_triggers_dr03() -> None:
    from design_eval.economy_sim import simulate_economy

    graph = {
        "genre": "card-rpg",
        "pools": [
            {"id": "gold", "initial": 50.0, "min": 0.0, "max": 10000.0, "critical_for_action": True},
            {"id": "gems", "initial": 50.0, "min": 0.0, "max": 10000.0, "critical_for_action": False},
        ],
        "sources": [],
        "drains": [],
        "converters": [
            {"id": "c1", "from": "gold", "to": "gems", "cost": 10.0, "output": 20.0, "rate_limit": 2},
            {"id": "c2", "from": "gems", "to": "gold", "cost": 10.0, "output": 20.0, "rate_limit": 2},
        ],
        "feedback_edges": [],
    }
    res = simulate_economy(graph, turns=10, runs=20, seed=5)
    assert res["status"] == "fail"
    assert len(res["arbitrage_loops"]) >= 1
    assert "DR-03" in [r["code"] for r in res["redlines"]]


# ---------------------------------------------------------------------------
# 6. pacing-curve Subcommand & Module (5 tests)
# ---------------------------------------------------------------------------


def test_pacing_curve_healthy_example_passes_and_emits_svg() -> None:
    from design_eval.pacing_curve import analyze_pacing, render_pacing_svg

    doc = json.loads((TEMPLATES_DIR / "pacing-timeline.example.json").read_text(encoding="utf-8"))
    res = analyze_pacing(doc)
    assert res["status"] == "pass"
    assert res["redlines"] == []
    assert 0.15 <= res["relief_ratio"] <= 0.25
    assert res["max_continuous_high_pressure_s"] <= 120.0
    assert res["dead_wait_ratio"] == 0.0
    assert res["persona_gradient"]["monotonic_ok"] is True

    svg = render_pacing_svg(doc, res)
    assert svg.startswith("<svg")
    assert "</svg>" in svg


def test_pacing_curve_slow_hook_triggers_dr06() -> None:
    from design_eval.pacing_curve import analyze_pacing

    doc = json.loads((TEMPLATES_DIR / "pacing-timeline.example.json").read_text(encoding="utf-8"))
    doc["first_feedback_hook_s"] = 28.0
    res = analyze_pacing(doc)
    assert "DR-06" in [r["code"] for r in res["redlines"]]


def test_pacing_curve_continuous_high_pressure_triggers_dr06() -> None:
    from design_eval.pacing_curve import analyze_pacing

    doc = {
        "genre": "action",
        "first_feedback_hook_s": 8.0,
        "total_duration_s": 180.0,
        "segments": [
            {"start_s": 0, "end_s": 15, "phase": "hook", "intensity": 40, "label": "hook"},
            {"start_s": 15, "end_s": 165, "phase": "peak", "intensity": 88, "label": "endless grind"},
            {"start_s": 165, "end_s": 180, "phase": "relief", "intensity": 20, "label": "end"},
        ],
    }
    res = analyze_pacing(doc)
    assert res["max_continuous_high_pressure_s"] == 150.0
    assert "DR-06" in [r["code"] for r in res["redlines"]]


def test_pacing_curve_dead_wait_over_15pct_triggers_dr06() -> None:
    from design_eval.pacing_curve import analyze_pacing

    doc = {
        "genre": "action",
        "first_feedback_hook_s": 8.0,
        "total_duration_s": 200.0,
        "segments": [
            {"start_s": 0, "end_s": 15, "phase": "hook", "intensity": 35, "label": "hook"},
            {"start_s": 15, "end_s": 80, "phase": "peak", "intensity": 75, "label": "wave 1"},
            {"start_s": 80, "end_s": 120, "phase": "dead_wait", "intensity": 5, "label": "empty wait"},
            {"start_s": 120, "end_s": 170, "phase": "peak", "intensity": 85, "label": "wave 2"},
            {"start_s": 170, "end_s": 200, "phase": "relief", "intensity": 20, "label": "shop"},
        ],
    }
    res = analyze_pacing(doc)
    assert res["dead_wait_ratio"] == 0.2
    assert "DR-06" in [r["code"] for r in res["redlines"]]


def test_pacing_curve_inverted_persona_gradient_warns() -> None:
    from design_eval.pacing_curve import analyze_pacing

    doc = json.loads((TEMPLATES_DIR / "pacing-timeline.example.json").read_text(encoding="utf-8"))
    doc["personas"] = {
        "novice": {"win_rate": 0.65, "runs": 10},
        "mid": {"win_rate": 0.40, "runs": 10},
        "skilled": {"win_rate": 0.30, "runs": 10},
        "learner": {"win_rate": 0.50, "runs": 10},
    }
    res = analyze_pacing(doc)
    assert res["persona_gradient"]["monotonic_ok"] is False
    assert len(res["warnings"]) >= 1


# ---------------------------------------------------------------------------
# 7. score Subcommand & Module (5 tests)
# ---------------------------------------------------------------------------


def test_score_ai_cap_4_5_without_calibration() -> None:
    from design_eval.schema import ALL_DIMS
    from design_eval.scorer import score_design

    payload = {
        "genre": "action",
        "calibrated": False,
        "dimensions": {d: {"score": 5.0, "evidence": "E3"} for d in ALL_DIMS},
    }
    res = score_design(payload)
    assert res["weighted"]["total"] == 4.5
    assert res["ai_capped"] is True
    for d in ALL_DIMS:
        assert res["dimensions"][d]["effective_score"] == 4.5


def test_score_human_calibration_unlocks_5_0() -> None:
    from design_eval.schema import ALL_DIMS
    from design_eval.scorer import score_design

    payload = {
        "genre": "action",
        "calibrated": True,
        "human_playtesters": 3,
        "dimensions": {d: {"score": 5.0, "evidence": "E3"} for d in ALL_DIMS},
    }
    res = score_design(payload)
    assert res["weighted"]["total"] == 5.0
    assert res["ai_capped"] is False


def test_score_evidence_caps_e1_e2_e3() -> None:
    from design_eval.scorer import score_design

    payload = {
        "genre": "action",
        "calibrated": True,
        "dimensions": {
            "F1": {"score": 5.0, "evidence": "E1"},
            "F2": {"score": 5.0, "evidence": "E2"},
            "F3": {"score": 5.0, "evidence": "E3"},
            "F4": {"score": 4.0, "evidence": "E3"},
            "F5": {"score": 4.0, "evidence": "E3"},
            "F6": {"score": 4.0, "evidence": "E3"},
            "F7": {"score": 4.0, "evidence": "E3"},
            "F8": {"score": 4.0, "evidence": "E3"},
        },
    }
    res = score_design(payload)
    assert res["dimensions"]["F1"]["effective_score"] == 3.5
    assert res["dimensions"]["F2"]["effective_score"] == 4.5
    assert res["dimensions"]["F3"]["effective_score"] == 5.0


def test_score_honest_untested_renormalization() -> None:
    from design_eval.scorer import score_design

    payload = {
        "genre": "action",
        "calibrated": False,
        "dimensions": {
            "F1": {"score": 4.0, "evidence": "E2"},
            "F2": {"score": None, "evidence": "E0"},
            "F3": {"score": 4.0, "evidence": "E2"},
            "F4": {"score": 4.0, "evidence": "E2"},
            "F5": {"score": 4.0, "evidence": "E2"},
            "F6": {"score": 4.0, "evidence": "E2"},
            "F7": {"score": 4.0, "evidence": "E2"},
            "F8": {"score": None, "evidence": "E0"},
        },
    }
    res = score_design(payload)
    assert res["dimensions"]["F2"]["effective_score"] is None
    assert res["dimensions"]["F8"]["effective_score"] is None
    assert res["weighted"]["complete"] is False
    assert res["weighted"]["total"] is None
    assert res["weighted"]["partial_renormalized"] == 4.0
    assert res["weighted"]["tested_weight"] == 75
    assert res["status"] == "untested"


def test_score_aggregates_blocking_redlines() -> None:
    from design_eval.schema import ALL_DIMS
    from design_eval.scorer import score_design

    payload = {
        "genre": "action",
        "calibrated": False,
        "dimensions": {d: {"score": 4.2, "evidence": "E2"} for d in ALL_DIMS},
    }
    choice_audit_bad = {
        "redlines": [{"code": "DR-02", "severity": "P0", "blocking": True, "detail": "dominant 88%"}]
    }
    res = score_design(payload, audit_reports=[choice_audit_bad])
    assert res["status"] == "fail"
    assert "DR-02" in [r["code"] for r in res["blocking_redlines"]]


# ---------------------------------------------------------------------------
# 8. prescribe, tasks, report, route & End-to-End CLI (8 tests)
# ---------------------------------------------------------------------------


def test_prescribe_from_playtest_fixtures_produces_prescriptions_and_md() -> None:
    from design_eval.prescribe import build_prescriptions, render_advice_markdown

    merged = json.loads((FIXTURE_DIR / "merged.json").read_text(encoding="utf-8"))
    metrics = json.loads((FIXTURE_DIR / "metrics.json").read_text(encoding="utf-8"))
    findings = json.loads((FIXTURE_DIR / "findings.json").read_text(encoding="utf-8"))
    video = json.loads((FIXTURE_DIR / "video-score.json").read_text(encoding="utf-8"))

    res = build_prescriptions(
        playtest_scores=merged,
        playtest_metrics=metrics,
        playtest_findings=findings,
        playtest_video=video,
        genre="action",
    )
    items = res["prescriptions"]
    assert len(items) >= 6

    repos_hit = {it["five_repo_route"]["repo"] for it in items}
    assert "game-design-guide" in repos_hit
    assert "game-hit-feel-guide" in repos_hit
    assert "game-ui-guide" in repos_hit

    design_items = [it for it in items if it["five_repo_route"]["repo"] == "game-design-guide"]
    assert len(design_items) >= 5
    all_lenses = {lens["name"] for it in design_items for lens in it["theory_lenses"]}
    assert {"Koster", "Schell", "Sid Meier", "Hodent"}.issubset(all_lenses)

    for it in design_items:
        assert it["id"].startswith("GD")
        assert len(it["mechanism_changes"]) >= 1
        assert it["numeric_starting_band"]
        assert len(it["side_effect_guardrails"]) >= 1
        assert it["minimal_greybox_experiment"]["metric"]
        assert it["evidence_status"] in {"confirmed", "assumed", "unknown"}

    md = render_advice_markdown(res)
    assert "# 游戏设计诊断与改造处方" in md
    assert "Koster" in md or "Schell" in md
    assert "game-hit-feel-guide" in md


def test_prescribe_from_design_score_only() -> None:
    from design_eval.prescribe import build_prescriptions
    from design_eval.scorer import score_design

    payload = {
        "genre": "management",
        "calibrated": False,
        "dimensions": {
            "F1": {"score": 4.2, "evidence": "E2"},
            "F2": {"score": 4.1, "evidence": "E2"},
            "F3": {"score": 3.0, "evidence": "E2", "note": "核心经营规则与休闲定位冲突"},
            "F4": {"score": 3.2, "evidence": "E2"},
            "F5": {"score": 4.0, "evidence": "E2"},
            "F6": {"score": 4.0, "evidence": "E2"},
            "F7": {"score": 4.1, "evidence": "E2"},
            "F8": {"score": 2.5, "evidence": "E2", "note": "后期金币通胀 8 倍无消耗漏"},
        },
    }
    ds = score_design(payload)
    res = build_prescriptions(design_score=ds, genre="management")
    design_dims = {d for it in res["prescriptions"] for d in it["design_dims"]}
    assert {"F3", "F4", "F8"}.issubset(design_dims)


def test_prescribe_genre_aware_differentiation() -> None:
    from design_eval.prescribe import build_prescriptions

    base_scores = {
        "dimensions": {
            "D6": {"effective_score": 2.6, "evidence_level": "E2"},
            "D8": {"effective_score": 2.8, "evidence_level": "E2"},
        }
    }
    act = build_prescriptions(playtest_scores=base_scores, genre="action")
    card = build_prescriptions(playtest_scores=base_scores, genre="card-rpg")
    act_text = " ".join(c for it in act["prescriptions"] for c in it["mechanism_changes"])
    card_text = " ".join(c for it in card["prescriptions"] for c in it["mechanism_changes"])
    assert act_text != card_text
    assert "牌" in card_text or "费用" in card_text or "抽牌" in card_text


def test_tasks_generates_gd_cards_with_tristate_and_no_overwrite(tmp_path: Path) -> None:
    from design_eval.prescribe import build_prescriptions
    from design_eval.tasks import generate_task_cards

    merged = json.loads((FIXTURE_DIR / "merged.json").read_text(encoding="utf-8"))
    findings = json.loads((FIXTURE_DIR / "findings.json").read_text(encoding="utf-8"))
    presc = build_prescriptions(playtest_scores=merged, playtest_findings=findings, genre="action")

    out_dir = tmp_path / "tasks"
    r1 = generate_task_cards(presc, out_dir)
    assert len(r1["written"]) >= 4
    first_card = Path(r1["written"][0])
    assert first_card.name == "GD01.md"
    content = first_card.read_text(encoding="utf-8")
    assert "confirmed" in content and "assumed" in content and "unknown" in content
    assert "最小灰盒验证实验" in content

    # Second run without --force skips existing files
    r2 = generate_task_cards(presc, out_dir, force=False)
    assert r2["written"] == []
    assert len(r2["skipped"]) == len(r1["written"])

    # Third run with --force overwrites
    r3 = generate_task_cards(presc, out_dir, force=True)
    assert len(r3["written"]) == len(r1["written"])


def test_report_generates_fixed_8_sections() -> None:
    from design_eval.prescribe import build_prescriptions
    from design_eval.report import generate_report
    from design_eval.scorer import score_design

    ev = json.loads((TEMPLATES_DIR / "design-evidence.example.json").read_text(encoding="utf-8"))
    ds = score_design(ev)
    merged = json.loads((FIXTURE_DIR / "merged.json").read_text(encoding="utf-8"))
    presc = build_prescriptions(playtest_scores=merged, design_score=ds, genre="action")

    md = generate_report(design_score=ds, prescriptions=presc)
    for idx in range(1, 9):
        assert f"## {idx}." in md


def test_route_subcommand_five_repos() -> None:
    from design_eval.prescribe import route_five_repos

    r_hit = route_five_repos(dims=["D3"])
    assert r_hit["primary_repo"] == "game-hit-feel-guide"

    r_ui = route_five_repos(dims=["D11A.A5"])
    assert r_ui["primary_repo"] == "game-ui-guide"

    r_dev = route_five_repos(dims=["D12"], finding_type="B")
    assert r_dev["primary_repo"] == "game-dev-guide"

    r_des = route_five_repos(dims=["D6"], finding_type="P0")
    assert r_des["primary_repo"] == "game-design-guide"

    r_pt = route_five_repos(keywords=["真人校准", "放行门禁"])
    assert r_pt["primary_repo"] == "game-playtest-guide"
    assert r_pt["matched"] is True


def test_route_covers_art_vfx_and_flags_no_match() -> None:
    from design_eval.prescribe import route_five_repos

    for sub in ("A1", "A2", "A3", "A6"):
        assert route_five_repos(dims=[f"D11A.{sub}"])["primary_repo"] == "game-aesthetics-guide"
    assert route_five_repos(dims=["D11A.A4"])["primary_repo"] == "game-hit-feel-guide"
    assert route_five_repos(keywords=["特效太花", "糊屏"])["primary_repo"] == "game-vfx-guide"
    assert route_five_repos(keywords=["画风不统一"])["primary_repo"] == "game-aesthetics-guide"
    assert route_five_repos(keywords=["绘本 Q 版草海"])["primary_repo"] == "game-painterly-chibi-3d-guide"
    assert route_five_repos(keywords=["今天天气"])["matched"] is False


def test_route_target_skills_belong_to_their_repo() -> None:
    from design_eval.schema import load_rules_json

    prefixes = {
        "game-dev-guide": "game-dev-",
        "game-painterly-chibi-3d-guide": "painterly-chibi-3d-",
    }
    for repo, meta in load_rules_json()["five_repo_routing"].items():
        prefix = prefixes.get(repo, repo[: -len("guide")])
        assert meta["target_skills"] and all(s.startswith(prefix) for s in meta["target_skills"]), repo


def test_cli_all_10_subcommands_support_out_and_self_test(tmp_path: Path) -> None:
    from design_eval.cli import main as cli_main

    assert cli_main(["--self-test"]) == 0

    b_out = tmp_path / "brief.json"
    assert cli_main(["brief", str(TEMPLATES_DIR / "design-brief.example.json"), "--out", str(b_out)]) == 0
    assert b_out.is_file()

    l_out = tmp_path / "loop.json"
    assert cli_main(["loop-audit", str(TEMPLATES_DIR / "loop-spec.example.json"), "--out", str(l_out)]) == 0
    assert l_out.is_file()

    c_out = tmp_path / "choice.json"
    assert cli_main(["choice-audit", str(TEMPLATES_DIR / "choice-table.example.json"), "--out", str(c_out)]) == 0
    assert c_out.is_file()

    e_out = tmp_path / "econ.json"
    assert (
        cli_main(
            [
                "economy-sim",
                str(TEMPLATES_DIR / "economy-graph.example.json"),
                "--turns",
                "15",
                "--runs",
                "40",
                "--seed",
                "42",
                "--out",
                str(e_out),
            ]
        )
        == 0
    )
    assert e_out.is_file()

    p_out = tmp_path / "pacing.json"
    p_svg = tmp_path / "pacing.svg"
    assert (
        cli_main(
            [
                "pacing-curve",
                str(TEMPLATES_DIR / "pacing-timeline.example.json"),
                "--svg",
                str(p_svg),
                "--out",
                str(p_out),
            ]
        )
        == 0
    )
    assert p_out.is_file() and p_svg.is_file()

    s_out = tmp_path / "score.json"
    assert (
        cli_main(
            [
                "score",
                str(TEMPLATES_DIR / "design-evidence.example.json"),
                "--brief",
                str(b_out),
                "--loop",
                str(l_out),
                "--choice",
                str(c_out),
                "--economy",
                str(e_out),
                "--pacing",
                str(p_out),
                "--out",
                str(s_out),
            ]
        )
        == 0
    )
    assert s_out.is_file()

    pr_dir = tmp_path / "presc"
    assert (
        cli_main(
            [
                "prescribe",
                "--playtest-scores",
                str(FIXTURE_DIR / "merged.json"),
                "--playtest-metrics",
                str(FIXTURE_DIR / "metrics.json"),
                "--playtest-findings",
                str(FIXTURE_DIR / "findings.json"),
                "--playtest-video",
                str(FIXTURE_DIR / "video-score.json"),
                "--design-score",
                str(s_out),
                "--genre",
                "action",
                "--out-dir",
                str(pr_dir),
            ]
        )
        == 0
    )
    assert (pr_dir / "design-prescriptions.json").is_file()
    assert (pr_dir / "design-advice.md").is_file()

    t_dir = tmp_path / "cards"
    assert (
        cli_main(
            ["tasks", str(pr_dir / "design-prescriptions.json"), "--out", str(t_dir)]
        )
        == 0
    )
    assert (t_dir / "GD01.md").is_file()

    rep_out = tmp_path / "report.md"
    assert (
        cli_main(
            [
                "report",
                "--design-score",
                str(s_out),
                "--prescriptions",
                str(pr_dir / "design-prescriptions.json"),
                "--out",
                str(rep_out),
            ]
        )
        == 0
    )
    assert rep_out.is_file()

    rt_out = tmp_path / "route.json"
    assert cli_main(["route", "--dims", "D3,D6", "--finding-type", "P0", "--out", str(rt_out)]) == 0
    assert rt_out.is_file()


def test_bundled_single_file_cli_runs_standalone(tmp_path: Path) -> None:
    bundle_script = TOOLS_DIR / "bundle_skill_cli.py"
    bundled_cli = tmp_path / "standalone_dir" / "design_eval_cli.py"
    bundled_cli.parent.mkdir(parents=True, exist_ok=True)

    res_bundle = subprocess.run(
        [sys.executable, "-B", str(bundle_script), "--out", str(bundled_cli)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_bundle.returncode == 0, res_bundle.stderr
    assert bundled_cli.is_file()

    # Run standalone in a completely isolated working directory without repo data/
    iso_dir = tmp_path / "isolated"
    iso_dir.mkdir()
    copied_cli = iso_dir / "design_eval_cli.py"
    shutil.copy2(bundled_cli, copied_cli)

    res_self = subprocess.run(
        [sys.executable, "-B", str(copied_cli), "--self-test"],
        cwd=str(iso_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_self.returncode == 0, res_self.stderr + res_self.stdout
    assert "SELF-TEST OK" in res_self.stdout

    # Also run prescribe standalone using copied fixture
    out_dir = iso_dir / "out"
    res_presc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(copied_cli),
            "prescribe",
            "--playtest-scores",
            str(FIXTURE_DIR / "merged.json"),
            "--genre",
            "action",
            "--out-dir",
            str(out_dir),
        ],
        cwd=str(iso_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_presc.returncode == 0, res_presc.stderr + res_presc.stdout
    assert (out_dir / "design-prescriptions.json").is_file()


# ---------------------------------------------------------------------------
# 9. Dual-Scenario Enhancements (0->1 Export, 4-Skill Routing, Intent Anchor,
#    Cross-Dim Syndromes, Wave 1-3 & 4-Step Implementation Ladder)
# ---------------------------------------------------------------------------


def test_brief_export_playtest_brief_module_and_cli(tmp_path: Path) -> None:
    from design_eval.brief import export_playtest_brief
    from design_eval.cli import main as cli_main

    doc = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    exported = export_playtest_brief(doc)
    for key in (
        "game",
        "round",
        "tier",
        "genre_profile",
        "core_experience",
        "target_feel",
        "mda_primary",
        "locked_at",
    ):
        assert key in exported, f"missing key {key}"
    assert exported["game"] == doc["title"]
    assert exported["genre_profile"] == "action"
    assert exported["core_experience"] == doc["core_fantasy"]
    assert exported["mda_primary"] == ["Challenge", "Sensation"]
    assert isinstance(exported["target_feel"], list) and len(exported["target_feel"]) >= 2

    out_audit = tmp_path / "brief-audit.json"
    out_pt = tmp_path / "playtest-brief.json"
    rc = cli_main(
        [
            "brief",
            str(TEMPLATES_DIR / "design-brief.example.json"),
            "--export-playtest-brief",
            str(out_pt),
            "--out",
            str(out_audit),
        ]
    )
    assert rc == 0
    assert out_pt.is_file()
    pt_doc = json.loads(out_pt.read_text(encoding="utf-8"))
    assert pt_doc["game"] == doc["title"]
    assert pt_doc["mda_primary"] == ["Challenge", "Sensation"]


def test_rules_and_prescribe_exact_four_skill_routing() -> None:
    from design_eval.prescribe import build_prescriptions
    from design_eval.schema import ALL_DIMS, load_rules_json

    rules = load_rules_json()
    assert rules["five_repo_routing"]["game-design-guide"]["target_skills"] == [
        "game-design-brief",
        "game-design-loop",
        "game-design-balance",
        "game-design-review",
    ]

    ds = {
        "genre": "action",
        "dimensions": {d: {"effective_score": 2.5, "evidence_level": "E2"} for d in ALL_DIMS},
    }
    res = build_prescriptions(design_score=ds, genre="action", rules=rules)
    by_fdim = {
        it["design_dims"][0]: it["five_repo_route"]["target_skill"]
        for it in res["prescriptions"]
        if it.get("design_dims")
    }
    assert by_fdim["F1"] == "game-design-brief -> game-design-loop"
    assert by_fdim["F3"] == "game-design-brief -> game-design-loop"
    for fd in ("F2", "F4", "F6", "F7"):
        assert by_fdim[fd] == "game-design-loop"
    for fd in ("F5", "F8"):
        assert by_fdim[fd] == "game-design-balance"
    for it in res["prescriptions"]:
        assert "game-design-prescribe" not in it["five_repo_route"]["target_skill"]
        assert "game-design-audit" not in it["five_repo_route"]["target_skill"]


def test_prescribe_intent_anchor_from_playtest_and_design_briefs(tmp_path: Path) -> None:
    from design_eval.cli import main as cli_main
    from design_eval.prescribe import build_prescriptions, render_advice_markdown

    pt_brief = {
        "game": "Arena Dodge v0.1",
        "round": "r1",
        "tier": "L1",
        "genre_profile": "action",
        "core_experience": "在不断加压的竞技场里边走位边反击，撑过 60 秒",
        "target_feel": ["利落", "有分量", "有预兆"],
    }
    design_brief = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    merged = json.loads((FIXTURE_DIR / "merged.json").read_text(encoding="utf-8"))

    res = build_prescriptions(
        playtest_scores=merged,
        playtest_brief=pt_brief,
        design_brief=design_brief,
        genre="action",
    )
    anchor = res["intent_anchor"]
    assert anchor["core_experience"] == pt_brief["core_experience"]
    assert anchor["target_feel"] == ["利落", "有分量", "有预兆"]
    assert anchor["mda_primary"] == ["Challenge", "Sensation"]

    md = render_advice_markdown(res)
    assert "立项初心锚定" in md
    assert pt_brief["core_experience"] in md
    assert "利落" in md

    pt_brief_path = tmp_path / "brief.json"
    pt_brief_path.write_text(json.dumps(pt_brief, ensure_ascii=False), encoding="utf-8")
    out_dir = tmp_path / "out_anchor"
    rc = cli_main(
        [
            "prescribe",
            "--playtest-scores",
            str(FIXTURE_DIR / "merged.json"),
            "--playtest-brief",
            str(pt_brief_path),
            "--design-brief",
            str(TEMPLATES_DIR / "design-brief.example.json"),
            "--genre",
            "action",
            "--out-dir",
            str(out_dir),
        ]
    )
    assert rc == 0
    saved = json.loads((out_dir / "design-prescriptions.json").read_text(encoding="utf-8"))
    assert saved["intent_anchor"]["core_experience"] == pt_brief["core_experience"]
    assert "立项初心锚定" in (out_dir / "design-advice.md").read_text(encoding="utf-8")


def test_prescribe_diagnose_four_cross_dim_syndromes() -> None:
    from design_eval.prescribe import build_prescriptions, diagnose_syndromes

    pt_all_low = {
        "dimensions": {
            "D1": {"effective_score": 2.8, "evidence_level": "E3"},
            "D2": {"effective_score": 2.8, "evidence_level": "E3"},
            "D4": {"effective_score": 2.9, "evidence_level": "E3"},
            "D5": {"effective_score": 2.0, "evidence_level": "E3"},
            "D6": {"effective_score": 2.4, "evidence_level": "E2"},
            "D7": {"effective_score": 1.8, "evidence_level": "E3"},
            "D8": {"effective_score": 1.5, "evidence_level": "E3"},
            "D9": {"effective_score": 2.0, "evidence_level": "E3"},
            "D10": {"effective_score": 2.0, "evidence_level": "E2"},
        }
    }
    syns = diagnose_syndromes(playtest_scores=pt_all_low)
    ids = {s["id"] for s in syns}
    assert {"SYN-01", "SYN-02", "SYN-03", "SYN-04"}.issubset(ids)
    for s in syns:
        assert s["name"] and s["diagnosis"] and s["leverage_fix"]
        assert len(s["triggered_dims"]) >= 2

    res = build_prescriptions(playtest_scores=pt_all_low, genre="action")
    assert {s["id"] for s in res["syndromes"]} >= {"SYN-01", "SYN-02", "SYN-03", "SYN-04"}


def test_prescribe_waves_strategic_direction_four_steps_and_tasks_render(tmp_path: Path) -> None:
    from design_eval.prescribe import build_prescriptions, render_advice_markdown
    from design_eval.schema import ALL_DIMS
    from design_eval.tasks import generate_task_cards

    ds = {
        "genre": "action",
        "dimensions": {d: {"effective_score": 2.6, "evidence_level": "E2"} for d in ALL_DIMS},
    }
    pt_scores = {
        "dimensions": {
            "D1": {"effective_score": 2.9, "evidence_level": "E3"},
            "D2": {"effective_score": 2.7, "evidence_level": "E3"},
            "D4": {"effective_score": 3.0, "evidence_level": "E3"},
            "D5": {"effective_score": 2.1, "evidence_level": "E3"},
            "D6": {"effective_score": 2.4, "evidence_level": "E2"},
            "D7": {"effective_score": 2.0, "evidence_level": "E3"},
            "D8": {"effective_score": 1.8, "evidence_level": "E3"},
            "D9": {"effective_score": 2.2, "evidence_level": "E3"},
            "D10": {"effective_score": 2.3, "evidence_level": "E2"},
        }
    }
    res = build_prescriptions(playtest_scores=pt_scores, design_score=ds, genre="action")

    expected_waves = {
        "F1": "Wave 1: 核心循环与体验止血",
        "F2": "Wave 1: 核心循环与体验止血",
        "F3": "Wave 1: 核心循环与体验止血",
        "F4": "Wave 2: 有趣决策与构筑变奏",
        "F6": "Wave 2: 有趣决策与构筑变奏",
        "F7": "Wave 2: 有趣决策与构筑变奏",
        "F5": "Wave 3: 心流曲线与长线留存",
        "F8": "Wave 3: 心流曲线与长线留存",
    }
    for it in res["prescriptions"]:
        assert it["iteration_wave"]
        assert it["strategic_direction"]
        steps = it["implementation_steps"]
        assert isinstance(steps, list) and len(steps) == 4
        for idx, st in enumerate(steps, start=1):
            assert st["step"] == idx
            assert st["layer"] and st["detail"]
        if it.get("design_dims"):
            fd = it["design_dims"][0]
            assert it["iteration_wave"] == expected_waves[fd]

    md = render_advice_markdown(res)
    assert "联合症候群诊断" in md
    assert "Wave 1: 核心循环与体验止血" in md
    assert "Wave 2: 有趣决策与构筑变奏" in md
    assert "Wave 3: 心流曲线与长线留存" in md
    assert "Step 1" in md and "Step 4" in md
    assert "playtest_eval_cli.py report r2/metrics.json" in md
    assert "--previous-merged r1/merged.json" in md

    cards_dir = tmp_path / "cards"
    r_cards = generate_task_cards(res, cards_dir, project_dir="sample-game", force=True)
    assert len(r_cards["written"]) >= 8
    card_txt = Path(r_cards["written"][0]).read_text(encoding="utf-8")
    assert "迭代波次" in card_txt
    assert "改进大方向" in card_txt
    assert "Step 1" in card_txt and "Step 4" in card_txt
    assert "playtest_eval_cli.py report r2/metrics.json" in card_txt
    assert "--previous-merged r1/merged.json" in card_txt


def test_four_skills_md_line_limit_and_dual_scenario_contracts() -> None:
    import re

    skills_root = REPO_ROOT / "skills"
    skill_names = (
        "game-design-brief",
        "game-design-loop",
        "game-design-balance",
        "game-design-review",
    )
    for name in skill_names:
        skill_md = skills_root / name / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert len(lines) <= 55, f"{name}/SKILL.md has {len(lines)} lines (>55)"
        assert "../../" not in text
        front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        assert front is not None
        keys = [
            ln.split(":", 1)[0].strip()
            for ln in front.group(1).splitlines()
            if ln and not ln.startswith(" ")
        ]
        assert set(keys) == {"name", "description"}

    brief_txt = (skills_root / "game-design-brief" / "SKILL.md").read_text(encoding="utf-8")
    assert "--export-playtest-brief" in brief_txt
    review_txt = (skills_root / "game-design-review" / "SKILL.md").read_text(encoding="utf-8")
    assert "--playtest-brief" in review_txt
    assert "Wave 1" in review_txt or "三波次" in review_txt
    assert "Step 1" in review_txt or "四层施工" in review_txt


# ---------------------------------------------------------------------------
# 10. v1.1 Practical Enhancements (SYN-01 Disambiguation, SYN-05, Playtest
#     Auto-Synthesis, Cross-Round Evolution, Short-Session Pacing & CLI Fix)
# ---------------------------------------------------------------------------


def test_v11_syn01_disambiguation_no_false_positive_and_triggers_on_coupling() -> None:
    from design_eval.prescribe import build_prescriptions, diagnose_syndromes

    # Case A: D2 < 3.5 & D5 < 3.5, but D6 >= 3.5, F3/F4 >= 3.5, no coupling finding -> NO SYN-01
    pt_no_couple = {
        "dimensions": {
            "D2": {"effective_score": 2.8, "evidence_level": "E3"},
            "D5": {"effective_score": 2.6, "evidence_level": "E3"},
            "D6": {"effective_score": 4.0, "evidence_level": "E3"},
        }
    }
    ds_healthy_f34 = {
        "dimensions": {
            "F3": {"effective_score": 4.0, "evidence_level": "E2"},
            "F4": {"effective_score": 3.8, "evidence_level": "E2"},
        }
    }
    syns_a = diagnose_syndromes(playtest_scores=pt_no_couple, design_score=ds_healthy_f34)
    assert "SYN-01" not in {s["id"] for s in syns_a}
    rx_a = build_prescriptions(playtest_scores=pt_no_couple, design_score=ds_healthy_f34, genre="action")
    assert "SYN-01" not in {s["id"] for s in rx_a["syndromes"]}
    assert any(
        it["five_repo_route"]["repo"] == "game-dev-guide" and "D2" in it["source_dims"]
        for it in rx_a["prescriptions"]
    )

    # Case B: D2 < 3.5 and D6 < 3.5 -> triggers SYN-01
    pt_d6_low = {
        "dimensions": {
            "D2": {"effective_score": 2.9, "evidence_level": "E3"},
            "D6": {"effective_score": 3.1, "evidence_level": "E3"},
        }
    }
    assert "SYN-01" in {s["id"] for s in diagnose_syndromes(playtest_scores=pt_d6_low)}

    # Case C: D2 < 3.5, D6 >= 3.5, but design_score F3 < 3.5 -> triggers SYN-01
    ds_f3_low = {"dimensions": {"F3": {"effective_score": 3.0, "evidence_level": "E2"}}}
    assert "SYN-01" in {s["id"] for s in diagnose_syndromes(playtest_scores=pt_no_couple, design_score=ds_f3_low)}

    # Case D: D2 < 3.5, D6 >= 3.5, active finding contains coupling keyword -> triggers SYN-01
    findings_coupled = [
        {"id": "P0-1", "status": "active", "type": "P0", "title": "移动与射击朝向锁死", "fact": "玩家无法边退边打风筝"}
    ]
    assert "SYN-01" in {
        s["id"]
        for s in diagnose_syndromes(
            playtest_scores=pt_no_couple,
            design_score=ds_healthy_f34,
            playtest_findings=findings_coupled,
        )
    }
    # Closed finding must NOT trigger SYN-01
    findings_closed = [
        {"id": "P0-1", "status": "closed", "type": "P0", "title": "aim lock coupled", "fact": "fixed"}
    ]
    assert "SYN-01" not in {
        s["id"]
        for s in diagnose_syndromes(
            playtest_scores=pt_no_couple,
            design_score=ds_healthy_f34,
            playtest_findings=findings_closed,
        )
    }


def test_v11_syn05_upper_ceiling_and_threat_concentration() -> None:
    from design_eval.prescribe import WAVE_3, diagnose_syndromes

    # Case A: mid & serious >= 0.85 with diff < 0.10 AND D5 < 3.5
    pt_scores = {"dimensions": {"D5": {"effective_score": 3.1, "evidence_level": "E3"}}}
    pt_metrics = {
        "personas": {
            "novice": {"win_rate": 0.15},
            "mid": {"win_rate": 0.90},
            "serious": {"win_rate": 0.96},
        },
        "summary": {"max_death_cause_share": 0.72},
    }
    syns_a = diagnose_syndromes(playtest_scores=pt_scores, playtest_metrics=pt_metrics)
    syn05 = [s for s in syns_a if s["id"] == "SYN-05"]
    assert len(syn05) == 1
    assert syn05[0]["severity"] == "P1"
    assert syn05[0]["recommended_wave"] == WAVE_3
    assert len(syn05[0]["triggered_dims"]) >= 2
    assert "40-75%" in syn05[0]["leverage_fix"] or "区分度" in syn05[0]["leverage_fix"]

    # Case B: overall_win_rate >= 0.55 AND max_death_cause_share >= 0.65 (even without D5)
    pt_metrics_b = {"summary": {"overall_win_rate": 0.62, "max_death_cause_share": 0.68}}
    syns_b = diagnose_syndromes(playtest_metrics=pt_metrics_b)
    assert "SYN-05" in {s["id"] for s in syns_b}

    # Case C: high win rate alone without threat concentration / balance alert -> NO SYN-05
    pt_scores_ok = {"dimensions": {"D5": {"effective_score": 4.2, "evidence_level": "E3"}}}
    pt_metrics_ok = {"summary": {"overall_win_rate": 0.60, "max_death_cause_share": 0.35}}
    ds_ok = {"dimensions": {"F5": {"effective_score": 4.1, "evidence_level": "E2"}}}
    assert "SYN-05" not in {
        s["id"] for s in diagnose_syndromes(playtest_scores=pt_scores_ok, playtest_metrics=pt_metrics_ok, design_score=ds_ok)
    }


def test_v11_score_synthesize_from_playtest_and_cli_merge(tmp_path: Path) -> None:
    from design_eval.cli import main as cli_main
    from design_eval.scorer import score_design, synthesize_evidence_from_playtest

    pt_scores = {
        "title": "Synth Arena R1",
        "genre": "action",
        "calibrated": True,  # Even if playtest claims calibrated, auto-synth MUST keep calibrated=False (4.5 cap)
        "dimensions": {
            "D1": {"effective_score": 5.0, "evidence_level": "E3"},
            "D4": {"effective_score": 3.4, "evidence_level": "E3"},
            "D5": {"effective_score": 3.2, "evidence_level": "E3"},
            "D6": {"effective_score": 3.0, "evidence_level": "E2"},
            "D7": {"effective_score": 2.8, "evidence_level": "E2"},
            "D8": {"effective_score": 2.6, "evidence_level": "E2"},
            "D9": {"effective_score": 3.4, "evidence_level": "E3"},
            "D10": {"effective_score": 3.0, "evidence_level": "E2"},
        },
    }
    pt_metrics = {
        "genre": "action",
        "summary": {
            "first_success_p50_s": 22.0,
            "unfair_death_ratio": 0.12,
            "encountered_enemy_types": 2,
            "build_normalized_entropy": 0.35,
            "build_counts": {"kite_laser": 9, "melee_dash": 1},
        },
        "personas": {
            "novice": {"win_rate": 0.10},
            "mid": {"win_rate": 0.90},
            "skilled": {"win_rate": 0.95},
        },
    }
    ev = synthesize_evidence_from_playtest(pt_scores, playtest_metrics=pt_metrics, genre="action")
    assert ev["calibrated"] is False
    for fd in ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"):
        ent = ev["dimensions"][fd]
        assert ent["evidence"] in {"E2", "E3"}
        assert ent["reference"]
        assert ent["note"]
    rl_codes = {r["code"] for r in ev["redlines_detected"]}
    assert "DR-06" in rl_codes
    assert "DR-02" in rl_codes

    scored = score_design(ev)
    assert scored["calibrated"] is False
    for fd in ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"):
        assert scored["dimensions"][fd]["effective_score"] <= 4.5

    # CLI: missing both input and --from-playtest-scores returns exit code 2
    assert cli_main(["score"]) == 2

    # CLI: --from-playtest-scores + --from-playtest-metrics without positional input
    s_path = tmp_path / "pt_scores.json"
    m_path = tmp_path / "pt_metrics.json"
    out_auto = tmp_path / "score_auto.json"
    s_path.write_text(json.dumps(pt_scores, ensure_ascii=False), encoding="utf-8")
    m_path.write_text(json.dumps(pt_metrics, ensure_ascii=False), encoding="utf-8")
    rc_auto = cli_main(
        ["score", "--from-playtest-scores", str(s_path), "--from-playtest-metrics", str(m_path), "--out", str(out_auto)]
    )
    assert rc_auto == 0
    auto_doc = json.loads(out_auto.read_text(encoding="utf-8"))
    assert auto_doc["calibrated"] is False
    assert {"DR-06", "DR-02"}.issubset({r["code"] for r in auto_doc["redlines"]})

    # CLI: explicit input overrides synthesized dims when both provided
    override_path = tmp_path / "override.json"
    override_path.write_text(
        json.dumps({"dimensions": {"F7": {"score": 4.4, "evidence": "E3", "note": "人工补充构筑实测"}}}, ensure_ascii=False),
        encoding="utf-8",
    )
    out_merged = tmp_path / "score_merged.json"
    rc_merge = cli_main(
        [
            "score",
            str(override_path),
            "--from-playtest-scores",
            str(s_path),
            "--from-playtest-metrics",
            str(m_path),
            "--out",
            str(out_merged),
        ]
    )
    assert rc_merge == 0
    merged_doc = json.loads(out_merged.read_text(encoding="utf-8"))
    assert merged_doc["dimensions"]["F7"]["effective_score"] == 4.4
    assert "人工补充" in merged_doc["dimensions"]["F7"]["note"]

    # CLI: prescribe --auto-design-score synthesizes design score into synthesized_design_score
    pr_dir = tmp_path / "presc_auto"
    rc_pr = cli_main(
        [
            "prescribe",
            "--playtest-scores",
            str(s_path),
            "--playtest-metrics",
            str(m_path),
            "--auto-design-score",
            "--out-dir",
            str(pr_dir),
        ]
    )
    assert rc_pr == 0
    pr_doc = json.loads((pr_dir / "design-prescriptions.json").read_text(encoding="utf-8"))
    assert "synthesized_design_score" in pr_doc
    assert pr_doc["synthesized_design_score"]["calibrated"] is False
    assert pr_doc["synthesized_design_score"]["weighted"]["tested_weight"] == 100


def test_v11_report_cross_round_evolution_and_regression_alert(tmp_path: Path) -> None:
    from design_eval.cli import main as cli_main
    from design_eval.report import generate_report
    from design_eval.schema import ALL_DIMS
    from design_eval.scorer import score_design

    r1_ev = {
        "title": "Evo Game",
        "genre": "action",
        "calibrated": False,
        "dimensions": {d: {"score": 3.5, "evidence": "E2"} for d in ALL_DIMS},
        "redlines_detected": [
            {"code": "DR-01", "title": "MDA 自相矛盾", "severity": "P0", "blocking": True, "detail": "conflict"},
            {"code": "DR-06", "title": "高压无喘息", "severity": "P1", "blocking": False, "detail": "long hp"},
        ],
    }
    r1_ev["dimensions"]["F2"] = {"score": 4.2, "evidence": "E2"}
    r1_score = score_design(r1_ev)

    r2_ev = {
        "title": "Evo Game",
        "genre": "action",
        "calibrated": False,
        "dimensions": {d: {"score": 4.1, "evidence": "E2"} for d in ALL_DIMS},
        "redlines_detected": [
            {"code": "DR-06", "title": "高压无喘息", "severity": "P1", "blocking": False, "detail": "long hp"},
            {"code": "DR-04", "title": "认知过载", "severity": "P1", "blocking": False, "detail": "text wall"},
        ],
    }
    r2_ev["dimensions"]["F2"] = {"score": 3.4, "evidence": "E2"}  # -0.8 regression!
    r2_score = score_design(r2_ev)

    r1_presc = {
        "syndromes": [
            {"id": "SYN-01", "name": "移瞄耦合/操控锁死致风筝死锁", "severity": "P0"},
            {"id": "SYN-02", "name": "过早 Grokking 与白板数值海绵", "severity": "P1"},
        ],
        "prescriptions": [],
    }
    r2_presc = {
        "syndromes": [
            {"id": "SYN-02", "name": "过早 Grokking 与白板数值海绵", "severity": "P1"},
        ],
        "prescriptions": [],
    }

    # Without previous inputs -> backward-compatible 8-section format
    md_single = generate_report(design_score=r2_score, prescriptions=r2_presc)
    assert "## 8." in md_single
    assert "## 9." not in md_single

    # With previous inputs -> evolution table + redline diff + syndrome closure + regression alert
    md_evo = generate_report(
        design_score=r2_score,
        prescriptions=r2_presc,
        previous_score=r1_score,
        previous_prescriptions=r1_presc,
    )
    assert "跨轮设计演进对比" in md_evo
    assert "DR-01" in md_evo and "DR-04" in md_evo and "DR-06" in md_evo
    assert "SYN-01" in md_evo and "SYN-02" in md_evo
    assert "退步告警" in md_evo
    assert "-0.8" in md_evo or "-0.80" in md_evo

    # CLI end-to-end
    p1 = tmp_path / "r1_score.json"
    p2 = tmp_path / "r2_score.json"
    pr1 = tmp_path / "r1_presc.json"
    pr2 = tmp_path / "r2_presc.json"
    rep = tmp_path / "evo_report.md"
    p1.write_text(json.dumps(r1_score, ensure_ascii=False), encoding="utf-8")
    p2.write_text(json.dumps(r2_score, ensure_ascii=False), encoding="utf-8")
    pr1.write_text(json.dumps(r1_presc, ensure_ascii=False), encoding="utf-8")
    pr2.write_text(json.dumps(r2_presc, ensure_ascii=False), encoding="utf-8")
    rc = cli_main(
        [
            "report",
            "--design-score",
            str(p2),
            "--prescriptions",
            str(pr2),
            "--previous-score",
            str(p1),
            "--previous-prescriptions",
            str(pr1),
            "--out",
            str(rep),
        ]
    )
    assert rc == 0
    rep_txt = rep.read_text(encoding="utf-8")
    assert "跨轮设计演进对比" in rep_txt and "退步告警" in rep_txt


def test_v11_pacing_short_session_relief_warning_and_upper_ceiling_saturated() -> None:
    from design_eval.pacing_curve import analyze_pacing

    # 60s short session with peaks and no relief -> explicit warning (not silent pass)
    short_no_relief = {
        "genre": "action",
        "first_feedback_hook_s": 8.0,
        "total_duration_s": 60.0,
        "segments": [
            {"start_s": 0, "end_s": 10, "phase": "hook", "intensity": 35},
            {"start_s": 10, "end_s": 35, "phase": "peak", "intensity": 80},
            {"start_s": 35, "end_s": 60, "phase": "boss", "intensity": 92},
        ],
    }
    res_short = analyze_pacing(short_no_relief)
    assert res_short["status"] == "warning"
    assert any("喘息" in w or "短局" in w for w in res_short["warnings"])

    # 60s short session with >= 8% relief -> passes cleanly
    short_with_relief = {
        "genre": "action",
        "first_feedback_hook_s": 8.0,
        "total_duration_s": 60.0,
        "segments": [
            {"start_s": 0, "end_s": 10, "phase": "hook", "intensity": 35},
            {"start_s": 10, "end_s": 32, "phase": "peak", "intensity": 80},
            {"start_s": 32, "end_s": 38, "phase": "relief", "intensity": 20},
            {"start_s": 38, "end_s": 60, "phase": "boss", "intensity": 92},
        ],
    }
    res_ok = analyze_pacing(short_with_relief)
    assert res_ok["status"] == "pass"
    assert res_ok["persona_gradient"]["upper_ceiling_saturated"] is False

    # Upper ceiling saturated: mid >= 0.95 and skilled >= 0.95
    saturated_doc = dict(short_with_relief)
    saturated_doc["personas"] = {
        "novice": {"win_rate": 0.20},
        "mid": {"win_rate": 0.96},
        "skilled": {"win_rate": 0.98},
        "learner": {"win_rate": 0.50},
    }
    res_sat = analyze_pacing(saturated_doc)
    assert res_sat["persona_gradient"]["upper_ceiling_saturated"] is True
    assert any("饱和" in w or "封顶" in w for w in res_sat["warnings"])


def test_v11_cross_repo_report_cli_signature_fixed() -> None:
    from design_eval.prescribe import build_prescriptions, render_advice_markdown
    from design_eval.tasks import render_design_task_card

    expected_cmd = (
        "python -B playtest_eval_cli.py report r2/metrics.json r2/primary.json "
        "r2/merged.json r2/gate-internal.json --previous-merged r1/merged.json "
        "--findings r2/findings.json --video r2/video-score.json --out r2/report.md"
    )
    pt = {"dimensions": {"D6": {"effective_score": 2.4, "evidence_level": "E3"}}}
    pr = build_prescriptions(playtest_scores=pt, genre="action")
    md = render_advice_markdown(pr)
    card = render_design_task_card(pr["prescriptions"][0])

    assert expected_cmd in md
    assert expected_cmd in card
    assert "--merged " not in md
    assert "--merged " not in card


def test_v11_syn01_ignores_positive_kiting_mentions_and_l_highlights() -> None:
    from design_eval.prescribe import diagnose_syndromes

    pt = {
        "dimensions": {
            "D2": {"effective_score": 3.0, "evidence_level": "E3"},
            "D5": {"effective_score": 1.0, "evidence_level": "E3"},
            "D6": {"effective_score": 3.9, "evidence_level": "E2"},
        }
    }
    ds = {
        "dimensions": {
            "F3": {"effective_score": 3.8},
            "F4": {"effective_score": 4.1},
        }
    }
    findings = {
        "items": [
            {
                "id": "F007",
                "type": "P2",
                "status": "active",
                "title": "mid 100% 且 orbiter 占 85.7%",
                "fact": "虽然边退边打风筝走位已经很流畅，但 orbiter 弹幕偏密。",
            },
            {
                "id": "F-L-01",
                "type": "L",
                "status": "active",
                "title": "智能锁敌与风筝走位优秀",
                "fact": "解耦了移动和瞄准耦合问题。",
            },
        ]
    }
    syns = diagnose_syndromes(playtest_scores=pt, playtest_findings=findings, design_score=ds)
    ids = [s["id"] for s in syns]
    assert "SYN-01" not in ids


# ---------------------------------------------------------------------------
# 11. v1.2 All-Genres (10 Genres, 30+ Aliases, N/A Weight Renormalization,
#     Core-Dim Guard, Genre-Aware Playbooks & Narrative N/A Skipping)
# ---------------------------------------------------------------------------


def test_v12_ten_genres_schema_aliases_and_configs() -> None:
    from design_eval.schema import (
        CORE_DESIGN_DIMS,
        GENRE_ALIASES,
        GENRES,
        list_genres,
        load_config,
        load_rules_json,
        normalize_genre,
    )

    expected_genres = (
        "action",
        "platformer",
        "shooter",
        "card-rpg",
        "tower-defense",
        "management",
        "survival-crafting",
        "puzzle",
        "narrative",
        "pvp-party",
    )
    assert GENRES == expected_genres
    assert list_genres() == list(expected_genres)
    assert CORE_DESIGN_DIMS == ("F1", "F2", "F3", "F5")
    assert len(GENRE_ALIASES) >= 30

    rules = load_rules_json()
    assert rules["core_design_dims"] == ["F1", "F2", "F3", "F5"]
    assert isinstance(rules["genre_aliases"], dict) and len(rules["genre_aliases"]) >= 30
    assert rules["genres"]["narrative"]["default_not_applicable"] == ["F7", "F8"]

    # Original 4 genres thresholds must remain 100% unchanged
    assert rules["genres"]["action"]["hook_max_s"] == 15.0
    assert rules["genres"]["action"]["keystone_ratio_min"] == 0.35
    assert rules["genres"]["card-rpg"]["keystone_ratio_min"] == 0.40
    assert rules["genres"]["management"]["economy_inflation_max"] == 4.0
    assert rules["genres"]["puzzle"]["elegance_ratio_min"] == 2.0

    # Alias normalization (case, spaces, underscores, unknown fallback)
    alias_cases = {
        "roguelite": "action",
        "Bullet Heaven": "action",
        "metroidvania": "platformer",
        "precision_platformer": "platformer",
        "FPS": "shooter",
        "twin_stick": "shooter",
        "deckbuilder": "card-rpg",
        "JRPG": "card-rpg",
        "td": "tower-defense",
        "auto_chess": "tower-defense",
        "tycoon": "management",
        "city_builder": "management",
        "survival": "survival-crafting",
        "open world survival": "survival-crafting",
        "match-3": "puzzle",
        "sokoban": "puzzle",
        "visual_novel": "narrative",
        "VN": "narrative",
        "moba": "pvp-party",
        "co_op": "pvp-party",
        "unknown-weird-genre": "action",
        None: "action",
    }
    for raw, target in alias_cases.items():
        assert normalize_genre(raw) == target, f"alias {raw!r} -> expected {target}"

    # All 10 genre configs exist, extend design-default.yaml, and load cleanly
    for g in expected_genres:
        cfg_path = CONFIGS_DIR / f"genre-{g}.yaml"
        assert cfg_path.is_file(), f"missing {cfg_path}"
        cfg = load_config(cfg_path)
        assert cfg["genre"] == g
        assert cfg["ai_cap"] == 4.5


def test_v12_score_not_applicable_renormalization_and_core_dim_protection() -> None:
    from design_eval.scorer import score_design

    # 1. Pure narrative game: F7 & F8 auto-default to not_applicable -> applicable_weight=80, complete=True
    vn_payload = {
        "title": "Pure Visual Novel",
        "genre": "visual-novel",
        "calibrated": False,
        "dimensions": {
            "F1": {"score": 4.2, "evidence": "E2"},
            "F2": {"score": 4.0, "evidence": "E2"},
            "F3": {"score": 4.4, "evidence": "E2"},
            "F4": {"score": 4.1, "evidence": "E2"},
            "F5": {"score": 4.3, "evidence": "E2"},
            "F6": {"score": 4.0, "evidence": "E2"},
        },
    }
    res_vn = score_design(vn_payload)
    assert res_vn["genre"] == "narrative"
    assert res_vn["status"] == "pass"
    assert res_vn["weighted"]["applicable_weight"] == 80
    assert res_vn["weighted"]["tested_weight"] == 80
    assert res_vn["weighted"]["untested_weight"] == 0
    assert res_vn["weighted"]["complete"] is True
    assert res_vn["weighted"]["not_applicable_dims"] == ["F7", "F8"]
    assert res_vn["weighted"]["rejected_not_applicable"] == []
    # (15*4.2 + 15*4.0 + 10*4.4 + 15*4.1 + 15*4.3 + 10*4.0) / 80 = 333.0 / 80 = 4.1625 -> 4.16
    assert res_vn["weighted"]["total"] == 4.16
    assert res_vn["dimensions"]["F7"]["not_applicable"] is True
    assert res_vn["dimensions"]["F8"]["not_applicable"] is True
    assert res_vn["dimensions"]["F1"]["not_applicable"] is False

    # 2. Hybrid narrative RPG: explicitly provides F7/F8 scores -> must count normally (applicable_weight=100)
    hybrid_payload = dict(vn_payload)
    hybrid_dims = dict(vn_payload["dimensions"])
    hybrid_dims["F7"] = {"score": 3.8, "evidence": "E2"}
    hybrid_dims["F8"] = {"score": 3.6, "evidence": "E2"}
    hybrid_payload["dimensions"] = hybrid_dims
    res_hyb = score_design(hybrid_payload)
    assert res_hyb["weighted"]["applicable_weight"] == 100
    assert res_hyb["weighted"]["tested_weight"] == 100
    assert res_hyb["weighted"]["not_applicable_dims"] == []
    assert res_hyb["dimensions"]["F7"]["not_applicable"] is False
    assert res_hyb["dimensions"]["F7"]["effective_score"] == 3.8

    # 3. Explicit per-dim N/A + evidence/config N/A + core dim rejection (F1, F3 cannot be excluded)
    guard_payload = {
        "title": "Guard Check",
        "genre": "platformer",
        "calibrated": True,
        "not_applicable": ["F1", "F7"],
        "dimensions": {
            "F1": {"score": 4.0, "evidence": "E3"},
            "F2": {"score": 4.0, "evidence": "E3"},
            "F3": {"not_applicable": True, "score": None, "evidence": "N/A"},
            "F4": {"score": 4.0, "evidence": "E3"},
            "F5": {"score": 4.0, "evidence": "E3"},
            "F6": {"score": 4.0, "evidence": "E3"},
            "F7": {"score": 2.0, "evidence": "E2"},
            "F8": {"evidence": "N/A"},
        },
    }
    res_guard = score_design(guard_payload, config={"not_applicable": ["F5"]})
    assert set(res_guard["weighted"]["rejected_not_applicable"]) == {"F1", "F3", "F5"}
    assert res_guard["weighted"]["not_applicable_dims"] == ["F7", "F8"]
    assert res_guard["weighted"]["applicable_weight"] == 80
    # F3 was rejected from N/A and had no score -> remains untested
    assert res_guard["dimensions"]["F3"]["not_applicable"] is False
    assert "F3" in res_guard["weighted"]["untested_dims"]
    assert res_guard["weighted"]["complete"] is False
    assert res_guard["status"] == "untested"


def test_v12_synthesize_and_prescribe_narrative_skips_na_and_all_genres_have_playbooks() -> None:
    from design_eval.prescribe import DESIGN_PLAYBOOK, build_prescriptions
    from design_eval.schema import ALL_DIMS, GENRES
    from design_eval.scorer import score_design, synthesize_evidence_from_playtest

    # Every F1..F8 playbook must have dedicated changes for all 10 genres
    for fd in ALL_DIMS:
        changes_map = DESIGN_PLAYBOOK[fd]["changes"]
        for g in GENRES:
            assert g in changes_map and len(changes_map[g]) >= 2, f"{fd} missing playbook for {g}"

    # Distinct genre prescriptions for new genres (e.g. platformer vs tower-defense vs pvp-party)
    low_pt = {
        "dimensions": {
            "D1": {"effective_score": 2.6, "evidence_level": "E2"},
            "D6": {"effective_score": 2.5, "evidence_level": "E2"},
            "D8": {"effective_score": 2.4, "evidence_level": "E2"},
            "D10": {"effective_score": 2.5, "evidence_level": "E2"},
        }
    }
    rx_plat = build_prescriptions(playtest_scores=low_pt, genre="metroidvania")
    rx_td = build_prescriptions(playtest_scores=low_pt, genre="auto-battler")
    rx_pvp = build_prescriptions(playtest_scores=low_pt, genre="moba")
    assert rx_plat["genre"] == "platformer"
    assert rx_td["genre"] == "tower-defense"
    assert rx_pvp["genre"] == "pvp-party"
    plat_txt = " ".join(c for it in rx_plat["prescriptions"] for c in it["mechanism_changes"])
    td_txt = " ".join(c for it in rx_td["prescriptions"] for c in it["mechanism_changes"])
    pvp_txt = " ".join(c for it in rx_pvp["prescriptions"] for c in it["mechanism_changes"])
    assert plat_txt != td_txt and td_txt != pvp_txt

    # Narrative playtest with D8 & D3 marked not_applicable -> F7/F8 & D3 must NOT receive prescriptions
    vn_pt = {
        "genre": "visual-novel",
        "dimensions": {
            "D1": {"effective_score": 3.0, "evidence_level": "E2"},
            "D3": {"effective_score": None, "evidence_level": "N/A", "not_applicable": True},
            "D4": {"effective_score": 3.8, "evidence_level": "E2"},
            "D5": {"effective_score": 3.9, "evidence_level": "E2"},
            "D6": {"effective_score": 2.8, "evidence_level": "E2"},
            "D7": {"effective_score": 3.9, "evidence_level": "E2"},
            "D8": {"effective_score": None, "evidence_level": "N/A", "not_applicable": True},
            "D9": {"effective_score": 4.0, "evidence_level": "E2"},
        },
    }
    ev_vn = synthesize_evidence_from_playtest(vn_pt, genre="vn")
    assert ev_vn["genre"] == "narrative"
    assert set(ev_vn.get("not_applicable") or []) >= {"F7", "F8"}
    sc_vn = score_design(ev_vn)
    assert sc_vn["weighted"]["not_applicable_dims"] == ["F7", "F8"]
    assert sc_vn["weighted"]["applicable_weight"] == 80
    assert sc_vn["weighted"]["complete"] is True

    rx_vn = build_prescriptions(playtest_scores=vn_pt, design_score=sc_vn, genre="vn")
    rx_dims = {d for it in rx_vn["prescriptions"] for d in it["design_dims"]}
    rx_src = {d for it in rx_vn["prescriptions"] for d in it["source_dims"]}
    assert "F7" not in rx_dims and "F8" not in rx_dims
    assert "D3" not in rx_src
    assert {"F1", "F3", "F4"}.intersection(rx_dims)


def test_v12_all_subcommands_accept_genre_aliases() -> None:
    from design_eval.brief import audit_brief
    from design_eval.choice_audit import audit_choices
    from design_eval.economy_sim import simulate_economy
    from design_eval.loop_audit import audit_loop
    from design_eval.pacing_curve import analyze_pacing

    b_doc = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    b_doc["genre"] = "metroidvania"
    assert audit_brief(b_doc)["genre"] == "platformer"

    l_doc = json.loads((TEMPLATES_DIR / "loop-spec.example.json").read_text(encoding="utf-8"))
    l_doc["genre"] = "twin-stick"
    assert audit_loop(l_doc)["genre"] == "shooter"

    c_doc = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    c_doc["genre"] = "auto-chess"
    assert audit_choices(c_doc)["genre"] == "tower-defense"

    e_doc = json.loads((TEMPLATES_DIR / "economy-graph.example.json").read_text(encoding="utf-8"))
    e_doc["genre"] = "sandbox"
    assert simulate_economy(e_doc, turns=10, runs=20, seed=42)["genre"] == "survival-crafting"

    p_doc = json.loads((TEMPLATES_DIR / "pacing-timeline.example.json").read_text(encoding="utf-8"))
    p_doc["genre"] = "battle-royale"
    assert analyze_pacing(p_doc)["genre"] == "pvp-party"




