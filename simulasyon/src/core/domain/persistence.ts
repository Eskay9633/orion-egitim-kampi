import { SnapshotId, makeSnapshotId } from './types.js';
import { PhaseClock } from './phase-clock.js';
import { TownState } from './town-state.js';

// ============================================================
// Snapshot — persisted state for save/load
// ============================================================

export type SnapshotReason =
  | 'manual'
  | 'auto-phase'
  | 'auto-day'
  | 'pre-scene'
  | 'post-scene'
  | 'crash-recovery';

export interface Snapshot {
  readonly snapshotId: SnapshotId;
  readonly townState: TownState;
  readonly capturedAt: PhaseClock;
  readonly reason: SnapshotReason;
  readonly description?: string;
  readonly schemaVersion: string;
}

export function createSnapshot(params: {
  snapshotId?: SnapshotId;
  townState: TownState;
  capturedAt: PhaseClock;
  reason?: SnapshotReason;
  description?: string;
  schemaVersion?: string;
}): Snapshot {
  if (!params.townState) throw new Error('Snapshot townState is required');

  return Object.freeze({
    snapshotId: params.snapshotId ?? makeSnapshotId(`snap-${Date.now()}`),
    townState: params.townState,
    capturedAt: params.capturedAt,
    reason: params.reason ?? 'manual',
    ...(params.description !== undefined ? { description: params.description } : {}),
    schemaVersion: params.schemaVersion ?? '1.0.0',
  });
}
