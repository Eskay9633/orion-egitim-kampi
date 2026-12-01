import { AgentId, GuildId } from '../../domain/types.js';
import { GuildState, applyGuildInfluenceDelta, applyFactionInfluenceDelta } from '../../domain/guild.js';
import { SceneOutcome } from '../../domain/scene.js';

// ============================================================
// Serialization shape
// ============================================================

export interface SerializedGuildInfluenceState {
  readonly guilds: Record<string, GuildState>;
}

// ============================================================
// GuildInfluenceEngine
// ============================================================

/**
 * GuildInfluenceEngine — sole writer of GuildState influence values.
 *
 * Invariants:
 * - State changes only via apply(SceneOutcome) — reactions to recorded facts.
 * - Influence is always clamped to [0, 100].
 * - The engine never decides scene outcomes; it only reacts to them.
 */
export class GuildInfluenceEngine {
  private guilds: Map<GuildId, GuildState>;

  constructor(initial: readonly GuildState[] = []) {
    this.guilds = new Map(initial.map(g => [g.guildId, g]));
  }

  /**
   * React to a resolved SceneOutcome.
   * Rules:
   *   - Positive prosperity effect + guild leader in scene → guild.influence +1
   *   - Conflict scene between guild members → losing faction influence -2
   *     (we use 'Conflict' scene type as the proxy; both factions absorb -1 each)
   *   - Aggressive-stance dominant faction + any scene → prosperity minor boost applied externally
   */
  apply(outcome: SceneOutcome): void {
    const participants = new Set<AgentId>(outcome.participantIds);

    for (const [guildId, guild] of this.guilds) {
      const leaderInScene = participants.has(guild.leaderId);
      const membersInScene = guild.memberIds.filter(id => participants.has(id));

      if (membersInScene.length === 0) continue;

      // Positive prosperity effect with leader present → guild gains influence
      const hasProsperityGain = outcome.proposedDeltas.societyEffects.some(
        e => e.effectType === 'prosperity' && e.magnitude > 0,
      );
      if (leaderInScene && hasProsperityGain) {
        this.guilds.set(guildId, applyGuildInfluenceDelta(guild, +1));
      }

      // Conflict scene → both dominant factions lose minor influence (conflict is costly)
      if (outcome.sceneType === 'Conflict') {
        const updated = this.guilds.get(guildId)!;
        this.guilds.set(
          guildId,
          applyFactionInfluenceDelta(updated, updated.dominantFactionIndex, -1),
        );
      }
    }
  }

  /**
   * Apply district-level stance effects (called once per phase by engine loop).
   * Aggressive-stance dominant faction: guild.influence +0.3 prosperity modifier (returned as map).
   */
  computeDistrictProsperityModifiers(): ReadonlyMap<GuildId, number> {
    const result = new Map<GuildId, number>();
    for (const [guildId, guild] of this.guilds) {
      const dominant = guild.factions[guild.dominantFactionIndex];
      if (!dominant) continue;
      switch (dominant.stance) {
        case 'muhafazakâr': result.set(guildId, +0.001); break;
        case 'agresif':     result.set(guildId, +0.003); break;
        case 'liberal':     result.set(guildId, +0.002); break;
        case 'savunmacı':   result.set(guildId, 0);       break;
        case 'reformcu':    result.set(guildId, +0.001); break;
        default:            result.set(guildId, 0);       break;
      }
    }
    return result;
  }

  // ----------------------------------------------------------
  // Reads
  // ----------------------------------------------------------

  getGuild(guildId: GuildId): GuildState | undefined {
    return this.guilds.get(guildId);
  }

  getAllGuilds(): readonly GuildState[] {
    return [...this.guilds.values()];
  }

  // ----------------------------------------------------------
  // Persistence
  // ----------------------------------------------------------

  serialize(): SerializedGuildInfluenceState {
    const guilds: Record<string, GuildState> = {};
    for (const [id, g] of this.guilds) guilds[id] = g;
    return { guilds };
  }

  rehydrate(state: SerializedGuildInfluenceState): void {
    this.guilds.clear();
    for (const [id, g] of Object.entries(state.guilds)) {
      this.guilds.set(id as GuildId, g);
    }
  }
}
