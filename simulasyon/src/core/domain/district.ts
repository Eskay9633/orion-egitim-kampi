import { LocationId, TownId, OrgId, DistrictId } from './types.js';

export type DistrictCharacter =
  | 'civic'
  | 'trade'
  | 'rural'
  | 'industrial'
  | 'science'
  | 'military'
  | 'residential';

export interface District {
  readonly districtId: DistrictId;
  readonly townId: TownId;
  readonly name: string;
  readonly characterType: DistrictCharacter;
  readonly locationIds: readonly LocationId[];
  /** Overall prosperity of the district [0, 1] */
  readonly prosperityIndex: number;
  /** Local unrest level [0, 1] */
  readonly unrestIndex: number;
  /** Which organization currently dominates this district, if any */
  readonly dominantOrgId: OrgId | null;
}

export interface DistrictEconomy {
  readonly districtId: DistrictId;
  readonly prosperityIndex: number;
  readonly resourcePool: {
    readonly grain: number;
    readonly materials: number;
    readonly currency: number;
  };
  readonly tradePartnerIds: readonly DistrictId[];
}

export function createDistrict(params: {
  districtId: DistrictId;
  townId: TownId;
  name: string;
  characterType: DistrictCharacter;
  locationIds?: readonly LocationId[];
  prosperityIndex?: number;
  unrestIndex?: number;
  dominantOrgId?: OrgId | null;
}): District {
  return Object.freeze({
    districtId: params.districtId,
    townId: params.townId,
    name: params.name,
    characterType: params.characterType,
    locationIds: Object.freeze([...(params.locationIds ?? [])]),
    prosperityIndex: params.prosperityIndex ?? 0.5,
    unrestIndex: params.unrestIndex ?? 0.2,
    dominantOrgId: params.dominantOrgId ?? null,
  });
}

export function createDistrictEconomy(params: {
  districtId: DistrictId;
  prosperityIndex?: number;
  grain?: number;
  materials?: number;
  currency?: number;
  tradePartnerIds?: readonly DistrictId[];
}): DistrictEconomy {
  return Object.freeze({
    districtId: params.districtId,
    prosperityIndex: params.prosperityIndex ?? 0.5,
    resourcePool: Object.freeze({
      grain: params.grain ?? 100,
      materials: params.materials ?? 100,
      currency: params.currency ?? 100,
    }),
    tradePartnerIds: Object.freeze([...(params.tradePartnerIds ?? [])]),
  });
}
