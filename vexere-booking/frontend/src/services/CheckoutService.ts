import { nanoid } from 'nanoid'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import env from '@/config/env.config'
import { BookingFormFields, PersonFields } from '@/models/BookingForm'
import * as BookingService from '@/services/BookingService'
import * as StripeService from '@/services/StripeService'
import * as UserService from '@/services/UserService'
import { getQuote, PaymentChoice, splitPayment } from '@/utils/carPricing'
import { formatDateTime } from '@/utils/formatDate'
import { SearchCriteria } from '@/utils/searchQuery'

export interface CheckoutRequest {
  car: bookcarsTypes.Car
  criteria: SearchCriteria
  options: bookcarsTypes.CarOptions
  paymentChoice: PaymentChoice
  people: BookingFormFields
  user?: bookcarsTypes.User
  license?: string | null
}

export interface CheckoutResult {
  bookingId: string
  sessionId: string
  /** Set when a Stripe payment form must be shown. The booking is not confirmed until it succeeds. */
  clientSecret?: string | null
}

export type CheckoutFailure = 'conflict' | 'accountExists' | 'unknown'

/** Turn an error of the checkout API into a case the UI can recover from. */
export const getFailure = (err: unknown): CheckoutFailure => {
  const response = (err as { response?: { status?: number, data?: unknown } })?.response
  if (response?.status === 409) {
    return 'conflict'
  }
  if (response?.status === 400 && /account already exists/i.test(String(response.data))) {
    return 'accountExists'
  }
  return 'unknown'
}

const toDriver = ({ fullName, email, phone, birthDate }: PersonFields) => ({
  fullName: fullName.trim(),
  email: email.trim(),
  phone: phone.trim(),
  birthDate,
})

/**
 * One pay-later attempt keeps one session ID, so that the backend can recognise a retry after a timeout.
 * Changing anything in the booking starts another attempt.
 */
let payLaterAttempt = { signature: '', sessionId: '' }

const getPayLaterSessionId = (signature: string) => {
  if (payLaterAttempt.signature !== signature) {
    payLaterAttempt = { signature, sessionId: nanoid() }
  }
  return payLaterAttempt.sessionId
}

export const placeBooking = async ({ car, criteria, options, paymentChoice, people, user, license }: CheckoutRequest): Promise<CheckoutResult> => {
  const quote = getQuote(car, criteria.from, criteria.to, options)
  const payLater = paymentChoice === 'payLater'
  // Payments are always made in the base currency, displayed conversions are estimates
  const amount = payLater ? Number(quote.total.toFixed(2)) : splitPayment(quote, paymentChoice).now

  const driver: bookcarsTypes.User | undefined = user
    ? undefined
    : { ...toDriver(people.driver), language: UserService.getLanguage(), license: license || undefined }

  const booking: bookcarsTypes.Booking = {
    ...options,
    supplier: car.supplier._id as string,
    car: car._id,
    driver: user?._id,
    pickupLocation: criteria.pickupLocationId,
    dropOffLocation: criteria.dropOffLocationId,
    from: criteria.from,
    to: criteria.to,
    status: bookcarsTypes.BookingStatus.Pending,
    price: amount,
    isDeposit: paymentChoice === 'payDeposit',
    isPayedInFull: paymentChoice === 'payInFull',
  }

  const additionalDriver = options.additionalDriver
    ? toDriver(people.additionalDriver) as bookcarsTypes.AdditionalDriver
    : undefined

  let sessionId: string
  let customerId: string | undefined
  let clientSecret: string | null | undefined

  if (payLater) {
    sessionId = getPayLaterSessionId(JSON.stringify([booking, driver, additionalDriver]))
  } else if (env.PAYMENT_GATEWAY === bookcarsTypes.PaymentGateway.Stripe) {
    const session = await StripeService.createCheckoutSession({
      amount,
      currency: env.BASE_CURRENCY,
      locale: UserService.getLanguage(),
      receiptEmail: (user?.email ?? driver?.email) as string,
      customerName: (user?.fullName ?? driver?.fullName) as string,
      name: bookcarsHelper.truncateString(`${env.WEBSITE_NAME} - ${car.name}`, StripeService.ORDER_NAME_MAX_LENGTH),
      description: bookcarsHelper.truncateString(
        `${car.name} - ${formatDateTime(criteria.from)} - ${formatDateTime(criteria.to)}`,
        StripeService.ORDER_DESCRIPTION_MAX_LENGTH,
      ),
    })
    sessionId = session.sessionId as string
    customerId = session.customerId
    clientSecret = session.clientSecret
  } else {
    sessionId = nanoid()
  }

  const { bookingId } = await BookingService.checkout({
    driver,
    booking,
    additionalDriver,
    payLater,
    sessionId,
    customerId,
    payPal: !payLater && env.PAYMENT_GATEWAY === bookcarsTypes.PaymentGateway.PayPal,
  })

  return { bookingId, sessionId, clientSecret }
}
