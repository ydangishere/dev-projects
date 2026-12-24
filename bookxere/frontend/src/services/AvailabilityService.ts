import * as bookcarsTypes from ':bookcars-types'
import * as CarService from '@/services/CarService'
import { buildCarsPayload, NO_FILTERS, SearchCriteria } from '@/utils/searchQuery'

export type Availability = 'available' | 'unavailable' | 'comingSoon'

/**
 * Ask the search API whether a car can be booked for a period.
 * This is information only: nothing is held until the backend accepts the booking.
 */
export const checkAvailability = async (car: bookcarsTypes.Car, criteria: SearchCriteria): Promise<Availability> => {
  const payload = { ...buildCarsPayload(criteria, NO_FILTERS, [car.supplier._id as string]), car: car._id }
  const data = await CarService.getCars(payload, 1, 1)
  const match = data?.[0]?.resultData?.[0]
  if (!match) {
    return 'unavailable'
  }
  return match.comingSoon ? 'comingSoon' : 'available'
}
