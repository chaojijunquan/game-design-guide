"""`tasks` subcommand: Generate `tasks/GD01.md..GDnn.md` design construction cards with confirmed/assumed/unknown tri-state."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

PathLike = Union[str, Path]


def _extract_prescriptions(doc: Any) -> List[Mapping[str, Any]]:
    if isinstance(doc, Mapping) and isinstance(doc.get("prescriptions"), list):
        return [x for x in doc["prescriptions"] if isinstance(x, Mapping)]
    if isinstance(doc, Mapping) and isinstance(doc.get("items"), list):
        return [x for x in doc["items"] if isinstance(x, Mapping)]
    if isinstance(doc, Sequence) and not isinstance(doc, (str, bytes)):
        return [x for x in doc if isinstance(x, Mapping)]
    return []


def render_design_task_card(
    item: Mapping[str, Any],
    *,
    keep_highlights: Optional[Sequence[Mapping[str, Any]]] = None,
    intent_anchor: Optional[Mapping[str, Any]] = None,
    project_dir: str = "<project-dir>",
) -> str:
    """Render a single `GDxx.md` actionable design card with evidence tri-state, 4-step ladder & greybox experiment."""
    gid = str(item.get("id") or "GD01")
    prio = str(item.get("priority") or "P1")
    title = str(item.get("title") or gid).strip()
    wave = str(item.get("iteration_wave") or "Wave 2: 有趣决策与构筑变奏")
    direction = str(item.get("strategic_direction") or "").strip()
    ev_status = str(item.get("evidence_status") or "assumed").lower()
    if ev_status not in ("confirmed", "assumed", "unknown"):
        ev_status = "assumed"

    src_dims = ", ".join(str(x) for x in (item.get("source_dims") or [])) or "无"
    des_dims = ", ".join(str(x) for x in (item.get("design_dims") or [])) or "无"
    redlines = ", ".join(str(x) for x in (item.get("redlines") or [])) or "无"
    rt = item.get("five_repo_route") if isinstance(item.get("five_repo_route"), Mapping) else {}
    exp = (
        item.get("minimal_greybox_experiment")
        if isinstance(item.get("minimal_greybox_experiment"), Mapping)
        else {}
    )

    confirmed_line = (
        str(item.get("root_cause") or "已由试玩分/遥测/审计工具实测确认")
        if ev_status == "confirmed"
        else "待补齐同口径基线采样数据"
    )
    assumed_line = (
        f"按当前处方改法（{item.get('numeric_starting_band') or '目标起步带'}）可显著拉升目标维度且不破坏既有爽点"
        if ev_status != "assumed"
        else str(item.get("root_cause") or "基于设计静态推理与理论透镜的根因假设，待灰盒验证")
    )
    unknown_line = (
        "中后期多系统叠加后的边缘组合效应与真实玩家主观情绪反馈（须真人试玩校准）"
        if ev_status != "unknown"
        else str(item.get("root_cause") or "尚缺少实测证据，须先采样再下结论")
    )

    lines: List[str] = [
        f"# {gid} [{prio}] {title}",
        "",
        f"- **项目目录**：`{project_dir}`",
        f"- **迭代波次**：`{wave}`",
        f"- **优先级**：`{prio}` | **主证据态**：`{ev_status}`",
        f"- **关联维度**：试玩 `{src_dims}` -> 设计 `{des_dims}` | **红线**：`{redlines}`",
        f"- **姊妹仓归属**：`{rt.get('repo', 'game-design-guide')}` -> `{rt.get('target_skill', 'game-design-review')}`",
    ]
    if direction:
        lines.append(f"- **改进大方向**：{direction}")
    if isinstance(intent_anchor, Mapping) and intent_anchor.get("core_experience"):
        feel_s = " / ".join(intent_anchor.get("target_feel") or []) or "未声明"
        mda_s = " / ".join(intent_anchor.get("mda_primary") or []) or "未声明"
        lines.append(
            f"- **立项初心锚定**：核心体验「{intent_anchor.get('core_experience')}」| 目标手感 `{feel_s}` | 主 MDA `{mda_s}`"
        )
    lines.extend(
        [
            "",
            "## 1. 证据三态评审（开工前必填）",
            "",
            "| 证据态 | 内容与依据 |",
            "| --- | --- |",
            f"| `confirmed`（已证实） | {confirmed_line} |",
            f"| `assumed`（待验证假设） | {assumed_line} |",
            f"| `unknown`（未知盲区） | {unknown_line} |",
            "",
            "## 2. 经典理论透镜引证",
            "",
        ]
    )

    lenses = item.get("theory_lenses") or []
    if lenses:
        for lens in lenses:
            if isinstance(lens, Mapping):
                lines.append(
                    f"- **{lens.get('name')}**（{lens.get('author')}《{lens.get('work')}》）：{lens.get('application')}"
                )
    else:
        lines.append("- 按 MDA / Koster / Schell 透镜核对核心循环与玩家情绪反馈。")

    lines.extend(["", "## 3. 改进大方向、四层施工阶梯与数值起步带", ""])
    if direction:
        lines.append(f"- **设计理念方向**：{direction}")
        lines.append("")
    steps = item.get("implementation_steps") or []
    if steps:
        lines.append("### 四层施工阶梯（Step 1..4 详细步骤细节）")
        lines.append("")
        for st in steps:
            if isinstance(st, Mapping):
                lines.append(f"- **Step {st.get('step')}（{st.get('layer')}）**：{st.get('detail')}")
            else:
                lines.append(f"- {st}")
        lines.append("")
    lines.append("### 品类定向机制改法")
    lines.append("")
    for idx, ch in enumerate(item.get("mechanism_changes") or [], start=1):
        lines.append(f"{idx}. {ch}")
    lines.extend(
        [
            "",
            f"- **数值起步带**：{item.get('numeric_starting_band') or '单次小步调参 10-15%'}",
            "",
            "## 4. 副作用护栏与必保 L 亮点",
            "",
        ]
    )
    for g_item in item.get("side_effect_guardrails") or ["每次仅动 1-2 个核心变量，防止连锁失衡。"]:
        lines.append(f"- **护栏**：{g_item}")
    if keep_highlights:
        for kh in keep_highlights:
            lines.append(f"- **保护亮点** `{kh.get('id', '')}` {kh.get('title', '')}：{kh.get('reason', '')}")
    else:
        lines.append("- **保护亮点**：保持现有高分维度与核心操作手感不回退。")

    lines.extend(
        [
            "",
            "## 5. 最小灰盒验证实验与验收标准",
            "",
            f"- **实验时长**：约 {exp.get('duration_min', 30)} 分钟（先验证，再进生产精修）",
            f"- **Given（实验搭建）**：{exp.get('setup', '最小可运行灰盒场景')}",
            f"- **When（执行动作）**：{exp.get('action', '按同口径跑 5-10 局对比采样')}",
            f"- **Then（量化通过线）**：指标 `{exp.get('metric', '目标维度指标')}` 达到 `{exp.get('pass_threshold', '达到目标带且无新增 P0')}`",
            "",
            "## 6. 交回与闭环复测（防「改 A 坏 B」）",
            "",
            f"- **跨仓交接说明**：{rt.get('handoff_note', '实验通过后按姊妹仓职责交接实现。')}",
            "- 灰盒实验验证通过并合入主分支后，必须回到 `game-playtest-guide` 同口径复测并执行防回退对照（`playtest_eval_cli.py` 在 `game-playtest-eval` 技能的 `scripts/` 里）：",
            "  ```bash",
            "  python -B playtest_eval_cli.py report r2/metrics.json r2/primary.json r2/merged.json r2/gate-internal.json --previous-merged r1/merged.json --findings r2/findings.json --video r2/video-score.json --out r2/report.md",
            "  ```",
            "- 确认目标维度达标且既有高分维度与 L 亮点无 `>= 0.5` 分回退，方可关闭本卡。",
            "",
        ]
    )
    return "\n".join(lines)


def generate_task_cards(
    prescriptions_doc: Any,
    out_dir: PathLike,
    *,
    project_dir: str = "<project-dir>",
    force: bool = False,
) -> Dict[str, Any]:
    """Write `GD01.md..GDnn.md` design construction cards without overwriting unless `force=True`."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)

    items = _extract_prescriptions(prescriptions_doc)
    keeps = (
        prescriptions_doc.get("keep_highlights")
        if isinstance(prescriptions_doc, Mapping) and isinstance(prescriptions_doc.get("keep_highlights"), list)
        else []
    )
    anchor = (
        prescriptions_doc.get("intent_anchor")
        if isinstance(prescriptions_doc, Mapping) and isinstance(prescriptions_doc.get("intent_anchor"), Mapping)
        else None
    )

    written: List[str] = []
    skipped: List[str] = []

    for idx, item in enumerate(items, start=1):
        gid = str(item.get("id") or f"GD{idx:02d}")
        safe_id = "".join(ch for ch in gid if ch.isalnum() or ch in ("-", "_")) or f"GD{idx:02d}"
        card_path = target / f"{safe_id}.md"
        if card_path.exists() and not force:
            skipped.append(str(card_path))
            continue
        content = render_design_task_card(
            item,
            keep_highlights=keeps,
            intent_anchor=anchor,
            project_dir=project_dir,
        )
        with card_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        written.append(str(card_path))

    return {
        "subcommand": "tasks",
        "out_dir": str(target),
        "total_items": len(items),
        "written": written,
        "skipped": skipped,
    }
