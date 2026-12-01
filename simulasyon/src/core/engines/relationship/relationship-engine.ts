import { AgentId, makeTrustScore, makeAffinityScore } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { Relationship, RelationshipType, createRelationship } from '../../domain/relationship.js';
import { SceneOutcome } from '../../domain/scene.js';

// ============================================================
// Serialization shape
// ============================================================

export interface SerializedRelationshipState {
  readonly relationships: readonly Relationship[];
}

// ============================================================
// Helpers
// ============================================================

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function deriveType(trust: number, affinity: number): RelationshipType {
  const avg = (trust + affinity) / 2;
  if (avg >= 0.55) return 'Friend';
  if (avg <= -0.55) return 'Enemy';
  if (trust >= 0.4 && affinity >= 0.3) return 'Ally';
  if (trust >= 0.35 && affinity < -0.1) return 'Rival';
  return 'Neutral';
}

// ============================================================
// RelationshipEngine
// ============================================================

/**
 * RelationshipEngine — sole writer of Relationship records.
 *
 * Invariants:
 * - Relationships are DIRECTED: A→B and B→A are separate independent records.
 *   Updating A→B never touches B→A.
 * - Values are mutable only via apply(SceneOutcome) — reactions to recorded facts.
 * - trust and affinity are clamped to [-1, 1].
 * - Named types (Friend, Enemy, etc.) are DERIVED from trust+affinity, never set.
 */
export class RelationshipEngine {
  // Key pattern: `${fromAgentId}->${toAgentId}`
  private readonly edges = new Map<string, Relationship>();

  /** React to a resolved SceneOutcome by applying proposedDeltas.relationshipShifts. */
  apply(outcome: SceneOutcome, clock: PhaseClock): void {
    for (const shift of outcome.proposedDeltas.relationshipShifts) {
      const key = this.edgeKey(shift.fromAgentId, shift.toAgentId);
      const existing = this.edges.get(key);

      const newTrust = clamp((existing?.trust ?? 0) + shift.trustDelta, -1, 1);
      const newAffinity = clamp((existing?.affinity ?? 0) + shift.affinityDelta, -1, 1);

      const updated = createRelationship({
        relationshipId: existing?.relationshipId,
        fromAgentId: shift.fromAgentId,
        toAgentId: shift.toAgentId,
        relationshipType: deriveType(newTrust, newAffinity),
        trust: newTrust,
        affinity: newAffinity,
        isPublic: existing?.isPublic ?? true,
        createdAt: existing?.createdAt ?? clock,
        lastUpdatedAt: clock,
      });

      this.edges.set(key, updated);
    }
  }

  /**
   * Returns all directed edges FROM the given agent.
   * Does NOT include edges directed at this agent.
   */
  view(fromAgentId: AgentId): readonly Relationship[] {
    const result: Relationship[] = [];
    for (const rel of this.edges.values()) {
      if (rel.fromAgentId === fromAgentId) result.push(rel);
    }
    return Object.freeze(result);
  }

  /** Returns the directed A→B edge, or undefined if it doesn't exist. */
  getRelationship(fromAgentId: AgentId, toAgentId: AgentId): Relationship | undefined {
    return this.edges.get(this.edgeKey(fromAgentId, toAgentId));
  }

  /** Returns all relationships as a flat list (for SocietyEngine/ElectionEngine reads). */
  getAllRelationships(): readonly Relationship[] {
    return Object.freeze([...this.edges.values()]);
  }

  /**
   * Seed an initial relationship (initialization only).
   * Does not violate the invariant because seed data is not a scene outcome;
   * it represents the town's starting state before any simulation.
   */
  seed(relationship: Relationship): void {
    const key = this.edgeKey(relationship.fromAgentId, relationship.toAgentId);
    this.edges.set(key, relationship);
  }

  serialize(): SerializedRelationshipState {
    return { relationships: Object.freeze([...this.edges.values()]) };
  }

  rehydrate(state: SerializedRelationshipState): void {
    this.edges.clear();
    for (const rel of state.relationships) {
      this.edges.set(this.edgeKey(rel.fromAgentId, rel.toAgentId), rel);
    }
  }

  private edgeKey(from: AgentId, to: AgentId): string {
    return `${from}->${to}`;
  }
}

// Re-export score factories for convenience in tests
export { makeTrustScore, makeAffinityScore };
