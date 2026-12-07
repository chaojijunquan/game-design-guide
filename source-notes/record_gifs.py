#!/usr/bin/env python3
"""Deterministic headless recorder for the 6 showcase GIFs and 2 lab screenshots.

Usage:
    python -B source-notes/record_gifs.py                              # record all 6 GIFs + 2 lab screenshots
    python -B source-notes/record_gifs.py hero koster lab              # record selected target(s)
    python -B source-notes/record_gifs.py --check-budget               # verify existing 6 GIFs + 2 PNGs offline
    python -B source-notes/record_gifs.py --check-determinism --check-budget
                                                                       # verify 30-frame determinism + budget gates
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PIL import Image
from playwright.sync_api import Browser, Page, Playwright, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCENES_HTML = ROOT / "source-notes" / "scenes.html"
LAB_HTML = ROOT / "demo" / "design-lab.html"
IMAGES_DIR = ROOT / "images"
FRAMES_ROOT = ROOT / "source-notes" / "_frames"

LAB_BUDGET_BYTES = 450 * 1024  # 460,800 B
DETERMINISM_FRAMES = 30

TARGETS: Dict[str, Tuple[str, int]] = {
    "hero": ("gif00-hero-design-lab.gif", 3072 * 1024),
    "koster": ("gif01-koster-chunking-flow.gif", 1536 * 1024),
    "mda": ("gif02-mda-loop-diagnosis.gif", 1536 * 1024),
    "choices": ("gif03-meier-choice-synergy.gif", 1536 * 1024),
    "pacing": ("gif04-schell-pacing-curve.gif", 1536 * 1024),
    "economy": ("gif05-machinations-economy-sim.gif", 1536 * 1024),
}

LAB_SHOTS: Dict[str, str] = {
    "dark": "lab-screenshot.png",
    "light": "lab-screenshot-light.png",
}

ENCODE_LADDER: Tuple[Tuple[int, int, bool], ...] = (
    (30, 128, False),
    (30, 96, False),
    (15, 96, True),
)


class BudgetExceededError(RuntimeError):
    """Raised when an encoded asset exceeds its byte budget after all tiers."""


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
    launch_args = ["--disable-gpu", "--disable-accelerated-2d-canvas"]
    try:
        return p.chromium.launch(headless=True, args=launch_args)
    except Exception:
        cached = _find_cached_chromium()
        if cached is not None:
            return p.chromium.launch(headless=True, executable_path=str(cached), args=launch_args)
        for channel in ("chrome", "msedge"):
            try:
                return p.chromium.launch(headless=True, channel=channel, args=launch_args)
            except Exception:
                continue
        raise


def find_ffmpeg() -> str:
    try:
        import imageio_ffmpeg  # noqa: PLC0415

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return str(exe)
    except Exception:
        pass
    which = shutil.which("ffmpeg")
    if which:
        return which
    raise RuntimeError("ffmpeg not found (neither imageio_ffmpeg nor PATH)")


def _attach_gates(page: Page) -> Tuple[List[str], List[str]]:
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
    page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    return external_urls, errors


def font_preflight(page: Page) -> Dict[str, Any]:
    res = page.evaluate("""() => {
        const make = (txt) => {
            const c = document.createElement('canvas'); c.width = 220; c.height = 48;
            const ctx = c.getContext('2d');
            ctx.fillStyle = '#000'; ctx.fillRect(0, 0, c.width, c.height);
            ctx.fillStyle = '#fff'; ctx.font = '24px "PingFang SC", "Microsoft YaHei", "Noto Sans SC", system-ui, sans-serif';
            ctx.textBaseline = 'top'; ctx.fillText(txt, 8, 8);
            const w = ctx.measureText(txt).width;
            const data = ctx.getImageData(0, 0, c.width, c.height).data;
            let lit = 0; for (let i = 0; i < data.length; i += 4) if (data[i] > 64) lit++;
            return { w, lit, data };
        };
        const a = make('游戏设计'); const b = make('\\u25a1\\u25a1\\u25a1\\u25a1');
        let diffPx = 0; for (let i = 0; i < a.data.length; i += 4) if (Math.abs(a.data[i] - b.data[i]) > 32) diffPx++;
        return { cjkLit: a.lit, widthDiff: Math.abs(a.w - b.w), diffPx };
    }""")
    if res["cjkLit"] < 40 or (res["widthDiff"] < 0.5 and res["diffPx"] < 40):
        raise RuntimeError(f"Chinese font preflight failed: {res}")
    return res


def ffmpeg_encode_gif(frames_dir: Path, out_gif: Path, fps: int, max_colors: int, even_only: bool) -> None:
    ffmpeg = find_ffmpeg()
    src_dir = frames_dir
    tmp_even: Optional[tempfile.TemporaryDirectory[str]] = None
    try:
        if even_only:
            tmp_even = tempfile.TemporaryDirectory(prefix="gd-even-")
            src_dir = Path(tmp_even.name)
            for idx, fp in enumerate(sorted(frames_dir.glob("f*.png"))[::2], start=1):
                shutil.copyfile(fp, src_dir / f"f{idx:04d}.png")
        vf = (
            f"split[a][b];"
            f"[a]palettegen=max_colors={max_colors}:stats_mode=full:reserve_transparent=0[p];"
            f"[b][p]paletteuse=dither=none:diff_mode=rectangle"
        )
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(fps), "-i", str(src_dir / "f%04d.png"),
            "-filter_complex", vf, "-loop", "0", str(out_gif),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {proc.stderr.strip()}")
    finally:
        if tmp_even is not None:
            tmp_even.cleanup()


def encode_with_budget(
    frames_dir: Path,
    out_gif: Path,
    budget_bytes: int,
    encoder: Callable[[Path, Path, int, int, bool], None] = ffmpeg_encode_gif,
) -> Dict[str, Any]:
    last_size = -1
    for fps, max_colors, even_only in ENCODE_LADDER:
        encoder(frames_dir, out_gif, fps, max_colors, even_only)
        last_size = out_gif.stat().st_size
        if last_size <= budget_bytes:
            return {"fps": fps, "max_colors": max_colors, "even_only": even_only, "bytes": last_size, "budget": budget_bytes}
    raise BudgetExceededError(f"{out_gif.name} exceeds budget after all tiers: {last_size} B > {budget_bytes} B")


def _optimize_lab_png(path: Path, budget_bytes: int = LAB_BUDGET_BYTES) -> int:
    sz = path.stat().st_size
    if sz <= budget_bytes:
        return sz
    with Image.open(path) as img:
        img.save(path, format="PNG", optimize=True, compress_level=9)
    sz = path.stat().st_size
    if sz <= budget_bytes:
        return sz
    with Image.open(path) as img:
        quant = img.convert("RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        quant.save(path, format="PNG", optimize=True, compress_level=9)
    sz = path.stat().st_size
    if sz > budget_bytes:
        raise BudgetExceededError(f"{path.name} exceeds budget: {sz} B > {budget_bytes} B")
    return sz


def _capture_scene_frames(
    browser: Browser,
    scene_id: str,
    frames_dir: Optional[Path] = None,
    max_frames: Optional[int] = None,
) -> Tuple[List[str], int]:
    vp = {"width": 1220, "height": 700} if scene_id == "hero" else {"width": 1020, "height": 620}
    context = browser.new_context(viewport=vp, device_scale_factor=1, color_scheme="dark")
    try:
        page = context.new_page()
        external_urls, errors = _attach_gates(page)
        page.goto(f"{SCENES_HTML.resolve().as_uri()}?scene={scene_id}&record=1", wait_until="load")
        page.wait_for_function("() => window.SCENE && window.SCENE.ready === true", timeout=15000)
        font_preflight(page)
        total_frames = int(page.evaluate("() => window.SCENE.frames"))
        count = min(total_frames, max_frames) if max_frames is not None else total_frames
        hashes: List[str] = []
        for idx in range(count):
            data_url = str(page.evaluate("() => document.getElementById('stage').toDataURL('image/png')"))
            _, b64 = data_url.split(",", 1)
            raw = base64.b64decode(b64)
            hashes.append(hashlib.sha256(raw).hexdigest())
            if frames_dir is not None:
                (frames_dir / f"f{idx + 1:04d}.png").write_bytes(raw)
            if idx + 1 < count:
                page.evaluate("() => window.SCENE.step()")
        if external_urls:
            raise RuntimeError(f"{scene_id}: external requests: {external_urls}")
        if errors:
            raise RuntimeError(f"{scene_id}: errors: {errors}")
        return hashes, total_frames
    finally:
        context.close()


def record_scene(browser: Browser, scene_id: str) -> Dict[str, Any]:
    fname, limit = TARGETS[scene_id]
    out_gif = IMAGES_DIR / fname
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"gd-frames-{scene_id}-") as td:
        fdir = Path(td)
        hashes, total_frames = _capture_scene_frames(browser, scene_id, frames_dir=fdir)
        tier = encode_with_budget(fdir, out_gif, budget_bytes=limit)
    combined = hashlib.sha256("".join(hashes).encode("ascii")).hexdigest()[:12]
    return {"id": scene_id, "file": fname, "frames": total_frames, "sha12": combined, **tier}


def record_lab_screenshots(browser: Browser) -> List[Dict[str, Any]]:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    results: List[Dict[str, Any]] = []
    base_uri = LAB_HTML.resolve().as_uri()
    for theme, fname in LAB_SHOTS.items():
        context = browser.new_context(viewport={"width": 1340, "height": 900}, device_scale_factor=1, color_scheme=theme)
        try:
            page = context.new_page()
            external_urls, errors = _attach_gates(page)
            page.goto(f"{base_uri}?tab=koster&preset=koster:flow&record=1&theme={theme}", wait_until="load")
            page.wait_for_function("() => window.__DESIGN_LAB__ && window.__DESIGN_LAB__.ready === true", timeout=15000)
            font_preflight(page)
            page.wait_for_timeout(60)
            out = IMAGES_DIR / fname
            page.screenshot(path=str(out), full_page=True)
            if external_urls:
                raise RuntimeError(f"lab/{theme}: external requests: {external_urls}")
            if errors:
                raise RuntimeError(f"lab/{theme}: errors: {errors}")
            sz = _optimize_lab_png(out, LAB_BUDGET_BYTES)
            with Image.open(out) as im:
                w, h = im.size
            results.append({"id": f"lab-{theme}", "file": fname, "bytes": sz, "budget": LAB_BUDGET_BYTES, "size": f"{w}x{h}"})
        finally:
            context.close()
    return results


def check_determinism(browser: Browser, scenes: Sequence[str], n_frames: int = DETERMINISM_FRAMES) -> Tuple[bool, List[str], List[Dict[str, Any]]]:
    errors: List[str] = []
    report: List[Dict[str, Any]] = []
    for scene_id in scenes:
        h1, _ = _capture_scene_frames(browser, scene_id, frames_dir=None, max_frames=n_frames)
        h2, _ = _capture_scene_frames(browser, scene_id, frames_dir=None, max_frames=n_frames)
        ok = h1 == h2
        digest = hashlib.sha256("".join(h1).encode("ascii")).hexdigest()[:12]
        if not ok:
            diff_idx = next((i for i, (a, b) in enumerate(zip(h1, h2)) if a != b), -1)
            errors.append(f"{scene_id}: determinism mismatch at frame {diff_idx}")
        report.append({"id": scene_id, "frames": len(h1), "sha12": digest, "ok": ok})
    return len(errors) == 0, errors, report


def check_budget(images_dir: Path = IMAGES_DIR) -> Tuple[bool, List[str], List[Dict[str, Any]]]:
    errors: List[str] = []
    report: List[Dict[str, Any]] = []
    for scene_id, (fname, limit) in TARGETS.items():
        p = images_dir / fname
        if not p.is_file():
            errors.append(f"missing {fname}")
            continue
        sz = p.stat().st_size
        if p.read_bytes()[:6] not in (b"GIF89a", b"GIF87a"):
            errors.append(f"invalid GIF header: {fname}")
        elif sz > limit:
            errors.append(f"{fname} exceeds budget: {sz} B > {limit} B")
        report.append({"id": scene_id, "file": fname, "bytes": sz, "budget": limit})
    for theme, fname in LAB_SHOTS.items():
        p = images_dir / fname
        if not p.is_file():
            errors.append(f"missing {fname}")
            continue
        sz = p.stat().st_size
        if p.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            errors.append(f"invalid PNG header: {fname}")
        elif sz > LAB_BUDGET_BYTES:
            errors.append(f"{fname} exceeds budget: {sz} B > {LAB_BUDGET_BYTES} B")
        report.append({"id": f"lab-{theme}", "file": fname, "bytes": sz, "budget": LAB_BUDGET_BYTES})
    return len(errors) == 0, errors, report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Record deterministic showcase GIFs and lab screenshots.")
    parser.add_argument("targets", nargs="*", help="Scene ID(s) from TARGETS and/or 'lab'. Default: all.")
    parser.add_argument("--check-determinism", action="store_true", help="Verify first 30 frames match across two runs.")
    parser.add_argument("--check-budget", action="store_true", help="Verify all 6 GIFs and 2 lab PNGs offline.")
    args = parser.parse_args(argv)

    valid = set(TARGETS) | {"lab"}
    bad = [t for t in args.targets if t not in valid]
    if bad:
        print(f"[FAIL] unknown target(s): {bad}; choose from {list(TARGETS) + ['lab']}", file=sys.stderr)
        return 2

    if args.check_determinism or args.check_budget:
        exit_code = 0
        if args.check_determinism:
            scenes = [t for t in args.targets if t in TARGETS] or list(TARGETS)
            with sync_playwright() as p:
                browser = _launch_chromium(p)
                try:
                    ok_det, det_errs, det_rep = check_determinism(browser, scenes)
                finally:
                    browser.close()
            for r in det_rep:
                print(f"  [{'PASS' if r['ok'] else 'FAIL'}] determinism {r['id']}: {r['frames']} frames x2 sha256={r['sha12']}")
            if not ok_det:
                for e in det_errs:
                    print(f"[FAIL] {e}", file=sys.stderr)
                exit_code = 1
        if args.check_budget:
            ok_b, b_errs, b_rep = check_budget(IMAGES_DIR)
            for r in b_rep:
                print(f"  [BUDGET] {r['file']}: {r['bytes']} B ({r['bytes']/1024:.1f} KB / {r['budget']/1024:.0f} KB)")
            if not ok_b:
                for e in b_errs:
                    print(f"[FAIL] {e}", file=sys.stderr)
                exit_code = 1
            else:
                print(f"[PASS] budget check passed ({len(b_rep)}/{len(TARGETS) + len(LAB_SHOTS)} assets within limits)")
        return exit_code

    full_run = len(args.targets) == 0
    scenes = list(TARGETS) if full_run else [t for t in args.targets if t in TARGETS]
    do_lab = full_run or ("lab" in args.targets)

    with sync_playwright() as p:
        browser = _launch_chromium(p)
        try:
            for sid in scenes:
                info = record_scene(browser, sid)
                tier_desc = f"{info['fps']}fps/{info['max_colors']}c" + ("/even" if info["even_only"] else "")
                print(f"  [OK] images/{info['file']} ({info['bytes']} B / {info['bytes']/1024:.1f} KB, {info['frames']}f, {tier_desc}, sha={info['sha12']})")
            if do_lab:
                for info in record_lab_screenshots(browser):
                    print(f"  [OK] images/{info['file']} ({info['size']}, {info['bytes']} B / {info['bytes']/1024:.1f} KB)")
        finally:
            browser.close()

    if FRAMES_ROOT.exists():
        shutil.rmtree(FRAMES_ROOT)
    print(f"[PASS] recorded {len(scenes)} GIF(s) and {2 if do_lab else 0} lab screenshot(s) with 0 external requests and 0 console errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
