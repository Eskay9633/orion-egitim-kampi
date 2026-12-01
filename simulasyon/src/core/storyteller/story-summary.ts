import { SceneId } from '../domain/types.js';
import { PhaseClock } from '../domain/phase-clock.js';

export type NarrationTone = 'neutral' | 'dramatic' | 'wry' | 'somber';
export type NarrationVisibility = 'observer' | 'debug';
export type NarrationSource = 'fallback' | 'model';

export interface StorySummary {
  readonly summaryId: string;
  readonly sceneId: SceneId;
  readonly text: string;
  readonly tone: NarrationTone;
  readonly visibility: NarrationVisibility;
  readonly atmosphere: string;
  readonly actionCount: number;
  readonly participantCount: number;
  readonly source: NarrationSource;
  readonly createdAt: PhaseClock;
}

export function createStorySummary(params: {
  summaryId: string;
  sceneId: SceneId;
  text: string;
  tone: NarrationTone;
  visibility: NarrationVisibility;
  atmosphere: string;
  actionCount: number;
  participantCount: number;
  source: NarrationSource;
  createdAt: PhaseClock;
}): StorySummary {
  if (!params.summaryId) throw new Error('StorySummary summaryId is required');
  if (!params.sceneId) throw new Error('StorySummary sceneId is required');
  if (!params.text) throw new Error('StorySummary text is required');

  return Object.freeze({
    summaryId: params.summaryId,
    sceneId: params.sceneId,
    text: params.text,
    tone: params.tone,
    visibility: params.visibility,
    atmosphere: params.atmosphere,
    actionCount: params.actionCount,
    participantCount: params.participantCount,
    source: params.source,
    createdAt: params.createdAt,
  });
}
