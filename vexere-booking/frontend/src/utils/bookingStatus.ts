import * as bookcarsTypes from ':bookcars-types'
import type { Tone } from ':design-system'

const { BookingStatus } = bookcarsTypes

export const STATUS_TONES: Record<bookcarsTypes.BookingStatus, Tone> = {
  [BookingStatus.Void]: 'neutral',
  [BookingStatus.Pending]: 'warning',
  [BookingStatus.Deposit]: 'info',
  [BookingStatus.Paid]: 'success',
  [BookingStatus.PaidInFull]: 'success',
  [BookingStatus.Reserved]: 'success',
  [BookingStatus.Cancelled]: 'danger',
}

/** Statuses for which the backend holds the car. */
export const isHeld = (status: bookcarsTypes.BookingStatus) => [
  BookingStatus.Deposit,
  BookingStatus.Paid,
  BookingStatus.PaidInFull,
  BookingStatus.Reserved,
].includes(status)

/** Same rule as POST /api/cancel-booking, plus the pick-up time which the backend does not check. */
export const canRequestCancellation = (booking: bookcarsTypes.Booking) => !!booking.cancellation
  && !booking.cancelRequest
  && booking.status !== BookingStatus.Cancelled
  && booking.status !== BookingStatus.Void
  && new Date(booking.from) > new Date()
