"""Core schema constants, single-source rules loader, YAML/JSON loader, and rounding utilities.

Aligned 100% with `data/design-rules.v1.0.json`. Pure Python 3.9+ standard library.
"""

from __future__ import annotations

import copy
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

PathLike = Union[str, Path]

RULES_VERSION: str = "1.0"
SCORING_VERSION: str = "design-v1.0-fun-first"

DESIGN_WEIGHTS: Dict[str, int] = {
    "F1": 15,
    "F2": 15,
    "F3": 10,
    "F4": 15,
    "F5": 15,
    "F6": 10,
    "F7": 10,
    "F8": 10,
}

ALL_DIMS: Tuple[str, ...] = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8")

CORE_DESIGN_DIMS: Tuple[str, ...] = ("F1", "F2", "F3", "F5")

EVIDENCE_CAPS: Dict[str, Optional[float]] = {
    "E3": 5.0,
    "E2": 4.5,
    "E1": 3.5,
    "E0": None,
}

AI_CAP: float = 4.5

REDLINE_IDS: Tuple[str, ...] = ("DR-01", "DR-02", "DR-03", "DR-04", "DR-05", "DR-06", "DR-07")

GENRES: Tuple[str, ...] = (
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

GENRE_ALIASES: Dict[str, str] = {
    "roguelite": "action",
    "roguelike": "action",
    "bullet-heaven": "action",
    "survivors": "action",
    "arpg": "action",
    "hack-and-slash": "action",
    "beat-em-up": "action",
    "metroidvania": "platformer",
    "side-scroller": "platformer",
    "parkour": "platformer",
    "precision-platformer": "platformer",
    "fps": "shooter",
    "tps": "shooter",
    "twin-stick": "shooter",
    "shmup": "shooter",
    "shoot-em-up": "shooter",
    "extraction-shooter": "shooter",
    "card": "card-rpg",
    "deckbuilder": "card-rpg",
    "dbg": "card-rpg",
    "rpg": "card-rpg",
    "jrpg": "card-rpg",
    "turn-based": "card-rpg",
    "turnbased": "card-rpg",
    "srpg": "card-rpg",
    "tactics": "card-rpg",
    "td": "tower-defense",
    "auto-battler": "tower-defense",
    "autobattler": "tower-defense",
    "auto-chess": "tower-defense",
    "base-defense": "tower-defense",
    "sim": "management",
    "simulation": "management",
    "tycoon": "management",
    "city-builder": "management",
    "factory": "management",
    "colony-sim": "management",
    "idle": "management",
    "survival": "survival-crafting",
    "sandbox": "survival-crafting",
    "crafting": "survival-crafting",
    "open-world-survival": "survival-crafting",
    "logic": "puzzle",
    "match3": "puzzle",
    "match-3": "puzzle",
    "sokoban": "puzzle",
    "casual": "puzzle",
    "physics-puzzle": "puzzle",
    "visual-novel": "narrative",
    "vn": "narrative",
    "avg": "narrative",
    "adventure": "narrative",
    "interactive-fiction": "narrative",
    "walking-sim": "narrative",
    "dating-sim": "narrative",
    "pvp": "pvp-party",
    "competitive": "pvp-party",
    "moba": "pvp-party",
    "fighting": "pvp-party",
    "party": "pvp-party",
    "co-op": "pvp-party",
    "coop": "pvp-party",
    "battle-royale": "pvp-party",
    "sports": "pvp-party",
    "racing": "pvp-party",
    "strategy": "management",
    "rts": "management",
    "4x": "management",
    "clicker": "management",
    "farming": "management",
    "trivia": "puzzle",
    "word": "puzzle",
    "endless-runner": "platformer",
    "roguelike-deckbuilder": "card-rpg",
    "动作": "action",
    "肉鸽": "action",
    "平台跳跃": "platformer",
    "银河城": "platformer",
    "射击": "shooter",
    "卡牌": "card-rpg",
    "回合制": "card-rpg",
    "战棋": "card-rpg",
    "塔防": "tower-defense",
    "自走棋": "tower-defense",
    "模拟经营": "management",
    "经营": "management",
    "策略": "management",
    "生存建造": "survival-crafting",
    "生存": "survival-crafting",
    "沙盒": "survival-crafting",
    "解谜": "puzzle",
    "益智": "puzzle",
    "消除": "puzzle",
    "叙事": "narrative",
    "剧情": "narrative",
    "视觉小说": "narrative",
    "多人对战": "pvp-party",
    "派对": "pvp-party",
    "格斗": "pvp-party",
}

MDA_AESTHETICS: Tuple[str, ...] = (
    "Sensation",
    "Fantasy",
    "Narrative",
    "Challenge",
    "Fellowship",
    "Discovery",
    "Expression",
    "Submission",
)

STATUS_ENUM: Tuple[str, ...] = ("pass", "fail", "untested", "warning", "not_applicable")

DEFAULT_RULES_PATH: Path = (
    Path(__file__).resolve().parents[2] / "data" / "design-rules.v1.0.json"
)


def round_half_up(value: Optional[float], digits: int = 2) -> Optional[float]:
    """Snap to 6 decimals first, then round half-up to `digits` decimal places."""
    if value is None:
        return None
    snapped = round(float(value), 6)
    dec = Decimal(f"{snapped:.6f}")
    quant = Decimal("1") if digits <= 0 else Decimal("1." + "0" * digits)
    return float(dec.quantize(quant, rounding=ROUND_HALF_UP))


def as_float(val: Any) -> Optional[float]:
    """Safely coerce a non-boolean scalar to float, else None."""
    if isinstance(val, bool) or val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def combine_statuses(statuses: Iterable[str]) -> str:
    """Resolve overall status with priority: fail > untested > warning > pass."""
    seen: Set[str] = set()
    for st in statuses:
        if st not in STATUS_ENUM:
            raise ValueError(f"Unknown status value: {st!r}")
        seen.add(st)
    if "fail" in seen:
        return "fail"
    if "untested" in seen:
        return "untested"
    if "warning" in seen:
        return "warning"
    return "pass"


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    """Recursively merge two mappings; override wins on non-mapping values."""
    merged: Dict[str, Any] = copy.deepcopy(dict(base))
    for key, val in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(val, Mapping):
            merged[key] = deep_merge(merged[key], val)
        else:
            merged[key] = copy.deepcopy(val)
    return merged


def load_rules_json(path: Optional[PathLike] = None) -> Dict[str, Any]:
    """Load the single-source-of-truth `data/design-rules.v1.0.json`."""
    target = Path(path) if path is not None else DEFAULT_RULES_PATH
    with target.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Rules file must contain a JSON object: {target}")
    return data


def validate_rules_integrity(rules: Mapping[str, Any]) -> None:
    """Validate structural invariants of the rules JSON."""
    dims = rules.get("dimensions")
    if not isinstance(dims, Mapping):
        raise ValueError("rules.dimensions must be an object")
    missing = [d for d in ALL_DIMS if d not in dims]
    if missing:
        raise ValueError(f"rules.dimensions missing: {missing}")
    weight_sum = sum(int(dims[d]["weight"]) for d in ALL_DIMS)
    if weight_sum != 100:
        raise ValueError(f"F1..F8 weights must sum to 100, got {weight_sum}")
    redlines = rules.get("redlines")
    if not isinstance(redlines, Mapping) or any(r not in redlines for r in REDLINE_IDS):
        raise ValueError("rules.redlines must define DR-01..DR-07")
    genres = rules.get("genres")
    if not isinstance(genres, Mapping) or any(g not in genres for g in GENRES):
        raise ValueError(f"rules.genres must define all 10 genres: {GENRES}")
    if rules.get("scoring_version") != SCORING_VERSION:
        raise ValueError(f"Unexpected scoring_version: {rules.get('scoring_version')!r}")


def _parse_scalar(raw: str) -> Any:
    text = raw.strip()
    if not text or text in ("null", "Null", "NULL", "~"):
        return None
    if text in ("true", "True", "TRUE"):
        return True
    if text in ("false", "False", "FALSE"):
        return False
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        if text.startswith('"'):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text[1:-1]
        return text[1:-1].replace("''", "'")
    if (text.startswith("[") and text.endswith("]")) or (
        text.startswith("{") and text.endswith("}")
    ):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    if text[0] in "[{\"'":
        raise ValueError(f"看不懂的值（没写完，或 {{}}、[] 里不是合法 JSON）：{text[:60]!r}")
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx]
    return line


