import React from 'react'
import * as bookcarsTypes from ':bookcars-types'
import { StatusBadge, Tone } from ':design-system'
import * as helper from '@/utils/helper'

interface BookingStatusProps {
  value: bookcarsTypes.BookingStatus
  /** Kept for the existing callers: the badge always shows an icon */
  showIcon?: boolean
  onClick?: (e: React.MouseEvent<HTMLElement>) => void
}

// Same tones as the customer site
const TONES: Record<bookcarsTypes.BookingStatus, Tone> = {
  [bookcarsTypes.BookingStatus.Void]: 'neutral',
  [bookcarsTypes.BookingStatus.Pending]: 'warning',
  [bookcarsTypes.BookingStatus.Deposit]: 'info',
  [bookcarsTypes.BookingStatus.Reserved]: 'success',
  [bookcarsTypes.BookingStatus.Paid]: 'success',
  [bookcarsTypes.BookingStatus.PaidInFull]: 'success',
  [bookcarsTypes.BookingStatus.Cancelled]: 'danger',
}

const BookingStatus = ({ value, onClick }: BookingStatusProps) => (
  <span onClick={onClick} role="presentation">
    <StatusBadge tone={TONES[value] ?? 'neutral'}>{helper.getBookingStatus(value)}</StatusBadge>
  </span>
)

export default BookingStatus
