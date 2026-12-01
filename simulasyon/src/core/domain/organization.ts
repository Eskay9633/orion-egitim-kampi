import { AgentId, OrgId, TownId } from './types.js';

// ============================================================
// Operative roles for secret organizations
// ============================================================

export type OperativeRole =
  | 'media_mole'
  | 'information_broker'
  | 'saboteur'
  | 'bureaucratic_mole'
  | 'financial_contact'
  | 'knowledge_broker'
  | 'law_enforcement_mole'
  | 'industrial_spy'
  | 'science_spy'
  | 'logistics_contact'
  | 'audit_specialist'
  | 'record_keeper'
  | 'investigative_journalist'
  | 'legal_advisor'
  | 'financial_investigator'
  | 'public_communicator'
  | 'crisis_mediator'
  | 'tech_auditor'
  | 'institutional_mapper'
  | 'logistics_monitor';

/** Preferred action types for each operative role (for DeterministicFallbackEngine bias). */
export const ROLE_ACTION_BIAS: Record<OperativeRole, readonly string[]> = {
  media_mole:              ['Whisper', 'Deceive', 'Observe'],
  information_broker:      ['Whisper', 'Reveal', 'Observe'],
  saboteur:                ['Threaten', 'Deceive', 'Accuse'],
  bureaucratic_mole:       ['Observe', 'Whisper', 'Agree'],
  financial_contact:       ['Bribe', 'Whisper', 'Propose'],
  knowledge_broker:        ['Observe', 'Whisper', 'Reveal'],
  law_enforcement_mole:    ['Observe', 'Defend', 'Whisper'],
  industrial_spy:          ['Observe', 'Whisper', 'Deceive'],
  science_spy:             ['Observe', 'Whisper', 'Reveal'],
  logistics_contact:       ['Propose', 'Agree', 'Whisper'],
  audit_specialist:        ['Observe', 'Accuse', 'Reveal'],
  record_keeper:           ['Observe', 'Reveal', 'Speak'],
  investigative_journalist:['Accuse', 'Reveal', 'Speak'],
  legal_advisor:           ['Defend', 'Propose', 'Speak'],
  financial_investigator:  ['Accuse', 'Reveal', 'Observe'],
  public_communicator:     ['Speak', 'Reveal', 'Propose'],
  crisis_mediator:         ['Propose', 'Agree', 'Defend'],
  tech_auditor:            ['Observe', 'Reveal', 'Propose'],
  institutional_mapper:    ['Observe', 'Speak', 'Reveal'],
  logistics_monitor:       ['Observe', 'Reveal', 'Speak'],
};

// ============================================================
// Organization visibility
// ============================================================

export type OrgVisibility = 'hidden' | 'suspected' | 'exposed';

// ============================================================
// OrgState (public organizations)
// ============================================================

export interface OrgState {
  readonly orgId: OrgId;
  readonly name: string;
  /** 'aser' | 'safak' | 'both' */
  readonly townScope: TownId | 'both';
  readonly isSecret: false;
  readonly leaderId: AgentId | null;
  readonly memberIds: readonly AgentId[];
  readonly influence: number;
  readonly agenda: string;
  readonly conflictTargets: readonly OrgId[];
  readonly cooperationTargets: readonly OrgId[];
}

// ============================================================
// SecretOrgState (Veil, Beacon)
// ============================================================

export interface SecretOrgState {
  readonly orgId: OrgId;
  readonly name: string;
  readonly townScope: TownId | 'both';
  readonly isSecret: true;
  readonly leaderId: AgentId | null;
  readonly memberIds: readonly AgentId[];
  readonly influence: number;
  readonly agenda: string;
  readonly conflictTargets: readonly OrgId[];
  readonly cooperationTargets: readonly OrgId[];
  readonly visibilityToPlayer: OrgVisibility;
  readonly operativeRoles: ReadonlyMap<AgentId, OperativeRole>;
}

export type AnyOrgState = OrgState | SecretOrgState;

// ============================================================
// Factories
// ============================================================

export function createOrgState(params: {
  orgId: OrgId;
  name: string;
  townScope: TownId | 'both';
  leaderId?: AgentId | null;
  memberIds?: readonly AgentId[];
  influence?: number;
  agenda?: string;
  conflictTargets?: readonly OrgId[];
  cooperationTargets?: readonly OrgId[];
}): OrgState {
  return Object.freeze({
    orgId: params.orgId,
    name: params.name,
    townScope: params.townScope,
    isSecret: false as const,
    leaderId: params.leaderId ?? null,
    memberIds: Object.freeze([...(params.memberIds ?? [])]),
    influence: Math.max(0, Math.min(100, params.influence ?? 50)),
    agenda: params.agenda ?? '',
    conflictTargets: Object.freeze([...(params.conflictTargets ?? [])]),
    cooperationTargets: Object.freeze([...(params.cooperationTargets ?? [])]),
  });
}

export function createSecretOrgState(params: {
  orgId: OrgId;
  name: string;
  townScope: TownId | 'both';
  leaderId?: AgentId | null;
  memberIds?: readonly AgentId[];
  influence?: number;
  agenda?: string;
  conflictTargets?: readonly OrgId[];
  cooperationTargets?: readonly OrgId[];
  visibilityToPlayer?: OrgVisibility;
  operativeRoles?: ReadonlyMap<AgentId, OperativeRole>;
}): SecretOrgState {
  return Object.freeze({
    orgId: params.orgId,
    name: params.name,
    townScope: params.townScope,
    isSecret: true as const,
    leaderId: params.leaderId ?? null,
    memberIds: Object.freeze([...(params.memberIds ?? [])]),
    influence: Math.max(0, Math.min(100, params.influence ?? 50)),
    agenda: params.agenda ?? '',
    conflictTargets: Object.freeze([...(params.conflictTargets ?? [])]),
    cooperationTargets: Object.freeze([...(params.cooperationTargets ?? [])]),
    visibilityToPlayer: params.visibilityToPlayer ?? 'hidden',
    operativeRoles: params.operativeRoles ?? new Map(),
  });
}
