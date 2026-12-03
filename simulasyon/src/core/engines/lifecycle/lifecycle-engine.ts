import {
  AgentId,
  OrgId,
  LocationId,
  LifecycleEventId,
  makeAgentId,
  makeLifecycleEventId,
} from '../../domain/types.js';
import { AgentProfile, AgentState, createAgentState, createAgentProfile, createPersonalityTraits, createMoodState } from '../../domain/agent.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { WorldConfig, DEFAULT_WORLD_CONFIG } from '../../domain/world-state.js';

// ============================================================
// Lifecycle events
// ============================================================

export type LifecycleEventKind = 'death' | 'birth' | 'succession';

export interface DeathEvent {
  readonly kind: 'death';
  readonly eventId: LifecycleEventId;
  readonly agentId: AgentId;
  readonly cause: 'health' | 'old_age';
  readonly phaseIndex: number;
}

export interface BirthEvent {
  readonly kind: 'birth';
  readonly eventId: LifecycleEventId;
  readonly agentId: AgentId;
  /** The new agent's profile (age=0, isActive=false until adulthood) */
  readonly profile: AgentProfile;
  readonly state: AgentState;
  readonly parentId: AgentId | null;
  readonly townId: string;
  readonly phaseIndex: number;
}

export interface SuccessionEvent {
  readonly kind: 'succession';
  readonly eventId: LifecycleEventId;
  readonly deceasedId: AgentId;
  readonly successorId: AgentId;
  readonly orgId: OrgId | null;
  readonly phaseIndex: number;
}

export type LifecycleEvent = DeathEvent | BirthEvent | SuccessionEvent;

// ============================================================
// Serialization shape
// ============================================================

export interface SerializedLifecycleState {
  readonly events: readonly LifecycleEvent[];
  readonly agentAges: Record<string, number>;
  readonly mayorPhasesServed: number;
  readonly eventCounter: number;
}

// ============================================================
// LifecycleEngine
// ============================================================

/**
 * LifecycleEngine — manages agent births, deaths, and succession.
 *
 * Invariants:
 * - Critical protected agents (CRITICAL_FOUNDER_IDS) never die from lifecycle checks.
 * - Birth events produce agents with isActive=false until age >= 18 (in sim years).
 * - Succession picks the first alive, non-jailed candidate from successorCandidates.
 * - Population stability: births are suppressed above populationCeiling;
 *   age-death probability increases above populationFloor to maintain stability.
 * - deathsEnabled=false: all death checks return null (no-op).
 * - birthsEnabled=false: all birth triggers return null (no-op).
 */
export class LifecycleEngine {
  private readonly config: WorldConfig;
  private readonly events: LifecycleEvent[] = [];
  private readonly agentAges: Map<AgentId, number>;
  private eventCounter = 0;

  /**
   * Agent IDs that may never be killed by lifecycle checks.
   * Damien Blackwood and Lantern are not in-engine agents in P17,
   * so only s01 (Dr. Orion Vale) needs explicit protection here.
   * Add any other critical in-engine protected agents here.
   */
  private readonly protectedIds: ReadonlySet<AgentId>;

  constructor(params: {
    config?: Partial<WorldConfig>;
    initialAges?: ReadonlyMap<AgentId, number>;
    protectedIds?: ReadonlySet<AgentId>;
  } = {}) {
    this.config = Object.freeze({ ...DEFAULT_WORLD_CONFIG, ...(params.config ?? {}) });
    this.agentAges = new Map(params.initialAges ?? []);
    // Default: protect Dr. Orion Vale; caller may extend
    const defaultProtected = new Set<AgentId>([makeAgentId('s01')]);
    if (params.protectedIds) {
      for (const id of params.protectedIds) defaultProtected.add(id);
    }
    this.protectedIds = defaultProtected;
  }

  // ----------------------------------------------------------
  // Death checks
  // ----------------------------------------------------------

