import React, { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button, Dialog, DialogActions, DialogContent, DialogTitle } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { Alert, Card, DetailList, ErrorState, Skeleton, Timeline, TimelineItem } from ':design-system'
import env from '@/config/env.config'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as listStrings } from '@/lang/booking-list'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as BookingService from '@/services/BookingService'
import { track } from '@/utils/analytics'
import { canRequestCancellation, isHeld } from '@/utils/bookingStatus'
import { CAR_OPTIONS } from '@/utils/carPricing'
import { formatDateTime } from '@/utils/formatDate'
import * as helper from '@/utils/helper'
import { optionLabels } from '@/utils/optionLabels'
import { useMoney } from '@/utils/useMoney'
import { useRequest } from '@/utils/useRequest'
import BookingStatusBadge from '@/components/BookingStatusBadge'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'
import NoMatch from './NoMatch'

const { BookingStatus } = bookcarsTypes

/** Progress derived from the stored status and dates. The backend keeps no history of status changes. */
const getTimeline = (booking: bookcarsTypes.Booking): TimelineItem[] => {
  const created: TimelineItem = { title: strings.TIMELINE_CREATED, state: 'done' }
  if (booking.status === BookingStatus.Cancelled || booking.status === BookingStatus.Void) {
    return [created, { title: helper.getBookingStatus(booking.status), state: 'failed' }]
  }

  const held = isHeld(booking.status)
  const now = new Date()
  const started = held && new Date(booking.from) <= now
  const ended = held && new Date(booking.to) <= now
  return [
    created,
    { title: strings.TIMELINE_CONFIRMED, state: held ? 'done' : 'current' },
    { title: strings.TIMELINE_PICK_UP, text: formatDateTime(booking.from), state: started ? 'done' : held ? 'current' : 'upcoming' },
    { title: strings.TIMELINE_DROP_OFF, text: formatDateTime(booking.to), state: ended ? 'done' : started ? 'current' : 'upcoming' },
  ]
}

const Booking = () => {
  const [params] = useSearchParams()
  const { user } = useUserContext() as UserContextType
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const money = useMoney()

  const id = params.get('b')
  const { data: booking, error, retry } = useRequest(user && id ? id : null, () => BookingService.getBooking(id!))

  if (!id) {
    return <NoMatch />
  }

  const handleCancel = async () => {
    try {
      setCancelling(true)
      const status = await BookingService.cancel(id)
      if (status === 200) {
        track('booking_cancelled', { stage: 'requested' })
        helper.info(listStrings.CANCEL_BOOKING_REQUEST_SENT)
      } else {
        helper.error(null, strings.CANCEL_NOT_ALLOWED)
      }
      retry()
    } catch (err) {
      helper.error(err)
    } finally {
      setCancelling(false)
      setConfirmOpen(false)
    }
  }

  const car = booking?.car as bookcarsTypes.Car
  const options = CAR_OPTIONS.filter(({ key }) => booking?.[key]).map(({ key }) => optionLabels()[key])

  return (
    <Layout strict>
      <div className="bk-page">
        <Link to="/bookings" className="bk-back">{`← ${strings.MY_BOOKINGS}`}</Link>
        {error ? (
          <ErrorState title={strings.CONFIRM_LOOKUP_ERROR} text={strings.ERROR_TEXT} action={<Button variant="contained" onClick={retry}>{strings.RETRY}</Button>} />
        ) : !booking ? (
          <div className="bk-stack" aria-busy="true"><Skeleton height={40} width="40%" /><Skeleton height={300} /></div>
        ) : (
          <div className="bk-columns bk-columns--summary">
            <div className="bk-stack">
              <Card>
                <h1 className="bk-title">{car.name}</h1>
                <BookingStatusBadge status={booking.status} />
                <img src={bookcarsHelper.joinURL(env.CDN_CARS, car.image)} alt={car.name} className="bk-hero-img" />
                <DetailList items={[
                  { label: strings.BOOKING_CODE, value: booking._id },
                  { label: commonStrings.SUPPLIER, value: (booking.supplier as bookcarsTypes.User).fullName },
                  { label: commonStrings.PICK_UP_LOCATION, value: `${(booking.pickupLocation as bookcarsTypes.Location).name} · ${formatDateTime(booking.from)}` },
                  { label: commonStrings.DROP_OFF_LOCATION, value: `${(booking.dropOffLocation as bookcarsTypes.Location).name} · ${formatDateTime(booking.to)}` },
                  { label: strings.EXTRAS, value: options.join(', ') || '—' },
                  { label: strings.TOTAL, value: money.format(booking.price!) },
                ]}
                />
              </Card>
            </div>

            <aside className="bk-stack">
              <Card title={strings.PROGRESS}><Timeline items={getTimeline(booking)} /></Card>
              <Card title={strings.CANCEL_POLICY}>
                {booking.cancelRequest && booking.status !== BookingStatus.Cancelled ? (
                  <Alert tone="info">{strings.CANCEL_REQUESTED}</Alert>
                ) : canRequestCancellation(booking) ? (
                  <div className="bk-stack">
                    <p>{strings.CANCEL_INCLUDED}</p>
                    <Button variant="outlined" color="error" onClick={() => setConfirmOpen(true)}>{listStrings.CANCEL}</Button>
                  </div>
                ) : (
                  <p>{strings.CANCEL_NOT_ALLOWED}</p>
                )}
              </Card>
            </aside>
          </div>
        )}
      </div>

      <Dialog open={confirmOpen} onClose={() => setConfirmOpen(false)}>
        <DialogTitle>{commonStrings.CONFIRM_TITLE}</DialogTitle>
        <DialogContent>{listStrings.CANCEL_BOOKING}</DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmOpen(false)} variant="outlined" disabled={cancelling}>{strings.KEEP_BOOKING}</Button>
          <Button onClick={handleCancel} variant="contained" color="error" disabled={cancelling}>{listStrings.CANCEL}</Button>
        </DialogActions>
      </Dialog>

      <Footer />
    </Layout>
  )
}

export default Booking
