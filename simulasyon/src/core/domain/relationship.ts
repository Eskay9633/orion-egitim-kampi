import { AgentId, RelationshipId, TrustScore, AffinityScore, makeRelationshipId, makeTrustScore, makeAffinityScore } from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// Relationship
// ============================================================

export type RelationshipType =
  | 'Friend'
  | 'Enemy'
  | 'Rival'
  | 'Ally'
  | 'Neutral'
  | 'Romantic'
  | 'Mentor'
  | 'Mentee'
  | 'Family';

export interface Relationship {
  readonly relationshipId: RelationshipId;
  readonly fromAgentId: AgentId;
  readonly toAgentId: AgentId;
  readonly relationshipType: RelationshipType;
  /** Trust level in range [-1, 1] */
  readonly trust: TrustScore;
  /** Affinity / likability in range [-1, 1] */
  readonly affinity: AffinityScore;
  readonly isPublic: boolean;
  readonly createdAt: PhaseClock;
  readonly lastUpdatedAt: PhaseClock;
}

export function createRelationship(params: {
  relationshipId?: RelationshipId;
  fromAgentId: AgentId;
  toAgentId: AgentId;
  relationshipType?: RelationshipType;
  trust?: number;
  affinity?: number;
  isPublic?: boolean;
  createdAt: PhaseClock;
  lastUpdatedAt?: PhaseClock;
}): Relationship {
  if (!params.fromAgentId) throw new Error('Relationship fromAgentId is required');
  if (!params.toAgentId) throw new Error('Relationship toAgentId is required');
  if (params.fromAgentId === params.toAgentId) {
    throw new Error('Relationship fromAgentId and toAgentId must be different agents');
  }

  return Object.freeze({
    relationshipId: params.relationshipId ?? makeRelationshipId(`rel-${params.fromAgentId}-${params.toAgentId}`),
    fromAgentId: params.fromAgentId,
    toAgentId: params.toAgentId,
    relationshipType: params.relationshipType ?? 'Neutral',
    trust: makeTrustScore(params.trust ?? 0),
    affinity: makeAffinityScore(params.affinity ?? 0),
    isPublic: params.isPublic ?? true,
    createdAt: params.createdAt,
    lastUpdatedAt: params.lastUpdatedAt ?? params.createdAt,
  });
}
