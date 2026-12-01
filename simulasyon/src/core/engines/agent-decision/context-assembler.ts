import { AgentId, OrgId } from '../../domain/types.js';
import { AgentProfile, AgentState } from '../../domain/agent.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SceneFrame, AgentDecision } from '../../domain/scene.js';
import { MemoryEngine } from '../memory/memory-engine.js';
import { RelationshipEngine } from '../relationship/relationship-engine.js';
import { SocietyEngine } from '../society/society-engine.js';
import { AgentContext, KnownTownMetrics } from './agent-context.js';
import { selectMemories } from './memory-selector.js';
import { OperativeRole } from '../../domain/organization.js';

export interface SecretOrgEntry {
  readonly role: OperativeRole;
  readonly orgId: OrgId;
}

export class ContextAssembler {
  constructor(
    private readonly memoryEngine: MemoryEngine,
    private readonly relationshipEngine: RelationshipEngine,
    private readonly societyEngine: SocietyEngine,
  ) {}

  assemble(
    agentId: AgentId,
    profile: AgentProfile,
    state: AgentState,
    frame: SceneFrame,
    clock: PhaseClock,
    priorTurns: readonly AgentDecision[] = [],
    secretOrgLookup?: (id: AgentId) => SecretOrgEntry | null,
  ): AgentContext {
    // Own memories only — never another agent's
    const allMemories = this.memoryEngine.recall(agentId);
    const relevantMemories = selectMemories(allMemories, frame, clock);

    // Own outgoing edges toward present participants only
    const allFromAgent = this.relationshipEngine.view(agentId);
    const participantSet = new Set(frame.participantIds);
    const participantRelationships = allFromAgent.filter((r) => participantSet.has(r.toAgentId));

    // Public town metrics — not raw internal engine state
    const metrics = this.societyEngine.getMetrics();
    const knownTownMetrics: KnownTownMetrics = {
      publicStability: metrics.stability,
      publicSentiment: Math.max(0, 1 - metrics.unrest),
      mayorId: this.societyEngine.getMayorId(),
    };

    // Secret org context — injected only when a lookup is provided
    const secretEntry = secretOrgLookup ? secretOrgLookup(agentId) : null;

    return Object.freeze({
      agentId,
      profile,
      state,
      clock,
      frame,
      relevantMemories,
      participantRelationships: Object.freeze([...participantRelationships]),
      knownTownMetrics,
      priorTurns: Object.freeze([...priorTurns]),
      secretRole: secretEntry?.role ?? null,
      secretOrgId: secretEntry?.orgId ?? null,
    });
  }
}
