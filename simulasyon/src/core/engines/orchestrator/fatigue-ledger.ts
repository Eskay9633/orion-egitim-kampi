import { AgentId, SceneType, LocationId } from '../../domain/types.js';
import { SceneTheme } from './scene-catalog.js';

/** Rolling window size — affects how far back spotlight and theme counts look. */
const WINDOW_SIZE = 20;

export interface RecentSceneRecord {
  readonly sceneType: SceneType;
  readonly theme: SceneTheme;
  readonly participantIds: readonly AgentId[];
  readonly locationId: LocationId;
  readonly phaseIndex: number;
}

export interface SerializedFatigueState {
  readonly sceneTypeLastUsed: Record<string, number>;
  readonly agentSpotlightCount: Record<string, number>;
  readonly locationLastUsed: Record<string, number>;
  readonly themeCount: Record<string, number>;
  readonly recentScenes: readonly RecentSceneRecord[];
  readonly secretOrgCooldowns: Record<string, number>;
}

export class FatigueLedger {
  private readonly sceneTypeLastUsed = new Map<SceneType, number>();
  private readonly agentSpotlightCount = new Map<AgentId, number>();
  private readonly locationLastUsed = new Map<LocationId, number>();
  private readonly themeCount = new Map<string, number>();
  private readonly recentScenes: RecentSceneRecord[] = [];
  /** Last phaseIndex when a secret-org operative appeared in a scene. */
  private readonly secretOrgCooldowns = new Map<AgentId, number>();

  record(rec: RecentSceneRecord): void {
    this.sceneTypeLastUsed.set(rec.sceneType, rec.phaseIndex);
    this.locationLastUsed.set(rec.locationId, rec.phaseIndex);
    this.themeCount.set(rec.theme, (this.themeCount.get(rec.theme) ?? 0) + 1);

    for (const id of rec.participantIds) {
      this.agentSpotlightCount.set(id, (this.agentSpotlightCount.get(id) ?? 0) + 1);
    }

    this.recentScenes.push(rec);
    if (this.recentScenes.length > WINDOW_SIZE) {
      const removed = this.recentScenes.shift()!;
      const prevTheme = this.themeCount.get(removed.theme) ?? 0;
      if (prevTheme > 1) this.themeCount.set(removed.theme, prevTheme - 1);
      else this.themeCount.delete(removed.theme);

      for (const id of removed.participantIds) {
        const prev = this.agentSpotlightCount.get(id) ?? 0;
        if (prev > 1) this.agentSpotlightCount.set(id, prev - 1);
        else this.agentSpotlightCount.delete(id);
      }
    }
  }

  getSceneTypeLastUsed(sceneType: SceneType): number | undefined {
    return this.sceneTypeLastUsed.get(sceneType);
  }

  getAgentSpotlightCount(agentId: AgentId): number {
    return this.agentSpotlightCount.get(agentId) ?? 0;
  }

  getLocationLastUsed(locationId: LocationId): number | undefined {
    return this.locationLastUsed.get(locationId);
  }

  getThemeCount(theme: SceneTheme): number {
    return this.themeCount.get(theme) ?? 0;
  }

  getRecentScenes(): readonly RecentSceneRecord[] {
    return this.recentScenes;
  }

  // ----------------------------------------------------------
  // Secret-org operative cooldowns
  // ----------------------------------------------------------

  /**
   * Record that an operative appeared in a scene this phase.
   * Call once per operative per scene they participate in.
   */
  recordOperativeCooldown(agentId: AgentId, phaseIndex: number): void {
    this.secretOrgCooldowns.set(agentId, phaseIndex);
  }

  /**
   * Returns true if the operative is still within their cooldown window
   * and should have reduced weight in participant selection.
   */
  isOnCooldown(agentId: AgentId, currentPhaseIndex: number, cooldownPhases: number): boolean {
    const lastPhase = this.secretOrgCooldowns.get(agentId);
    if (lastPhase === undefined) return false;
    return currentPhaseIndex - lastPhase < cooldownPhases;
  }

  /** Average spotlight count across agents that have appeared at all. */
  getAverageSpotlight(): number {
    if (this.agentSpotlightCount.size === 0) return 0;
    let total = 0;
    for (const c of this.agentSpotlightCount.values()) total += c;
    return total / this.agentSpotlightCount.size;
  }

  serialize(): SerializedFatigueState {
    return {
      sceneTypeLastUsed: Object.fromEntries(this.sceneTypeLastUsed),
      agentSpotlightCount: Object.fromEntries(this.agentSpotlightCount),
      locationLastUsed: Object.fromEntries(this.locationLastUsed),
      themeCount: Object.fromEntries(this.themeCount),
      recentScenes: [...this.recentScenes],
      secretOrgCooldowns: Object.fromEntries(this.secretOrgCooldowns),
    };
  }

  rehydrate(state: SerializedFatigueState): void {
    this.sceneTypeLastUsed.clear();
    this.agentSpotlightCount.clear();
    this.locationLastUsed.clear();
    this.themeCount.clear();
    this.recentScenes.length = 0;
    this.secretOrgCooldowns.clear();
    for (const [k, v] of Object.entries(state.sceneTypeLastUsed)) {
      this.sceneTypeLastUsed.set(k as SceneType, v);
    }
    for (const [k, v] of Object.entries(state.agentSpotlightCount)) {
      this.agentSpotlightCount.set(k as AgentId, v);
    }
    for (const [k, v] of Object.entries(state.locationLastUsed)) {
      this.locationLastUsed.set(k as LocationId, v);
    }
    for (const [k, v] of Object.entries(state.themeCount)) {
      this.themeCount.set(k, v);
    }
    this.recentScenes.push(...state.recentScenes);
    for (const [k, v] of Object.entries(state.secretOrgCooldowns ?? {})) {
      this.secretOrgCooldowns.set(k as AgentId, v);
    }
  }
}
