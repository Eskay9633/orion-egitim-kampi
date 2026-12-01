import { AgentId, SceneId } from '../domain/types.js';
import {
  AdapterState,
  AdapterStatus,
  FallbackReason,
  WebLLMCaller,
  WebLLMPurpose,
  WebLLMSource,
} from './adapter-lifecycle.js';
import { IModelBackend, CompletionSettings } from './model-backend.js';
import { ModelDownloadPolicy } from './model-download-policy.js';

// ============================================================
// Request / Response types
// ============================================================

export interface WebLLMAdapterRequest {
  readonly requestId: string;
  readonly caller: WebLLMCaller;
  readonly purpose: WebLLMPurpose;
  readonly prompt: string;
  readonly contextRefs: {
    readonly agentId?: AgentId;
    readonly sceneId?: SceneId;
  };
  readonly settings: CompletionSettings;
}

export interface WebLLMAdapterResponse {
  readonly responseId: string;
  readonly requestId: string;
  readonly output: string;
  readonly source: WebLLMSource;
  readonly status: 'ok' | 'error' | 'timeout';
  readonly metadata: {
    readonly tokensUsed?: number;
    readonly latencyMs?: number;
    readonly fallbackReason?: FallbackReason;
  };
}

// ============================================================
// Budget constants
// ============================================================

/** Maximum number of characters in a prompt before rejection (§12.1). */
export const MAX_INPUT_CHARS = 16_384;

/** Maximum output tokens clamped by the adapter (§12.2). */
export const MAX_OUTPUT_TOKENS = 512;

export const DEFAULT_TEMPERATURE = 0.7;

// ============================================================
// Permitted callers (§2.1)
// ============================================================

const PERMITTED_CALLERS = new Set<WebLLMCaller>(['agent-decision', 'storyteller']);

// ============================================================
// WebLLMAdapter
// ============================================================

let requestSeq = 0;

/**
 * WebLLMAdapter — the single boundary between AgentTownLab and any
 * language model (Constitution §12; Architecture §12A).
 *
 * Invariants (§19):
 * - Never owns decisions (adapter proposes, AgentDecisionEngine decides).
 * - Never owns narration meaning (adapter drafts, Storyteller finalizes).
 * - Only `agent-decision` and `storyteller` callers are permitted (§2.1).
 * - TownOrchestrator must NEVER call this adapter (§2.2).
 * - Every failure path ends playable — all errors route to fallback (§15.1).
 * - Nothing leaves the device — no remote API calls for inference (§14).
 */
export class WebLLMAdapter {
  private state: AdapterState = 'UNINITIALIZED';
  private fallbackReason: FallbackReason | undefined;
  private loadProgress = 0;
  private enabled = true;
  private readonly backend: IModelBackend | null;

  constructor(backend: IModelBackend | null = null) {
    this.backend = backend;
  }

  // ----------------------------------------------------------
  // Status
  // ----------------------------------------------------------

  getStatus(): AdapterStatus {
    return Object.freeze({
      state: this.state,
      ...(this.fallbackReason !== undefined ? { fallbackReason: this.fallbackReason } : {}),
      ...(this.state === 'LOADING' ? { loadProgress: this.loadProgress } : {}),
    });
  }

  getState(): AdapterState { return this.state; }
  isReady(): boolean { return this.state === 'READY'; }
  isInFallback(): boolean { return this.state === 'FALLBACK'; }
  getFallbackReason(): FallbackReason | undefined { return this.fallbackReason; }

  // ----------------------------------------------------------
  // Toggle (§17)
  // ----------------------------------------------------------

  enable(): void {
    this.enabled = true;
  }

  /**
   * Turns the LLM off immediately. In-flight requests are abandoned;
   * subsequent complete() calls route to fallback (§17.2).
   */
  disable(): void {
    this.enabled = false;
    if (this.state === 'READY' || this.state === 'LOADING' || this.state === 'CHECKING') {
      this.unload();
    } else {
      this.transitionToFallback('toggle-off');
    }
  }

  // ----------------------------------------------------------
  // Lifecycle (§5)
  // ----------------------------------------------------------

