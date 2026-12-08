"""Golden self-test suite for `design_eval` (`--self-test`), runnable standalone without repo files."""

from __future__ import annotations

from typing import Dict

from .balance_curve import analyze_balance_curve, render_balance_curve_svg
from .brief import audit_brief, export_playtest_brief
from .choice_audit import audit_choices
from .economy_sim import simulate_economy
from .loop_audit import audit_loop
from .pacing_curve import analyze_pacing, render_pacing_svg
from .prescribe import build_prescriptions, diagnose_syndromes, render_advice_markdown, route_five_repos
from .report import generate_report
from .schema import (
    ALL_DIMS,
    CORE_DESIGN_DIMS,
    DESIGN_WEIGHTS,
    GENRES,
    load_rules_json,
    normalize_genre,
    round_half_up,
    validate_rules_integrity,
)
from .scorer import score_design, synthesize_evidence_from_playtest
from .tasks import render_design_task_card


def run_self_test() -> int:
    """Run deterministic golden checks across all core engines and print summary."""
    rules = load_rules_json()
    validate_rules_integrity(rules)
    assert sum(DESIGN_WEIGHTS.values()) == 100
    assert round_half_up(2.675, 2) == 2.68

    # 1. Brief pass + DR-01 fail
    brief_ok = {
        "title": "Golden Brief",
        "genre": "action",
        "mda": {
            "primary": ["Challenge", "Sensation"],
            "secondary": ["Expression"],
            "mechanics_to_aesthetics": [
                {"mechanic": "Graze", "dynamic": "Risk", "aesthetic": "Challenge", "supports_target": True}
            ],
        },
        "atomic_verbs": [{"verb": "Dash", "prep": "p", "action": "a", "outcome": "o", "feedback": "f"}],
        "concentric_loops": {
            "micro_30s": {"goal": "g", "action": "a", "reward": "r", "feeds_next": "m"},
            "meso_3m": {"goal": "g", "action": "a", "reward": "r", "feeds_next": "M"},
            "macro_30m": {"goal": "g", "action": "a", "reward": "r", "feeds_next": "loop"},
        },
        "elegance": {"core_rules_count": 4, "emergent_interactions_count": 8},
    }
    assert audit_brief(brief_ok, rules=rules)["status"] == "pass"
    pt_brief_exp = export_playtest_brief(brief_ok)
    assert pt_brief_exp["game"] == "Golden Brief" and pt_brief_exp["mda_primary"] == ["Challenge", "Sensation"]

    brief_bad = dict(brief_ok)
    brief_bad["mda"] = {"primary": ["Challenge", "Submission"], "secondary": [], "mechanics_to_aesthetics": []}
    b_bad_res = audit_brief(brief_bad, rules=rules)
    assert b_bad_res["status"] == "fail" and any(x["code"] == "DR-01" for x in b_bad_res["redlines"])

    # 2. Loop audit + DR-04
    loop_bad = {
        "genre": "action",
        "atomic_loop": {"observe": "o", "decide": "d", "act": "a", "feedback": "f", "pattern_update": "p"},
        "onboarding_windows": [{"start_s": 0, "end_s": 30, "new_concepts": ["a", "b", "c", "d"], "tutorial_words": 10}],
        "four_step_onboarding": {"safe_intro": True, "twist": True, "mastery_test": True, "synthesis": True},
        "elegance": {"core_rules_count": 3, "emergent_interactions_count": 6},
    }
    l_res = audit_loop(loop_bad, rules=rules)
    assert any(x["code"] == "DR-04" for x in l_res["redlines"])

    # 3. Choice audit + DR-02 & DR-05
    choice_bad = {
        "genre": "action",
        "decision_points": [
            {
                "id": "DP1",
                "options": [
                    {"id": "A", "pick_rate": 0.85, "cost_or_risk": "c", "upside": "u", "situational_edge": "e"},
                    {"id": "B", "pick_rate": 0.15, "cost_or_risk": "c", "upside": "u", "situational_edge": "e"},
                ],
            }
        ],
        "upgrades": [
            {"id": "S1", "kind": "stat_filler", "alters_decision_space": False},
            {"id": "S2", "kind": "stat_filler", "alters_decision_space": False},
            {"id": "S3", "kind": "stat_filler", "alters_decision_space": False},
            {"id": "S4", "kind": "stat_filler", "alters_decision_space": False},
        ],
    }
    c_res = audit_choices(choice_bad, rules=rules)
    c_codes = {x["code"] for x in c_res["redlines"]}
    assert "DR-02" in c_codes and "DR-05" in c_codes

    # 4. Economy sim deterministic + DR-03 arbitrage
    econ_graph = {
        "genre": "action",
        "pools": [
            {"id": "a", "initial": 50.0, "min": 0.0, "max": 500.0, "critical_for_action": True},
            {"id": "b", "initial": 50.0, "min": 0.0, "max": 500.0},
        ],
        "sources": [{"id": "s", "to": "a", "rate": 10.0, "variance": 1.0}],
        "drains": [{"id": "d", "from": "a", "rate": 9.0, "variance": 1.0, "required": True}],
        "converters": [
            {"id": "c1", "from": "a", "to": "b", "cost": 10.0, "output": 15.0},
            {"id": "c2", "from": "b", "to": "a", "cost": 10.0, "output": 15.0},
        ],
        "feedback_edges": [],
    }
    e1 = simulate_economy(econ_graph, turns=10, runs=20, seed=7, rules=rules)
    e2 = simulate_economy(econ_graph, turns=10, runs=20, seed=7, rules=rules)
    assert e1 == e2 and any(x["code"] == "DR-03" for x in e1["redlines"])

    # 5. Pacing curve + SVG + DR-06
    pacing_ok = {
        "genre": "action",
        "first_feedback_hook_s": 10.0,
        "total_duration_s": 200.0,
        "segments": [
            {"start_s": 0, "end_s": 15, "phase": "hook", "intensity": 35},
            {"start_s": 15, "end_s": 95, "phase": "peak", "intensity": 75},
            {"start_s": 95, "end_s": 135, "phase": "relief", "intensity": 20},
            {"start_s": 135, "end_s": 200, "phase": "boss", "intensity": 92},
        ],
        "personas": {
            "novice": {"win_rate": 0.10},
            "mid": {"win_rate": 0.22},
            "skilled": {"win_rate": 0.68},
            "learner": {"win_rate": 0.44},
        },
    }
    p_res = analyze_pacing(pacing_ok, rules=rules)
    assert p_res["status"] == "pass"
    svg = render_pacing_svg(pacing_ok, p_res)
    assert "<svg" in svg and "</svg>" in svg

    # 6. Scorer AI cap 4.5 vs human 5.0 & untested renormalization
    all5: Dict[str, Dict[str, object]] = {d: {"score": 5.0, "evidence": "E3"} for d in ALL_DIMS}
    s_ai = score_design({"dimensions": all5, "calibrated": False}, rules=rules)
    s_hum = score_design({"dimensions": all5, "calibrated": True}, rules=rules)
    assert s_ai["weighted"]["total"] == 4.5
    assert s_hum["weighted"]["total"] == 5.0

    # 7. Prescribe + syndromes + wave/steps + route + tasks + report
    pt_scores = {
        "genre": "action",
        "dimensions": {
            "D1": {"effective_score": 2.5, "evidence_level": "E3"},
            "D2": {"effective_score": 2.6, "evidence_level": "E3"},
            "D3": {"effective_score": 2.8, "evidence_level": "E2"},
            "D4": {"effective_score": 2.7, "evidence_level": "E3"},
            "D5": {"effective_score": 2.1, "evidence_level": "E3"},
            "D6": {"effective_score": 2.4, "evidence_level": "E3"},
            "D7": {"effective_score": 2.0, "evidence_level": "E3"},
            "D8": {"effective_score": 1.8, "evidence_level": "E3"},
            "D9": {"effective_score": 2.2, "evidence_level": "E3"},
            "D10": {"effective_score": 2.3, "evidence_level": "E2"},
            "D11A": {"effective_score": 3.5, "subanchors": {"A5": {"effective_score": 2.7}}},
        },
    }
    pr_res = build_prescriptions(
        playtest_scores=pt_scores,
        playtest_brief=pt_brief_exp,
        design_brief=brief_ok,
        genre="action",
        rules=rules,
    )
    repos = {x["five_repo_route"]["repo"] for x in pr_res["prescriptions"]}
    assert {"game-design-guide", "game-hit-feel-guide", "game-ui-guide"}.issubset(repos)
    assert {"SYN-01", "SYN-02", "SYN-03", "SYN-04"}.issubset({s["id"] for s in pr_res["syndromes"]})
    assert all(len(x["implementation_steps"]) == 4 and x["iteration_wave"] for x in pr_res["prescriptions"])
    advice_md = render_advice_markdown(pr_res)
    assert "# 游戏设计诊断与改造处方" in advice_md and "report r2/metrics.json" in advice_md and "--merged " not in advice_md
    card_md = render_design_task_card(pr_res["prescriptions"][0], intent_anchor=pr_res["intent_anchor"])
    assert "confirmed" in card_md and "Step 4" in card_md and "--merged " not in card_md
    rep_md = generate_report(design_score=s_ai, prescriptions=pr_res)
    assert "## 8." in rep_md
    assert route_five_repos(dims=["D3"], rules=rules)["primary_repo"] == "game-hit-feel-guide"

    # 8. v1.1 checks: SYN-01 disambiguation, SYN-05, auto-synthesis, short-session pacing & cross-round report
    no_syn01 = diagnose_syndromes(
        playtest_scores={"dimensions": {"D2": {"effective_score": 2.8}, "D5": {"effective_score": 2.6}, "D6": {"effective_score": 4.0}}}
    )
    assert "SYN-01" not in {s["id"] for s in no_syn01}
    syn05_hits = diagnose_syndromes(
        playtest_scores={"dimensions": {"D5": {"effective_score": 3.0}}},
        playtest_metrics={"personas": {"mid": {"win_rate": 0.90}, "serious": {"win_rate": 0.96}}},
    )
    assert "SYN-05" in {s["id"] for s in syn05_hits}
    ev_synth = synthesize_evidence_from_playtest(pt_scores, genre="action", rules=rules)
    assert ev_synth["calibrated"] is False
    assert score_design(ev_synth, rules=rules)["weighted"]["tested_weight"] == 100
    rep_evo = generate_report(design_score=s_ai, previous_score=s_hum, prescriptions=pr_res, previous_prescriptions=pr_res)
    assert "跨轮设计演进对比" in rep_evo

    # 9. v1.2 checks: 10 genres + alias normalization + narrative N/A weight renorm + core-dim guard
    assert len(GENRES) == 10 and CORE_DESIGN_DIMS == ("F1", "F2", "F3", "F5")
    assert normalize_genre("visual-novel") == "narrative"
    assert normalize_genre("metroidvania") == "platformer"
    assert normalize_genre("auto-battler") == "tower-defense"
    vn_sc = score_design(
        {
            "genre": "vn",
            "calibrated": False,
            "not_applicable": ["F1"],  # core dim -> must be rejected
            "dimensions": {d: {"score": 4.0, "evidence": "E2"} for d in ("F1", "F2", "F3", "F4", "F5", "F6")},
        },
        rules=rules,
    )
    assert vn_sc["genre"] == "narrative" and vn_sc["weighted"]["applicable_weight"] == 80
    assert vn_sc["weighted"]["complete"] is True and vn_sc["weighted"]["total"] == 4.0
    assert vn_sc["weighted"]["not_applicable_dims"] == ["F7", "F8"]
    assert vn_sc["weighted"]["rejected_not_applicable"] == ["F1"]
    vn_rx = build_prescriptions(
        playtest_scores={
            "genre": "vn",
            "dimensions": {
                "D1": {"effective_score": 2.8, "evidence_level": "E2"},
                "D8": {"effective_score": None, "evidence_level": "N/A", "not_applicable": True},
            },
        },
        design_score=vn_sc,
        genre="vn",
        rules=rules,
    )
    assert "F7" not in {d for it in vn_rx["prescriptions"] for d in it["design_dims"]}

    # 10. v1.3 checks: balance-curve N1-N6 + DR-07 + SVG + narrative exemption + balance_telemetry
    bal_ok = analyze_balance_curve(
        {
            "genre": "action",
            "player": {"hp": 100, "base_damage": 25, "attack_rate": 2.5, "first_hit_s": 0.15, "hit_prob": 0.9, "hitstop_ms": 60},
            "enemies": [
                {"id": "g", "tier": "fodder", "hp": 80, "weakpoint_mult": 2.0, "enemy_damage": 15, "attack_rate": 0.75, "telegraph_s": 0.45, "power_unit": 15},
                {"id": "k", "tier": "elite", "hp": 220, "shield": 50, "armor": 25, "weakpoint_mult": 1.8, "enemy_damage": 35, "attack_rate": 0.5, "telegraph_s": 0.7, "power_unit": 45},
            ],
            "upgrades": [{"id": "u1", "damage_mult": 1.3}, {"id": "u2", "damage_mult": 1.8}],
            "waves": [
                {"wave": 1, "player_power": 100, "respite_s": 4.0, "spawns": [{"enemy_id": "g", "count": 4}]},
                {"wave": 2, "player_power": 135, "respite_s": 5.0, "is_elite_peak": True, "spawns": [{"enemy_id": "k", "count": 2}, {"enemy_id": "g", "count": 2}]},
                {"wave": 3, "player_power": 160, "respite_s": 4.0, "spawns": [{"enemy_id": "g", "count": 5}]},
            ],
        },
        rules=rules,
    )
    assert bal_ok["status"] == "pass" and len(bal_ok["n6_hitfeel_coupling"]["feedback_director_mapping"]) == 4
    bal_svg = render_balance_curve_svg({}, bal_ok)
    assert "<svg" in bal_svg and "HTK" in bal_svg
    bal_sponge = analyze_balance_curve(
        {"genre": "action", "player": {"hp": 100, "base_damage": 25, "attack_rate": 2.0}, "enemies": [{"id": "s", "tier": "fodder", "hp": 625}]},
        rules=rules,
    )
    assert bal_sponge["status"] == "fail" and any(x["code"] == "DR-07" and x["blocking"] for x in bal_sponge["redlines"])
    bal_vn = analyze_balance_curve({"genre": "narrative"}, rules=rules)
    assert bal_vn["combat_applicable"] is False and bal_vn["status"] == "not_applicable"

    print(
        "SELF-TEST OK (design_eval v1.3: rules=100%, 10 genres, 7 redlines DR-01..DR-07, "
        f"ai_cap={s_ai['weighted']['total']}, human={s_hum['weighted']['total']}, "
        f"vn_renorm={vn_sc['weighted']['total']}/{vn_sc['weighted']['applicable_weight']}, "
        f"prescriptions={len(pr_res['prescriptions'])})"
    )
    return 0
