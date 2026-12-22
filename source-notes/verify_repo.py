#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nine repository gates for game-design-guide.

Stdlib only. PNG width is read directly from the IHDR chunk without Pillow.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import py_compile
import re
import subprocess
import sys
import tempfile
from typing import List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "source-notes"))
import check_skill_meta  # noqa: E402

TEXT_EXTS = {
    ".md", ".json", ".yaml", ".py", ".js", ".mjs", ".html", ".ps1", ".sh", ".gd", ".cs", ".txt",
}
LOCAL_ONLY_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".pytest_cache"}

SKILLS = (
    "game-design-brief",
    "game-design-loop",
    "game-design-balance",
    "game-design-review",
)
CODE_MIRRORS = (
    "godot/pacing_economy_director.gd",
    "phaser/pacing-economy-director.js",
    "unity/PacingEconomyDirector.cs",
)
REDLINES = ("DR-01", "DR-02", "DR-03", "DR-04", "DR-05", "DR-06", "DR-07")
GENRES = (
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
REPOS = (
    "game-design-guide",
    "game-dev-guide",
    "game-hit-feel-guide",
    "game-ui-guide",
    "game-playtest-guide",
)
DIAGRAMS = (
    "fig01-five-repo-ecosystem.png",
    "fig02-koster-pattern-chunking-corridor.png",
    "fig03-mda-and-sylvester-emotion-engine.png",
    "fig04-concentric-loops-30s-3m-30m.png",
    "fig05-meier-triangularity-and-synergy.png",
    "fig06-schell-interest-curve-and-pacing.png",
    "fig07-machinations-economy-feedback.png",
    "fig08-playtest-to-design-prescription.png",
)
GIFS = (
    ("gif00-hero-design-lab.gif", 3072 * 1024),
    ("gif01-koster-chunking-flow.gif", 1536 * 1024),
    ("gif02-mda-loop-diagnosis.gif", 1536 * 1024),
    ("gif03-meier-choice-synergy.gif", 1536 * 1024),
    ("gif04-schell-pacing-curve.gif", 1536 * 1024),
    ("gif05-machinations-economy-sim.gif", 1536 * 1024),
)
LAB_SIZE_LIMITS = (
    ("demo/engine/design_sim.js", 35 * 1024),
    ("demo/engine/design_lab_ui.js", 40 * 1024),
)
LINK_RE = re.compile(
    r"(?:\[[^\]]*\]\(|!\[[^\]]*\]\()([^)\s]+)|(?:src|href)=\"([^\"]+)\"|srcset=\"([^\"]+)\"",
    re.IGNORECASE,
)


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def iter_text_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if LOCAL_ONLY_DIRS.intersection(path.relative_to(ROOT).parts):
            continue
        if path.suffix.lower() in TEXT_EXTS:
            yield path


def _piece(*parts: str) -> str:
    return "".join(parts)


def check_encoding(errors: List[str]) -> None:
    """Gate 1: UTF-8 without BOM + LF newlines on all tracked text files."""
    for path in iter_text_files():
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"[ENCODING/BOM] {rel(path)}")
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"[ENCODING/UTF8] {rel(path)}: {exc}")
            continue
        if b"\r\n" in raw or b"\r" in raw:
            errors.append(f"[ENCODING/CRLF] {rel(path)}")


def structural_privacy_patterns() -> List[re.Pattern[str]]:
    """Build generic local-path and internal-codename patterns without self-matching."""
    ws = _piece("/", "workspace", "/")
    steam_tmp = _piece("/", "tmp", "/", "steam")
    drive_c = _piece("C", ":", "/")
    drive_d = _piece("D", ":", "/")
    drive_win = _piece(r"[A-Za-z]", ":", r"[/\\]", r"(?:PROJ|Users)", r"[/\\]")
    bot_a = _piece("codex", "-bot")
    bot_b = _piece("kimi", "-bot")
    bot_c = _piece("codex", "-lead-bot")
    lane = _piece("tt", "-gd-")
    model = _piece("gpt", "-6", r"\.2")
    codenames = "|".join(
        [
            re.escape(bot_a),
            re.escape(bot_b),
            re.escape(bot_c),
            re.escape(lane) + r"[a-z0-9-]+",
            model,
        ]
    )
    sources = (
        re.escape(ws),
        re.escape(steam_tmp),
        re.escape(drive_c),
        re.escape(drive_d),
        drive_win,
        r"PartnerID\s+\d+",
        r"\b(?:" + codenames + r")\b",
    )
    return [re.compile(pat) for pat in sources]


