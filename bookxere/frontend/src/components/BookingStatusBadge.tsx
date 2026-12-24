import React from 'react'
import * as bookcarsTypes from ':bookcars-types'
import { StatusBadge } from ':design-system'
import { STATUS_TONES } from '@/utils/bookingStatus'
import * as helper from '@/utils/helper'

const BookingStatusBadge = ({ status }: { status: bookcarsTypes.BookingStatus }) => (
  <StatusBadge tone={STATUS_TONES[status] ?? 'neutral'}>{helper.getBookingStatus(status)}</StatusBadge>
)

export default BookingStatusBadge
