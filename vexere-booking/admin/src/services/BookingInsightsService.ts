import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import * as BookingService from '@/services/BookingService'
import * as SupplierService from '@/services/SupplierService'
import * as helper from '@/utils/helper'
import { CONFIRMED_STATUSES, getPeriodRange, isPickedUpBetween, Period } from '@/utils/bookingMetrics'

/**
 * The backend has no statistics endpoint: figures are computed from the booking list.
 * Above this number of bookings the screens say that the figures are partial.
 */
export const MAX_BOOKINGS = 1000

const getSupplierIds = async (user: bookcarsTypes.User) => (
  helper.admin(user) ? bookcarsHelper.flattenSuppliers(await SupplierService.getAllSuppliers()) : [user._id as string]
)

const fetchBookings = async (
  suppliers: string[],
  statuses: bookcarsTypes.BookingStatus[],
  filter?: bookcarsTypes.Filter,
) => {
  const data = await BookingService.getBookings({ suppliers, statuses, filter }, 1, MAX_BOOKINGS)
  const pageInfo = data?.[0]?.pageInfo
  return {
    bookings: data?.[0]?.resultData ?? [],
    total: Array.isArray(pageInfo) && pageInfo.length > 0 ? pageInfo[0].totalRecords : 0,
  }
}

const byPickup = (a: bookcarsTypes.Booking, b: bookcarsTypes.Booking) => new Date(a.from).getTime() - new Date(b.from).getTime()

/** Bookings whose pick-up is in the period. */
export const getPeriodBookings = async (user: bookcarsTypes.User, period: Period) => {
  const { from, to } = getPeriodRange(period)
  const { bookings, total } = await fetchBookings(await getSupplierIds(user), bookcarsHelper.getAllBookingStatuses(), { from })
  return {
    bookings: bookings.filter((booking) => isPickedUpBetween(booking, from, to)),
    partial: total > MAX_BOOKINGS,
  }
}

/** Upcoming bookings that need an action, or a car to hand over. */
export const getWorkQueue = async (user: bookcarsTypes.User) => {
  const { Pending } = bookcarsTypes.BookingStatus
  const now = new Date()
  const { bookings } = await fetchBookings(await getSupplierIds(user), [Pending, ...CONFIRMED_STATUSES], { from: now })
  const inSevenDays = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 8)
  const sorted = [...bookings].sort(byPickup)
  return {
    pending: sorted.filter((booking) => booking.status === Pending && !booking.cancelRequest),
    cancelRequests: sorted.filter((booking) => booking.cancelRequest),
    upcoming: sorted.filter((booking) => booking.status !== Pending && isPickedUpBetween(booking, now, inSevenDays)),
  }
}
