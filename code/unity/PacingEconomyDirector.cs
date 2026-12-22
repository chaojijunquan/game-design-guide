using System;
using System.Collections.Generic;
using UnityEngine;

namespace GameDesignGuide
{
    /// <summary>
    /// Zero-dependency Unity reference controller for Fun-First Game Design:
    /// 1) Schell Sawtooth Pacing Scheduler (hook -> pressure/peak -> 15-25% relief -> boss, max 120s high pressure)
    /// 2) Anti-Dominant-Strategy Dynamic Reward Weighter (Shannon entropy H_norm &amp; p_max tracking)
    /// 3) Machinations Negative-Feedback-Damped Resource Pool Controller (guards DR-03 deadlock &amp; snowball)
    /// </summary>
    public class PacingEconomyDirector : MonoBehaviour
    {
        public enum PacingPhase
        {
            Hook,
            Pressure,
            Relief,
            Peak,
            Boss
        }

        [Serializable]
        public class ResourcePool
        {
            public string id;
            public float value;
            public float minValue;
            public float maxValue;
            public float inflationThreshold;
            public float lowThreshold;
        }

        public struct ChoiceHealth
        {
            public float NormalizedEntropy;
            public float MaxShare;
            public bool DominantWarning;
        }

        [Header("Schell Sawtooth Pacing")]
        [SerializeField] private float maxContinuousHighPressureS = 120f;
        [SerializeField] private float targetReliefDurationS = 18f;
        [SerializeField] private float pressureCycleDurationS = 65f;
        [SerializeField] private float hookDurationS = 12f;
        [SerializeField] private float highPressureThreshold = 65f;

        [Header("Anti-Dominance Choice Balancing")]
        [SerializeField] private float dominanceWarnShare = 0.65f;
        [SerializeField] private float pityBoostStrength = 0.35f;

        [Header("Machinations Negative Feedback")]
        [SerializeField] private float inflationTaxGain = 0.12f;
        [SerializeField] private float lowPoolCatchupGain = 0.15f;

        public PacingPhase CurrentPhase { get; private set; } = PacingPhase.Hook;
        public float ElapsedS { get; private set; }
        public float PhaseElapsedS { get; private set; }
        public float ContinuousHighPressureS { get; private set; }
        public float TotalReliefS { get; private set; }
        public int WaveIndex { get; private set; }
        public float CurrentIntensity { get; private set; } = 35f;

        public event Action<PacingPhase, PacingPhase, float> OnPhaseChanged;
        public event Action<string, float> OnReliefForced;
        public event Action<string, float, float> OnPoolChanged;
        public event Action<string, string> OnEconomyAlert;

        private readonly Dictionary<string, int> _optionPicks = new Dictionary<string, int>();
        private readonly Dictionary<string, ResourcePool> _pools = new Dictionary<string, ResourcePool>();

        private void Awake()
        {
            RegisterPool("energy", 40f, 0f, 120f, 60f, 30f);
            RegisterPool("gold", 50f, 0f, 400f, 80f, 20f);
        }

        private void Update()
        {
            StepPacing(Time.deltaTime);
        }

        public void StepPacing(float deltaS)
        {
            if (deltaS <= 0f) return;

            ElapsedS += deltaS;
            PhaseElapsedS += deltaS;

            if (CurrentPhase == PacingPhase.Relief)
            {
                TotalReliefS += deltaS;
                ContinuousHighPressureS = 0f;
                CurrentIntensity = Mathf.Lerp(CurrentIntensity, 22f, Mathf.Clamp01(deltaS * 2.5f));
                if (PhaseElapsedS >= targetReliefDurationS)
                {
                    WaveIndex += 1;
                    PacingPhase next = (WaveIndex > 0 && WaveIndex % 4 == 0)
                        ? PacingPhase.Boss
                        : PacingPhase.Pressure;
                    EnterPhase(next, 60f + Mathf.Min(WaveIndex * 8f, 32f));
                }
                return;
            }

            if (CurrentPhase == PacingPhase.Hook)
            {
                CurrentIntensity = 35f;
                if (PhaseElapsedS >= hookDurationS)
                {
                    EnterPhase(PacingPhase.Pressure, 58f);
                }
                return;
            }

            float target = 62f + Mathf.Min(WaveIndex * 8f, 25f);
            if (CurrentPhase == PacingPhase.Peak) target = Mathf.Min(target + 14f, 92f);
            else if (CurrentPhase == PacingPhase.Boss) target = 95f;
            CurrentIntensity = Mathf.Lerp(CurrentIntensity, target, Mathf.Clamp01(deltaS * 1.5f));

            if (CurrentIntensity >= highPressureThreshold)
            {
                ContinuousHighPressureS += deltaS;
            }
            else
            {
                ContinuousHighPressureS = Mathf.Max(0f, ContinuousHighPressureS - deltaS * 0.5f);
            }

            // Hard DR-06 guardrail: never exceed continuous high-pressure budget
            if (ContinuousHighPressureS >= maxContinuousHighPressureS)
            {
                float prevHp = ContinuousHighPressureS;
                EnterPhase(PacingPhase.Relief, 22f);
                OnReliefForced?.Invoke("DR-06 continuous high-pressure cap reached", prevHp);
                return;
            }

            if (CurrentPhase == PacingPhase.Pressure && PhaseElapsedS >= pressureCycleDurationS * 0.55f)
            {
                EnterPhase(PacingPhase.Peak, Mathf.Min(target + 14f, 92f));
            }
            else if ((CurrentPhase == PacingPhase.Peak || CurrentPhase == PacingPhase.Boss)
                && PhaseElapsedS >= pressureCycleDurationS * 0.45f)
            {
                EnterPhase(PacingPhase.Relief, 22f);
            }
        }

