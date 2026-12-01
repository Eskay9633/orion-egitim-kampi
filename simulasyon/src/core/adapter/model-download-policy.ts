// ============================================================
// ModelDownloadPolicy — one-time consent + auto-load state
// ============================================================

export type ConsentDecision = 'not-asked' | 'granted' | 'declined';

export interface DownloadPromptData {
  readonly webGpuAvailable: boolean;
  readonly modelInstalled: boolean;
  readonly estimatedSizeMb: number;
}

/**
 * ModelDownloadPolicy manages the user's consent for downloading and
 * enabling a local AI model.
 *
 * Rules (per spec):
 * - Never auto-download a model silently on first launch.
 * - If WebGPU is available and no model is installed, surface a consent prompt.
 * - "Download and Enable" → grant; future launches auto-load cached model.
 * - "Continue with Fallback Only" → decline; no download ever attempted.
 * - Fallback mode must start immediately; never wait for model download.
 */
export class ModelDownloadPolicy {
  private consentDecision: ConsentDecision = 'not-asked';
  private webGpuAvailable = false;
  private modelInstalled = false;
  private readonly estimatedSizeMb: number;

  constructor(estimatedSizeMb = 1500) {
    this.estimatedSizeMb = estimatedSizeMb;
  }

  setWebGpuAvailable(available: boolean): void {
    this.webGpuAvailable = available;
  }

  setModelInstalled(installed: boolean): void {
    this.modelInstalled = installed;
  }

  /**
   * Returns true when a one-time consent prompt should be shown to the user:
   * WebGPU is present, no model is cached, and the user hasn't been asked yet.
   */
  requiresConsentPrompt(): boolean {
    return this.webGpuAvailable && !this.modelInstalled && this.consentDecision === 'not-asked';
  }

  /**
   * Returns true when the adapter should automatically load the cached model:
   * user previously consented and the model weights are already on-device.
   */
  shouldAutoLoad(): boolean {
    return this.consentDecision === 'granted' && this.modelInstalled;
  }

  /**
   * User chose "Download and Enable".
   * After the model is downloaded and cached, `setModelInstalled(true)` must be
   * called so `shouldAutoLoad()` returns true on subsequent launches.
   */
  grantConsent(): void {
    this.consentDecision = 'granted';
  }

  /**
   * User chose "Continue with Fallback Only".
   * No model download is ever attempted after this.
   */
  declineConsent(): void {
    this.consentDecision = 'declined';
  }

  getConsentDecision(): ConsentDecision {
    return this.consentDecision;
  }

  isWebGpuAvailable(): boolean {
    return this.webGpuAvailable;
  }

  isModelInstalled(): boolean {
    return this.modelInstalled;
  }

  getPromptData(): DownloadPromptData {
    return {
      webGpuAvailable: this.webGpuAvailable,
      modelInstalled: this.modelInstalled,
      estimatedSizeMb: this.estimatedSizeMb,
    };
  }
}