def check_privacy(errors: List[str], privacy_list: Optional[str]) -> None:
    """Gate 2: Zero local paths or internal codenames."""
    patterns = structural_privacy_patterns()
    extra = None
    if privacy_list:
        lp = Path(privacy_list)
        if not lp.is_file():
            errors.append(f"[PRIVACY] privacy list not found: {lp}")
        else:
            raw = json.loads(lp.read_text(encoding="utf-8"))
            terms = raw.get("terms") if isinstance(raw, dict) else raw
            if isinstance(terms, list):
                cleaned = [t.strip() for t in terms if isinstance(t, str) and t.strip()]
                if cleaned:
                    extra = re.compile("|".join(re.escape(t) for t in cleaned), re.IGNORECASE)

    for path in iter_text_files():
        text = path.read_text(encoding="utf-8")
        for pat in patterns:
            m = pat.search(text)
            if m:
                errors.append(f"[PRIVACY] {rel(path)}: matched structural pattern ({m.group(0)!r})")
                break
        else:
            if extra is not None:
                m = extra.search(text)
                if m:
                    errors.append(f"[PRIVACY] {rel(path)}: matched external term")


def check_skills(errors: List[str]) -> None:
    """Gate 3: 4 skills SKILL.md <= 60 lines, exact frontmatter keys, no README/CHANGELOG, no '../../'."""
    for name in SKILLS:
        folder = ROOT / "skills" / name
        skill_md = folder / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"[SKILLS] missing skills/{name}/SKILL.md")
            continue
        text = skill_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        if len(lines) > 60:
            errors.append(f"[SKILLS] skills/{name}/SKILL.md has {len(lines)} lines (> 60)")
        front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not front:
            errors.append(f"[SKILLS] skills/{name}/SKILL.md missing YAML frontmatter")
        else:
            keys = [
                ln.split(":", 1)[0].strip()
                for ln in front.group(1).splitlines()
                if ln and not ln.startswith(" ")
            ]
            if set(keys) != {"name", "description"}:
                errors.append(f"[SKILLS] skills/{name}/SKILL.md frontmatter keys={keys} != ['name', 'description']")
        for forbidden in ("README.md", "CHANGELOG.md"):
            if (folder / forbidden).exists() or any(folder.rglob(forbidden)):
                errors.append(f"[SKILLS] skills/{name} must not contain {forbidden}")
        for path in folder.rglob("*"):
            if path.is_file() and path.suffix.lower() in TEXT_EXTS:
                if "../../" in path.read_text(encoding="utf-8"):
                    errors.append(f"[SKILLS] relative '../../' found in {rel(path)}")


