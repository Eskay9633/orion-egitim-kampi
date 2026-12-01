import { AgentId, LocationId, DistrictId, GuildId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SocietyMetrics } from '../../domain/town-state.js';
import { Relationship } from '../../domain/relationship.js';
import { SceneOutcome } from '../../domain/scene.js';
import { District } from '../../domain/district.js';

// ============================================================
// Serialization shape
// ============================================================

export interface SerializedSocietyState {
  readonly metrics: SocietyMetrics;
  readonly mayorId: AgentId | undefined;
}

// ============================================================
// Helpers
// ============================================================

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value));
}

// ============================================================
// SocietyEngine
// ============================================================

/**
 * SocietyEngine — sole writer of town-wide societal state.
 *
 * Invariants:
 * - State changes only via apply(SceneOutcome) — reactions to recorded facts.
 * - electionSupport is always DERIVED from relationships + metrics; never assigned.
 * - mayorId is only updated when a 'mayor-elected' electionSignal appears in an outcome.
 * - The engine never decides outcomes; it only reacts to them.
 */
export class SocietyEngine {
  private metrics: SocietyMetrics;
  private mayorId: AgentId | undefined;

  constructor(initial: Partial<SocietyMetrics> = {}) {
    this.metrics = {
      stability: initial.stability ?? 0.7,
      prosperity: initial.prosperity ?? 0.5,
      unrest: initial.unrest ?? 0.2,
      corruption: initial.corruption ?? 0.1,
    };
  }

  /**
   * React to a resolved SceneOutcome.
   * Processes societyEffects from proposedDeltas and mirrors the mayor
   * from any 'mayor-elected' electionSignal.
   * SceneOutcome is never modified.
   */
  apply(outcome: SceneOutcome, _clock: PhaseClock): void {
    for (const effect of outcome.proposedDeltas.societyEffects) {
      this.applyEffect(effect.effectType, effect.magnitude);
    }

    // Mirror mayor from authoritative election result signal
    for (const signal of outcome.proposedDeltas.electionSignals) {
      if (signal.signalType === 'mayor-elected') {
        this.mayorId = signal.agentId;
      }
    }
  }

  getMetrics(): SocietyMetrics {
    return Object.freeze({ ...this.metrics });
  }

  getMayorId(): AgentId | undefined {
    return this.mayorId;
  }

  /**
   * Derives election support for each candidate from relationships and current metrics.
   *
   * Support is NEVER assigned — it emerges from:
   * - Baseline from (stability * trust-climate-proxy)
   * - Aggregated relationship affinity+trust directed AT each candidate
   *
   * Returns a ReadonlyMap of candidateId → support score [0, 1].
   */
  deriveElectionSupport(
    candidateIds: readonly AgentId[],
    relationships: readonly Relationship[]
  ): ReadonlyMap<AgentId, number> {
    const support = new Map<AgentId, number>();

    // Base support seeded from town stability (calm towns give broader baseline)
    const base = clamp01(this.metrics.stability * (1 - this.metrics.unrest) * 0.3);
    for (const id of candidateIds) {
      support.set(id, base);
    }

    // Aggregate incoming relationship sentiment toward each candidate
    for (const rel of relationships) {
      const current = support.get(rel.toAgentId);
      if (current === undefined) continue; // rel.toAgentId is not a candidate

      // Average trust+affinity from [-1,1] into a [0, 0.1] contribution per edge
      const contribution = ((rel.trust + rel.affinity) / 2 + 1) / 2 * 0.1;
      support.set(rel.toAgentId, clamp01(current + contribution));
    }

    return support as ReadonlyMap<AgentId, number>;
  }

  /**
   * Apply district-level effects from a scene outcome and optional guild stance
   * modifiers. Returns a new array of updated District records (immutable update).
   *
   * - The scene's location is mapped to a district via locationToDistrictId.
   * - Prosperity/unrest effects from the outcome are applied at 20% strength
   *   to that district (districts move slowly).
   * - Guild stance modifiers (from GuildInfluenceEngine.computeDistrictProsperityModifiers)
   *   are applied as small positive nudges to matching district prosperityIndex.
   * - A cross-town prosperity modifier (e.g., from WorldOrchestrator.propagateCrossTown)
   *   is applied uniformly across all districts when provided.
   */
  applyDistrictEffects(params: {
    outcome: SceneOutcome;
    districts: readonly District[];
    locationToDistrictId: ReadonlyMap<LocationId, DistrictId>;
    guildModifiers?: ReadonlyMap<GuildId, number>;
    crossTownProsperityModifier?: number;
  }): District[] {
    const { outcome, districts, locationToDistrictId, guildModifiers, crossTownProsperityModifier } = params;

    const sceneDistrictId = locationToDistrictId.get(outcome.location);

    // Sum prosperity and unrest deltas from this scene
    let prosperityDelta = 0;
    let unrestDelta = 0;
    for (const effect of outcome.proposedDeltas.societyEffects) {
      const capped = Math.max(-0.25, Math.min(0.25, effect.magnitude));
      if (effect.effectType === 'prosperity') prosperityDelta += capped;
      if (effect.effectType === 'unrest') unrestDelta += capped;
    }

    return districts.map(district => {
      let prosperity = district.prosperityIndex;
      let unrest = district.unrestIndex;

      // Local scene effects — only for the district where the scene occurred
      if (district.districtId === sceneDistrictId) {
        prosperity = clamp01(prosperity + prosperityDelta * 0.2);
        unrest = clamp01(unrest + unrestDelta * 0.2);
      }

      // Guild stance modifier for this district's dominant guild
      if (guildModifiers) {
        for (const [, mod] of guildModifiers) {
          prosperity = clamp01(prosperity + mod);
        }
      }

      // Cross-town prosperity modifier (uniform, e.g. from Orion trade link)
      if (crossTownProsperityModifier) {
        prosperity = clamp01(prosperity + crossTownProsperityModifier);
      }

      if (prosperity === district.prosperityIndex && unrest === district.unrestIndex) {
        return district;
      }

      return Object.freeze({ ...district, prosperityIndex: prosperity, unrestIndex: unrest });
    });
  }

  serialize(): SerializedSocietyState {
    return { metrics: { ...this.metrics }, mayorId: this.mayorId };
  }

  rehydrate(state: SerializedSocietyState): void {
    this.metrics = { ...state.metrics };
    this.mayorId = state.mayorId;
  }

  private applyEffect(effectType: string, rawMagnitude: number): void {
    // Cap per-scene effect to ±0.25 to prevent single outcomes from dominating
    const magnitude = Math.max(-0.25, Math.min(0.25, rawMagnitude));

    switch (effectType) {
      case 'stability':
        this.metrics = { ...this.metrics, stability: clamp01(this.metrics.stability + magnitude) };
        break;
      case 'prosperity':
        this.metrics = { ...this.metrics, prosperity: clamp01(this.metrics.prosperity + magnitude) };
        break;
      case 'unrest':
        this.metrics = { ...this.metrics, unrest: clamp01(this.metrics.unrest + magnitude) };
        break;
      case 'corruption':
        this.metrics = { ...this.metrics, corruption: clamp01(this.metrics.corruption + magnitude) };
        break;
      // Unknown effect types are silently ignored (forward-compatible)
    }
  }
}
