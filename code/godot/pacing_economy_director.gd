class_name PacingEconomyDirector
extends Node
## Zero-dependency Godot 4 reference controller for Fun-First Game Design:
## 1) Schell Sawtooth Pacing Scheduler (hook -> pressure/peak -> 15-25% relief -> boss, max 120s high pressure)
## 2) Anti-Dominant-Strategy Dynamic Reward Weighter (tracks Shannon entropy H_norm & p_max)
## 3) Machinations Negative-Feedback-Damped Resource Pool Controller (prevents DR-03 deadlock & snowball)

signal phase_changed(old_phase: String, new_phase: String, intensity: float)
signal relief_forced(reason: String, continuous_high_pressure_s: float)
signal pool_changed(pool_id: String, value: float, delta: float)
signal economy_alert(code: String, detail: String)

enum Phase { HOOK, PRESSURE, RELIEF, PEAK, BOSS }

@export_group("Schell Sawtooth Pacing")
@export var max_continuous_high_pressure_s: float = 120.0
@export var target_relief_duration_s: float = 18.0
@export var pressure_cycle_duration_s: float = 65.0
@export var hook_duration_s: float = 12.0
@export var high_pressure_threshold: float = 65.0

@export_group("Anti-Dominance Choice Balancing")
@export var dominance_warn_share: float = 0.65
@export var pity_boost_strength: float = 0.35

@export_group("Machinations Negative Feedback")
@export var inflation_tax_gain: float = 0.12
@export var low_pool_catchup_gain: float = 0.15

var current_phase: Phase = Phase.HOOK
var elapsed_s: float = 0.0
var phase_elapsed_s: float = 0.0
var continuous_high_pressure_s: float = 0.0
var total_relief_s: float = 0.0
var wave_index: int = 0
var current_intensity: float = 35.0

# Option pick counts for Shannon entropy and soft anti-dominance weighting
var _option_picks: Dictionary = {}
# Resource pools: pool_id -> {value, min_val, max_val, inflation_threshold, low_threshold}
var _pools: Dictionary = {}


func _ready() -> void:
	register_pool("energy", 40.0, 0.0, 120.0, 60.0, 30.0)
	register_pool("gold", 50.0, 0.0, 400.0, 80.0, 20.0)


func _process(delta: float) -> void:
	step_pacing(delta)


## Advances the Schell sawtooth pacing state machine by `delta` seconds.
func step_pacing(delta: float) -> void:
	if delta <= 0.0:
		return
	elapsed_s += delta
	phase_elapsed_s += delta

	if current_phase == Phase.RELIEF:
		total_relief_s += delta
		continuous_high_pressure_s = 0.0
		current_intensity = lerpf(current_intensity, 22.0, clampf(delta * 2.5, 0.0, 1.0))
		if phase_elapsed_s >= target_relief_duration_s:
			wave_index += 1
			var next_phase := Phase.BOSS if (wave_index > 0 and wave_index % 4 == 0) else Phase.PRESSURE
			_enter_phase(next_phase, 60.0 + minf(float(wave_index) * 8.0, 32.0))
		return

	if current_phase == Phase.HOOK:
		current_intensity = 35.0
		if phase_elapsed_s >= hook_duration_s:
			_enter_phase(Phase.PRESSURE, 58.0)
		return

	# Active pressure / peak / boss phase
	var target_intensity := 62.0 + minf(float(wave_index) * 8.0, 25.0)
	if current_phase == Phase.PEAK:
		target_intensity = minf(target_intensity + 14.0, 92.0)
	elif current_phase == Phase.BOSS:
		target_intensity = 95.0
	current_intensity = lerpf(current_intensity, target_intensity, clampf(delta * 1.5, 0.0, 1.0))

	if current_intensity >= high_pressure_threshold:
		continuous_high_pressure_s += delta
	else:
		continuous_high_pressure_s = maxf(0.0, continuous_high_pressure_s - delta * 0.5)

	# Hard DR-06 guardrail: never exceed continuous high-pressure budget
	if continuous_high_pressure_s >= max_continuous_high_pressure_s:
		var prev_hp := continuous_high_pressure_s
		_enter_phase(Phase.RELIEF, 22.0)
		relief_forced.emit("DR-06 continuous high-pressure cap reached", prev_hp)
		return

	if current_phase == Phase.PRESSURE and phase_elapsed_s >= pressure_cycle_duration_s * 0.55:
		_enter_phase(Phase.PEAK, minf(target_intensity + 14.0, 92.0))
	elif current_phase in [Phase.PEAK, Phase.BOSS] and phase_elapsed_s >= pressure_cycle_duration_s * 0.45:
		_enter_phase(Phase.RELIEF, 22.0)


func get_relief_ratio() -> float:
	if elapsed_s <= 0.0:
		return 0.0
	return total_relief_s / elapsed_s


func _enter_phase(next_phase: Phase, intensity: float) -> void:
	var old_name := _phase_name(current_phase)
	current_phase = next_phase
	phase_elapsed_s = 0.0
	current_intensity = intensity
	phase_changed.emit(old_name, _phase_name(next_phase), current_intensity)


