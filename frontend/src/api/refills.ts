import { api } from './client'
import type { Medication } from './types'

/** Active medications at or below their refill threshold (a plain array, not paginated). */
export const listLowSupply = (profileId: number) =>
  api<Medication[]>('/api/refills/low-supply/', { query: { profile: profileId } })