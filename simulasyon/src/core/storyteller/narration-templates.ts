import { SceneType } from '../domain/types.js';
import { NarrationTone } from './story-summary.js';
import { PublicDecisionView } from './visibility-filter.js';

// Deterministic atmosphere strings — same SceneType always yields same string
export const ATMOSPHERE_BY_SCENE_TYPE: Readonly<Record<SceneType, string>> = {
  Conversation:   'The air carries the murmur of everyday exchanges.',
  Conflict:       'Tension hangs thick between the parties.',
  Negotiation:    'A careful silence marks the space between words.',
  CouncilMeeting: 'The formal setting lends weight to every statement.',
  ElectionDebate: 'The town watches, its future held in the balance.',
  SocialGathering:'Warmth and noise fill the shared space.',
  Investigation:  'Every detail feels charged with possible meaning.',
  Announcement:   'Attention gathers around whoever holds the floor.',
  PrivateMeeting: 'The quiet is thick with what goes unsaid.',
  PublicEvent:    'The crowd breathes as one organism, restless and watching.',
};

const DRAMATIC_TYPES = new Set<SceneType>(['Conflict', 'PublicEvent', 'ElectionDebate']);
const SOMBER_TYPES   = new Set<SceneType>(['PrivateMeeting', 'Negotiation']);

export function selectTone(sceneType: SceneType): NarrationTone {
  if (DRAMATIC_TYPES.has(sceneType)) return 'dramatic';
  if (SOMBER_TYPES.has(sceneType))   return 'somber';
  return 'neutral';
}

export function selectAtmosphere(sceneType: SceneType): string {
  return ATMOSPHERE_BY_SCENE_TYPE[sceneType];
}

const SCENE_TYPE_LABELS: Readonly<Record<SceneType, string>> = {
  Conversation:   'a conversation',
  Conflict:       'a conflict',
  Negotiation:    'a negotiation',
  CouncilMeeting: 'a council meeting',
  ElectionDebate: 'an election debate',
  SocialGathering:'a social gathering',
  Investigation:  'an investigation',
  Announcement:   'an announcement',
  PrivateMeeting: 'a private meeting',
  PublicEvent:    'a public event',
};

/**
 * Builds deterministic fallback narration text from public facts.
 * Same inputs → same output. Never invents facts.
 */
export function buildNarrationText(params: {
  day: number;
  phase: string;
  sceneType: SceneType;
  participantNames: readonly string[];
  locationId: string;
  publicActions: readonly PublicDecisionView[];
}): string {
  const { day, phase, sceneType, participantNames, locationId, publicActions } = params;

  const participants = participantNames.length === 0
    ? 'No participants'
    : participantNames.join(', ');

  const label = SCENE_TYPE_LABELS[sceneType];
  const header = `Day ${day}, ${phase}. ${participants} took part in ${label} at ${locationId}.`;

  if (publicActions.length === 0) {
    return `${header}\n  The gathering passed without recorded action.`;
  }

  const lines = publicActions.map((a) => {
    const targetPart = a.targets.length > 0 ? ` to ${a.targets.join(', ')}` : '';
    return `  ${a.agentId} ${a.actionType}s${targetPart}: "${a.content}"`;
  });

  return [header, ...lines].join('\n');
}
