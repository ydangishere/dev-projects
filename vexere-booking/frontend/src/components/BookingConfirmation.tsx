import React, { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import { Alert, Card, DetailList, ErrorState, Skeleton } from ':design-system'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import { strings as listStrings } from '@/lang/booking-list'
import * as BookingService from '@/services/BookingService'
import { track } from '@/utils/analytics'
import { isHeld } from '@/utils/bookingStatus'
import { formatDateTime } from '@/utils/formatDate'
import { useMoney } from '@/utils/useMoney'
import { useRequest } from '@/utils/useRequest'
import BookingStatusBadge from '@/components/BookingStatusBadge'

interface BookingConfirmationProps {
  bookingId: string
  sessionId?: string
  paymentChoice?: string
}

const { BookingStatus } = bookcarsTypes

/** Result of a checkout. The message depends only on the status stored by the backend. */
const BookingConfirmation = ({ bookingId, sessionId, paymentChoice }: BookingConfirmationProps) => {
  const { user } = useUserContext() as UserContextType
  const money = useMoney()
  const { data: booking, error, retry } = useRequest(bookingId, () => BookingService.getBooking(bookingId, sessionId))

  const accepted = !!booking && (booking.status === BookingStatus.Pending || isHeld(booking.status))

  useEffect(() => {
    const key = `bc-fe-tracked-${bookingId}`
    if (accepted && !sessionStorage.getItem(key)) {
      sessionStorage.setItem(key, '1')
      track('booking_confirmed', { payment_choice: paymentChoice ?? 'online', status: booking.status })
    }
  }, [accepted, booking, bookingId, paymentChoice])

  if (error) {
    return (
      <ErrorState
        title={strings.CONFIRM_LOOKUP_ERROR}
        text={`${strings.BOOKING_CODE}: ${bookingId}`}
        action={<Button variant="contained" onClick={retry}>{strings.RETRY}</Button>}
      />
    )
  }

  if (!booking) {
    return <div className="bk-stack" aria-busy="true"><Skeleton height={80} /><Skeleton height={260} /></div>
  }

  const message = booking.status === BookingStatus.Pending
    ? { tone: 'warning' as const, title: strings.CONFIRM_PENDING_TITLE, text: strings.CONFIRM_PENDING_TEXT }
    : isHeld(booking.status)
      ? { tone: 'success' as const, title: strings.CONFIRM_PAID_TITLE, text: strings.CONFIRM_PAID_TEXT }
      : booking.status === BookingStatus.Cancelled
        ? { tone: 'danger' as const, title: strings.CONFIRM_CANCELLED_TITLE, text: '' }
        : { tone: 'danger' as const, title: strings.CONFIRM_VOID_TITLE, text: strings.CONFIRM_VOID_TEXT }

  return (
    <div className="bk-stack bk-narrow">
      <h1 className="bk-title">{message.title}</h1>
      {message.text && <Alert tone={message.tone}>{message.text}</Alert>}

      <Card title={strings.BOOKING_SUMMARY}>
        <DetailList items={[
          { label: strings.BOOKING_CODE, value: booking._id },
          { label: listStrings.STATUS, value: <BookingStatusBadge status={booking.status} /> },
          { label: listStrings.CAR, value: (booking.car as bookcarsTypes.Car).name },
          { label: commonStrings.SUPPLIER, value: (booking.supplier as bookcarsTypes.User).fullName },
          { label: commonStrings.PICK_UP_LOCATION, value: `${(booking.pickupLocation as bookcarsTypes.Location).name} · ${formatDateTime(booking.from)}` },
          { label: commonStrings.DROP_OFF_LOCATION, value: `${(booking.dropOffLocation as bookcarsTypes.Location).name} · ${formatDateTime(booking.to)}` },
          { label: strings.TOTAL, value: money.format(booking.price!) },
        ]}
        />
      </Card>

      {accepted && (
        <Card title={strings.NEXT_STEPS}>
          <ul className="bk-list">
            <li>{strings.NEXT_STEP_DOCUMENTS}</li>
            <li>{user ? strings.NEXT_STEP_TRACK : strings.NEXT_STEP_GUEST}</li>
          </ul>
        </Card>
      )}

      <div className="bk-actions">
        {user && <Button component={Link} to="/bookings" variant="contained">{strings.VIEW_BOOKINGS}</Button>}
        <Button component={Link} to="/" variant="outlined">{commonStrings.GO_TO_HOME}</Button>
      </div>
    </div>
  )
}

export default BookingConfirmation
