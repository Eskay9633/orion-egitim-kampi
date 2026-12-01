import { LocationId } from './types.js';

// ============================================================
// Location
// ============================================================

export type LocationType =
  | 'TownSquare'
  | 'Tavern'
  | 'CouncilHall'
  | 'Market'
  | 'Residence'
  | 'Church'
  | 'Jail'
  | 'Farm'
  | 'Forest'
  | 'Road';

export interface Location {
  readonly locationId: LocationId;
  readonly name: string;
  readonly description: string;
  readonly locationType: LocationType;
  readonly capacity: number;
  readonly isPublic: boolean;
  readonly connectedLocationIds: readonly LocationId[];
}

export function createLocation(params: {
  locationId: LocationId;
  name: string;
  description?: string;
  locationType: LocationType;
  capacity?: number;
  isPublic?: boolean;
  connectedLocationIds?: readonly LocationId[];
}): Location {
  if (!params.locationId) throw new Error('Location locationId is required');
  if (!params.name) throw new Error('Location name is required');
  return Object.freeze({
    locationId: params.locationId,
    name: params.name,
    description: params.description ?? '',
    locationType: params.locationType,
    capacity: params.capacity ?? 20,
    isPublic: params.isPublic ?? true,
    connectedLocationIds: Object.freeze([...(params.connectedLocationIds ?? [])]),
  });
}
