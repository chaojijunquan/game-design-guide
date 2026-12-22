"""`economy-sim` subcommand: Deterministic-seed Machinations Monte Carlo economy simulator (DR-03)."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .balance_curve import _pick
from .schema import (
    as_float,
    load_rules_json,
    make_redline,
    normalize_genre,
    round_half_up,
)


POLARITIES: Dict[str, str] = {"positive": "positive", "negative": "negative"}


def _percentile(sorted_vals: List[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _detect_arbitrage_loops(converters: List[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Detect directed converter cycles whose net conversion multiplier exceeds 1.0."""
    adj: Dict[str, List[Tuple[str, float, str]]] = {}
    for idx, conv in enumerate(converters, start=1):
        src = str(conv.get("from") or "").strip()
        dst = str(conv.get("to") or "").strip()
        cost = as_float(conv.get("cost")) or 0.0
        out = as_float(conv.get("output")) or 0.0
        cid = str(conv.get("id") or f"conv-{idx}")
        if src and dst and cost > 0.0 and out > 0.0:
            adj.setdefault(src, []).append((dst, out / cost, cid))

    found: List[Dict[str, Any]] = []
    seen_cycles: set[Tuple[str, ...]] = set()
    nodes = sorted(adj.keys())

    def dfs(start: str, cur: str, path_nodes: List[str], path_edges: List[str], mult: float) -> None:
        if len(path_nodes) > 6:
            return
        for nxt, ratio, eid in adj.get(cur, []):
            new_mult = mult * ratio
            if nxt == start and new_mult > 1.0 + 1e-9:
                canonical = tuple(sorted(path_edges + [eid]))
                if canonical not in seen_cycles:
                    seen_cycles.add(canonical)
                    found.append(
                        {
                            "cycle_pools": path_nodes + [start],
                            "converters": path_edges + [eid],
                            "net_multiplier": round_half_up(new_mult, 4),
                        }
                    )
            elif nxt not in path_nodes and nxt > start:
                dfs(start, nxt, path_nodes + [nxt], path_edges + [eid], new_mult)

    for start_node in nodes:
        dfs(start_node, start_node, [start_node], [], 1.0)
    return found


