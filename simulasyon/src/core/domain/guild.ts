import { AgentId, GuildId, TownId } from './types.js';

export interface GuildFaction {
  readonly name: string;
  readonly leaderId: AgentId;
  readonly memberIds: readonly AgentId[];
  /** Influence within the guild [0, 100] */
  readonly influence: number;
  readonly stance: string;
  readonly goal: string;
}

export interface GuildState {
  readonly guildId: GuildId;
  readonly name: string;
  readonly townId: TownId;
  readonly leaderId: AgentId;
  readonly memberIds: readonly AgentId[];
  /** Overall influence in town [0, 100] */
  readonly influence: number;
  readonly factions: readonly GuildFaction[];
  /** Index into factions[] of the currently dominant faction */
  readonly dominantFactionIndex: number;
}

export function createGuildState(params: {
  guildId: GuildId;
  name: string;
  townId: TownId;
  leaderId: AgentId;
  memberIds?: readonly AgentId[];
  influence?: number;
  factions?: readonly GuildFaction[];
  dominantFactionIndex?: number;
}): GuildState {
  return Object.freeze({
    guildId: params.guildId,
    name: params.name,
    townId: params.townId,
    leaderId: params.leaderId,
    memberIds: Object.freeze([...(params.memberIds ?? [])]),
    influence: Math.max(0, Math.min(100, params.influence ?? 50)),
    factions: Object.freeze([...(params.factions ?? [])]),
    dominantFactionIndex: params.dominantFactionIndex ?? 0,
  });
}

/** Returns a new GuildState with influence clamped to [0, 100]. */
export function applyGuildInfluenceDelta(state: GuildState, delta: number): GuildState {
  return Object.freeze({
    ...state,
    influence: Math.max(0, Math.min(100, state.influence + delta)),
  });
}

/** Returns a new GuildState with updated faction influence. */
export function applyFactionInfluenceDelta(
  state: GuildState,
  factionIndex: number,
  delta: number,
): GuildState {
  if (factionIndex < 0 || factionIndex >= state.factions.length) return state;
  const updatedFactions = state.factions.map((f, i) =>
    i === factionIndex
      ? Object.freeze({ ...f, influence: Math.max(0, Math.min(100, f.influence + delta)) })
      : f,
  );
  // Recompute dominant faction index
  let maxInf = -1;
  let domIdx = state.dominantFactionIndex;
  for (let i = 0; i < updatedFactions.length; i++) {
    if (updatedFactions[i]!.influence > maxInf) {
      maxInf = updatedFactions[i]!.influence;
      domIdx = i;
    }
  }
  return Object.freeze({ ...state, factions: Object.freeze(updatedFactions), dominantFactionIndex: domIdx });
}
