#!/usr/bin/env python3
"""Fill or check Markdown single-source tables from data/design-rules.v1.0.json.

Stdlib only. Reads UTF-8 (no BOM) and writes UTF-8 (no BOM) with LF newlines.
Supported markers:
  - <!-- BEGIN:f1-f8-weights --> ... <!-- END:f1-f8-weights -->
  - <!-- BEGIN:design-redlines --> ... <!-- END:design-redlines -->
  - <!-- BEGIN:five-repo-bridge --> ... <!-- END:five-repo-bridge -->
  - <!-- BEGIN:genre-matrix --> ... <!-- END:genre-matrix -->
  - <!-- BEGIN:genre-pacing --> ... <!-- END:genre-pacing -->
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
DIM_ORDER = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8")
REDLINE_ORDER = ("DR-01", "DR-02", "DR-03", "DR-04", "DR-05", "DR-06", "DR-07")
GENRE_ORDER = (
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
REPO_ORDER = (
    "game-design-guide",
    "game-playtest-guide",
    "game-hit-feel-guide",
    "game-ui-guide",
    "game-dev-guide",
    "game-vfx-guide",
    "game-aesthetics-guide",
    "game-painterly-chibi-3d-guide",
)
REPO_LINKS = {
    "game-design-guide": "**`game-design-guide`（本仓）**",
    "game-playtest-guide": "[`game-playtest-guide`](https://github.com/chaojijunquan/game-playtest-guide)",
    "game-hit-feel-guide": "[`game-hit-feel-guide`](https://github.com/chaojijunquan/game-hit-feel-guide)",
    "game-ui-guide": "[`game-ui-guide`](https://github.com/chaojijunquan/game-ui-guide)",
    "game-dev-guide": "[`game-dev-guide`](https://github.com/chaojijunquan/game-dev-guide)",
    "game-vfx-guide": "[`game-vfx-guide`](https://github.com/chaojijunquan/game-vfx-guide)",
    "game-aesthetics-guide": "`game-aesthetics-guide`（暂未公开）",
    "game-painterly-chibi-3d-guide": "[`game-painterly-chibi-3d-guide`](https://github.com/chaojijunquan/game-painterly-chibi-3d-guide)",
}
MARKER = re.compile(r"<!-- (BEGIN|END):([A-Za-z0-9-]+) -->")


def _fmt_num(val: Any) -> str:
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        if abs(val - round(val)) < 1e-9:
            return f"{val:.1f}"
        return f"{val:.4f}".rstrip("0").rstrip(".")
    return str(val)


def _fmt_pct(val: float) -> str:
    return f"{int(round(float(val) * 100))}%"


def read_lf(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise SystemExit(f"BOM is not allowed: {path}")
    text = raw.decode("utf-8")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def write_lf(path: Path, text: str) -> None:
    if text and not text.endswith("\n"):
        text += "\n"
    path.write_bytes(text.encode("utf-8"))


def load_rules(path: Path) -> Dict[str, Any]:
    rules = json.loads(read_lf(path))
    dims = rules.get("dimensions") or {}
    missing_dims = [d for d in DIM_ORDER if d not in dims]
    if missing_dims:
        raise SystemExit(f"missing dimensions in rules: {missing_dims}")
    weight_sum = sum(int(dims[d]["weight"]) for d in DIM_ORDER)
    if weight_sum != 100:
        raise SystemExit(f"F1-F8 weights sum to {weight_sum}, expected 100")

    redlines = rules.get("redlines") or {}
    missing_rl = [r for r in REDLINE_ORDER if r not in redlines]
    if missing_rl:
        raise SystemExit(f"missing redlines in rules: {missing_rl}")

    routing = rules.get("five_repo_routing") or {}
    missing_repos = [r for r in REPO_ORDER if r not in routing]
    if missing_repos:
        raise SystemExit(f"missing repos in five_repo_routing: {missing_repos}")

    genres = rules.get("genres") or {}
    missing_genres = [g for g in GENRE_ORDER if g not in genres]
    if missing_genres:
        raise SystemExit(f"missing genres in rules: {missing_genres}")
    return rules


def render_f1_f8_weights(rules: Dict[str, Any]) -> str:
    dims = rules["dimensions"]
    ai_cap = _fmt_num(rules.get("ai_cap", 4.5))
    lines = [
        "| 维度 | 名称 | 权重 | 对应试玩维 | 主诊断理论透镜 | 核心核查内容 |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for code in DIM_ORDER:
        row = dims[code]
        pt_dims = "、".join(row.get("playtest_dims") or [])
        if row.get("handles_p0"):
            pt_dims = f"{pt_dims}（含 P0）" if pt_dims else "P0"
        lenses = " / ".join(row.get("primary_lenses") or [])
        lines.append(
            f"| **{code}** | {row['name']} | {row['weight']} | `{pt_dims}` | {lenses} | {row['description']} |"
        )
    lines.append(
        f"| **合计** | 8 维加权总分（未校准 AI 硬封顶 `{ai_cap}`，真人校准解锁 `5.0`） | **100** | `D1, D4–D10 + P0` | 9 大理论透镜 | 证据封顶：`E3≤5.0 / E2≤4.5 / E1≤3.5 / E0=未测` |"
    )
    return "\n".join(lines)


def _format_redline_threshold(code: str, row: Dict[str, Any]) -> str:
    if code == "DR-01":
        return "主副 MDA 靶心 > 3 项，或核心机制与目标美学直接冲突"
    if code == "DR-02":
        return (
            f"单一选项选取率 > {_fmt_pct(row['warn_share'])} 告警 / "
            f"> {_fmt_pct(row['block_share'])} 阻断；归一化熵 < {_fmt_num(row['min_normalized_entropy'])} 告警 / < {_fmt_num(row['block_normalized_entropy'])} 阻断"
        )
    if code == "DR-03":
        return (
            f"死锁率 > {_fmt_pct(row['max_deadlock_rate'])}、"
            f"通胀比 > {_fmt_num(row['max_inflation_ratio'])}×、"
            f"关键资源池期末 < 初值的 {_fmt_pct(row['min_deflation_ratio'])} 或存在套利环"
        )
    if code == "DR-04":
        return (
            f"30 秒窗口未组块新概念 > {row['max_unchunked_concepts_30s']} 个，"
            f"或单步说明 > {row['max_tutorial_words_per_step']} 字（边玩边看的交互说明 > {row['max_interactive_words_per_step']} 字）"
        )
    if code == "DR-05":
        return (
            f"Keystone 占比 < {_fmt_pct(row['min_keystone_ratio'])}、"
            f"纯数值填充 > {_fmt_pct(row['max_stat_filler_ratio'])} 或优雅度 < {_fmt_num(row['min_elegance_ratio'])}"
        )
    if code == "DR-06":
        return (
            f"首钩子、连续高压超过品类上限（动作 {_fmt_num(row['max_hook_s'])}s / {_fmt_num(row['max_continuous_high_pressure_s'])}s），"
            f"喘息谷低于品类下限（动作 {_fmt_pct(row['relief_ratio_min'])}；高于上限只告警），或空等 ≥ {_fmt_pct(row['max_dead_wait_ratio'])}"
        )
    if code == "DR-07":
        fband = row.get("fodder_htk_band") or [2, 6]
        return (
            f"小怪 HTK 不在 {fband[0]}–{fband[1]}（>{row.get('fodder_htk_block', 15)} 阻断）、"
            f"非割草 1 击死 > {_fmt_pct(row.get('trivial_oneshot_max_ratio', 0.80))}、"
            f"假弱点/升级有效断点 < {_fmt_pct(row.get('min_upgrade_breakpoint_efficiency', 0.50))}、"
            f"无预警瞬融 < {_fmt_num(row.get('min_instant_melt_ttd_s', 1.0))}s、"
            f"单波跳变 > +{_fmt_pct(row.get('max_wave_spike_ratio', 0.45))}（>+{_fmt_pct(row.get('block_wave_spike_ratio', 0.70))} 阻断）"
            f"或顿帧 > {_fmt_num(row.get('max_hitstop_ms_per_s', 300.0))}ms/s"
        )
    return str(row.get("description") or "")


def render_design_redlines(rules: Dict[str, Any]) -> str:
    redlines = rules["redlines"]
    lines = [
        "| 编号 | 红线名称 | 严重级 | 阻断 | 关联维度 | 量化阈值与说明 |",
        "| --- | --- | :---: | :---: | --- | --- |",
    ]
    for code in REDLINE_ORDER:
        row = redlines[code]
        blocking = "阻断" if row.get("blocking") else "警告"
        dims = "、".join(row.get("dimensions") or [])
        threshold = _format_redline_threshold(code, row)
        lines.append(
            f"| **{code}** | {row['title']} | `{row['severity']}` | {blocking} | `{dims}` | {threshold}（{row['description']}） |"
        )
    return "\n".join(lines)


def render_five_repo_bridge(rules: Dict[str, Any]) -> str:
    routing = rules["five_repo_routing"]
    lines = [
        "| 仓库 | 定位与职责 | 承接试玩维度 | 承接发现类型 | 边界说明 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for repo in REPO_ORDER:
        row = routing[repo]
        pt_dims = "、".join(row.get("owns_playtest_dims") or []) or "—"
        findings = "、".join(row.get("owns_findings") or []) or "—"
        lines.append(
            f"| {REPO_LINKS.get(repo, repo)} | {row['role']} | `{pt_dims}` | `{findings}` | {row['boundary']} |"
        )
    return "\n".join(lines)


def render_genre_matrix(rules: Dict[str, Any]) -> str:
    genres = rules["genres"]
    lines = [
        "| 品类 ID | 涵盖子类型 | 首钩子上限 | 喘息谷带 | 连续高压上限 | Keystone 下限 | 优雅度下限 | 经济通胀上限 | 默认 N/A 维 |",
        "| --- | --- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |",
    ]
    for code in GENRE_ORDER:
        row = genres[code]
        rb = row.get("relief_ratio_band") or [0.15, 0.25]
        na = "、".join(row.get("default_not_applicable") or []) or "—"
        lines.append(
            f"| `{code}` | {row.get('zh', code)} | ≤ {_fmt_num(row['hook_max_s'])}s | "
            f"{_fmt_pct(rb[0])}–{_fmt_pct(rb[1])} | ≤ {_fmt_num(row['max_continuous_high_pressure_s'])}s | "
            f"≥ {_fmt_pct(row['keystone_ratio_min'])} | ≥ {_fmt_num(row['elegance_ratio_min'])} | "
            f"≤ {_fmt_num(row['economy_inflation_max'])}× | `{na}` |"
        )
    return "\n".join(lines)


def render_genre_pacing(rules: Dict[str, Any]) -> str:
    """给 game-design-balance 的节奏参考：10 个品类的首反馈、喘息、高压与四画像胜率带。"""
    names = ("novice", "mid", "learner", "skilled")
    lines = [
        "| 品类 | 首反馈 | 喘息谷 | 连续高压 | " + " | ".join(f"`{n}`" for n in names) + " |",
        "| --- | ---: | :---: | ---: | " + " | ".join("---" for _ in names) + " |",
    ]
    for code in GENRE_ORDER:
        row = rules["genres"][code]
        bands = row.get("persona_win_rate_bands") or {}
        lo, hi = row["relief_ratio_band"]
        cells = [f"{_fmt_pct(bands[n][0])}–{_fmt_pct(bands[n][1])}" if n in bands else "—" for n in names]
        lines.append(
            f"| `{code}` | ≤ {_fmt_num(row['hook_max_s'])}s | {_fmt_pct(lo)}–{_fmt_pct(hi)} | "
            f"≤ {_fmt_num(row['max_continuous_high_pressure_s'])}s | " + " | ".join(cells) + " |"
        )
    return "\n".join(lines)


RENDERERS = {
    "genre-pacing": render_genre_pacing,
    "f1-f8-weights": render_f1_f8_weights,
    "design-redlines": render_design_redlines,
    "five-repo-bridge": render_five_repo_bridge,
    "genre-matrix": render_genre_matrix,
}


def render_block(block_id: str, rules: Dict[str, Any]) -> str:
    body = RENDERERS[block_id](rules).rstrip("\n")
    return f"<!-- BEGIN:{block_id} -->\n{body}\n<!-- END:{block_id} -->"


def transform(text: str, rules: Dict[str, Any]) -> Tuple[str, List[str]]:
    matches = list(MARKER.finditer(text))
    if not matches and "<!-- BEGIN:" in text:
        raise SystemExit("unclosed or malformed marker")
    pieces: List[str] = []
    cursor = 0
    open_id: Optional[str] = None
    seen: List[str] = []
    for match in matches:
        kind, block_id = match.group(1), match.group(2)
        if kind == "BEGIN":
            if open_id is not None:
                raise SystemExit(f"unclosed block: {open_id}")
            if block_id not in RENDERERS:
                raise SystemExit(f"unsupported block id: {block_id}")
            pieces.append(text[cursor:match.start()])
            open_id = block_id
        else:
            if open_id is None:
                raise SystemExit(f"END without BEGIN: {block_id}")
            if block_id != open_id:
                raise SystemExit(f"mismatched END {block_id} for {open_id}")
            pieces.append(render_block(open_id, rules))
            seen.append(open_id)
            cursor = match.end()
            open_id = None
    if open_id is not None:
        raise SystemExit(f"unclosed block: {open_id}")
    pieces.append(text[cursor:])
    return "".join(pieces), seen


def resolve(path_str: str) -> Path:
    path = Path(path_str)
    if path.is_absolute():
        return path
    cwd_path = Path.cwd() / path
    if cwd_path.exists() or (Path.cwd() / path.parent).exists():
        return cwd_path
    return ROOT / path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fill or check Markdown tables from data/design-rules.v1.0.json."
    )
    parser.add_argument("--rules", default="data/design-rules.v1.0.json")
    parser.add_argument("--files", nargs="*", default=None)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)

    files = args.files if args.files else [
        "README.md",
        "游戏设计指南.md",
        "skills/game-design-review/references/rubric-f1-f8-and-redlines.md",
        "skills/game-design-balance/references/flow-and-interest-curves.md",
    ]
    rules_path = resolve(args.rules)
    if not rules_path.is_file():
        raise SystemExit(f"rules not found: {rules_path}")
    rules = load_rules(rules_path)

    failed = False
    for name in files:
        path = resolve(name)
        if not path.is_file():
            print(f"missing file: {path}", file=sys.stderr)
            failed = True
            continue
        original = read_lf(path)
        updated, seen = transform(original, rules)
        if updated == original:
            print(f"ok {path.name}: {', '.join(seen) if seen else 'no blocks'}")
            continue
        if args.check:
            print(f"DIFF {path}")
            for line in difflib.unified_diff(
                original.splitlines(),
                updated.splitlines(),
                fromfile=str(path),
                tofile=str(path) + " (generated)",
                lineterm="",
            ):
                print(line)
            failed = True
            continue
        write_lf(path, updated)
        print(f"updated {path.name}: {', '.join(seen)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
