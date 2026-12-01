import { AgentId, SceneId } from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// StorySummary — narrative condensation of scene/arc events
// ============================================================

export type StorySummaryScope = 'scene' | 'day' | 'arc' | 'campaign';

export interface StorySummary {
  readonly summaryId: string;
  readonly scope: StorySummaryScope;
  readonly title: string;
  readonly narrativeText: string;
  readonly keyAgentIds: readonly AgentId[];
  readonly relatedSceneIds: readonly SceneId[];
  readonly significanceScore: number;  // 0-1
  readonly createdAt: PhaseClock;
}

export function createStorySummary(params: {
  summaryId?: string;
  scope: StorySummaryScope;
  title: string;
  narrativeText: string;
  keyAgentIds?: readonly AgentId[];
  relatedSceneIds?: readonly SceneId[];
  significanceScore?: number;
  createdAt: PhaseClock;
}): StorySummary {
  if (!params.title) throw new Error('StorySummary title is required');
  if (!params.narrativeText) throw new Error('StorySummary narrativeText is required');

  const significance = params.significanceScore ?? 0.5;
  if (significance < 0 || significance > 1) {
    throw new Error(`StorySummary significanceScore must be in [0, 1], got ${significance}`);
  }

  return Object.freeze({
    summaryId: params.summaryId ?? `summary-${Date.now()}-${Math.random()}`,
    scope: params.scope,
    title: params.title,
    narrativeText: params.narrativeText,
    keyAgentIds: Object.freeze([...(params.keyAgentIds ?? [])]),
    relatedSceneIds: Object.freeze([...(params.relatedSceneIds ?? [])]),
    significanceScore: significance,
    createdAt: params.createdAt,
  });
}
