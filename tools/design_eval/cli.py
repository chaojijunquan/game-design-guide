"""Unified argparse CLI for `design_eval` (11 subcommands + `--self-test`, zero dependencies)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, List, Optional, Sequence

from .balance_curve import analyze_balance_curve, render_balance_curve_svg
from .brief import audit_brief, export_playtest_brief
from .choice_audit import audit_choices
from .economy_sim import simulate_economy
from .loop_audit import audit_loop
from .pacing_curve import analyze_pacing, render_pacing_svg
from .prescribe import build_prescriptions, render_advice_markdown, route_five_repos
from .report import generate_report
from .schema import GENRES, load_config, load_json_or_yaml, load_rules_json, normalize_genre
from .scorer import score_design, synthesize_evidence_from_playtest
from .self_test import run_self_test
from .tasks import generate_task_cards


def _write_json(data: Any, out_path: Optional[str]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def _write_text(text: str, out_path: Optional[str]) -> None:
    content = text if text.endswith("\n") else text + "\n"
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
    else:
        sys.stdout.write(content)


def _load_opt(path: Optional[str], *, is_config: bool = False) -> Optional[Any]:
    if not path:
        return None
    return load_config(path) if is_config else load_json_or_yaml(path)


def _load_spec(path: str) -> Any:
    doc = load_json_or_yaml(path)
    if not isinstance(doc, dict):
        raise ValueError(f"{path} 最外层要是一个对象 {{...}}，读到的是 {type(doc).__name__}")
    return doc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="design_eval",
        description="Game Design Evaluation & Prescription Toolkit v1.3 (Fun-First, 10 genres, N1-N6 balance-curve, zero dependencies).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in golden self-test suite and exit.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<subcommand>")

    # 1. brief
    p_br = sub.add_parser("brief", help="Audit MDA 8 aesthetics, atomic verbs, concentric loops & DR-01.")
    p_br.add_argument("input", help="Design brief JSON/YAML file.")
    p_br.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    p_br.add_argument("--require-pass", action="store_true", help="Exit code 2 if brief fails blocking redlines.")
    p_br.add_argument(
        "--export-playtest-brief",
        dest="export_playtest_brief",
        default=None,
        help="Export a game-playtest-guide compatible brief.json to this path.",
    )
    p_br.add_argument("--out", default=None, help="Output JSON path (stdout if omitted).")

    # 2. loop-audit
    p_lp = sub.add_parser("loop-audit", help="Audit Koster atomic loop, Hodent 30s cognitive load (DR-04) & elegance.")
    p_lp.add_argument("input", help="Loop spec JSON/YAML file.")
    p_lp.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    p_lp.add_argument("--out", default=None, help="Output JSON path.")
    p_lp.add_argument("--require-pass", action="store_true", help="Exit code 2 when status is fail or untested.")

    # 3. choice-audit
    p_ch = sub.add_parser("choice-audit", help="Audit Shannon entropy, dominant strategies (DR-02), Keystone ratio (DR-05) & synergies.")
    p_ch.add_argument("input", help="Choice table JSON/YAML file.")
    p_ch.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    p_ch.add_argument("--out", default=None, help="Output JSON path.")
    p_ch.add_argument("--require-pass", action="store_true", help="Exit code 2 when status is fail or untested.")

    # 4. economy-sim
    p_ec = sub.add_parser("economy-sim", help="Run deterministic Machinations Monte Carlo economy simulation (DR-03).")
    p_ec.add_argument("input", help="Economy graph JSON/YAML file.")
    p_ec.add_argument("--turns", type=int, default=None, help="Override simulation turns.")
    p_ec.add_argument("--runs", type=int, default=None, help="Override Monte Carlo runs.")
    p_ec.add_argument("--seed", type=int, default=None, help="Override deterministic RNG seed.")
    p_ec.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    p_ec.add_argument("--out", default=None, help="Output JSON path.")
    p_ec.add_argument("--require-pass", action="store_true", help="Exit code 2 when status is fail or untested.")

    # 5. pacing-curve
    p_pc = sub.add_parser("pacing-curve", help="Audit interest curve, relief valley ratio, DR-06 & 4-persona flow gradient.")
    p_pc.add_argument("input", help="Pacing timeline JSON/YAML file.")
    p_pc.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    p_pc.add_argument("--svg", default=None, help="Optional output path for standalone SVG interest curve chart.")
    p_pc.add_argument("--out", default=None, help="Output JSON path.")
    p_pc.add_argument("--require-pass", action="store_true", help="Exit code 2 when status is fail or untested.")

    # 5b. balance-curve
    p_bc = sub.add_parser("balance-curve", help="Audit N1-N6 combat HTK/TTD/Lanchester sawtooth curve, DR-07 & FeedbackDirector mapping.")
    p_bc.add_argument("input", help="Balance curve spec JSON/YAML file.")
    p_bc.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    p_bc.add_argument("--svg", default=None, help="Optional output path for dual-panel standalone SVG chart.")
    p_bc.add_argument("--out", default=None, help="Output JSON path.")
    p_bc.add_argument("--require-pass", action="store_true", help="Exit code 2 when status is fail or untested.")

    # 6. score
    p_sc = sub.add_parser("score", help="Compute F1-F8 weighted design score with E0-E3 & AI 4.5 caps.")
    p_sc.add_argument("input", nargs="?", default=None, help="Design evidence JSON/YAML file (optional when using --from-playtest-*).")
    p_sc.add_argument("--from-playtest-scores", default=None, help="Auto-synthesize F1-F8 evidence from playtest merged/primary scores JSON.")
    p_sc.add_argument("--from-playtest-metrics", default=None, help="Optional playtest metrics JSON for auto-synthesis.")
    p_sc.add_argument("--from-playtest-findings", default=None, help="Optional playtest findings JSON for auto-synthesis.")
    p_sc.add_argument("--from-playtest-brief", default=None, help="Optional playtest brief JSON for auto-synthesis.")
    p_sc.add_argument("--brief", default=None, help="Optional brief audit JSON.")
    p_sc.add_argument("--loop", default=None, help="Optional loop-audit JSON.")
    p_sc.add_argument("--choice", default=None, help="Optional choice-audit JSON.")
    p_sc.add_argument("--economy", default=None, help="Optional economy-sim JSON.")
    p_sc.add_argument("--pacing", default=None, help="Optional pacing-curve JSON.")
    p_sc.add_argument("--balance", default=None, help="Optional balance-curve JSON.")
    p_sc.add_argument("--config", default=None, help="Optional config YAML/JSON.")
    genre_help = (
        "Target genre ("
        + "/".join(GENRES)
        + "; also accepts 60+ aliases like roguelite, metroidvania, fps, deckbuilder, td, survival, vn, moba)."
    )
    p_sc.add_argument("--genre", default=None, help="Override genre: " + genre_help)
    p_sc.add_argument("--out", default=None, help="Output JSON path.")

    # 7. prescribe
    p_pr = sub.add_parser("prescribe", help="Bridge playtest outputs or design scores into theory-backed design prescriptions.")
    p_pr.add_argument("--playtest-scores", default=None, help="game-playtest-guide merged/primary scores JSON.")
    p_pr.add_argument("--playtest-metrics", default=None, help="game-playtest-guide metrics JSON.")
    p_pr.add_argument("--playtest-findings", default=None, help="game-playtest-guide findings JSON.")
    p_pr.add_argument("--playtest-video", default=None, help="game-playtest-guide video-score JSON.")
    p_pr.add_argument("--playtest-brief", default=None, help="game-playtest-guide brief.json for intent anchoring.")
    p_pr.add_argument("--design-brief", default=None, help="game-design-guide design-brief.json for intent anchoring.")
    p_pr.add_argument("--design-score", default=None, help="design_eval score JSON.")
    p_pr.add_argument("--balance", default=None, help="Optional balance-curve JSON.")
    p_pr.add_argument(
        "--auto-design-score",
        action="store_true",
        help="Auto-synthesize a reference F1-F8 design score from playtest inputs when --design-score is omitted.",
    )
    p_pr.add_argument("--genre", default=None, help=genre_help)
    p_pr.add_argument("--quality-bar", type=float, default=4.0, help="Target quality bar (default 4.0).")
    p_pr.add_argument("--out-dir", dest="out_dir", default=None, help="Output directory for design-prescriptions.json and design-advice.md.")
    p_pr.add_argument("--out", dest="out", default=None, help="Output JSON file or directory path.")

    # 8. tasks
    p_tk = sub.add_parser("tasks", help="Generate tasks/GD01.md..GDnn.md actionable design construction cards.")
    p_tk.add_argument("prescriptions", help="design-prescriptions.json file.")
    p_tk.add_argument("--out", "--out-dir", dest="out_dir", default="tasks", help="Output directory for GDxx.md cards (default: tasks).")
    p_tk.add_argument("--project-dir", default="<project-dir>", help="Project directory label in generated cards.")
    p_tk.add_argument("--force", action="store_true", help="Overwrite existing GDxx.md files.")

    # 9. report
    p_rp = sub.add_parser("report", help="Generate fixed 8-section Markdown design review & prescription report (plus optional cross-round evolution).")
    p_rp.add_argument("--design-score", default=None, help="design_eval score JSON.")
    p_rp.add_argument("--brief", default=None, help="Optional brief audit JSON.")
    p_rp.add_argument("--loop", default=None, help="Optional loop-audit JSON.")
    p_rp.add_argument("--choice", default=None, help="Optional choice-audit JSON.")
    p_rp.add_argument("--economy", default=None, help="Optional economy-sim JSON.")
    p_rp.add_argument("--pacing", default=None, help="Optional pacing-curve JSON.")
    p_rp.add_argument("--balance", default=None, help="Optional balance-curve JSON.")
    p_rp.add_argument("--prescriptions", default=None, help="Optional design-prescriptions.json.")
    p_rp.add_argument("--previous-score", default=None, help="Optional previous-round design_eval score JSON for evolution diff.")
    p_rp.add_argument("--previous-prescriptions", default=None, help="Optional previous-round design-prescriptions.json for syndrome closure diff.")
    p_rp.add_argument("--out", default=None, help="Output Markdown path (stdout if omitted).")

    # 10. route
    p_rt = sub.add_parser("route", help="Route dimensions, findings, or symptoms across the 5 orthogonal repositories.")
    p_rt.add_argument("--dims", default="", help="Comma-separated dimensions (e.g. D3,D6,D11A.A5).")
    p_rt.add_argument("--finding-type", default="", help="Finding type (P0/P1/B/L).")
    p_rt.add_argument("--keywords", default="", help="Comma-separated symptom keywords.")
    p_rt.add_argument("--input", default=None, help="Optional JSON file with dims/finding_type/keywords.")
    p_rt.add_argument("--out", default=None, help="Output JSON path.")

    return parser


def _exit_code(res: Any, require_pass: bool) -> int:
    """`--require-pass`：不通过或没有可检查的数据都返回 2。"""
    return 2 if require_pass and res.get("status") in ("fail", "untested") else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8")
    try:
        return _run(argv)
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1


def _run(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()

    if not args.command:
        parser.print_help()
        return 1

    rules = load_rules_json()

    if args.command == "brief":
        doc = _load_spec(args.input)
        cfg = _load_opt(args.config, is_config=True)
        res = audit_brief(doc, config=cfg, rules=rules)
        if args.export_playtest_brief:
            pt_brief = export_playtest_brief(doc)
            _write_json(pt_brief, args.export_playtest_brief)
            res["exported_playtest_brief"] = str(args.export_playtest_brief)
        _write_json(res, args.out)
        return _exit_code(res, args.require_pass)

    if args.command == "loop-audit":
        doc = _load_spec(args.input)
        cfg = _load_opt(args.config, is_config=True)
        res = audit_loop(doc, config=cfg, rules=rules)
        _write_json(res, args.out)
        return _exit_code(res, args.require_pass)

    if args.command == "choice-audit":
        doc = _load_spec(args.input)
        cfg = _load_opt(args.config, is_config=True)
        res = audit_choices(doc, config=cfg, rules=rules)
        _write_json(res, args.out)
        return _exit_code(res, args.require_pass)

    if args.command == "economy-sim":
        doc = _load_spec(args.input)
        cfg = _load_opt(args.config, is_config=True)
        res = simulate_economy(
            doc,
            turns=args.turns,
            runs=args.runs,
            seed=args.seed,
            config=cfg,
            rules=rules,
        )
        _write_json(res, args.out)
        return _exit_code(res, args.require_pass)

    if args.command == "pacing-curve":
        doc = _load_spec(args.input)
        cfg = _load_opt(args.config, is_config=True)
        res = analyze_pacing(doc, config=cfg, rules=rules)
        if args.svg:
            svg_txt = render_pacing_svg(doc, res)
            _write_text(svg_txt, args.svg)
            res["svg_path"] = str(args.svg)
        _write_json(res, args.out)
        return _exit_code(res, args.require_pass)

    if args.command == "balance-curve":
        doc = _load_spec(args.input)
        cfg = _load_opt(args.config, is_config=True)
        res = analyze_balance_curve(doc, config=cfg, rules=rules)
        if args.svg:
            svg_txt = render_balance_curve_svg(doc, res)
            _write_text(svg_txt, args.svg)
            res["svg_path"] = str(args.svg)
        _write_json(res, args.out)
        return _exit_code(res, args.require_pass)

    if args.command == "score":
        has_playtest_in = bool(args.from_playtest_scores or args.from_playtest_metrics)
        if not args.input and not has_playtest_in:
            sys.stderr.write(
                "error: `score` requires an evidence input file or `--from-playtest-scores` / `--from-playtest-metrics`.\n"
            )
            return 2

        if has_playtest_in:
            ev = synthesize_evidence_from_playtest(
                _load_opt(args.from_playtest_scores),
                playtest_metrics=_load_opt(args.from_playtest_metrics),
                playtest_findings=_load_opt(args.from_playtest_findings),
                playtest_brief=_load_opt(args.from_playtest_brief),
                genre=normalize_genre(args.genre) if args.genre else None,
                rules=rules,
            )
            if args.input:
                explicit = load_json_or_yaml(args.input)
                if isinstance(explicit, dict):
                    merged_dims = dict(ev.get("dimensions") or {})
                    if isinstance(explicit.get("dimensions"), dict):
                        for dk, dv in explicit["dimensions"].items():
                            merged_dims[dk] = dv
                    merged_rls = list(ev.get("redlines_detected") or [])
                    if isinstance(explicit.get("redlines_detected"), list):
                        merged_rls.extend(explicit["redlines_detected"])
                    if isinstance(explicit.get("redlines"), list):
                        merged_rls.extend(explicit["redlines"])
                    for k, v in explicit.items():
                        if k not in ("dimensions", "redlines_detected", "redlines"):
                            ev[k] = v
                    ev["dimensions"] = merged_dims
                    ev["redlines_detected"] = merged_rls
        else:
            ev = load_json_or_yaml(args.input)

        cfg = _load_opt(args.config, is_config=True)
        audits: List[Any] = []
        for opt_p in (args.brief, args.loop, args.choice, args.economy, args.pacing, args.balance):
            loaded = _load_opt(opt_p)
            if loaded is not None:
                audits.append(loaded)
        res = score_design(
            ev,
            audit_reports=audits,
            config=cfg,
            genre=normalize_genre(args.genre) if args.genre else None,
            rules=rules,
        )
        _write_json(res, args.out)
        return 0

    if args.command == "prescribe":
        res = build_prescriptions(
            playtest_scores=_load_opt(args.playtest_scores),
            playtest_metrics=_load_opt(args.playtest_metrics),
            playtest_findings=_load_opt(args.playtest_findings),
            playtest_video=_load_opt(args.playtest_video),
            playtest_brief=_load_opt(args.playtest_brief),
            design_brief=_load_opt(args.design_brief),
            design_score=_load_opt(args.design_score),
            balance_curve=_load_opt(args.balance),
            auto_design_score=bool(args.auto_design_score),
            genre=normalize_genre(args.genre) if args.genre else None,
            quality_bar=args.quality_bar,
            rules=rules,
        )
        md_text = render_advice_markdown(res)
        target = args.out_dir or args.out
        if target:
            p = Path(target)
            if p.suffix.lower() == ".json":
                _write_json(res, str(p))
                _write_text(md_text, str(p.parent / "design-advice.md"))
            else:
                p.mkdir(parents=True, exist_ok=True)
                _write_json(res, str(p / "design-prescriptions.json"))
                _write_text(md_text, str(p / "design-advice.md"))
        else:
            _write_json(res, None)
        for item in res.get("unrouted_findings") or []:
            sys.stderr.write(f"warning: 发现 {item['id']}（P0）不归玩法设计，已转 {item['target_skill']}。\n")
        return 0

    if args.command == "tasks":
        doc = load_json_or_yaml(args.prescriptions)
        res = generate_task_cards(
            doc,
            args.out_dir,
            project_dir=args.project_dir,
            force=args.force,
        )
        _write_json(res, None)
        if res["skipped"]:
            sys.stderr.write(f"error: {len(res['skipped'])} 张卡已存在，内容还是旧的；换本轮的新目录，或加 --force 覆盖。\n")
            return 2
        return 0

    if args.command == "report":
        md = generate_report(
            design_score=_load_opt(args.design_score),
            brief_audit=_load_opt(args.brief),
            loop_audit=_load_opt(args.loop),
            choice_audit=_load_opt(args.choice),
            economy_sim=_load_opt(args.economy),
            pacing_curve=_load_opt(args.pacing),
            balance_curve=_load_opt(args.balance),
            prescriptions=_load_opt(args.prescriptions),
            previous_score=_load_opt(args.previous_score),
            previous_prescriptions=_load_opt(args.previous_prescriptions),
        )
        _write_text(md, args.out)
        return 0

    if args.command == "route":
        in_doc = _load_opt(args.input) or {}
        dims = [x.strip() for x in args.dims.split(",") if x.strip()] or list(in_doc.get("dims") or [])
        kws = [x.strip() for x in args.keywords.split(",") if x.strip()] or list(in_doc.get("keywords") or [])
        ftype = args.finding_type or str(in_doc.get("finding_type") or "")
        res = route_five_repos(dims=dims, finding_type=ftype, keywords=kws, rules=rules)
        _write_json(res, args.out)
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