def check_rules(errors: List[str]) -> None:
    """Gate 4: Rules JSON weights=100, 6 redlines, configs/*.yaml valid JSON, gen_guide_tables --check."""
    rules_path = ROOT / "data" / "design-rules.v1.0.json"
    if not rules_path.is_file():
        errors.append("[RULES] missing data/design-rules.v1.0.json")
        return
    try:
        rules = json.loads(rules_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"[RULES] invalid JSON in data/design-rules.v1.0.json: {exc}")
        return

    dims = rules.get("dimensions") or {}
    if len(dims) != 8 or sum(int(dims[d]["weight"]) for d in dims) != 100:
        errors.append(f"[RULES] F1-F8 dimensions count/weights invalid: count={len(dims)}")

    rls = rules.get("redlines") or {}
    missing_rl = [r for r in REDLINES if r not in rls]
    if missing_rl:
        errors.append(f"[RULES] missing redlines: {missing_rl}")

    genres = rules.get("genres") or {}
    missing_g = [g for g in GENRES if g not in genres]
    if missing_g:
        errors.append(f"[RULES] missing genres: {missing_g}")

    routing = rules.get("five_repo_routing") or {}
    missing_rp = [rp for rp in REPOS if rp not in routing]
    if missing_rp:
        errors.append(f"[RULES] missing five_repo_routing entries: {missing_rp}")
    else:
        got_skills = routing["game-design-guide"].get("target_skills")
        if got_skills != list(SKILLS):
            errors.append(f"[RULES] game-design-guide target_skills={got_skills} != {list(SKILLS)}")

    cfg_files = sorted((ROOT / "configs").glob("*.yaml"))
    if not cfg_files:
        errors.append("[RULES] no configs/*.yaml files found")
    for cfg in cfg_files:
        try:
            json.loads(cfg.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"[RULES] configs/{cfg.name} is not valid JSON: {exc}")

    gen_script = ROOT / "source-notes" / "gen_guide_tables.py"
    if not gen_script.is_file():
        errors.append("[RULES] missing source-notes/gen_guide_tables.py")
    else:
        proc = subprocess.run(
            [sys.executable, "-B", str(gen_script), "--check", "--files", "游戏设计指南.md", "README.md"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            detail = (proc.stdout + "\n" + proc.stderr).strip()
            errors.append(f"[RULES] gen_guide_tables.py --check failed: {detail}")


def check_sync(errors: List[str]) -> None:
    """Gate 5: Byte-identical sync across code/, tools/design_eval_cli.py, configs/, templates/ and skills/."""
    for mirror in CODE_MIRRORS:
        src = ROOT / "code" / mirror
        dst = ROOT / "skills" / "game-design-balance" / "examples" / mirror
        if not src.is_file() or not dst.is_file():
            errors.append(f"[SYNC] missing code mirror: {mirror}")
        elif src.read_bytes() != dst.read_bytes():
            errors.append(f"[SYNC] byte drift in code mirror: {mirror}")

    cli = ROOT / "tools" / "design_eval_cli.py"
    if not cli.is_file():
        errors.append("[SYNC] missing tools/design_eval_cli.py")
    else:
        cli_bytes = cli.read_bytes()
        for name in SKILLS:
            dst = ROOT / "skills" / name / "scripts" / "design_eval_cli.py"
            if not dst.is_file() or dst.read_bytes() != cli_bytes:
                errors.append(f"[SYNC] CLI byte drift: skills/{name}/scripts/design_eval_cli.py")

    root_cfgs = ROOT / "configs"
    root_tpls = ROOT / "templates"
    for name in SKILLS:
        sdir = ROOT / "skills" / name
        cdir = sdir / "configs"
        if cdir.is_dir():
            for cp in sorted(cdir.iterdir()):
                if not cp.is_file():
                    continue
                src = root_cfgs / cp.name
                if not src.is_file():
                    errors.append(f"[SYNC] orphan skill config: {rel(cp)}")
                elif cp.read_bytes() != src.read_bytes():
                    errors.append(f"[SYNC] config byte drift: {rel(cp)}")
        tdir = sdir / "templates"
        if tdir.is_dir():
            for tp in sorted(tdir.iterdir()):
                if not tp.is_file():
                    continue
                src = root_tpls / tp.name
                if not src.is_file():
                    errors.append(f"[SYNC] orphan skill template: {rel(tp)}")
                elif tp.read_bytes() != src.read_bytes():
                    errors.append(f"[SYNC] template byte drift: {rel(tp)}")


def check_python(errors: List[str]) -> None:
    """Gate 6: Compile all .py files + run module, root CLI, and skill CLI --self-test."""
    py_files = [p for p in iter_text_files() if p.suffix.lower() == ".py"]
    with tempfile.TemporaryDirectory() as tmp:
        for idx, path in enumerate(py_files):
            source = path.read_text(encoding="utf-8")
            try:
                compile(source, str(path), "exec")
                py_compile.compile(str(path), cfile=str(Path(tmp) / f"{idx}_{path.stem}.pyc"), doraise=True)
            except (SyntaxError, py_compile.PyCompileError, ValueError) as exc:
                errors.append(f"[PYTHON] compile failed {rel(path)}: {exc}")

    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "tools")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    commands = [
        [sys.executable, "-B", "-m", "design_eval", "--self-test"],
        [sys.executable, "-B", str(ROOT / "tools" / "design_eval_cli.py"), "--self-test"],
        [
            sys.executable,
            "-B",
            str(ROOT / "skills" / "game-design-review" / "scripts" / "design_eval_cli.py"),
            "--self-test",
        ],
    ]
    for cmd in commands:
        proc = subprocess.run(
            cmd,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            tail = (proc.stdout + "\n" + proc.stderr).strip().splitlines()
            errors.append(f"[PYTHON] self-test failed ({' '.join(cmd[-2:])}): {' | '.join(tail[-6:])}")


def check_pages(errors: List[str]) -> None:
    """Gate 7: .nojekyll 0B, entry redirects to design-lab.html, inline SVG favicon on all non-fixture HTML."""
    marker = ROOT / ".nojekyll"
    if not marker.is_file() or marker.stat().st_size != 0:
        errors.append("[PAGES] .nojekyll must exist and be 0 bytes")

    for name in ("index.html", "demo/index.html"):
        p = ROOT / name
        if not p.is_file():
            errors.append(f"[PAGES] missing {name}")
            continue
        txt = p.read_text(encoding="utf-8")
        if "design-lab.html" not in txt or "location.replace" not in txt:
            errors.append(f"[PAGES] {name} missing design-lab.html redirect")

    if not (ROOT / "demo" / "design-lab.html").is_file():
        errors.append("[PAGES] missing demo/design-lab.html")

    for path in iter_text_files():
        if path.suffix.lower() != ".html":
            continue
        if rel(path).startswith("fixtures/"):
            continue
        if "image/svg+xml" not in path.read_text(encoding="utf-8"):
            errors.append(f"[PAGES] missing inline image/svg+xml favicon: {rel(path)}")


def _clean_target(raw: str) -> str:
    target = raw.strip().strip("<>")
    if not target or target.startswith(("#", "http://", "https://", "mailto:", "data:")):
        return ""
    target = target.split("#", 1)[0].split("?", 1)[0].strip()
    while target.startswith("./"):
        target = target[2:]
    return target.replace("\\", "/")


def _link_targets(text: str) -> List[str]:
    found: List[str] = []
    for m in LINK_RE.finditer(text):
        chunks = [m.group(1), m.group(2)]
        if m.group(3):
            chunks.extend(part.strip().split()[0] for part in m.group(3).split(",") if part.strip())
        for c in chunks:
            if c:
                found.append(c)
    return found


def check_links(errors: List[str]) -> None:
    """Gate 8: All relative links and images in 游戏设计指南.md, README.md, source-notes/README.md exist."""
    docs = (ROOT / "游戏设计指南.md", ROOT / "README.md", ROOT / "source-notes" / "README.md")
    for doc in docs:
        if not doc.is_file():
            errors.append(f"[LINKS] missing {rel(doc)}")
            continue
        for raw in _link_targets(doc.read_text(encoding="utf-8")):
            target = _clean_target(raw)
            if not target:
                continue
            resolved = (doc.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"[LINKS] broken link '{target}' in {rel(doc)}")


def png_width(path: Path) -> int:
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise ValueError(f"not a valid PNG: {rel(path)}")
    return int.from_bytes(raw[16:20], "big")


def check_visuals(errors: List[str]) -> None:
    """Gate 9: 16 diagrams, 6 GIFs, 2 screenshots, build_lab_data --check, source-notes/README counts, JS sizes."""
    for theme in ("light", "dark"):
        folder = ROOT / "images" / "diagrams" / theme
        found = {p.name for p in folder.glob("*.png")} if folder.is_dir() else set()
        if found != set(DIAGRAMS):
            missing = sorted(set(DIAGRAMS) - found)
            extra = sorted(found - set(DIAGRAMS))
            errors.append(f"[VISUALS] images/diagrams/{theme} mismatch missing={missing} extra={extra}")
            continue
        for name in DIAGRAMS:
            p = folder / name
            try:
                w = png_width(p)
            except ValueError as exc:
                errors.append(f"[VISUALS] {exc}")
                continue
            if w < 1800:
                errors.append(f"[VISUALS] {rel(p)} width {w} < 1800")
            if p.stat().st_size > 250 * 1024:
                errors.append(f"[VISUALS] {rel(p)} size {p.stat().st_size} > 250 KB")

    for name, limit in GIFS:
        p = ROOT / "images" / name
        if not p.is_file():
            errors.append(f"[VISUALS] missing images/{name}")
        elif p.stat().st_size > limit:
            errors.append(f"[VISUALS] images/{name} size {p.stat().st_size} > {limit}")

    for name in ("lab-screenshot.png", "lab-screenshot-light.png"):
        p = ROOT / "images" / name
        if not p.is_file():
            errors.append(f"[VISUALS] missing images/{name}")
        elif p.stat().st_size > 450 * 1024:
            errors.append(f"[VISUALS] images/{name} size {p.stat().st_size} > 450 KB")

    for name, limit in LAB_SIZE_LIMITS:
        p = ROOT / name
        if not p.is_file():
            errors.append(f"[VISUALS] missing {name}")
        elif p.stat().st_size >= limit:
            errors.append(f"[VISUALS] {name} size {p.stat().st_size} B >= {limit} B")

    builder = ROOT / "source-notes" / "build_lab_data.py"
    if not builder.is_file():
        errors.append("[VISUALS] missing source-notes/build_lab_data.py")
    else:
        proc = subprocess.run(
            [sys.executable, "-B", str(builder), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            errors.append(f"[VISUALS] build_lab_data.py --check failed: {(proc.stdout + proc.stderr).strip()}")

    readme = ROOT / "source-notes" / "README.md"
    if not readme.is_file():
        errors.append("[VISUALS] missing source-notes/README.md")
    else:
        txt = readme.read_text(encoding="utf-8")
        if "6 张 GIF" not in txt:
            errors.append("[VISUALS] source-notes/README.md missing '6 张 GIF'")
        if "8 张图解" not in txt:
            errors.append("[VISUALS] source-notes/README.md missing '8 张图解'")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Game Design Guide 9/9 repository gate.")
    parser.add_argument("--privacy-list", default="", help="Optional external JSON term list.")
    args = parser.parse_args(argv)

    errors: List[str] = []
    gates = (
        ("1 encoding", lambda: check_encoding(errors)),
        ("2 privacy", lambda: check_privacy(errors, args.privacy_list or None)),
        ("3 skills", lambda: (check_skills(errors), errors.extend(check_skill_meta.run(ROOT)))),
        ("4 rules", lambda: check_rules(errors)),
        ("5 sync", lambda: check_sync(errors)),
        ("6 python", lambda: check_python(errors)),
        ("7 pages", lambda: check_pages(errors)),
        ("8 links", lambda: check_links(errors)),
        ("9 visuals", lambda: check_visuals(errors)),
    )
    results = []
    for name, fn in gates:
        before = len(errors)
        fn()
        passed = len(errors) == before
        results.append((name, passed))

    if errors:
        print("[FAIL] Repository gate failed:")
        for name, ok in results:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
        for item in errors:
            print("  -", item)
        return 1

    print("[PASS] Repository gate passed (9/9: encoding, privacy, skills, rules, sync, python, pages, links, visuals).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
