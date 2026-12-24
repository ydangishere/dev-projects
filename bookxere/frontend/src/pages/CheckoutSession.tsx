import React from 'react'
import { Link, useParams } from 'react-router-dom'
import { Button } from '@mui/material'
import { ErrorState, Skeleton } from ':design-system'
import { strings as checkoutStrings } from '@/lang/checkout'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as BookingService from '@/services/BookingService'
import * as StripeService from '@/services/StripeService'
import { useRequest } from '@/utils/useRequest'
import BookingConfirmation from '@/components/BookingConfirmation'
import Layout from '@/components/Layout'
import NoMatch from './NoMatch'

/** Return page of Stripe: the backend checks the payment before anything is shown as confirmed. */
const CheckoutSession = () => {
  const { sessionId } = useParams()

  const { data, error, retry } = useRequest(sessionId ?? null, async () => {
    const status = await StripeService.checkCheckoutSession(sessionId!)
    return { found: status !== 204, bookingId: await BookingService.getBookingId(sessionId!) }
  })

  if (data && (!data.found || !data.bookingId)) {
    return <NoMatch />
  }

  return (
    <Layout strict={false}>
      <div className="bk-page">
        {error ? (
          <ErrorState
            title={checkoutStrings.PAYMENT_FAILED}
            text={strings.CONFIRM_VOID_TEXT}
            action={(
              <div className="bk-actions">
                <Button variant="contained" onClick={retry}>{strings.RETRY}</Button>
                <Button component={Link} to="/" variant="outlined">{commonStrings.GO_TO_HOME}</Button>
              </div>
            )}
          />
        ) : data ? (
          <BookingConfirmation bookingId={data.bookingId} sessionId={sessionId} />
        ) : (
          <div role="status"><p>{checkoutStrings.CHECKING}</p><Skeleton height={260} /></div>
        )}
      </div>
    </Layout>
  )
}

export default CheckoutSession
