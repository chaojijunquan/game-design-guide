/**
 * Zero-dependency Phaser 3/4 reference director for Fun-First Game Design:
 * 1) Schell Sawtooth Pacing Scheduler (hook -> pressure/peak -> 15-25% relief -> boss, max 120s high pressure)
 * 2) Anti-Dominant-Strategy Dynamic Reward Weighter (Shannon entropy H_norm & p_max tracking)
 * 3) Machinations Negative-Feedback-Damped Resource Pool Controller (guards DR-03 deadlock & snowball)
 */
export class PacingEconomyDirector {
  /**
   * @param {Phaser.Scene | null} scene Optional Phaser Scene for EventEmitter notifications.
   * @param {object} [opts]
   */
  constructor(scene = null, opts = {}) {
    this.scene = scene;
    this.events = scene && scene.events ? scene.events : null;

    this.maxContinuousHighPressureS = opts.maxContinuousHighPressureS ?? 120.0;
    this.targetReliefDurationS = opts.targetReliefDurationS ?? 18.0;
    this.pressureCycleDurationS = opts.pressureCycleDurationS ?? 65.0;
    this.hookDurationS = opts.hookDurationS ?? 12.0;
    this.highPressureThreshold = opts.highPressureThreshold ?? 65.0;

    this.dominanceWarnShare = opts.dominanceWarnShare ?? 0.65;
    this.pityBoostStrength = opts.pityBoostStrength ?? 0.35;
    this.inflationTaxGain = opts.inflationTaxGain ?? 0.12;
    this.lowPoolCatchupGain = opts.lowPoolCatchupGain ?? 0.15;

    this.phase = "hook";
    this.elapsedS = 0;
    this.phaseElapsedS = 0;
    this.continuousHighPressureS = 0;
    this.totalReliefS = 0;
    this.waveIndex = 0;
    this.intensity = 35;

    /** @type {Map<string, number>} */
    this._optionPicks = new Map();
    /** @type {Map<string, {value:number, min:number, max:number, inflationThreshold:number, lowThreshold:number}>} */
    this._pools = new Map();

    this.registerPool("energy", 40, 0, 120, 60, 30);
    this.registerPool("gold", 50, 0, 400, 80, 20);
  }

  /**
   * Call from Phaser Scene.update(time, deltaMs).
   * @param {number} deltaMs Frame delta in milliseconds.
   */
  update(deltaMs) {
    const dt = Math.max(0, Number(deltaMs) || 0) / 1000;
    if (dt <= 0) return;

    this.elapsedS += dt;
    this.phaseElapsedS += dt;

    if (this.phase === "relief") {
      this.totalReliefS += dt;
      this.continuousHighPressureS = 0;
      this.intensity += (22 - this.intensity) * Math.min(1, dt * 2.5);
      if (this.phaseElapsedS >= this.targetReliefDurationS) {
        this.waveIndex += 1;
        const nextPhase = this.waveIndex > 0 && this.waveIndex % 4 === 0 ? "boss" : "pressure";
        this._enterPhase(nextPhase, 60 + Math.min(this.waveIndex * 8, 32));
      }
      return;
    }

    if (this.phase === "hook") {
      this.intensity = 35;
      if (this.phaseElapsedS >= this.hookDurationS) {
        this._enterPhase("pressure", 58);
      }
      return;
    }

    let target = 62 + Math.min(this.waveIndex * 8, 25);
    if (this.phase === "peak") target = Math.min(target + 14, 92);
    if (this.phase === "boss") target = 95;
    this.intensity += (target - this.intensity) * Math.min(1, dt * 1.5);

    if (this.intensity >= this.highPressureThreshold) {
      this.continuousHighPressureS += dt;
    } else {
      this.continuousHighPressureS = Math.max(0, this.continuousHighPressureS - dt * 0.5);
    }

    // Hard DR-06 guardrail: never exceed continuous high-pressure budget
    if (this.continuousHighPressureS >= this.maxContinuousHighPressureS) {
      const prevHp = this.continuousHighPressureS;
      this._enterPhase("relief", 22);
      this._emit("design:reliefForced", {
        reason: "DR-06 continuous high-pressure cap reached",
        continuousHighPressureS: prevHp,
      });
      return;
    }

    if (this.phase === "pressure" && this.phaseElapsedS >= this.pressureCycleDurationS * 0.55) {
      this._enterPhase("peak", Math.min(target + 14, 92));
    } else if (
      (this.phase === "peak" || this.phase === "boss") &&
      this.phaseElapsedS >= this.pressureCycleDurationS * 0.45
    ) {
      this._enterPhase("relief", 22);
    }
  }

