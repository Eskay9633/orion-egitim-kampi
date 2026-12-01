import { AgentId, OrgId } from '../../domain/types.js';
import { AgentProfile, AgentState } from '../../domain/agent.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SceneFrame, AgentDecision } from '../../domain/scene.js';
import { Memory } from '../../domain/memory.js';
import { Relationship } from '../../domain/relationship.js';
import { OperativeRole } from '../../domain/organization.js';

export interface KnownTownMetrics {
  readonly publicStability: number;
  readonly publicSentiment: number;
  readonly mayorId: AgentId | undefined;
}

export interface AgentContext {
  readonly agentId: AgentId;
  readonly profile: AgentProfile;
  readonly state: AgentState;
  readonly clock: PhaseClock;
  readonly frame: SceneFrame;
  readonly relevantMemories: readonly Memory[];
  readonly participantRelationships: readonly Relationship[];
  readonly knownTownMetrics: KnownTownMetrics;
  readonly priorTurns: readonly AgentDecision[];
  /** Secret org role injected by ContextAssembler when agent is an operative */
  readonly secretRole: OperativeRole | null;
  /** The org this agent is an operative for (null if not an operative) */
  readonly secretOrgId: OrgId | null;
  /** Sahnedeki katılımcıların adları (yalnız sahnede bulunanlar; içerik metni için) */
  readonly participantNames?: ReadonlyMap<AgentId, string>;
}