        public float GetReliefRatio() => ElapsedS > 0f ? TotalReliefS / ElapsedS : 0f;

        public void RegisterChoiceOptions(IEnumerable<string> optionIds)
        {
            foreach (string id in optionIds)
            {
                if (!_optionPicks.ContainsKey(id)) _optionPicks[id] = 0;
            }
        }

        public void RecordChoicePick(string optionId)
        {
            _optionPicks[optionId] = _optionPicks.TryGetValue(optionId, out int count) ? count + 1 : 1;
        }

        public ChoiceHealth GetChoiceHealth()
        {
            int n = _optionPicks.Count;
            if (n < 2) return new ChoiceHealth { NormalizedEntropy = 1f, MaxShare = 0f, DominantWarning = false };

            int total = 0;
            foreach (int c in _optionPicks.Values) total += c;
            if (total <= 0) return new ChoiceHealth { NormalizedEntropy = 1f, MaxShare = 0f, DominantWarning = false };

            float entropy = 0f;
            float maxShare = 0f;
            foreach (int c in _optionPicks.Values)
            {
                float p = (float)c / total;
                if (p > maxShare) maxShare = p;
                if (p > 0f) entropy -= p * Mathf.Log(p, 2f);
            }

            float hNorm = entropy / Mathf.Log(n, 2f);
            return new ChoiceHealth
            {
                NormalizedEntropy = hNorm,
                MaxShare = maxShare,
                DominantWarning = maxShare > dominanceWarnShare || hNorm < 0.70f
            };
        }

        public Dictionary<string, float> ComputeOfferWeights(IReadOnlyList<string> candidateIds)
        {
            var weights = new Dictionary<string, float>(candidateIds.Count);
            if (candidateIds.Count == 0) return weights;

            int total = 0;
            for (int i = 0; i < candidateIds.Count; i++)
            {
                if (_optionPicks.TryGetValue(candidateIds[i], out int c)) total += c;
            }

            float mean = 1f / candidateIds.Count;
            for (int i = 0; i < candidateIds.Count; i++)
            {
                string id = candidateIds[i];
                int picked = _optionPicks.TryGetValue(id, out int c) ? c : 0;
                float share = total == 0 ? mean : (float)picked / total;
                float deficit = mean - share;
                weights[id] = Mathf.Clamp(1f + deficit * pityBoostStrength * candidateIds.Count, 0.55f, 1.75f);
            }
            return weights;
        }

        public void RegisterPool(
            string poolId,
            float initial,
            float minVal,
            float maxVal,
            float inflationThreshold,
            float lowThreshold)
        {
            _pools[poolId] = new ResourcePool
            {
                id = poolId,
                value = Mathf.Clamp(initial, minVal, maxVal),
                minValue = minVal,
                maxValue = maxVal,
                inflationThreshold = inflationThreshold,
                lowThreshold = lowThreshold
            };
        }

        public float ApplySource(string poolId, float baseRate)
        {
            if (!_pools.TryGetValue(poolId, out ResourcePool pool)) return 0f;
            float catchup = pool.value < pool.lowThreshold
                ? (pool.lowThreshold - pool.value) * lowPoolCatchupGain
                : 0f;
            return MutatePool(pool, Mathf.Max(0f, baseRate + catchup));
        }

        /// <summary>维护费：不够就扣到 0 并返回 true。买东西必须传 required = true，钱不够才会返回 false。</summary>
        public bool ApplyDrain(string poolId, float baseRate, bool required = false)
        {
            if (!_pools.TryGetValue(poolId, out ResourcePool pool)) return false;
            float extraTax = pool.value > pool.inflationThreshold
                ? (pool.value - pool.inflationThreshold) * inflationTaxGain
                : 0f;
            float cost = Mathf.Max(0f, baseRate + extraTax);
            if (required && pool.value < baseRate)
            {
                OnEconomyAlert?.Invoke(
                    "DR-03-RISK",
                    $"Pool '{poolId}' below required drain {baseRate:F2} (val={pool.value:F2})");
                return false;
            }
            MutatePool(pool, -Mathf.Min(pool.value, cost));
            return true;
        }

        public float GetPoolValue(string poolId)
        {
            return _pools.TryGetValue(poolId, out ResourcePool pool) ? pool.value : 0f;
        }

        private void EnterPhase(PacingPhase nextPhase, float intensity)
        {
            PacingPhase oldPhase = CurrentPhase;
            CurrentPhase = nextPhase;
            PhaseElapsedS = 0f;
            CurrentIntensity = intensity;
            OnPhaseChanged?.Invoke(oldPhase, nextPhase, intensity);
        }

        private float MutatePool(ResourcePool pool, float delta)
        {
            float prev = pool.value;
            pool.value = Mathf.Clamp(prev + delta, pool.minValue, pool.maxValue);
            float applied = pool.value - prev;
            if (!Mathf.Approximately(applied, 0f))
            {
                OnPoolChanged?.Invoke(pool.id, pool.value, applied);
            }
            return applied;
        }
    }
}
