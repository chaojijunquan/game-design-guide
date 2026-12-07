#!/usr/bin/env python3
"""Offline Chromium browser self-test & Python CLI parity verifier for Game Design Lab.

Usage:
    python -B source-notes/lab_selftest.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LAB_PATH = ROOT / "demo" / "design-lab.html"
INDEX_PATH = ROOT / "index.html"
DEMO_INDEX_PATH = ROOT / "demo" / "index.html"
CLI_PATH = ROOT / "tools" / "design_eval_cli.py"
TEMPLATES_DIR = ROOT / "templates"
FIXTURE_DIR = ROOT / "fixtures" / "arena-dodge-playtest-sample"

TABS = ["koster", "mda", "choices", "pacing", "economy", "bridge"]
SIZE_LIMITS = {
    "design_sim.js": 35 * 1024,
    "design_lab_ui.js": 40 * 1024,
}


def _find_cached_chromium() -> Optional[Path]:
    cache_roots: List[Path] = []
    env_dir = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env_dir and env_dir != "0":
        cache_roots.append(Path(env_dir))
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        cache_roots.append(Path(local_app) / "ms-playwright")
    home = Path.home()
    cache_roots.extend([
        home / "AppData" / "Local" / "ms-playwright",
        home / ".cache" / "ms-playwright",
        home / "Library" / "Caches" / "ms-playwright",
    ])
    rel_bins = (
        Path("chrome-win64") / "chrome.exe",
        Path("chrome-win") / "chrome.exe",
        Path("chrome-linux") / "chrome",
        Path("chrome-linux64") / "chrome",
        Path("chrome-mac") / "Chromium.app" / "Contents" / "MacOS" / "Chromium",
    )
    for root in cache_roots:
        if not root.is_dir():
            continue
        for folder in sorted(root.glob("chromium-*"), reverse=True):
            for rel in rel_bins:
                cand = folder / rel
                if cand.is_file():
                    return cand
    return None


def _launch_chromium(p: Playwright) -> Browser:
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        cached = _find_cached_chromium()
        if cached is not None:
            return p.chromium.launch(headless=True, executable_path=str(cached))
        for channel in ("chrome", "msedge"):
            try:
                return p.chromium.launch(headless=True, channel=channel)
            except Exception:
                continue
        raise


def _attach_gates(page: Page) -> tuple[List[str], List[str]]:
    external_urls: List[str] = []
    errors: List[str] = []

    def _route(route: Any) -> None:
        url = str(route.request.url)
        if url.startswith("file://") or url.startswith("data:") or url.startswith("about:"):
            route.continue_()
        else:
            external_urls.append(url)
            route.abort()

    page.route("**/*", _route)
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    return external_urls, errors


def _run_cli(args: Sequence[str]) -> Dict[str, Any]:
    cmd = [sys.executable, "-B", str(CLI_PATH), *args]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"CLI error ({proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def _assert_close(a: Any, b: Any, label: str, tol: float = 1e-4) -> None:
    if b is None:
        if a is not None:
            raise AssertionError(f"{label}: expected None, got {a!r}")
        return
    if a is None or abs(float(a) - float(b)) > tol:
        raise AssertionError(f"{label}: JS={a!r} != Py={b!r}")


def static_checks() -> None:
    for fname, limit in SIZE_LIMITS.items():
        p = ROOT / "demo" / "engine" / fname
        if not p.is_file():
            raise AssertionError(f"missing {p}")
        sz = p.stat().st_size
        if sz >= limit:
            raise AssertionError(f"{fname}: {sz} B >= limit {limit} B")
        text = p.read_text(encoding="utf-8")
        if re.search(r"\bfetch\s*\(", text) or "XMLHttpRequest" in text:
            raise AssertionError(f"{fname} contains network API call")
        if "\r\n" in text:
            raise AssertionError(f"{fname} has CRLF line endings")

    lab_html = LAB_PATH.read_text(encoding="utf-8")
    if re.search(r'<script[^>]+src="https?:|<link[^>]+rel="stylesheet"|<img[^>]+src="https?:|@import|url\(\s*[\'"]?https?:', lab_html):
        raise AssertionError("design-lab.html references external network resource")
    if 'type="module"' in lab_html:
        raise AssertionError("design-lab.html uses type=module")

    fav_re = re.compile(r'<link rel="icon"[^>]*href="(data:image/svg\+xml,[^"]+)"')
    favs = {}
    for p in (INDEX_PATH, DEMO_INDEX_PATH, LAB_PATH):
        m = fav_re.search(p.read_text(encoding="utf-8"))
        if not m:
            raise AssertionError(f"{p.name} missing inline SVG favicon")
        favs[p.name] = m.group(1)
    if len(set(favs.values())) != 1:
        raise AssertionError(f"favicon mismatch across entry HTML files: {favs.keys()}")

    if "location.replace('demo/design-lab.html'" not in INDEX_PATH.read_text(encoding="utf-8"):
        raise AssertionError("root index.html missing location.replace('demo/design-lab.html')")
    if "location.replace('design-lab.html'" not in DEMO_INDEX_PATH.read_text(encoding="utf-8"):
        raise AssertionError("demo/index.html missing location.replace('design-lab.html')")


def run_ui_and_parity(page: Page) -> None:
    uri = LAB_PATH.resolve().as_uri()
    for theme in ("dark", "light"):
        page.goto(f"{uri}?theme={theme}&record=1", wait_until="load")
        page.wait_for_function("() => window.__DESIGN_LAB__ && window.__DESIGN_LAB__.ready === true", timeout=15000)
        cur_th = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
        if cur_th != theme:
            raise AssertionError(f"theme mismatch: expected {theme}, got {cur_th}")

        # Traverse all 6 tabs via API and verify stage content + canvas rendering
        for tid in TABS:
            ok = page.evaluate("(id) => window.__DESIGN_LAB__.setTab(id)", tid)
            if not ok:
                raise AssertionError(f"setTab({tid}) returned false")
            st = page.evaluate("() => window.__DESIGN_LAB__.getState().tab")
            if st != tid:
                raise AssertionError(f"tab state {st} != {tid}")
            if tid != "bridge":
                non_blank = page.evaluate(f"""() => {{
                    const cv = document.querySelector('#stage-col canvas');
                    if (!cv || cv.width === 0 || cv.height === 0) return false;
                    const data = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
                    const seen = new Set();
                    for (let i = 0; i < data.length; i += 4 * 113) seen.add((data[i]<<16)|(data[i+1]<<8)|data[i+2]);
                    return seen.size >= 4;
                }}""")
                if not non_blank:
                    raise AssertionError(f"canvas blank on tab={tid} theme={theme}")

        # Test keyboard shortcuts 1-6
        page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
        for idx, tid in enumerate(TABS, start=1):
            page.keyboard.press(str(idx))
            st = page.evaluate("() => window.__DESIGN_LAB__.getState().tab")
            if st != tid:
                raise AssertionError(f"hotkey {idx} did not switch to {tid} (got {st})")

    # Test presets + DR-01/DR-02/DR-03 trigger checks
    page.evaluate("() => window.__DESIGN_LAB__.setTab('mda')")
    page.evaluate("() => window.__DESIGN_LAB__.applyPreset('mda:conflict')")
    if "DR-01" not in page.locator("#verdict-col").inner_text():
        raise AssertionError("mda:conflict failed to trigger DR-01")

    page.evaluate("() => window.__DESIGN_LAB__.setTab('choices')")
    page.evaluate("() => window.__DESIGN_LAB__.applyPreset('choices:dominant')")
    if "DR-02" not in page.locator("#verdict-col").inner_text():
        raise AssertionError("choices:dominant failed to trigger DR-02")

    page.evaluate("() => window.__DESIGN_LAB__.setTab('economy')")
    page.evaluate("() => window.__DESIGN_LAB__.applyPreset('economy:snowball')")
    if "DR-03" not in page.locator("#verdict-col").inner_text():
        raise AssertionError("economy:snowball failed to trigger DR-03")

    # Test importing local merged.json in bridge tab
    merged_sample = json.loads((FIXTURE_DIR / "merged.json").read_text(encoding="utf-8"))
    imp = page.evaluate("(obj) => window.__DESIGN_LAB__.importMergedJson(obj, 'merged.json')", merged_sample)
    if imp["rx"]["prescription_count"] < 5:
        raise AssertionError(f"imported merged.json produced too few prescriptions: {imp['rx']['prescription_count']}")

    # ---- Python CLI vs JS DesignSim Parity Checks ----
    # 1. brief
    brief_in = json.loads((TEMPLATES_DIR / "design-brief.example.json").read_text(encoding="utf-8"))
    py_brief = _run_cli(["brief", "templates/design-brief.example.json"])
    js_brief = page.evaluate("(d) => window.DesignSim.auditBrief(d, window.DESIGN_RULES)", brief_in)
    assert js_brief["status"] == py_brief["status"], f"brief status {js_brief['status']} != {py_brief['status']}"
    _assert_close(js_brief["elegance_ratio"], py_brief["elegance_ratio"], "brief.elegance_ratio")
    assert js_brief["mda_target_count"] == py_brief["mda_target_count"]

    # 2. loop-audit
    loop_in = json.loads((TEMPLATES_DIR / "loop-spec.example.json").read_text(encoding="utf-8"))
    py_loop = _run_cli(["loop-audit", "templates/loop-spec.example.json"])
    js_loop = page.evaluate("(d) => window.DesignSim.auditLoop(d, window.DESIGN_RULES)", loop_in)
    assert js_loop["status"] == py_loop["status"]
    assert js_loop["max_unchunked_concepts_30s"] == py_loop["max_unchunked_concepts_30s"]
    _assert_close(js_loop["four_step_coverage"], py_loop["four_step_coverage"], "loop.four_step_coverage")
    _assert_close(js_loop["elegance_ratio"], py_loop["elegance_ratio"], "loop.elegance_ratio")

    # 3. choice-audit
    ch_in = json.loads((TEMPLATES_DIR / "choice-table.example.json").read_text(encoding="utf-8"))
    py_ch = _run_cli(["choice-audit", "templates/choice-table.example.json"])
    js_ch = page.evaluate("(d) => window.DesignSim.auditChoices(d, window.DESIGN_RULES)", ch_in)
    assert js_ch["status"] == py_ch["status"]
    _assert_close(js_ch["decision_audits"][0]["normalized_entropy"], py_ch["decision_audits"][0]["normalized_entropy"], "choice.entropy")
    _assert_close(js_ch["decision_audits"][0]["max_pick_share"], py_ch["decision_audits"][0]["max_pick_share"], "choice.max_pick_share")
    _assert_close(js_ch["upgrade_audit"]["keystone_ratio"], py_ch["upgrade_audit"]["keystone_ratio"], "choice.keystone_ratio")
    _assert_close(js_ch["upgrade_audit"]["synergy_connectivity"], py_ch["upgrade_audit"]["synergy_connectivity"], "choice.synergy")

    # 4. pacing-curve
    pac_in = json.loads((TEMPLATES_DIR / "pacing-timeline.example.json").read_text(encoding="utf-8"))
    py_pac = _run_cli(["pacing-curve", "templates/pacing-timeline.example.json"])
    js_pac = page.evaluate("(d) => window.DesignSim.analyzePacing(d, window.DESIGN_RULES)", pac_in)
    assert js_pac["status"] == py_pac["status"]
    _assert_close(js_pac["relief_ratio"], py_pac["relief_ratio"], "pacing.relief_ratio")
    _assert_close(js_pac["dead_wait_ratio"], py_pac["dead_wait_ratio"], "pacing.dead_wait_ratio")
    _assert_close(js_pac["max_continuous_high_pressure_s"], py_pac["max_continuous_high_pressure_s"], "pacing.max_hp")

    # 5. economy-sim (deterministic same-seed + zero-variance exact match + 200-run parity)
    eco_in = json.loads((TEMPLATES_DIR / "economy-graph.example.json").read_text(encoding="utf-8"))
    py_eco = _run_cli(["economy-sim", "templates/economy-graph.example.json", "--runs", "200", "--seed", "42"])
    js_eco1 = page.evaluate("(d) => window.DesignSim.simulateEconomy(d, {runs:200,seed:42}, window.DESIGN_RULES)", eco_in)
    js_eco2 = page.evaluate("(d) => window.DesignSim.simulateEconomy(d, {runs:200,seed:42}, window.DESIGN_RULES)", eco_in)
    assert js_eco1 == js_eco2, "JS economy-sim not deterministic for same seed"
    assert js_eco1["status"] == py_eco["status"], f"eco status {js_eco1['status']} != {py_eco['status']}"
    assert js_eco1["deadlock_rate"] == py_eco["deadlock_rate"]
    assert abs(js_eco1["max_inflation_ratio"] - py_eco["max_inflation_ratio"]) < 0.15

    # 6. score (including AI 4.5 cap check)
    ev_in = json.loads((TEMPLATES_DIR / "design-evidence.example.json").read_text(encoding="utf-8"))
    ev_in["dimensions"]["F1"]["score"] = 5.0
    py_sc = _run_cli(["score", "templates/design-evidence.example.json"])
    js_sc_exact = page.evaluate("(d) => window.DesignSim.scoreDesign(d, [], window.DESIGN_RULES)", json.loads((TEMPLATES_DIR / "design-evidence.example.json").read_text(encoding="utf-8")))
    _assert_close(js_sc_exact["weighted"]["total"], py_sc["weighted"]["total"], "score.weighted.total")
    assert js_sc_exact["status"] == py_sc["status"]
    js_sc_cap = page.evaluate("(d) => window.DesignSim.scoreDesign(d, [], window.DESIGN_RULES)", ev_in)
    assert js_sc_cap["ai_capped"] is True and js_sc_cap["dimensions"]["F1"]["effective_score"] == 4.5

    # 7. prescribe & route
    py_rx = _run_cli([
        "prescribe",
        "--playtest-scores", "fixtures/arena-dodge-playtest-sample/merged.json",
        "--playtest-metrics", "fixtures/arena-dodge-playtest-sample/metrics.json",
        "--playtest-findings", "fixtures/arena-dodge-playtest-sample/findings.json",
        "--playtest-video", "fixtures/arena-dodge-playtest-sample/video-score.json",
    ])
    js_rx = page.evaluate("""() => window.DesignSim.buildPrescriptions({
        playtest_scores: window.DESIGN_SAMPLE_PLAYTEST.merged,
        playtest_metrics: window.DESIGN_SAMPLE_PLAYTEST.metrics,
        playtest_findings: window.DESIGN_SAMPLE_PLAYTEST.findings,
        playtest_video: window.DESIGN_SAMPLE_PLAYTEST.video
    }, window.DESIGN_RULES)""")
    assert js_rx["prescription_count"] == py_rx["prescription_count"], f"rx count {js_rx['prescription_count']} != {py_rx['prescription_count']}"
    assert js_rx["five_repo_summary"] == py_rx["five_repo_summary"], f"five_repo_summary {js_rx['five_repo_summary']} != {py_rx['five_repo_summary']}"
    assert len(js_rx["keep_highlights"]) == len(py_rx["keep_highlights"])
    assert [s["id"] for s in js_rx["syndromes"]] == [s["id"] for s in py_rx["syndromes"]], "syndromes parity mismatch"

    # 8. v1.1 parity: SYN-01 disambiguation, SYN-05 & short-session pacing / upper ceiling saturation
    js_no_syn1 = page.evaluate("""() => window.DesignSim.diagnoseSyndromes({
        playtest_scores: {dimensions: {D2: {effective_score: 2.8}, D5: {effective_score: 2.6}, D6: {effective_score: 4.0}}}
    }).map((s) => s.id)""")
    assert "SYN-01" not in js_no_syn1, f"JS false-positive SYN-01: {js_no_syn1}"
    js_syn5 = page.evaluate("""() => window.DesignSim.diagnoseSyndromes({
        playtest_scores: {dimensions: {D5: {effective_score: 3.1}}},
        playtest_metrics: {personas: {mid: {win_rate: 0.90}, serious: {win_rate: 0.95}}}
    }).map((s) => s.id)""")
    assert "SYN-05" in js_syn5, f"JS missing SYN-05: {js_syn5}"
    js_short_pac = page.evaluate("""() => window.DesignSim.analyzePacing({
        genre: "action", first_feedback_hook_s: 8, total_duration_s: 60,
        segments: [{start_s: 0, end_s: 10, phase: "hook", intensity: 35}, {start_s: 10, end_s: 60, phase: "boss", intensity: 90}],
        personas: {novice: {win_rate: 0.2}, mid: {win_rate: 0.96}, skilled: {win_rate: 0.98}, learner: {win_rate: 0.5}}
    }, window.DESIGN_RULES)""")
    assert js_short_pac["status"] == "warning" and js_short_pac["persona_gradient"]["upper_ceiling_saturated"] is True

    py_rt = _run_cli(["route", "--dims", "D6", "--finding-type", "P0"])
    js_rt = page.evaluate("() => window.DesignSim.routeFiveRepos({dims:['D6'], finding_type:'P0'}, window.DESIGN_RULES)")
    assert js_rt["primary_repo"] == py_rt["primary_repo"] == "game-design-guide"

    # 9. v1.2 parity: 10-genre dropdown, no horizontal overflow, alias normalization & narrative N/A weight renorm
    page.evaluate("() => window.__DESIGN_LAB__.setTab('pacing')")
    g_cnt = page.evaluate("() => document.querySelectorAll('#p-g option').length")
    assert g_cnt == 10, f"expected 10 genres in pacing dropdown, got {g_cnt}"
    overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
    assert not overflow, "horizontal overflow detected on pacing tab"
    js_alias = page.evaluate("() => [window.DesignSim.normalizeGenre('visual-novel', window.DESIGN_RULES), window.DesignSim.normalizeGenre('metroidvania', window.DESIGN_RULES), window.DesignSim.normalizeGenre('auto_battler', window.DESIGN_RULES)]")
    assert js_alias == ["narrative", "platformer", "tower-defense"], f"JS alias mismatch: {js_alias}"
    js_vn = page.evaluate("""() => window.DesignSim.scoreDesign({
        genre: "vn", calibrated: false, not_applicable: ["F1"],
        dimensions: {F1:{score:4,evidence:"E2"},F2:{score:4,evidence:"E2"},F3:{score:4,evidence:"E2"},F4:{score:4,evidence:"E2"},F5:{score:4,evidence:"E2"},F6:{score:4,evidence:"E2"}}
    }, [], window.DESIGN_RULES)""")
    assert js_vn["genre"] == "narrative" and js_vn["weighted"]["applicable_weight"] == 80
    assert js_vn["weighted"]["complete"] is True and js_vn["weighted"]["total"] == 4.0
    assert js_vn["weighted"]["not_applicable_dims"] == ["F7", "F8"]
    assert js_vn["weighted"]["rejected_not_applicable"] == ["F1"]


def main() -> int:
    static_checks()
    with sync_playwright() as p:
        browser = _launch_chromium(p)
        try:
            ctx = browser.new_context(viewport={"width": 1400, "height": 920}, device_scale_factor=1)
            try:
                page = ctx.new_page()
                ext_urls, errors = _attach_gates(page)
                run_ui_and_parity(page)
                if ext_urls:
                    raise AssertionError(f"External requests detected: {ext_urls}")
                if errors:
                    raise AssertionError(f"Console/page errors detected: {errors}")
            finally:
                ctx.close()
        finally:
            browser.close()
    print("[PASS] full self-test: 0 external requests, 0 console/page errors, 6 tabs x 2 themes, hotkeys 1-6, and 8-subcommand Python CLI parity verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