def _parse_simple_yaml(text: str) -> Any:
    """Minimal pure-stdlib parser for simple block-style YAML fallback."""
    tokens: List[Tuple[int, str]] = []
    for raw_line in text.splitlines():
        cleaned = _strip_yaml_comment(raw_line).rstrip()
        stripped = cleaned.strip()
        if not stripped or stripped in ("---", "..."):
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((indent, stripped))
    if not tokens:
        return {}

    def parse_block(index: int, min_indent: int) -> Tuple[Any, int]:
        indent, content = tokens[index]
        if content.startswith("- ") or content == "-":
            items: List[Any] = []
            while index < len(tokens):
                c_ind, c_txt = tokens[index]
                if c_ind < min_indent or c_ind != indent:
                    break
                if not (c_txt.startswith("- ") or c_txt == "-"):
                    break
                rest = c_txt[1:].strip()
                index += 1
                if not rest:
                    if index < len(tokens) and tokens[index][0] > c_ind:
                        val, index = parse_block(index, tokens[index][0])
                        items.append(val)
                    else:
                        items.append(None)
                elif rest[0] not in "[{\"'" and re.search(r":(\s|$)", rest):
                    raise ValueError(f"列表里的对象请写成 {{...}}：{rest[:60]!r}")
                else:
                    items.append(_parse_scalar(rest))
            return items, index

        mapping: Dict[str, Any] = {}
        while index < len(tokens):
            c_ind, c_txt = tokens[index]
            if c_ind < min_indent or c_ind != indent:
                break
            if ":" not in c_txt:
                break
            key_part, _, val_part = c_txt.partition(":")
            key = str(_parse_scalar(key_part.strip()))
            rest = val_part.strip()
            index += 1
            if rest:
                mapping[key] = _parse_scalar(rest)
            elif index < len(tokens) and tokens[index][0] > c_ind:
                val, index = parse_block(index, tokens[index][0])
                mapping[key] = val
            else:
                mapping[key] = None
        return mapping, index

    parsed, used = parse_block(0, tokens[0][0])
    if used < len(tokens):
        raise ValueError(f"YAML 只解析到第 {used}/{len(tokens)} 行，停在：{tokens[used][1]!r}")
    return parsed


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} 不是合法的 JSON 数值")


