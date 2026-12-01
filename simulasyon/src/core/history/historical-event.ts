import { AgentId, LocationId, OrgId } from '../domain/types.js';

// ============================================================
// Core historical record — one entry in the world timeline
// ============================================================

export interface HistoricalRecord {
  readonly recordId: string;
  readonly phaseIndex: number;
  readonly day: number;
  readonly year: number;
  readonly title: string;
  readonly description: string;
  readonly involvedAgentIds: readonly AgentId[];
  readonly involvedOrgId?: OrgId;
  readonly significanceScore: number;
  readonly eventKind: string;
  readonly locationId?: LocationId;
}

// ============================================================
// Agent legacy — stored when an agent dies
// ============================================================

export interface AgentLegacy {
  readonly agentId: AgentId;
  readonly name: string;
  readonly occupation: string;
  readonly deathPhase: number;
  readonly fameScore: number;
  readonly significantEventCount: number;
  readonly backstory: string;
}

// ============================================================
// Fame entry — for the leaderboard
// ============================================================

export interface FameEntry {
  readonly agentId: AgentId;
  readonly name: string;
  readonly occupation: string;
  readonly fameScore: number;
  readonly isAlive: boolean;
}

// ============================================================
// Organization history summary
// ============================================================

export interface OrgHistoryEntry {
  readonly orgId: string;
  readonly recordIds: readonly string[];
}

// ============================================================
// Location history summary
// ============================================================

export interface LocationHistoryEntry {
  readonly locationId: string;
  readonly recordIds: readonly string[];
}

// ============================================================
// Year chronicle — human-readable summary of a simulated year
// ============================================================

export interface YearChronicle {
  readonly year: number;
  readonly text: string;
  readonly significantEventCount: number;
}

// ============================================================
// Top-level historical report
// ============================================================

export interface HistoricalReport {
  readonly totalRecords: number;
  readonly totalYears: number;
  readonly topFameEntry: FameEntry | undefined;
  readonly mostFamousDeceased: AgentLegacy | undefined;
  readonly mostSignificantEvent: HistoricalRecord | undefined;
  readonly biggestConflict: HistoricalRecord | undefined;
  readonly electionCount: number;
  readonly deathCount: number;
  readonly birthCount: number;
  readonly veilOperationCount: number;
  readonly beaconInvestigationCount: number;
  readonly legacyCount: number;
}
