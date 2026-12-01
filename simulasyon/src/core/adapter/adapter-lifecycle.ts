// ============================================================
// WebLLM Adapter lifecycle state machine types
// ============================================================

export type AdapterState =
  | 'UNINITIALIZED'
  | 'CHECKING'
  | 'LOADING'
  | 'READY'
  | 'FALLBACK'
  | 'UNLOADING'
  | 'ERROR';

/**
 * Machine-readable reason for FALLBACK or ERROR state.
 * Surfaced to the Frontend (§16.2) for actionable messaging.
 * Never changes simulation rules — only describes the quality context.
 */
export type FallbackReason =
  | 'webgpu-unsupported'
  | 'toggle-off'
  | 'load-failed'
  | 'out-of-memory'
  | 'device-lost'
  | 'over-budget'
  | 'forbidden-caller'
  | 'model-not-loaded'
  | 'consent-required'
  | 'timeout';

export interface AdapterStatus {
  readonly state: AdapterState;
  readonly fallbackReason?: FallbackReason;
  /** 0–1 during LOADING; undefined otherwise. */
  readonly loadProgress?: number;
  readonly modelId?: string;
}

/** Callers permitted to invoke the adapter (§2.1). */
export type WebLLMCaller = 'agent-decision' | 'storyteller';

/** Purpose of the completion call (§9.1). */
export type WebLLMPurpose = 'decide' | 'narrate';

/** Whether the response came from the model or the deterministic fallback (§10.1). */
export type WebLLMSource = 'model' | 'fallback';