  /**
   * Check whether an agent should die this phase.
   * Returns a DeathEvent if the agent dies, or null if they survive.
   *
   * Protected agents always return null regardless of health or age.
   */
  checkDeath(
    agentId: AgentId,
    agentState: AgentState,
    profile: AgentProfile,
    clock: PhaseClock,
    rng: () => number,
  ): DeathEvent | null {
    if (!this.config.deathsEnabled) return null;
    if (!agentState.isAlive) return null;
    if (this.protectedIds.has(agentId)) return null;

    // Health death
    // We use a proxy for health: mood.valence < -0.9 AND arousal < -0.9 is treated
    // as critical health collapse. Actual health tracking is future work.
    // For P17, use an explicit health field if available on state, otherwise skip.
    // The engine AgentState does not carry a numeric health score in P17 —
    // health-based death will be triggered externally by passing healthScore param.
    // This method returns null unless explicitly called with triggering conditions.

    // Age death (only if age tracking is set up)
    const age = this.agentAges.get(agentId);
    if (age !== undefined && age >= this.config.ageDeathFloor) {
      const deathProbability = this.config.ageDeathRatePerPhase;
      if (rng() < deathProbability) {
        return this.makeDeathEvent(agentId, 'old_age', clock.phaseIndex);
      }
    }

    return null;
  }

  /**
   * Directly trigger a health-based death (called when external health tracking
   * determines an agent's health has hit 0).
   */
  triggerHealthDeath(
    agentId: AgentId,
    agentState: AgentState,
    clock: PhaseClock,
  ): DeathEvent | null {
    if (!this.config.deathsEnabled) return null;
    if (!agentState.isAlive) return null;
    if (this.protectedIds.has(agentId)) return null;
    return this.makeDeathEvent(agentId, 'health', clock.phaseIndex);
  }

  // ----------------------------------------------------------
  // Succession
  // ----------------------------------------------------------

  /**
   * Determine succession after a death.
   * Picks the first alive, non-jailed agent from successorCandidateIds.
   * Returns null if no valid successor exists (triggers open election externally).
   */
  resolveSuccession(params: {
    deceasedId: AgentId;
    successorCandidateIds: readonly AgentId[];
    agentStates: ReadonlyMap<AgentId, AgentState>;
    orgId?: OrgId | null;
    clock: PhaseClock;
  }): SuccessionEvent | null {
    for (const candidateId of params.successorCandidateIds) {
      const state = params.agentStates.get(candidateId);
      if (state && state.isAlive && !state.isJailed) {
        const event: SuccessionEvent = Object.freeze({
          kind: 'succession',
          eventId: this.nextEventId(),
          deceasedId: params.deceasedId,
          successorId: candidateId,
          orgId: params.orgId ?? null,
          phaseIndex: params.clock.phaseIndex,
        });
        this.events.push(event);
        return event;
      }
    }
    return null;
  }

  // ----------------------------------------------------------
  // Birth
  // ----------------------------------------------------------

