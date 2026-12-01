import { AgentId, TownId } from '../../domain/types.js';
import { SceneOutcome } from '../../domain/scene.js';
import { WorldState, TownSlice } from '../../domain/world-state.js';

// ============================================================
// Cross-town propagation result
// ============================================================

export interface CrossTownPropagationResult {
  /** Town that received secondary effects */
  readonly targetTownId: TownId;
  /** AgentIds that acted as cross-town bridges in this outcome */
  readonly bridgeAgentIds: readonly AgentId[];
  /**
   * Small prosperity modifier to apply to the secondary town.
   * Computed by WorldOrchestrator from the number of cross-town agents
   * in the scene; actual district update is handled by SocietyEngine.
   */
  readonly prosperityModifier: number;
}

// ============================================================
// WorldOrchestrator
// ============================================================

/**
 * WorldOrchestrator — routes phases between towns and propagates
 * cross-town effects.
 *
 * Responsibilities:
 * - selectActiveTown(): decides which town gets the next scene phase
 *   (round-robin, biased toward higher unrest)
 * - isCrossTownScene(): detects when a scene includes a cross-town agent
 * - propagateCrossTown(): computes secondary-town prosperity modifier
 *   for scenes involving cross-town bridge agents
 *
 * The orchestrator is stateless between phases (no private mutable state).
 * The caller advances the phaseIndex and passes a fresh WorldState each call.
 */
export class WorldOrchestrator {
  // ----------------------------------------------------------
  // Active town selection
  // ----------------------------------------------------------

  /**
   * Select which town should run the next scene phase.
   *
   * Strategy: round-robin across towns but double-weight the town with
   * the highest average district unrest. This keeps high-tension towns
   * slightly more active without making them monopolize the simulation.
   *
   * Returns the first townId in townIds if no towns exist (should never
   * happen in normal operation).
   */
  selectActiveTown(
    world: WorldState,
    phaseIndex: number,
    getAverageUnrest: (townId: TownId) => number,
  ): TownId {
    if (world.townIds.length === 0) {
      throw new Error('WorldOrchestrator: no towns in WorldState');
    }
    if (world.townIds.length === 1) {
      return world.townIds[0];
    }

    // Build a weighted list: each town appears once, plus one extra slot
    // if it has the highest unrest.
    const unrestByTown = world.townIds.map(id => ({ id, unrest: getAverageUnrest(id) }));
    const maxUnrest = Math.max(...unrestByTown.map(u => u.unrest));
    const highTensionIds = unrestByTown
      .filter(u => u.unrest === maxUnrest)
      .map(u => u.id);

    const slots: TownId[] = [...world.townIds];
    for (const id of highTensionIds) slots.push(id);

    return slots[phaseIndex % slots.length];
  }

  // ----------------------------------------------------------
  // Cross-town scene detection
  // ----------------------------------------------------------

  /**
   * Returns true if any participant in the outcome is a cross-town agent
   * (i.e., appears in WorldState.crossTownAgentIds).
   */
  isCrossTownScene(outcome: SceneOutcome, world: WorldState): boolean {
    for (const agentId of outcome.participantIds) {
      if (world.crossTownAgentIds.has(agentId)) return true;
    }
    return false;
  }

  // ----------------------------------------------------------
  // Cross-town propagation
  // ----------------------------------------------------------

  /**
   * Compute cross-town prosperity propagation for a scene outcome.
   *
   * For each cross-town link whose agent participated in the scene,
   * apply a small prosperity modifier (+0.002 per bridge agent) to
   * the secondary town. The modifier is positive only when the scene
   * had a net positive prosperity effect.
   *
   * Returns null if the scene has no cross-town participants.
   */
  propagateCrossTown(
    outcome: SceneOutcome,
    activeTownId: TownId,
    world: WorldState,
  ): CrossTownPropagationResult | null {
    const participants = new Set<AgentId>(outcome.participantIds);

    const bridgeLinks = world.crossTownLinks.filter(
      link =>
        participants.has(link.agentId) &&
        (link.primaryTownId === activeTownId || link.secondaryTownId === activeTownId),
    );

    if (bridgeLinks.length === 0) return null;

    const bridgeAgentIds = bridgeLinks.map(l => l.agentId);

    // Net prosperity signal from the scene
    const netProsperity = outcome.proposedDeltas.societyEffects
      .filter(e => e.effectType === 'prosperity')
      .reduce((sum, e) => sum + e.magnitude, 0);

    const prosperityModifier = netProsperity > 0 ? bridgeLinks.length * 0.002 : 0;

    // Secondary town: the "other side" of the cross-town link
    const secondaryTownId = bridgeLinks[0].primaryTownId === activeTownId
      ? bridgeLinks[0].secondaryTownId
      : bridgeLinks[0].primaryTownId;

    return Object.freeze({
      targetTownId: secondaryTownId,
      bridgeAgentIds: Object.freeze(bridgeAgentIds),
      prosperityModifier,
    });
  }

  // ----------------------------------------------------------
  // Reads
  // ----------------------------------------------------------

  getTownSlice(world: WorldState, townId: TownId): TownSlice | undefined {
    return world.towns.get(townId);
  }
}
