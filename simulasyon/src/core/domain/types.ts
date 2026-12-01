// ============================================================
// Branded ID types
// ============================================================

export type AgentId = string & { readonly _brand: 'AgentId' };
export type SceneId = string & { readonly _brand: 'SceneId' };
export type LocationId = string & { readonly _brand: 'LocationId' };
export type DecisionId = string & { readonly _brand: 'DecisionId' };
export type MemoryId = string & { readonly _brand: 'MemoryId' };
export type RumorId = string & { readonly _brand: 'RumorId' };
export type RelationshipId = string & { readonly _brand: 'RelationshipId' };
export type ElectionId = string & { readonly _brand: 'ElectionId' };
export type SnapshotId = string & { readonly _brand: 'SnapshotId' };
export type TownStateId = string & { readonly _brand: 'TownStateId' };

// P17 — world-level IDs
export type TownId = string & { readonly _brand: 'TownId' };
export type DistrictId = string & { readonly _brand: 'DistrictId' };
export type GuildId = string & { readonly _brand: 'GuildId' };
export type OrgId = string & { readonly _brand: 'OrgId' };
export type LifecycleEventId = string & { readonly _brand: 'LifecycleEventId' };

// ============================================================
// ID Factories
// ============================================================

export const makeAgentId = (s: string): AgentId => s as AgentId;
export const makeSceneId = (s: string): SceneId => s as SceneId;
export const makeLocationId = (s: string): LocationId => s as LocationId;
export const makeDecisionId = (s: string): DecisionId => s as DecisionId;
export const makeMemoryId = (s: string): MemoryId => s as MemoryId;
export const makeRumorId = (s: string): RumorId => s as RumorId;
export const makeRelationshipId = (s: string): RelationshipId => s as RelationshipId;
export const makeElectionId = (s: string): ElectionId => s as ElectionId;
export const makeSnapshotId = (s: string): SnapshotId => s as SnapshotId;
export const makeTownStateId = (s: string): TownStateId => s as TownStateId;

// P17 factories
export const makeTownId = (s: string): TownId => s as TownId;
export const makeDistrictId = (s: string): DistrictId => s as DistrictId;
export const makeGuildId = (s: string): GuildId => s as GuildId;
export const makeOrgId = (s: string): OrgId => s as OrgId;
export const makeLifecycleEventId = (s: string): LifecycleEventId => s as LifecycleEventId;

// ============================================================
// Enums
// ============================================================

export type Phase = 'Morning' | 'Afternoon' | 'Evening' | 'Night';

export const PHASES: readonly Phase[] = ['Morning', 'Afternoon', 'Evening', 'Night'] as const;

export type SceneType =
  | 'Conversation'
  | 'Conflict'
  | 'Negotiation'
  | 'CouncilMeeting'
  | 'ElectionDebate'
  | 'SocialGathering'
  | 'Investigation'
  | 'Announcement'
  | 'PrivateMeeting'
  | 'PublicEvent';

export type ActionType =
  | 'Speak'
  | 'Whisper'
  | 'Accuse'
  | 'Defend'
  | 'Propose'
  | 'Agree'
  | 'Disagree'
  | 'Threaten'
  | 'Bribe'
  | 'Reveal'
  | 'Deceive'
  | 'Observe'
  | 'Leave'
  | 'Join';

export type IntentType = 'truthful' | 'deceptive' | 'neutral';

export type ProposedByType = 'orchestrator' | 'observer-signal';

// ============================================================
// Score types
// ============================================================

/** A trust score in range [-1, 1] */
export type TrustScore = number & { readonly _brand: 'TrustScore' };
/** An affinity score in range [-1, 1] */
export type AffinityScore = number & { readonly _brand: 'AffinityScore' };
/** A mood value in range [-1, 1] */
export type MoodValue = number & { readonly _brand: 'MoodValue' };

export const makeTrustScore = (n: number): TrustScore => {
  if (n < -1 || n > 1) throw new Error(`TrustScore must be in [-1, 1], got ${n}`);
  return n as TrustScore;
};

export const makeAffinityScore = (n: number): AffinityScore => {
  if (n < -1 || n > 1) throw new Error(`AffinityScore must be in [-1, 1], got ${n}`);
  return n as AffinityScore;
};

export const makeMoodValue = (n: number): MoodValue => {
  if (n < -1 || n > 1) throw new Error(`MoodValue must be in [-1, 1], got ${n}`);
  return n as MoodValue;
};