  /**
   * UNINITIALIZED → CHECKING → LOADING → READY
   *                           → FALLBACK (no WebGPU / consent required / declined)
   *
   * Always returns without blocking — the app is interactive from the
   * first moment regardless of model state (§5.2 lazy loading guarantee).
   */
  async initialize(policy?: ModelDownloadPolicy): Promise<AdapterStatus> {
    this.state = 'CHECKING';

    if (!this.enabled) {
      this.transitionToFallback('toggle-off');
      return this.getStatus();
    }

    // Consent gate (§17; download policy)
    if (policy) {
      if (policy.requiresConsentPrompt()) {
        this.transitionToFallback('consent-required');
        return this.getStatus();
      }
      if (policy.getConsentDecision() === 'declined') {
        this.transitionToFallback('toggle-off');
        return this.getStatus();
      }
    }

    // Backend / WebGPU availability
    if (!this.backend || !this.backend.isAvailable()) {
      this.transitionToFallback('webgpu-unsupported');
      return this.getStatus();
    }

    // Should we auto-load? (already consented + model cached)
    if (policy && !policy.shouldAutoLoad()) {
      this.transitionToFallback('model-not-loaded');
      return this.getStatus();
    }

    // Load
    this.state = 'LOADING';
    this.loadProgress = 0;
    try {
      // Real browser: await mlc.CreateMLCEngine(modelId, { initProgressCallback })
      // Here the backend.isAvailable() already confirmed readiness.
      this.loadProgress = 1.0;
      this.state = 'READY';
      this.fallbackReason = undefined;
    } catch (err) {
      this.state = 'ERROR';
      this.transitionToFallback('load-failed');
    }
    return this.getStatus();
  }

  /**
   * Transitions READY → UNLOADING → FALLBACK.
   * Frees GPU/memory; the app continues on deterministic fallback (§5.2).
   */
  unload(): void {
    if (this.state === 'READY' || this.state === 'LOADING') {
      this.state = 'UNLOADING';
    }
    this.transitionToFallback('toggle-off');
  }

  // ----------------------------------------------------------
  // Completion (§9–§12)
  // ----------------------------------------------------------

  /**
   * Single entry point for all model I/O.
   *
   * Pipeline:
   *   validate caller → validate budget → route to model or fallback
   *
   * Every code path returns a valid WebLLMAdapterResponse with `source`
   * flagged.  No path throws — errors always produce a fallback response.
   */
  async complete(request: WebLLMAdapterRequest): Promise<WebLLMAdapterResponse> {
    // 1. Caller enforcement (§2.3) — hard boundary, not a convention
    if (!PERMITTED_CALLERS.has(request.caller)) {
      return this.buildFallbackResponse(request, 'forbidden-caller', 'error');
    }

    // 2. Budget check (§12.1)
    if (request.prompt.length > MAX_INPUT_CHARS) {
      return this.buildFallbackResponse(request, 'over-budget', 'error');
    }

    // 3. State routing
    if (this.state !== 'READY' || !this.backend) {
      return this.buildFallbackResponse(request, this.fallbackReason ?? 'model-not-loaded', 'ok');
    }

    // 4. Attempt inference
    const t0 = Date.now();
    try {
      const settings: CompletionSettings = {
        temperature: request.settings.temperature ?? DEFAULT_TEMPERATURE,
        maxTokens: Math.min(request.settings.maxTokens ?? MAX_OUTPUT_TOKENS, MAX_OUTPUT_TOKENS),
      };
      const raw = await this.backend.complete(request.prompt, settings);
      const latencyMs = Date.now() - t0;

      return Object.freeze({
        responseId: `resp-${++requestSeq}`,
        requestId: request.requestId,
        output: raw,
        source: 'model' as WebLLMSource,
        status: 'ok',
        metadata: Object.freeze({ latencyMs }),
      });
    } catch (err) {
      this.state = 'ERROR';
      this.transitionToFallback('device-lost');
      return this.buildFallbackResponse(request, 'device-lost', 'error');
    }
  }

  // ----------------------------------------------------------
  // Private helpers
  // ----------------------------------------------------------

  private transitionToFallback(reason: FallbackReason): void {
    this.state = 'FALLBACK';
    this.fallbackReason = reason;
  }

  private buildFallbackResponse(
    request: WebLLMAdapterRequest,
    reason: FallbackReason,
    status: 'ok' | 'error' | 'timeout' = 'ok',
  ): WebLLMAdapterResponse {
    return Object.freeze({
      responseId: `resp-${++requestSeq}`,
      requestId: request.requestId,
      output: '',
      source: 'fallback' as WebLLMSource,
      status,
      metadata: Object.freeze({ fallbackReason: reason }),
    });
  }
}
