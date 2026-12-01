import { SceneType, Phase } from '../../domain/types.js';
import { ThreadKind } from './open-thread.js';

export type SceneTheme =
  | 'social'
  | 'economic'
  | 'civic'
  | 'covert'
  | 'crisis'
  | 'intimate'
  | 'cultural';

export type Rarity = 'Common' | 'Frequent' | 'Occasional' | 'Rare' | 'Exceptional';

export interface CatalogEntry {
  readonly sceneType: SceneType;
  readonly theme: SceneTheme;
  readonly baseWeight: number;
  readonly rarity: Rarity;
  /** Phases in which this scene may be offered. Empty = any phase. */
  readonly suitablePhases: readonly Phase[];
  readonly minParticipants: number;
  readonly maxParticipants: number;
  /** Thread kinds that boost this scene's offer-probability. */
  readonly threadKinds: readonly ThreadKind[];
}

export const RARITY_BASE_WEIGHT: Readonly<Record<Rarity, number>> = {
  Common:      10,
  Frequent:     7,
  Occasional:   4,
  Rare:         2,
  Exceptional:  1,
};

// Cooldown window (phases) after a scene type fires before its weight fully recovers
export const RARITY_COOLDOWN_PHASES: Readonly<Record<Rarity, number>> = {
  Common:       2,
  Frequent:     3,
  Occasional:   6,
  Rare:        10,
  Exceptional: 16,
};

// ============================================================
// Scene Catalog
// ============================================================
// Maps each SceneType to its orchestrator metadata.
// Phase suitability follows ORCHESTRATOR_POLICY §9.1:
//   Morning/Afternoon = routines + civic/economic peak
//   Evening           = social/relational
//   Night             = covert/intimate
// ============================================================

export const SCENE_CATALOG: readonly CatalogEntry[] = [
  {
    sceneType: 'Conversation',
    theme: 'social',
    baseWeight: RARITY_BASE_WEIGHT.Common,
    rarity: 'Common',
    suitablePhases: [],          // any phase — the connective tissue
    minParticipants: 2,
    maxParticipants: 5,
    threadKinds: ['rumor', 'romance', 'feud'],
  },
  {
    sceneType: 'SocialGathering',
    theme: 'cultural',
    baseWeight: RARITY_BASE_WEIGHT.Frequent,
    rarity: 'Frequent',
    suitablePhases: ['Morning', 'Afternoon', 'Evening'],
    minParticipants: 3,
    maxParticipants: 8,
    threadKinds: ['romance'],
  },
  {
    sceneType: 'Conflict',
    theme: 'economic',
    baseWeight: RARITY_BASE_WEIGHT.Frequent,
    rarity: 'Frequent',
    suitablePhases: ['Morning', 'Afternoon'],
    minParticipants: 2,
    maxParticipants: 4,
    threadKinds: ['feud', 'debt', 'scandal'],
  },
  {
    sceneType: 'Negotiation',
    theme: 'covert',
    baseWeight: RARITY_BASE_WEIGHT.Occasional,
    rarity: 'Occasional',
    suitablePhases: ['Afternoon', 'Evening'],
    minParticipants: 2,
    maxParticipants: 3,
    threadKinds: ['debt', 'promise'],
  },
  {
    sceneType: 'CouncilMeeting',
    theme: 'civic',
    baseWeight: RARITY_BASE_WEIGHT.Occasional,
    rarity: 'Occasional',
    suitablePhases: ['Morning', 'Afternoon'],
    minParticipants: 3,
    maxParticipants: 8,
    threadKinds: ['leadership', 'scandal'],
  },
  {
    sceneType: 'ElectionDebate',
    theme: 'civic',
    baseWeight: RARITY_BASE_WEIGHT.Rare,
    rarity: 'Rare',
    suitablePhases: ['Afternoon'],
    minParticipants: 2,
    maxParticipants: 8,
    threadKinds: ['leadership'],
  },
  {
    sceneType: 'Investigation',
    theme: 'civic',
    baseWeight: RARITY_BASE_WEIGHT.Occasional,
    rarity: 'Occasional',
    suitablePhases: ['Morning', 'Afternoon'],
    minParticipants: 2,
    maxParticipants: 4,
    threadKinds: ['investigation', 'scandal', 'rumor'],
  },
  {
    sceneType: 'Announcement',
    theme: 'cultural',
    baseWeight: RARITY_BASE_WEIGHT.Frequent,
    rarity: 'Frequent',
    suitablePhases: ['Morning', 'Afternoon'],
    minParticipants: 1,
    maxParticipants: 5,
    threadKinds: ['scandal', 'leadership'],
  },
  {
    sceneType: 'PrivateMeeting',
    theme: 'intimate',
    baseWeight: RARITY_BASE_WEIGHT.Frequent,
    rarity: 'Frequent',
    suitablePhases: ['Evening', 'Night'],
    minParticipants: 2,
    maxParticipants: 3,
    threadKinds: ['romance', 'feud', 'promise'],
  },
  {
    sceneType: 'PublicEvent',
    theme: 'crisis',
    baseWeight: RARITY_BASE_WEIGHT.Occasional,
    rarity: 'Occasional',
    suitablePhases: ['Afternoon', 'Evening'],
    minParticipants: 3,
    maxParticipants: 8,
    threadKinds: ['scandal', 'feud', 'investigation'],
  },
];
