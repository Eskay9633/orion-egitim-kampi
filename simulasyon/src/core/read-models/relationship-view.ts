import { AgentId } from '../domain/types.js';
import { Relationship, RelationshipType } from '../domain/relationship.js';

export interface RelationshipPublicView {
  readonly fromAgentId: AgentId;
  readonly toAgentId: AgentId;
  readonly relationshipType: RelationshipType;
  // trust and affinity values deliberately excluded
  // only isPublic=true relationships are projected
}

export function projectRelationshipPublicView(
  rel: Relationship,
): RelationshipPublicView {
  return Object.freeze({
    fromAgentId: rel.fromAgentId,
    toAgentId: rel.toAgentId,
    relationshipType: rel.relationshipType,
  });
}

export function projectPublicRelationships(
  relationships: readonly Relationship[],
): readonly RelationshipPublicView[] {
  return Object.freeze(
    relationships
      .filter((r) => r.isPublic)
      .map(projectRelationshipPublicView),
  );
}
