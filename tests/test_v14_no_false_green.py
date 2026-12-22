"""坏输入、空数据、写错的名字都不能判通过；处方只写真正命中的东西，P0 不丢。"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from design_eval.cli import main  # noqa: E402
from design_eval.pacing_curve import analyze_pacing  # noqa: E402
from design_eval.prescribe import build_prescriptions  # noqa: E402

TEMPLATES = {
    "loop-audit": "loop-spec",
    "choice-audit": "choice-table",
    "economy-sim": "economy-graph",
    "pacing-curve": "pacing-timeline",
    "balance-curve": "balance-curve",
}


def template(cmd: str) -> dict:
    return json.loads((ROOT / "templates" / f"{TEMPLATES[cmd]}.example.json").read_text(encoding="utf-8"))


def run(tmp_path: Path, cmd: str, doc: object, *extra: str, name: str = "in.json") -> tuple[int, dict]:
    src, out = tmp_path / name, tmp_path / "out.json"
    text = doc if isinstance(doc, (str, bytes)) else json.dumps(doc, ensure_ascii=False)
    src.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    out.unlink(missing_ok=True)
    code = main([cmd, str(src), "--out", str(out), *extra])
    return code, json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}


@pytest.mark.parametrize("cmd", TEMPLATES)
def test_template_passes_and_empty_is_untested(tmp_path: Path, cmd: str) -> None:
    assert run(tmp_path, cmd, template(cmd), "--require-pass")[0] == 0
    code, res = run(tmp_path, cmd, {"genre": "action"}, "--require-pass")
    assert (code, res["status"]) == (2, "untested")


@pytest.mark.parametrize("bad", ['{"decision_points": [', "", "- a\n- b\n", '{"genre": "action",}'])
def test_unreadable_input_is_an_error(tmp_path: Path, bad: str, capsys: pytest.CaptureFixture[str]) -> None:
    code, res = run(tmp_path, "choice-audit", bad)
    assert code == 1 and res == {}
    assert "in.json" in capsys.readouterr().err


def test_bom_json_is_read(tmp_path: Path) -> None:
    doc = template("choice-audit")
    for opt, rate in zip(doc["decision_points"][0]["options"], (0.9, 0.05, 0.05)):
        opt["pick_rate"] = rate
    assert run(tmp_path, "choice-audit", "\ufeff" + json.dumps(doc))[1]["status"] == "fail"


def _spec(tier: str = "fodder", armor: dict | None = None, armor_value: float = 0) -> dict:
    return {
        "genre": "action",
        "armor_model": armor or {"type": "ratio", "k": 100},
        "player": {"base_damage": 25},
        "enemies": [{"id": "e1", "tier": tier, "hp": 5000, "armor": armor_value}],
    }


@pytest.mark.parametrize("tier", ["fodder", "minion", "normal", "杂兵"])
def test_sponge_fodder_is_blocked_under_every_alias(tmp_path: Path, tier: str) -> None:
    assert run(tmp_path, "balance-curve", _spec(tier), "--require-pass")[0] == 2


def test_unknown_enum_or_reference_is_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tmp_path, "balance-curve", _spec("trashmob"))[0] == 1
    assert "enemies[0].tier" in capsys.readouterr().err
    assert run(tmp_path, "balance-curve", _spec(armor={"type": "subtractive"}))[0] == 1
    waves = {**_spec(), "waves": [{"wave": 1, "spawns": [{"enemy_id": "typo", "count": 3}]}]}
    assert run(tmp_path, "balance-curve", waves)[0] == 1
    graph = template("economy-sim")
    graph["sources"][0]["to"] = "typo"
    assert run(tmp_path, "economy-sim", graph)[0] == 1
    assert "sources[0].to='typo'" in capsys.readouterr().err


def test_choice_entropy_has_warn_and_block_tiers(tmp_path: Path) -> None:
    doc = template("choice-audit")
    options = doc["decision_points"][0]["options"][:3]
    doc["decision_points"] = [{**doc["decision_points"][0], "options": options}]
    for rates, status in (((0.80, 0.19, 0.01), "fail"), ((0.64, 0.33, 0.03), "warning"), ((0.4, 0.3, 0.3), "pass")):
        for opt, rate in zip(options, rates):
            opt["pick_rate"] = rate
        assert run(tmp_path, "choice-audit", doc)[1]["status"] == status, rates
    for opt in options:
        opt.pop("pick_rate")
    assert "没有 pick_rate" in run(tmp_path, "choice-audit", doc)[1]["warnings"][0]


def test_dried_up_critical_pool_blocks(tmp_path: Path) -> None:
    graph = {
        "genre": "action",
        "pools": [{"id": "ammo", "initial": 100, "critical_for_action": True}, {"id": "gold", "initial": 0}],
        "sources": [{"id": "s", "to": "gold", "rate": 500}],
        "drains": [{"id": "d", "from": "ammo", "rate": 3}],
    }
    _, res = run(tmp_path, "economy-sim", graph, "--turns", "30")
    assert [r["code"] for r in res["redlines"]] == ["DR-03"] and "干涸" in res["redlines"][0]["detail"]
    assert any("gold 初值为 0" in w for w in res["warnings"])


@pytest.mark.skipif(shutil.which("node") is None, reason="没有 node，实验室内核对拍未测")
def test_lab_kernel_agrees_with_cli(tmp_path: Path) -> None:
    choice = template("choice-audit")
    options = choice["decision_points"][0]["options"][:3]
    for opt, rate in zip(options, (0.80, 0.19, 0.01)):
        opt["pick_rate"] = rate
    choice["decision_points"] = [{**choice["decision_points"][0], "options": options}]
    dry = {"genre": "action", "pools": [{"id": "ammo", "initial": 100, "critical_for_action": True}], "drains": [{"id": "d", "from": "ammo", "rate": 3}], "turns": 30}
    js = (
        "globalThis.window=globalThis;const fs=require('fs');"
        "for(const f of ['design_rules_data.js','design_sim.js'])(0,eval)(fs.readFileSync('demo/engine/'+f,'utf8'));"
        "const [c,e]=JSON.parse(fs.readFileSync(0,'utf8'));"
        "console.log(JSON.stringify([DesignSim.auditChoices(c,DESIGN_RULES).status,DesignSim.simulateEconomy(e,{},DESIGN_RULES).status]))"
    )
    out = subprocess.run(["node", "-e", js], cwd=ROOT, input=json.dumps([choice, dry]), capture_output=True, text=True, encoding="utf-8", check=True)
    cli = [run(tmp_path, "choice-audit", choice)[1]["status"], run(tmp_path, "economy-sim", dry)[1]["status"]]
    assert json.loads(out.stdout) == cli == ["fail", "fail"]


def test_playtest_persona_names_are_checked_too() -> None:
    timeline = template("pacing-curve")
    timeline["personas"] = {"serious": {"win_rate": 0.10}, "learning": {"win_rate": 0.01}, "pro": {"win_rate": 1.0}}
    res = analyze_pacing(timeline)
    assert {d["persona"] for d in res["persona_gradient"]["band_deviations"]} == {"skilled", "learner"}
    assert any("不认识的画像名 pro" in w for w in res["warnings"])


def test_unknown_genre_is_announced(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from design_eval.schema import normalize_genre

    assert normalize_genre("塔防") == "tower-defense" and normalize_genre("模拟经营") == "management"
    assert normalize_genre("no-such-genre") == "action"
    assert "no-such-genre" in capsys.readouterr().err


LOW = {"dimensions": {d: {"effective_score": 2.4, "evidence_level": "E2"} for d in ("D1", "D4", "D5", "D6", "D7", "D8", "D9", "D10")}}


def test_prescriptions_use_the_genres_own_numbers_and_steps() -> None:
    by_genre = {g: build_prescriptions(playtest_scores=LOW, genre=g)["prescriptions"] for g in ("action", "management", "narrative", "puzzle")}
    text = json.dumps(by_genre["narrative"] + by_genre["puzzle"] + by_genre["management"], ensure_ascii=False)
    for shooter_only in ("刷怪", "子弹", "穿透", "清怪"):
        assert shooter_only not in text
    assert "刷怪" in json.dumps(by_genre["action"], ensure_ascii=False)
    assert {d for it in by_genre["narrative"] for d in it["design_dims"]}.isdisjoint({"F7", "F8"})
    pace = next(it for it in by_genre["narrative"] if it["design_dims"] == ["F5"])
    assert "喘息谷占比 20-35%" in pace["numeric_starting_band"] and "<= 180s" in pace["numeric_starting_band"]


def test_only_real_hits_are_listed_as_redlines() -> None:
    res = build_prescriptions(playtest_scores=LOW, genre="action")
    assert all(it["redlines"] == [] for it in res["prescriptions"])
    zero = {"summary": {"encountered_enemy_types": 0}}
    from design_eval.scorer import synthesize_evidence_from_playtest

    good = {"dimensions": {"D7": {"effective_score": 5.0, "evidence_level": "E2"}}}
    assert synthesize_evidence_from_playtest(good, playtest_metrics=zero, genre="action")["dimensions"]["F6"]["score"] == 5.0


@pytest.mark.parametrize(
    "dims,skill",
    [(["D12"], "game-dev-process"), (["D2"], "game-dev-process"), (["D3"], "game-hit-feel-brief"), (["D11A"], "game-aesthetics-eval"), ([], "game-design-review")],
)
def test_p0_outside_design_is_handed_off_not_dropped(dims: list[str], skill: str) -> None:
    findings = {"items": [{"id": "F9", "type": "P0", "title": "t", "reason": "r", "dimensions": dims, "evidence_status": "confirmed"}]}
    res = build_prescriptions(playtest_findings=findings, genre="action")
    assert [u["target_skill"] for u in res["unrouted_findings"]] == [skill]
    assert res["prescriptions"][0]["priority"] == "P0" and "F9" in res["prescriptions"][0]["root_cause"]


def test_blocking_video_draft_becomes_a_card() -> None:
    video = {"findings_drafts": [{"code": "VF-WCAG-FLASH", "severity": "P0", "blocking": True, "title": "闪光", "dimension": "D3/M3/E8", "remediation_bridge": "game-hit-feel-add"}]}
    res = build_prescriptions(playtest_video=video, genre="action")
    assert res["unrouted_findings"][0]["target_skill"].startswith("game-hit-feel-")


def test_rerun_into_a_used_task_dir_fails_loudly(tmp_path: Path) -> None:
    doc = tmp_path / "rx.json"
    doc.write_text(json.dumps(build_prescriptions(playtest_scores=LOW, genre="action"), ensure_ascii=False), encoding="utf-8")
    assert [main(["tasks", str(doc), "--out", str(tmp_path / "t"), *x]) for x in ([], [], ["--force"])] == [0, 2, 0]


HALF_YAML = [
    'genre: action\nenemies:\n  - {"id": "a", "hp": 80}\n  - {"id": "b", "hp": 99',
    'genre: action\nenemies: [{"id": "a", "hp": 80}',
    'genre: action\nwaves:\n  - {"wave": 1, "challenge_power": 90}\nenemies:\n  - id: a',
    'enemies:\n  - {"id": "a", "hp": 80}\ngenre: "act',
]


@pytest.mark.parametrize("bad", HALF_YAML)
def test_half_written_yaml_is_an_error(tmp_path: Path, bad: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tmp_path, "balance-curve", bad, name="in.yaml") == (1, {})
    assert "in.yaml" in capsys.readouterr().err


@pytest.mark.parametrize("cmd", TEMPLATES)
def test_wrong_encoding_or_shape_names_the_file(tmp_path: Path, cmd: str, capsys: pytest.CaptureFixture[str]) -> None:
    for bad in ('{"title": "中文"}'.encode("gbk"), "{}".encode("utf-16"), "[]", "null", "3", '{"first_feedback_hook_s": NaN}'):
        assert run(tmp_path, cmd, bad) == (1, {}), bad
        err = capsys.readouterr().err
        assert "in.json" in err and len(err.splitlines()) == 1, bad


@pytest.mark.parametrize(
    "cmd,doc",
    [
        ("economy-sim", {"pools": [{"id": "gold", "initial": 5}], "sources": [{"id": "s", "to": "gold", "rates": 5}]}),
        ("pacing-curve", {"segments": [{"phase": "peak", "intensity": 90}], "first_feedback_hook_s": 3}),
        ("balance-curve", {"upgrades": [{"id": "u", "damage_mult": 1.01}]}),
        ("balance-curve", {"waves": [{"wave": 1}, {"wave": 2}]}),
    ],
)
def test_data_without_numbers_is_untested(tmp_path: Path, cmd: str, doc: dict) -> None:
    code, res = run(tmp_path, cmd, {"genre": "action", **doc}, "--require-pass")
    assert (code, res["status"]) == (2, "untested")


def test_partly_missing_numbers_are_reported(tmp_path: Path) -> None:
    graph = template("economy-sim")
    graph["drains"][0].pop("rate")
    assert any("drains[0]" in w for w in run(tmp_path, "economy-sim", graph)[1]["warnings"])
    timeline = template("pacing-curve")
    timeline["segments"][1].pop("end_s")
    assert any("segments[1]" in w for w in run(tmp_path, "pacing-curve", timeline)[1]["warnings"])


def test_misspelled_hp_is_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    doc = {"genre": "action", "horde_mode": True, "enemies": [{"id": "e1", "HP": 99999}]}
    assert run(tmp_path, "balance-curve", doc)[0] == 1
    assert "enemies[0]" in capsys.readouterr().err


def _edit(cmd: str, group: str, field: str, value: object) -> dict:
    doc = template(cmd)
    doc[group][0][field] = value
    return doc


@pytest.mark.parametrize(
    "cmd,group,field,value,where,options",
    [
        ("economy-sim", "sources", "to", "typo", "sources[0].to", "energy / gold / threat"),
        ("economy-sim", "feedback_edges", "target_node", "typo", "feedback_edges[0].target_node", "shop_reroll_and_heal"),
        ("economy-sim", "feedback_edges", "polarity", "postive", "feedback_edges[0].polarity", "positive / negative"),
        ("balance-curve", "enemies", "attack_type", "range", "enemies[0].attack_type", "melee / ranged"),
        ("choice-audit", "upgrades", "kind", "stat-filler", "upgrades[0].kind", "stat_filler"),
        ("choice-audit", "upgrades", "synergy_targets", ["UP-99"], "upgrades[0].synergy_targets", "UP-02"),
    ],
)
def test_unknown_names_list_what_is_available(
    tmp_path: Path, cmd: str, group: str, field: str, value: object, where: str, options: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(tmp_path, cmd, _edit(cmd, group, field, value))[0] == 1
    err = capsys.readouterr().err
    assert where in err and options in err.partition("可用")[2]


def test_unknown_phase_is_announced(tmp_path: Path) -> None:
    timeline = {"genre": "action", "segments": [{"phase": "preasure", "start_s": 0, "end_s": 80, "intensity": 60}]}
    res = run(tmp_path, "pacing-curve", timeline)[1]
    assert res["status"] == "warning" and any("preasure" in w and "pressure" in w for w in res["warnings"])


@pytest.mark.skipif(shutil.which("node") is None, reason="没有 node，实验室内核对拍未测")
def test_lab_word_limits_come_from_the_rules() -> None:
    js = (
        "globalThis.window=globalThis;const fs=require('fs');"
        "for(const f of ['design_rules_data.js','design_sim.js'])(0,eval)(fs.readFileSync('demo/engine/'+f,'utf8'));"
        "const R=JSON.parse(JSON.stringify(DESIGN_RULES)),d=R.redlines['DR-04'];"
        "const hit=(words,interactive)=>[DesignSim.auditLoop({onboarding_windows:[{tutorial_words:words,interactive}]},R),"
        "DesignSim.simulateKosterCorridor({tutorialWords:words,interactive},R)].map(x=>x.redlines.some(r=>r.code==='DR-04'));"
        "const out=[hit(45,false),hit(46,false),hit(90,true),hit(91,true)];"
        "d.max_tutorial_words_per_step=20;d.max_interactive_words_per_step=30;"
        "console.log(JSON.stringify([...out,hit(21,false),hit(31,true),hit(30,true)]))"
    )
    out = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [[hit, hit] for hit in (False, True, False, True, True, True, False)]


@pytest.mark.parametrize(
    "query,repo",
    [
        ({"dims": ["E6"]}, "game-hit-feel-guide"),
        ({"dims": ["E8"]}, "game-hit-feel-guide"),
        ({"keywords": ["频闪"]}, "game-hit-feel-guide"),
        ({"dims": ["V3"]}, "game-vfx-guide"),
        ({"finding_type": "vfx"}, "game-vfx-guide"),
        ({"finding_type": "L5"}, "game-aesthetics-guide"),
        ({"finding_type": "painterly"}, "game-painterly-chibi-3d-guide"),
        ({"finding_type": "crash"}, "game-dev-guide"),
    ],
)
def test_route_honours_the_ownership_table(query: dict, repo: str) -> None:
    from design_eval.prescribe import route_five_repos

    res = route_five_repos(**query)
    assert (res["matched"], res["primary_repo"]) == (True, repo)


@pytest.mark.parametrize("dim,skill", [("D11A.A1", "game-aesthetics-eval"), ("D11A.A4", "game-hit-feel-brief")])
def test_p0_on_an_art_anchor_goes_where_route_sends_it(dim: str, skill: str) -> None:
    findings = {"items": [{"id": "F9", "type": "P0", "title": "t", "dimensions": [dim]}]}
    assert [u["target_skill"] for u in build_prescriptions(playtest_findings=findings)["unrouted_findings"]] == [skill]


@pytest.mark.parametrize("genre", ["narrative", "puzzle", "management", "card-rpg", "tower-defense"])
def test_combat_targets_stay_in_realtime_genres(genre: str) -> None:
    items = build_prescriptions(playtest_scores=LOW, genre=genre)["prescriptions"]
    text = json.dumps([[it["numeric_starting_band"], it["minimal_greybox_experiment"]] for it in items], ensure_ascii=False)
    assert not [w for w in ("前摇", "走位", "unfair_death", "不公平死亡", "3 个波次") if w in text]
