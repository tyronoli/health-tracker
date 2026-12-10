import { useQuery } from '@tanstack/react-query'
import { listLowSupply } from '../api/refills'
import { useCareLinks } from './useCare'
import { medicationKeys } from './useMedications'

/**
 * What needs the logged-in person's attention. It is always about the person themselves,
 * never about the profile they happen to be viewing.
 * The low-supply key starts with ['medications'], so logging a dose or a refill refreshes it.
 */
export function useAlerts(userId: number) {
  const care = useCareLinks()
  const low = useQuery({
    queryKey: [...medicationKeys.all, 'low-supply', userId],
    queryFn: () => listLowSupply(userId),
  })

  const requests = (care.data?.results ?? []).filter(
    (link) => link.recipient.id === userId && link.status === 'pending',
  )
  const lowSupply = low.data ?? []

  return {
    requests,
    lowSupply,
    count: requests.length + lowSupply.length,
    isPending: care.isPending || low.isPending,
    hasError: care.isError || low.isError,
  }
}