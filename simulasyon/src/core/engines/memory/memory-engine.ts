import { AgentId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { Memory, MemoryType, createMemory, Rumor, createRumor } from '../../domain/memory.js';
import { SceneOutcome } from '../../domain/scene.js';

// ============================================================
// Serialization shape
// ============================================================

export interface SerializedMemoryState {
  readonly agentMemories: Record<string, readonly Memory[]>;
  readonly rumors: readonly Rumor[];
}

// ============================================================
// RecallOptions
// ============================================================

export interface RecallOptions {
  /** Only return memories with importance >= this value */
  readonly minImportance?: number;
  /** Restrict to a specific MemoryType */
  readonly memoryType?: MemoryType;
  /** Max number of results (sorted by importance desc) */
  readonly limit?: number;
  /** Include decayed memories (default: false) */
  readonly includeDecayed?: boolean;
}

// ============================================================
// Helpers
// ============================================================

const VALID_MEMORY_TYPES = new Set<string>([
  'Observation', 'Conversation', 'Rumor', 'SelfReflection', 'EmotionalEvent', 'PoliticalEvent',
]);

function toMemoryType(s: string | undefined): MemoryType {
  if (s && VALID_MEMORY_TYPES.has(s)) return s as MemoryType;
  return 'Observation';
}

// ============================================================
// Cap
// ============================================================

/** Maximum memories retained per agent. Lowest-importance memories are evicted first. */
export const MAX_MEMORIES_PER_AGENT = 200;

// ============================================================
// MemoryEngine
// ============================================================

/**
 * MemoryEngine — sole writer of Memory and Rumor records.
 *
 * Invariants:
 * - Writes memories only as a REACTION to an immutable SceneOutcome.
 * - SceneOutcome is never modified by this engine.
 * - Memories are strictly agent-scoped: recall(agentId) returns only
 *   memories belonging to that agent. No cross-agent leakage is possible.
 * - Rumor records are created when a MemoryEvent marks isRumor=true, or
 *   when a Whisper+deceptive action is detected in orderedActions.
 */
export class MemoryEngine {
  private readonly agentMemories = new Map<AgentId, Memory[]>();
  private readonly allRumors: Rumor[] = [];

  /**
   * React to a resolved, immutable SceneOutcome.
   * Creates memories from proposedDeltas.memoryEvents and detects
   * rumor-spreading from orderedActions. SceneOutcome is never touched.
   */
  commit(outcome: SceneOutcome, clock: PhaseClock): void {
    // 1. Process structured memory events from proposedDeltas
    for (const event of outcome.proposedDeltas.memoryEvents) {
      const memory = createMemory({
        agentId: event.agentId,
        memoryType: toMemoryType(event.memoryType),
        description: event.description,
        importance: event.importance,
        emotionalValence: event.emotionalValence ?? 0,
        relatedSceneId: outcome.sceneId,
        createdAt: clock,
        isDecayed: false,
      });
      this.addToStore(event.agentId, memory);

      // If flagged as a rumor, also create a Rumor record
      if (event.isRumor) {
        const rumor = createRumor({
          originatorId: event.rumorOriginatorId ?? event.agentId,
          content: event.description,
          spreadCount: 1,
          isVerified: false,
          isMalicious: false,
          createdAt: clock,
        });
        this.allRumors.push(rumor);
      }
    }

    // 2. Detect rumor-spreading from Whisper + deceptive orderedActions
    for (const action of outcome.orderedActions) {
      if (action.actionType === 'Whisper' && action.intent === 'deceptive') {
        const rumor = createRumor({
          originatorId: action.agentId,
          content: action.content,
          spreadCount: action.targets.length,
          isVerified: false,
          isMalicious: true,
          createdAt: clock,
        });
        this.allRumors.push(rumor);

        // Each target receives a subjective rumor memory
        for (const targetId of action.targets) {
          const rumorMemory = createMemory({
            agentId: targetId,
            memoryType: 'Rumor',
            description: `Heard from ${action.agentId}: "${action.content}"`,
            importance: 0.6,
            emotionalValence: -0.2,
            relatedAgentIds: [action.agentId],
            relatedSceneId: outcome.sceneId,
            createdAt: clock,
            isDecayed: false,
          });
          this.addToStore(targetId, rumorMemory);
        }
      }
    }
  }

  /**
   * Returns memories belonging exclusively to agentId.
   * No other agent's memories are ever included.
   */
  recall(agentId: AgentId, options: RecallOptions = {}): readonly Memory[] {
    let memories: Memory[] = [...(this.agentMemories.get(agentId) ?? [])];

    if (!options.includeDecayed) {
      memories = memories.filter((m) => !m.isDecayed);
    }
    if (options.memoryType !== undefined) {
      const mt = options.memoryType;
      memories = memories.filter((m) => m.memoryType === mt);
    }
    if (options.minImportance !== undefined) {
      const threshold = options.minImportance;
      memories = memories.filter((m) => m.importance >= threshold);
    }

    // Sort by importance desc, then phaseIndex desc (most recent first on tie)
    memories.sort(
      (a, b) =>
        b.importance - a.importance ||
        b.createdAt.phaseIndex - a.createdAt.phaseIndex
    );

    if (options.limit !== undefined) {
      memories = memories.slice(0, options.limit);
    }

    return Object.freeze(memories);
  }

  getRumors(): readonly Rumor[] {
    return Object.freeze([...this.allRumors]);
  }

  getMemoryCount(agentId: AgentId): number {
    return this.agentMemories.get(agentId)?.length ?? 0;
  }

  getKnownAgentIds(): readonly AgentId[] {
    return Object.freeze([...this.agentMemories.keys()]);
  }

  serialize(): SerializedMemoryState {
    const agentMemories: Record<string, readonly Memory[]> = {};
    for (const [id, mems] of this.agentMemories) {
      agentMemories[id] = [...mems];
    }
    return { agentMemories, rumors: [...this.allRumors] };
  }

  rehydrate(state: SerializedMemoryState): void {
    this.agentMemories.clear();
    this.allRumors.length = 0;
    for (const [id, mems] of Object.entries(state.agentMemories)) {
      this.agentMemories.set(id as AgentId, [...mems]);
    }
    this.allRumors.push(...state.rumors);
  }

  private addToStore(agentId: AgentId, memory: Memory): void {
    if (!this.agentMemories.has(agentId)) {
      this.agentMemories.set(agentId, []);
    }
    const store = this.agentMemories.get(agentId)!;
    store.push(memory);
    if (store.length > MAX_MEMORIES_PER_AGENT) {
      // Evict lowest-importance memories first; break ties by keeping newer ones
      store.sort((a, b) => b.importance - a.importance || b.createdAt.phaseIndex - a.createdAt.phaseIndex);
      store.length = MAX_MEMORIES_PER_AGENT;
    }
  }
}
