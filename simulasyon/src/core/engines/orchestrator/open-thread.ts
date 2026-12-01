import { AgentId, SceneId, SceneType } from '../../domain/types.js';

export type ThreadKind =
  | 'rumor'
  | 'investigation'
  | 'scandal'
  | 'feud'
  | 'romance'
  | 'debt'
  | 'promise'
  | 'leadership';

export type ThreadStatus = 'open' | 'advancing' | 'cooling' | 'resolved-by-agents' | 'faded';

export interface OpenThread {
  readonly threadId: string;
  readonly kind: ThreadKind;
  readonly involvedAgentIds: readonly AgentId[];
  readonly heat: number;          // [0,1] — current narrative pressure
  readonly age: number;           // phases elapsed since opened
  readonly softDeadline: number;  // phaseIndex when thread should resolve or fade
  readonly status: ThreadStatus;
  readonly originSceneId?: SceneId;
}

// Which SceneTypes each thread kind tends to boost (offer-probability only)
export const THREAD_SCENE_RELEVANCE: Readonly<Record<ThreadKind, readonly SceneType[]>> = {
  rumor:         ['Conversation', 'Investigation', 'Announcement'],
  investigation: ['Investigation', 'Announcement', 'CouncilMeeting'],
  scandal:       ['Announcement', 'PublicEvent', 'CouncilMeeting', 'ElectionDebate'],
  feud:          ['Conflict', 'Negotiation', 'PrivateMeeting'],
  romance:       ['PrivateMeeting', 'Conversation', 'SocialGathering'],
  debt:          ['Conflict', 'Negotiation', 'CouncilMeeting'],
  promise:       ['Conversation', 'Negotiation', 'CouncilMeeting'],
  leadership:    ['CouncilMeeting', 'ElectionDebate', 'PublicEvent'],
};
