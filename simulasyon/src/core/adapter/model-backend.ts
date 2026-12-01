// ============================================================
// IModelBackend — swappable inference transport contract
// ============================================================

export interface CompletionSettings {
  readonly temperature?: number;
  readonly maxTokens?: number;
}

/**
 * IModelBackend is the single abstraction the WebLLMAdapter uses for
 * actual inference.  The real implementation wraps the WebGPU/WebLLM
 * engine.  Tests inject a mock.  Callers never see this interface.
 */
export interface IModelBackend {
  /** Returns true if the backend has an initialized model ready for inference. */
  isAvailable(): boolean;

  /** Runs inference on `prompt` and returns the raw completion string. */
  complete(prompt: string, settings: CompletionSettings): Promise<string>;
}

/**
 * Detects WebGPU support in the current environment.
 * Returns false in Node.js (where `navigator` is not defined), which
 * ensures tests and CI always fall through to the deterministic fallback.
 */
export function detectWebGpu(): boolean {
  if (typeof navigator === 'undefined') return false;
  return 'gpu' in navigator;
}