  getReliefRatio() {
    return this.elapsedS > 0 ? this.totalReliefS / this.elapsedS : 0;
  }

  /** @param {string[]} optionIds */
  registerChoiceOptions(optionIds) {
    for (const id of optionIds) {
      if (!this._optionPicks.has(id)) this._optionPicks.set(id, 0);
    }
  }

  /** @param {string} optionId */
  recordChoicePick(optionId) {
    this._optionPicks.set(optionId, (this._optionPicks.get(optionId) ?? 0) + 1);
  }

  /** Computes normalized Shannon entropy H / log2(N) and max pick share p_max. */
  getChoiceHealth() {
    const n = this._optionPicks.size;
    if (n < 2) return { normalizedEntropy: 1, maxShare: 0, dominantWarning: false };
    let total = 0;
    for (const c of this._optionPicks.values()) total += c;
    if (total <= 0) return { normalizedEntropy: 1, maxShare: 0, dominantWarning: false };

    let entropy = 0;
    let maxShare = 0;
    for (const c of this._optionPicks.values()) {
      const p = c / total;
      if (p > maxShare) maxShare = p;
      if (p > 0) entropy -= p * Math.log2(p);
    }
    const normalizedEntropy = entropy / Math.log2(n);
    return {
      normalizedEntropy,
      maxShare,
      dominantWarning: maxShare > this.dominanceWarnShare || normalizedEntropy < 0.7,
    };
  }

  /**
   * Computes soft anti-dominance offer weights without stripping player agency.
   * @param {string[]} candidateIds
   * @returns {Record<string, number>}
   */
  computeOfferWeights(candidateIds) {
    /** @type {Record<string, number>} */
    const weights = {};
    if (!candidateIds.length) return weights;
    let total = 0;
    for (const id of candidateIds) total += this._optionPicks.get(id) ?? 0;
    const mean = 1 / candidateIds.length;
    for (const id of candidateIds) {
      const share = total === 0 ? mean : (this._optionPicks.get(id) ?? 0) / total;
      const deficit = mean - share;
      const raw = 1 + deficit * this.pityBoostStrength * candidateIds.length;
      weights[id] = Math.max(0.55, Math.min(1.75, raw));
    }
    return weights;
  }

  registerPool(poolId, initial, minVal, maxVal, inflationThreshold, lowThreshold) {
    const clamped = Math.max(minVal, Math.min(maxVal, initial));
    this._pools.set(poolId, {
      value: clamped,
      min: minVal,
      max: maxVal,
      inflationThreshold,
      lowThreshold,
    });
  }

  applySource(poolId, baseRate) {
    const pool = this._pools.get(poolId);
    if (!pool) return 0;
    const catchup =
      pool.value < pool.lowThreshold
        ? (pool.lowThreshold - pool.value) * this.lowPoolCatchupGain
        : 0;
    return this._mutatePool(poolId, Math.max(0, baseRate + catchup));
  }

  /** 维护费：不够就扣到 0 并返回 true。买东西必须传 required = true，钱不够才会返回 false。 */
  applyDrain(poolId, baseRate, required = false) {
    const pool = this._pools.get(poolId);
    if (!pool) return false;
    const extraTax =
      pool.value > pool.inflationThreshold
        ? (pool.value - pool.inflationThreshold) * this.inflationTaxGain
        : 0;
    const cost = Math.max(0, baseRate + extraTax);
    if (required && pool.value < baseRate) {
      this._emit("design:economyAlert", {
        code: "DR-03-RISK",
        poolId,
        required: baseRate,
        value: pool.value,
      });
      return false;
    }
    this._mutatePool(poolId, -Math.min(pool.value, cost));
    return true;
  }

  getPoolValue(poolId) {
    const pool = this._pools.get(poolId);
    return pool ? pool.value : 0;
  }

  _enterPhase(nextPhase, intensity) {
    const oldPhase = this.phase;
    this.phase = nextPhase;
    this.phaseElapsedS = 0;
    this.intensity = intensity;
    this._emit("design:phaseChanged", { oldPhase, newPhase: nextPhase, intensity });
  }

  _mutatePool(poolId, delta) {
    const pool = this._pools.get(poolId);
    const prev = pool.value;
    pool.value = Math.max(pool.min, Math.min(pool.max, prev + delta));
    const applied = pool.value - prev;
    if (Math.abs(applied) > 1e-6) {
      this._emit("design:poolChanged", { poolId, value: pool.value, delta: applied });
    }
    return applied;
  }

  _emit(eventName, payload) {
    if (this.events && typeof this.events.emit === "function") {
      this.events.emit(eventName, payload);
    }
  }
}
