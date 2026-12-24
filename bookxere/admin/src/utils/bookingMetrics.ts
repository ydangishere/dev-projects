import * as bookcarsTypes from ':bookcars-types'

const { BookingStatus } = bookcarsTypes

/** Statuses that hold the car (see saveBookingsWithAvailability in the backend). */
export const CONFIRMED_STATUSES = [
  BookingStatus.Deposit,
  BookingStatus.Reserved,
  BookingStatus.Paid,
  BookingStatus.PaidInFull,
]

export const PERIODS = ['next30', 'last30', 'last90', 'last365'] as const
export type Period = typeof PERIODS[number]

const DAYS: Record<Period, [number, number]> = {
  next30: [0, 30],
  last30: [-30, 0],
  last90: [-90, 0],
  last365: [-365, 0],
}

/** Whole local days: from the start of the first day to the start of the day after the last one. */
export const getPeriodRange = (period: Period, now = new Date()) => {
  const [start, end] = DAYS[period]
  const day = (offset: number) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset)
  return { from: day(start), to: day(end + 1) }
}

export const isPickedUpBetween = (booking: bookcarsTypes.Booking, from: Date, to: Date) => {
  const pickup = new Date(booking.from).getTime()
  return pickup >= from.getTime() && pickup < to.getTime()
}

export const isConfirmed = (booking: bookcarsTypes.Booking) => CONFIRMED_STATUSES.includes(booking.status)

export interface BookingGroup {
  key: string
  label: string
  count: number
  value: number
}

/** Count and total price per group, highest value first. */
export const groupBookings = (
  bookings: bookcarsTypes.Booking[],
  getGroup: (booking: bookcarsTypes.Booking) => { key: string, label: string },
): BookingGroup[] => {
  const groups = new Map<string, BookingGroup>()
  for (const booking of bookings) {
    const { key, label } = getGroup(booking)
    const group = groups.get(key) ?? { key, label, count: 0, value: 0 }
    group.count += 1
    group.value += booking.price ?? 0
    groups.set(key, group)
  }
  return [...groups.values()].sort((a, b) => b.value - a.value)
}

export const summarize = (bookings: bookcarsTypes.Booking[]) => {
  const confirmed = bookings.filter(isConfirmed)
  const value = confirmed.reduce((sum, booking) => sum + (booking.price ?? 0), 0)
  return {
    total: bookings.length,
    confirmed: confirmed.length,
    cancelled: bookings.filter((booking) => booking.status === BookingStatus.Cancelled).length,
    value,
    average: confirmed.length > 0 ? value / confirmed.length : 0,
  }
}