def load_json_or_yaml(path: PathLike) -> Any:
    """Load a JSON or JSON-compatible/simple YAML file using pure stdlib."""
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{p} 不是 UTF-8 编码，请另存为 UTF-8：{exc}") from exc
    if not raw.strip():
        raise ValueError(f"输入文件是空的：{p}")
    is_json = p.suffix.lower() == ".json" or raw.lstrip()[:1] in ("{", "[")
    try:
        return json.loads(raw, parse_constant=_reject_constant) if is_json else _parse_simple_yaml(raw)
    except ValueError as exc:
        raise ValueError(f"{p} 解析失败：{exc}") from exc


def load_config(path: PathLike, _seen: Optional[Set[Path]] = None) -> Dict[str, Any]:
    """Load a config YAML/JSON file with recursive `extends` deep-merge."""
    p = Path(path).resolve()
    seen = set(_seen) if _seen else set()
    if p in seen:
        raise ValueError(f"Circular config extends detected: {p}")
    seen.add(p)
    doc = load_json_or_yaml(p)
    if not isinstance(doc, Mapping):
        raise ValueError(f"Config file must contain an object: {p}")
    result = copy.deepcopy(dict(doc))
    parent_ref = result.pop("extends", None)
    if isinstance(parent_ref, str) and parent_ref.strip():
        parent_path = (p.parent / parent_ref).resolve()
        parent_cfg = load_config(parent_path, seen)
        return deep_merge(parent_cfg, result)
    return result


def make_redline(
    code: str,
    detail: str,
    rules: Optional[Mapping[str, Any]] = None,
    *,
    blocking_override: Optional[bool] = None,
) -> Dict[str, Any]:
    """Construct a standardized redline dictionary from single-source rules."""
    r = rules or load_rules_json()
    spec = (r.get("redlines") or {}).get(code, {})
    blocking = bool(spec.get("blocking", False)) if blocking_override is None else bool(blocking_override)
    return {
        "code": code,
        "title": str(spec.get("title") or code),
        "severity": str(spec.get("severity") or ("P0" if blocking else "P1")),
        "blocking": blocking,
        "dimensions": list(spec.get("dimensions") or []),
        "detail": detail,
    }


def list_genres() -> List[str]:
    """Return the ordered list of all 10 supported canonical genres."""
    return list(GENRES)


_WARNED_GENRES: Set[str] = set()


def normalize_genre(genre: Optional[str]) -> str:
    """Normalize a genre or alias into one of the 10 supported canonical baselines."""
    raw = str(genre or "action").strip().lower()
    slug = re.sub(r"[\s_]+", "-", raw).strip("-")
    if slug in GENRES:
        return slug
    if slug in GENRE_ALIASES:
        return GENRE_ALIASES[slug]
    if raw not in _WARNED_GENRES:
        _WARNED_GENRES.add(raw)
        sys.stderr.write(f"warning: 不认识的品类 {genre!r}，按 action 的阈值处理；可选：{' / '.join(GENRES)}\n")
    return "action"