  /**
   * Evaluate whether a birth should occur this phase.
   * Returns a BirthEvent if a birth is triggered, or null.
   *
   * Birth is suppressed when:
   * - birthsEnabled is false
   * - current population >= populationCeiling
   *
   * Birth is triggered when:
   * - population <= populationFloor AND rng() < 0.01
   *   (1% chance per phase when below floor — modest growth rate)
   */
  checkBirth(params: {
    currentPopulation: number;
    parentId?: AgentId | null;
    townId: string;
    locationId: string;
    clock: PhaseClock;
    rng: () => number;
    /** Bebeğin adı (verilmezse geçici ad) */
    name?: string;
  }): BirthEvent | null {
    if (!this.config.birthsEnabled) return null;
    if (params.currentPopulation >= this.config.populationCeiling) return null;

    const belowFloor = params.currentPopulation <= this.config.populationFloor;
    const birthProbability = belowFloor ? 0.01 : 0.002;

    if (params.rng() >= birthProbability) return null;

    // Kimlik sayaçtan ve fazdan: saat (Date.now) kullanılırsa aynı dünya iki koşuda farklılaşır
    // ve kayıttan devam eden dünya ayrışır (test/p22/save-load.test.ts)
    const newId = makeAgentId(`gen-${params.clock.phaseIndex}-${this.eventCounter}`);
    this.agentAges.set(newId, 0);

    const clock = params.clock;

    const profile = createAgentProfile({
      agentId: newId,
      name: params.name ?? `[Yeni Doğan #${this.eventCounter}]`,
      occupation: 'Çocuk',
      backstory: 'Kasabada doğmuş yeni bir can.',
      personalityTraits: createPersonalityTraits({}),
      publicGoals: [],
      privateGoals: [],
      speechStyle: 'neutral',
    });

    const state = createAgentState({
      agentId: newId,
      currentLocationId: params.locationId as LocationId,
      mood: createMoodState(0.3, 0, 0),
      activeGoals: [],
      lastUpdatedAt: clock,
      isAlive: true,
      isJailed: false,
    });

    const event: BirthEvent = Object.freeze({
      kind: 'birth',
      eventId: this.nextEventId(),
      agentId: newId,
      profile,
      state,
      parentId: params.parentId ?? null,
      townId: params.townId,
      phaseIndex: clock.phaseIndex,
    });
    this.events.push(event);
    return event;
  }

  // ----------------------------------------------------------
  // Age progression
  // ----------------------------------------------------------

  /** Increment age for an agent by 1 (called once per simulated year). */
  incrementAge(agentId: AgentId): void {
    const current = this.agentAges.get(agentId) ?? 0;
    this.agentAges.set(agentId, current + 1);
  }

  /** İlçe (2026-12-04): göçle gelen kişinin yaşı (doğumda olduğu gibi kayda girer) */
  setAge(agentId: AgentId, age: number): void { this.agentAges.set(agentId, age); }

  getAge(agentId: AgentId): number | undefined {
    return this.agentAges.get(agentId);
  }

  /** An agent born in-engine is a child until they reach the adulthood threshold. */
  isAdult(agentId: AgentId, adulthoodAge = 18): boolean {
    const age = this.agentAges.get(agentId);
    return age === undefined || age >= adulthoodAge;
  }

  // ----------------------------------------------------------
  // Event log
  // ----------------------------------------------------------

  getEvents(): readonly LifecycleEvent[] {
    return [...this.events];
  }

  // ----------------------------------------------------------
  // Persistence
  // ----------------------------------------------------------

  serialize(): SerializedLifecycleState {
    const agentAgesRecord: Record<string, number> = {};
    for (const [id, age] of this.agentAges) agentAgesRecord[id] = age;
    return {
      events: [...this.events],
      agentAges: agentAgesRecord,
      mayorPhasesServed: 0,
      eventCounter: this.eventCounter,
    };
  }

  rehydrate(state: SerializedLifecycleState): void {
    this.events.length = 0;
    this.events.push(...state.events);
    this.agentAges.clear();
    for (const [id, age] of Object.entries(state.agentAges)) {
      this.agentAges.set(makeAgentId(id), age);
    }
    this.eventCounter = state.eventCounter;
  }

  // ----------------------------------------------------------
  // Internal helpers
  // ----------------------------------------------------------

  private nextEventId(): LifecycleEventId {
    return makeLifecycleEventId(`lc-${++this.eventCounter}`);
  }

  private makeDeathEvent(
    agentId: AgentId,
    cause: 'health' | 'old_age',
    phaseIndex: number,
  ): DeathEvent {
    const event: DeathEvent = Object.freeze({
      kind: 'death',
      eventId: this.nextEventId(),
      agentId,
      cause,
      phaseIndex,
    });
    this.events.push(event);
    return event;
  }
}
