import { AgentId, SceneId } from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// WebLLMRequest
// ============================================================

export type WebLLMRole = 'system' | 'user' | 'assistant';

export interface WebLLMMessage {
  readonly role: WebLLMRole;
  readonly content: string;
}

export interface WebLLMRequest {
  readonly requestId: string;
  readonly agentId: AgentId;
  readonly sceneId: SceneId;
  readonly messages: readonly WebLLMMessage[];
  readonly temperature?: number;
  readonly maxTokens?: number;
  readonly createdAt: PhaseClock;
}

export function createWebLLMRequest(params: {
  requestId?: string;
  agentId: AgentId;
  sceneId: SceneId;
  messages: readonly WebLLMMessage[];
  temperature?: number;
  maxTokens?: number;
  createdAt: PhaseClock;
}): WebLLMRequest {
  if (!params.agentId) throw new Error('WebLLMRequest agentId is required');
  if (!params.sceneId) throw new Error('WebLLMRequest sceneId is required');
  if (!params.messages || params.messages.length === 0) {
    throw new Error('WebLLMRequest messages must not be empty');
  }

  return Object.freeze({
    requestId: params.requestId ?? `req-${Date.now()}-${Math.random()}`,
    agentId: params.agentId,
    sceneId: params.sceneId,
    messages: Object.freeze([...params.messages.map(m => Object.freeze({ ...m }))]),
    ...(params.temperature !== undefined ? { temperature: params.temperature } : {}),
    ...(params.maxTokens !== undefined ? { maxTokens: params.maxTokens } : {}),
    createdAt: params.createdAt,
  });
}

// ============================================================
// WebLLMResponse
// ============================================================

export type WebLLMStatus = 'success' | 'error' | 'timeout' | 'filtered';

export interface WebLLMResponse {
  readonly requestId: string;
  readonly agentId: AgentId;
  readonly sceneId: SceneId;
  readonly status: WebLLMStatus;
  readonly content: string;
  readonly tokensUsed?: number;
  readonly latencyMs?: number;
  readonly errorMessage?: string;
  readonly respondedAt: PhaseClock;
}

export function createWebLLMResponse(params: {
  requestId: string;
  agentId: AgentId;
  sceneId: SceneId;
  status: WebLLMStatus;
  content: string;
  tokensUsed?: number;
  latencyMs?: number;
  errorMessage?: string;
  respondedAt: PhaseClock;
}): WebLLMResponse {
  if (!params.requestId) throw new Error('WebLLMResponse requestId is required');
  if (!params.agentId) throw new Error('WebLLMResponse agentId is required');

  return Object.freeze({
    requestId: params.requestId,
    agentId: params.agentId,
    sceneId: params.sceneId,
    status: params.status,
    content: params.content,
    ...(params.tokensUsed !== undefined ? { tokensUsed: params.tokensUsed } : {}),
    ...(params.latencyMs !== undefined ? { latencyMs: params.latencyMs } : {}),
    ...(params.errorMessage !== undefined ? { errorMessage: params.errorMessage } : {}),
    respondedAt: params.respondedAt,
  });
}
