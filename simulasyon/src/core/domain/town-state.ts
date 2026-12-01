import { AgentId, TownStateId, makeTownStateId } from './types.js';
import { PhaseClock } from './phase-clock.js';
import { AgentProfile, AgentState } from './agent.js';
import { Location } from './location.js';
import { Memory, Rumor } from './memory.js';
import { Relationship } from './relationship.js';
import { Election } from './election.js';

// ============================================================
// TownState — the complete simulation state snapshot
// ============================================================

export type GovernmentType =
  | 'Democracy'
  | 'Oligarchy'
  | 'Monarchy'
  | 'Anarchy';

export interface SocietyMetrics {
  readonly stability: number;     // 0-1
  readonly prosperity: number;    // 0-1
  readonly unrest: number;        // 0-1
  readonly corruption: number;    // 0-1
}

export interface TownState {
  readonly townStateId: TownStateId;
  readonly townName: string;
  readonly clock: PhaseClock;
  readonly agentProfiles: ReadonlyMap<AgentId, AgentProfile>;
  readonly agentStates: ReadonlyMap<AgentId, AgentState>;
  readonly locations: ReadonlyMap<string, Location>;
  readonly memories: readonly Memory[];
  readonly rumors: readonly Rumor[];
  readonly relationships: readonly Relationship[];
  readonly elections: readonly Election[];
  readonly governmentType: GovernmentType;
  readonly councilMemberIds: readonly AgentId[];
  readonly mayorId?: AgentId;
  readonly societyMetrics: SocietyMetrics;
}

function defaultSocietyMetrics(): SocietyMetrics {
  return Object.freeze({
    stability: 0.7,
    prosperity: 0.5,
    unrest: 0.2,
    corruption: 0.1,
  });
}

export function createTownState(params: {
  townStateId?: TownStateId;
  townName: string;
  clock: PhaseClock;
  agentProfiles?: ReadonlyMap<AgentId, AgentProfile>;
  agentStates?: ReadonlyMap<AgentId, AgentState>;
  locations?: ReadonlyMap<string, Location>;
  memories?: readonly Memory[];
  rumors?: readonly Rumor[];
  relationships?: readonly Relationship[];
  elections?: readonly Election[];
  governmentType?: GovernmentType;
  councilMemberIds?: readonly AgentId[];
  mayorId?: AgentId;
  societyMetrics?: Partial<SocietyMetrics>;
}): TownState {
  if (!params.townName) throw new Error('TownState townName is required');

  const metrics = { ...defaultSocietyMetrics(), ...(params.societyMetrics ?? {}) };

  return Object.freeze({
    townStateId: params.townStateId ?? makeTownStateId(`town-${Date.now()}`),
    townName: params.townName,
    clock: params.clock,
    agentProfiles: params.agentProfiles ?? new Map(),
    agentStates: params.agentStates ?? new Map(),
    locations: params.locations ?? new Map(),
    memories: Object.freeze([...(params.memories ?? [])]),
    rumors: Object.freeze([...(params.rumors ?? [])]),
    relationships: Object.freeze([...(params.relationships ?? [])]),
    elections: Object.freeze([...(params.elections ?? [])]),
    governmentType: params.governmentType ?? 'Democracy',
    councilMemberIds: Object.freeze([...(params.councilMemberIds ?? [])]),
    ...(params.mayorId !== undefined ? { mayorId: params.mayorId } : {}),
    societyMetrics: Object.freeze(metrics),
  });
}
