import React from 'react'
import { useLocation } from 'react-router-dom'
import { Stepper } from ':design-system'
import { strings } from '@/lang/flow'
import Confirmation from '@/components/BookingConfirmation'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'
import NoMatch from './NoMatch'

const BookingConfirmation = () => {
  const { state } = useLocation() as { state: { bookingId?: string, sessionId?: string, paymentChoice?: string } | null }

  if (!state?.bookingId) {
    return <NoMatch />
  }

  return (
    <Layout strict={false}>
      <div className="bk-page">
        <Stepper label={strings.CHECKOUT_PROGRESS} current={2} steps={[strings.STEP_DETAILS, strings.STEP_REVIEW, strings.STEP_DONE]} />
        <Confirmation bookingId={state.bookingId} sessionId={state.sessionId} paymentChoice={state.paymentChoice} />
      </div>
      <Footer />
    </Layout>
  )
}

export default BookingConfirmation
