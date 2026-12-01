import { AgentId, TownId, DistrictId, GuildId, OrgId } from './types.js';
import { District, DistrictEconomy } from './district.js';
import { GuildState } from './guild.js';
import { AnyOrgState } from './organization.js';

// ============================================================
// WorldConfig — global simulation parameters
// ============================================================

export interface WorldConfig {
  /** Fazda sahne sayısı (verilmezse nüfusa göre; P25) */
  readonly scenesPerPhase?: number;
  /** Whether new agents can be born during simulation */
  readonly birthsEnabled: boolean;
  /** Whether agents can die during simulation */
  readonly deathsEnabled: boolean;
  /** Phases elapsed per simulated year (controls age progression) */
  readonly phasesPerYear: number;
  /** How many phases a mayor may serve before a term-limit election triggers */
  readonly mayorTermPhases: number;
  /** How many consecutive phases of unrest > 0.8 triggers a no-confidence vote */
  readonly crisisUnrestThresholdPhases: number;
  /** Minimum health (0–100) below which a non-protected agent dies */
  readonly deathHealthThreshold: number;
  /** Base probability per phase that an agent aged > ageDeathFloor may die of old age */
  readonly ageDeathRatePerPhase: number;
  /** Age above which old-age death becomes possible */
  readonly ageDeathFloor: number;
  /** Target population floor — births are triggered when population falls below this */
  readonly populationFloor: number;
  /** Target population ceiling — births are suppressed when population exceeds this */
  readonly populationCeiling: number;
  /** Secret-org operative cooldown in phases after appearing in a scene */
  readonly secretOrgCooldownPhases: number;
}

export const DEFAULT_WORLD_CONFIG: WorldConfig = Object.freeze({
  birthsEnabled: true,
  deathsEnabled: true,
  phasesPerYear: 1460,          // 4 phases/day × 365 days
  mayorTermPhases: 240,         // ~60 days
  crisisUnrestThresholdPhases: 3,
  deathHealthThreshold: 0,
  ageDeathRatePerPhase: 0.001,
  ageDeathFloor: 80,
  populationFloor: 100,
  populationCeiling: 160,
  secretOrgCooldownPhases: 3,
});

// ============================================================
// CrossTownLink — agents / districts connected across towns
// ============================================================

export interface CrossTownLink {
  /** Agent who operates in both towns (e.g., Dr. Orion Vale) */
  readonly agentId: AgentId;
  readonly primaryTownId: TownId;
  readonly secondaryTownId: TownId;
  /** Location IDs where this agent appears in each town */
  readonly primaryLocationKey: string;
  readonly secondaryLocationKey: string;
}

// ============================================================
// TownSlice — per-town data held in WorldState
// ============================================================

export interface TownSlice {
  readonly townId: TownId;
  readonly name: string;
  readonly districts: ReadonlyMap<DistrictId, District>;
  readonly districtEconomies: ReadonlyMap<DistrictId, DistrictEconomy>;
  readonly guilds: ReadonlyMap<GuildId, GuildState>;
  readonly organizations: ReadonlyMap<OrgId, AnyOrgState>;
  /** Current mayor's AgentId, or null if the seat is vacant */
  readonly mayorId: AgentId | null;
  /** Phases the current mayor has served (used for term-limit checks) */
  readonly mayorPhasesServed: number;
  /** PhaseIndex of consecutive high-unrest start (undefined if not in crisis) */
  readonly crisisUnrestStartPhase: number | undefined;
}

// ============================================================
// WorldState — top-level container
// ============================================================

export interface WorldState {
  readonly townIds: readonly TownId[];
  readonly towns: ReadonlyMap<TownId, TownSlice>;
  readonly crossTownLinks: readonly CrossTownLink[];
  /** AgentIds that may appear in scenes across town boundaries */
  readonly crossTownAgentIds: ReadonlySet<AgentId>;
  readonly config: WorldConfig;
}

// ============================================================
// Factory
// ============================================================

export function createWorldState(params: {
  townIds: readonly TownId[];
  towns: ReadonlyMap<TownId, TownSlice>;
  crossTownLinks?: readonly CrossTownLink[];
  crossTownAgentIds?: ReadonlySet<AgentId>;
  config?: Partial<WorldConfig>;
}): WorldState {
  return Object.freeze({
    townIds: Object.freeze([...params.townIds]),
    towns: params.towns,
    crossTownLinks: Object.freeze([...(params.crossTownLinks ?? [])]),
    crossTownAgentIds: params.crossTownAgentIds ?? new Set(),
    config: Object.freeze({ ...DEFAULT_WORLD_CONFIG, ...(params.config ?? {}) }),
  });
}

export function createTownSlice(params: {
  townId: TownId;
  name: string;
  districts?: ReadonlyMap<DistrictId, District>;
  districtEconomies?: ReadonlyMap<DistrictId, DistrictEconomy>;
  guilds?: ReadonlyMap<GuildId, GuildState>;
  organizations?: ReadonlyMap<OrgId, AnyOrgState>;
  mayorId?: AgentId | null;
  mayorPhasesServed?: number;
  crisisUnrestStartPhase?: number;
}): TownSlice {
  return Object.freeze({
    townId: params.townId,
    name: params.name,
    districts: params.districts ?? new Map(),
    districtEconomies: params.districtEconomies ?? new Map(),
    guilds: params.guilds ?? new Map(),
    organizations: params.organizations ?? new Map(),
    mayorId: params.mayorId ?? null,
    mayorPhasesServed: params.mayorPhasesServed ?? 0,
    crisisUnrestStartPhase: params.crisisUnrestStartPhase,
  });
}