func _phase_name(p: Phase) -> String:
	match p:
		Phase.HOOK:
			return "hook"
		Phase.PRESSURE:
			return "pressure"
		Phase.RELIEF:
			return "relief"
		Phase.PEAK:
			return "peak"
		Phase.BOSS:
			return "boss"
	return "unknown"


## Registers an option ID for anti-dominance tracking (Sid Meier interesting decisions).
func register_choice_options(option_ids: Array[String]) -> void:
	for opt_id in option_ids:
		if not _option_picks.has(opt_id):
			_option_picks[opt_id] = 0


func record_choice_pick(option_id: String) -> void:
	_option_picks[option_id] = int(_option_picks.get(option_id, 0)) + 1


## Computes normalized Shannon entropy H / log2(N) and max pick share p_max.
func get_choice_health() -> Dictionary:
	var n := _option_picks.size()
	if n < 2:
		return {"normalized_entropy": 1.0, "max_share": 0.0, "dominant_warning": false}
	var total := 0
	for count in _option_picks.values():
		total += int(count)
	if total <= 0:
		return {"normalized_entropy": 1.0, "max_share": 0.0, "dominant_warning": false}

	var entropy := 0.0
	var max_share := 0.0
	for count in _option_picks.values():
		var p := float(count) / float(total)
		if p > max_share:
			max_share = p
		if p > 0.0:
			entropy -= p * (log(p) / log(2.0))
	var h_norm := entropy / (log(float(n)) / log(2.0))
	return {
		"normalized_entropy": h_norm,
		"max_share": max_share,
		"dominant_warning": max_share > dominance_warn_share or h_norm < 0.70,
	}


## Returns soft-balanced offering weights for a candidate option list (boosts under-picked options).
func compute_offer_weights(candidate_ids: Array[String]) -> Dictionary:
	var weights: Dictionary = {}
	if candidate_ids.is_empty():
		return weights
	var total := 0
	for cid in candidate_ids:
		total += int(_option_picks.get(cid, 0))
	var mean_share := 1.0 / float(candidate_ids.size())
	for cid in candidate_ids:
		var share := mean_share if total == 0 else float(_option_picks.get(cid, 0)) / float(total)
		var deficit := mean_share - share
		weights[cid] = clampf(1.0 + deficit * pity_boost_strength * float(candidate_ids.size()), 0.55, 1.75)
	return weights


## Registers a Machinations resource pool with inflation & low-resource damping thresholds.
func register_pool(
	pool_id: String,
	initial: float,
	min_val: float,
	max_val: float,
	inflation_threshold: float,
	low_threshold: float
) -> void:
	_pools[pool_id] = {
		"value": clampf(initial, min_val, max_val),
		"min": min_val,
		"max": max_val,
		"inflation_threshold": inflation_threshold,
		"low_threshold": low_threshold,
	}


## Applies a source inflow with negative-feedback catch-up when the pool drops below `low_threshold`.
func apply_source(pool_id: String, base_rate: float) -> float:
	if not _pools.has(pool_id):
		return 0.0
	var pool: Dictionary = _pools[pool_id]
	var val: float = float(pool["value"])
	var low_th: float = float(pool["low_threshold"])
	var catchup := 0.0
	if val < low_th:
		catchup = (low_th - val) * low_pool_catchup_gain
	var inflow := maxf(0.0, base_rate + catchup)
	return _mutate_pool(pool_id, inflow)


## Applies a drain outflow with negative-feedback inflation damping above `inflation_threshold`.
## 维护费：不够就扣到 0 并返回 true。买东西必须传 required = true，钱不够才会返回 false。
func apply_drain(pool_id: String, base_rate: float, required: bool = false) -> bool:
	if not _pools.has(pool_id):
		return false
	var pool: Dictionary = _pools[pool_id]
	var val: float = float(pool["value"])
	var inf_th: float = float(pool["inflation_threshold"])
	var extra_tax := maxf(0.0, (val - inf_th) * inflation_tax_gain)
	var total_cost := maxf(0.0, base_rate + extra_tax)
	if required and val < base_rate:
		economy_alert.emit("DR-03-RISK", "Pool '%s' below required drain %.2f (val=%.2f)" % [pool_id, base_rate, val])
		return false
	_mutate_pool(pool_id, -minf(val, total_cost))
	return true


func get_pool_value(pool_id: String) -> float:
	if not _pools.has(pool_id):
		return 0.0
	return float(_pools[pool_id]["value"])


func _mutate_pool(pool_id: String, delta: float) -> float:
	var pool: Dictionary = _pools[pool_id]
	var prev: float = float(pool["value"])
	var next_val := clampf(prev + delta, float(pool["min"]), float(pool["max"]))
	pool["value"] = next_val
	var applied := next_val - prev
	if not is_zero_approx(applied):
		pool_changed.emit(pool_id, next_val, applied)
	return applied