def simulate_economy(
    graph: Mapping[str, Any],
    *,
    turns: Optional[int] = None,
    runs: Optional[int] = None,
    seed: Optional[int] = None,
    config: Optional[Mapping[str, Any]] = None,
    rules: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Run a deterministic Monte Carlo Machinations simulation and detect deadlock, inflation, and arbitrage."""
    r = rules or load_rules_json()
    cfg = config or {}
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), Mapping) else {}
    genre = normalize_genre(graph.get("genre") or cfg.get("genre"))
    genre_spec = (r.get("genres") or {}).get(genre, {})

    dr03 = (r.get("redlines") or {}).get("DR-03", {})
    max_deadlock_rate = float(
        thresholds.get("max_deadlock_rate", dr03.get("max_deadlock_rate", 0.15))
    )
    max_inflation_limit = float(
        thresholds.get(
            "max_inflation_ratio",
            genre_spec.get("economy_inflation_max", dr03.get("max_inflation_ratio", 5.0)),
        )
    )

    min_deflation = float(thresholds.get("min_deflation_ratio", dr03.get("min_deflation_ratio", 0.15)))

    n_turns = max(1, int(turns if turns is not None else (graph.get("turns") or 30)))
    n_runs = max(1, int(runs if runs is not None else (graph.get("runs") or 100)))
    sim_seed = int(seed if seed is not None else (graph.get("seed") or 42))

    pools_raw = [p for p in (graph.get("pools") or []) if isinstance(p, Mapping)]
    sources = [s for s in (graph.get("sources") or []) if isinstance(s, Mapping)]
    drains = [d for d in (graph.get("drains") or []) if isinstance(d, Mapping)]
    converters = [c for c in (graph.get("converters") or []) if isinstance(c, Mapping)]
    feedback_edges = [f for f in (graph.get("feedback_edges") or []) if isinstance(f, Mapping)]

    pool_specs: Dict[str, Dict[str, Any]] = {}
    for p in pools_raw:
        pid = str(p.get("id") or "").strip()
        if not pid:
            continue
        p_min = as_float(p.get("min"))
        p_max = as_float(p.get("max"))
        pool_specs[pid] = {
            "id": pid,
            "initial": float(as_float(p.get("initial")) or 0.0),
            "min": 0.0 if p_min is None else float(p_min),
            "max": None if p_max is None else float(p_max),
            "critical_for_action": bool(p.get("critical_for_action", False)),
        }

    # 引用写错时资源不会进账，结果看着正常：直接报错，不往下算
    flow_ids = {str(n.get("id") or "") for n in sources + drains}
    bad_refs = [
        f"{kind}[{i}].{field}={str(row.get(field) or '')!r}"
        for kind, rows, field, known in (
            ("sources", sources, "to", pool_specs),
            ("drains", drains, "from", pool_specs),
            ("converters", converters, "from", pool_specs),
            ("converters", converters, "to", pool_specs),
            ("feedback_edges", feedback_edges, "source_pool", pool_specs),
            ("feedback_edges", feedback_edges, "target_node", flow_ids),
        )
        for i, row in enumerate(rows)
        if str(row.get(field) or "").strip() not in known
    ]
    if bad_refs:
        raise ValueError(
            f"经济图引用了不存在的节点：{'；'.join(bad_refs)}。target_node 可用 {' / '.join(sorted(flow_ids))}；其余可用 {' / '.join(pool_specs)}"
        )
    for i, fb in enumerate(feedback_edges):
        _pick(fb.get("polarity"), "negative", POLARITIES, f"feedback_edges[{i}].polarity")
    idle = [
        f"{kind}[{i}]"
        for kind, rows, fields in (("sources", sources, ("rate",)), ("drains", drains, ("rate",)), ("converters", converters, ("cost", "output")))
        for i, row in enumerate(rows)
        if any(as_float(row.get(f)) is None for f in fields)
    ]

    # Index feedback edges by target_node
    fb_by_target: Dict[str, List[Mapping[str, Any]]] = {}
    for fb in feedback_edges:
        tgt = str(fb.get("target_node") or "").strip()
        if tgt:
            fb_by_target.setdefault(tgt, []).append(fb)

    rng = random.Random(sim_seed)
    # trajectories[pool_id][turn] = list of values across runs
    trajectories: Dict[str, List[List[float]]] = {
        pid: [[] for _ in range(n_turns + 1)] for pid in pool_specs
    }
    deadlocked_runs = 0
    positive_fb_count = sum(1 for fb in feedback_edges if str(fb.get("polarity") or "").lower() == "positive")
    negative_fb_count = sum(1 for fb in feedback_edges if str(fb.get("polarity") or "").lower() == "negative")

    for _ in range(n_runs):
        state: Dict[str, float] = {pid: spec["initial"] for pid, spec in pool_specs.items()}
        for pid, val in state.items():
            trajectories[pid][0].append(val)

        run_deadlocked = False
        zero_streak: Dict[str, int] = {pid: 0 for pid in pool_specs}

        for turn in range(1, n_turns + 1):
            # 1. Sources
            for s in sources:
                sid = str(s.get("id") or "")
                to_pool = str(s.get("to") or "").strip()
                if to_pool not in state:
                    continue
                every = max(1, int(as_float(s.get("active_every")) or 1))
                if turn % every != 0:
                    continue
                base_rate = float(as_float(s.get("rate")) or 0.0)
                var = max(0.0, float(as_float(s.get("variance")) or 0.0))
                rate = base_rate + (rng.uniform(-var, var) if var > 0.0 else 0.0)
                for fb in fb_by_target.get(sid, []):
                    sp = str(fb.get("source_pool") or "").strip()
                    if sp not in state:
                        continue
                    pol = str(fb.get("polarity") or "negative").lower()
                    gain = float(as_float(fb.get("gain")) or 0.0)
                    thr = float(as_float(fb.get("threshold")) or 0.0)
                    v = state[sp]
                    if pol == "positive":
                        rate += abs(gain) * max(0.0, v - thr)
                    else:
                        if gain < 0.0:
                            rate += abs(gain) * max(0.0, thr - v)
                        else:
                            rate -= abs(gain) * max(0.0, v - thr)
                rate = max(0.0, rate)
                state[to_pool] += rate

            # 2. Converters
            for c in converters:
                src_p = str(c.get("from") or "").strip()
                dst_p = str(c.get("to") or "").strip()
                cost = float(as_float(c.get("cost")) or 0.0)
                out = float(as_float(c.get("output")) or 0.0)
                limit = max(1, int(as_float(c.get("rate_limit")) or 1))
                if src_p in state and dst_p in state and cost > 0.0 and out > 0.0:
                    for _ in range(limit):
                        if state[src_p] >= cost + pool_specs[src_p]["min"]:
                            state[src_p] -= cost
                            state[dst_p] += out
                        else:
                            break

            # 3. Drains
            for d in drains:
                did = str(d.get("id") or "")
                from_pool = str(d.get("from") or "").strip()
                if from_pool not in state:
                    continue
                base_rate = float(as_float(d.get("rate")) or 0.0)
                var = max(0.0, float(as_float(d.get("variance")) or 0.0))
                rate = base_rate + (rng.uniform(-var, var) if var > 0.0 else 0.0)
                for fb in fb_by_target.get(did, []):
                    sp = str(fb.get("source_pool") or "").strip()
                    if sp not in state:
                        continue
                    pol = str(fb.get("polarity") or "negative").lower()
                    gain = float(as_float(fb.get("gain")) or 0.0)
                    thr = float(as_float(fb.get("threshold")) or 0.0)
                    v = state[sp]
                    if pol == "negative":
                        rate += abs(gain) * max(0.0, v - thr)
                    else:
                        rate -= abs(gain) * max(0.0, v - thr)
                rate = max(0.0, rate)
                req = bool(d.get("required", False))
                p_min = pool_specs[from_pool]["min"]
                if req and state[from_pool] - rate < p_min - 1e-9:
                    run_deadlocked = True
                state[from_pool] -= rate

            # 4. Clamp bounds & track critical depletion
            for pid, spec in pool_specs.items():
                if state[pid] < spec["min"]:
                    state[pid] = spec["min"]
                if spec["max"] is not None and state[pid] > spec["max"]:
                    state[pid] = spec["max"]
                if spec["critical_for_action"]:
                    if state[pid] <= spec["min"] + 1e-9:
                        zero_streak[pid] += 1
                        if zero_streak[pid] >= 2:
                            run_deadlocked = True
                    else:
                        zero_streak[pid] = 0
                trajectories[pid][turn].append(state[pid])

        if run_deadlocked:
            deadlocked_runs += 1

    deadlock_rate = round_half_up(deadlocked_runs / n_runs, 4) or 0.0
    arbitrage_loops = _detect_arbitrage_loops(converters)

    pool_summaries: Dict[str, Dict[str, Any]] = {}
    max_inflation_ratio = 0.0
    for pid, spec in pool_specs.items():
        p10_traj: List[float] = []
        p50_traj: List[float] = []
        p90_traj: List[float] = []
        for turn_vals in trajectories[pid]:
            sv = sorted(turn_vals)
            p10_traj.append(round_half_up(_percentile(sv, 0.10), 2) or 0.0)
            p50_traj.append(round_half_up(_percentile(sv, 0.50), 2) or 0.0)
            p90_traj.append(round_half_up(_percentile(sv, 0.90), 2) or 0.0)

        init_v = spec["initial"]
        final_p50 = p50_traj[-1]
        peak_p90 = max(p90_traj) if p90_traj else final_p50
        infl = round_half_up(final_p50 / init_v, 3) if init_v > 0.0 else None
        if infl is not None and infl > max_inflation_ratio:
            max_inflation_ratio = infl

        pool_summaries[pid] = {
            "initial": init_v,
            "final_p10": p10_traj[-1],
            "final_p50": final_p50,
            "final_p90": p90_traj[-1],
            "peak_p90": peak_p90,
            "inflation_ratio": infl,
            "p10_trajectory": p10_traj,
            "p50_trajectory": p50_traj,
            "p90_trajectory": p90_traj,
        }

    redlines: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if deadlock_rate > max_deadlock_rate:
        redlines.append(
            make_redline(
                "DR-03",
                f"经济死锁率 {deadlock_rate * 100:.1f}% 超过上限 {max_deadlock_rate * 100:.0f}%（必需消耗或关键行动资源池耗尽）。",
                r,
            )
        )
    if max_inflation_ratio > max_inflation_limit:
        redlines.append(
            make_redline(
                "DR-03",
                f"经济通胀/滚雪球比达 {max_inflation_ratio:.2f}x，超过 {genre} 上限 {max_inflation_limit:.2f}x（缺少负反馈阻尼消耗漏）。",
                r,
            )
        )
    if arbitrage_loops:
        redlines.append(
            make_redline(
                "DR-03",
                f"检测到 {len(arbitrage_loops)} 条正收益套利转换环（净倍率 {arbitrage_loops[0]['net_multiplier']}x），将破坏经济稀缺性。",
                r,
            )
        )
    for pid, spec in pool_specs.items():
        end_ratio = pool_summaries[pid]["inflation_ratio"]
        final_v = pool_summaries[pid]["final_p50"]
        if end_ratio is None:
            if final_v > 0.0:
                warnings.append(f"资源池 {pid} 初值为 0，算不出通胀比（期末 P50={final_v:g}）；要检查通胀就给一个非零初值。")
        elif end_ratio < min_deflation:
            msg = f"资源池 {pid} 期末只剩初值的 {end_ratio * 100:.1f}%（< {min_deflation * 100:.0f}%），经济干涸。"
            if spec["critical_for_action"]:
                redlines.append(make_redline("DR-03", msg, r))
            else:
                warnings.append(msg)
    if positive_fb_count > 0 and negative_fb_count == 0:
        warnings.append("经济图包含正反馈回路但没有任何负反馈阻尼边，中后期存在滚雪球失控风险。")

    if idle:
        warnings.append(f"{'、'.join(idle)} 没写 rate（或 cost / output），按 0 算，没有参与模拟。")

    blocking = [x for x in redlines if x.get("blocking")]
    status = "fail" if blocking else ("warning" if (redlines or warnings) else "pass")
    if not pool_specs or len(idle) == len(sources) + len(drains) + len(converters):
        status = "untested"
        warnings.append("没有资源池或没有任何流入流出，什么都没模拟。")

    return {
        "subcommand": "economy-sim",
        "title": str(graph.get("title") or "Untitled Economy Simulation"),
        "genre": genre,
        "status": status,
        "seed": sim_seed,
        "turns": n_turns,
        "runs": n_runs,
        "deadlock_rate": deadlock_rate,
        "max_inflation_ratio": round_half_up(max_inflation_ratio, 3) or 0.0,
        "arbitrage_loops": arbitrage_loops,
        "feedback_balance": {
            "positive_edges": positive_fb_count,
            "negative_edges": negative_fb_count,
        },
        "pool_summaries": pool_summaries,
        "redlines": redlines,
        "blocking_redlines": blocking,
        "warnings": warnings,
    }
