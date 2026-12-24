import React, { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Button, Checkbox, CircularProgress, FormControlLabel, FormHelperText } from '@mui/material'
import { EmbeddedCheckout, EmbeddedCheckoutProvider } from '@stripe/react-stripe-js'
import { loadStripe } from '@stripe/stripe-js'
import { PayPalButtons } from '@paypal/react-paypal-js'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { Alert, Card, DetailList, ErrorState, Skeleton, Stepper } from ':design-system'
import env from '@/config/env.config'
import { RecaptchaContextType, useRecaptchaContext } from '@/context/RecaptchaContext'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as checkoutStrings } from '@/lang/checkout'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import { strings as headerStrings } from '@/lang/header'
import { BookingFormFields, createBookingSchema, EMPTY_PERSON } from '@/models/BookingForm'
import { Availability, checkAvailability } from '@/services/AvailabilityService'
import * as BookingService from '@/services/BookingService'
import * as CarService from '@/services/CarService'
import { CheckoutFailure, CheckoutResult, getFailure, placeBooking } from '@/services/CheckoutService'
import * as LocationService from '@/services/LocationService'
import * as PayPalService from '@/services/PayPalService'
import * as UserService from '@/services/UserService'
import { track } from '@/utils/analytics'
import { getDefaultOptions, getQuote, PaymentChoice, splitPayment } from '@/utils/carPricing'
import { onlinePaymentEnabled } from '@/utils/features'
import { formatDateTime } from '@/utils/formatDate'
import * as helper from '@/utils/helper'
import { optionLabels } from '@/utils/optionLabels'
import { buildCarUrl, buildSearchParams, parseCarId, parseCriteria, SearchCriteria } from '@/utils/searchQuery'
import { useRequest } from '@/utils/useRequest'
import BookingSummary from '@/components/BookingSummary'
import DriverLicense from '@/components/DriverLicense'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'
import OptionSelector from '@/components/OptionSelector'
import PaymentMethod from '@/components/PaymentMethod'
import PersonFields from '@/components/PersonFields'
import SocialLogin from '@/components/SocialLogin'
import Unauthorized from '@/components/Unauthorized'
import NoMatch from './NoMatch'

const isStripe = env.PAYMENT_GATEWAY === bookcarsTypes.PaymentGateway.Stripe

// Outside of the component, so that Stripe is not loaded again on every render
const stripePromise = isStripe && onlinePaymentEnabled ? loadStripe(env.STRIPE_PUBLISHABLE_KEY) : null

const getPaymentChoices = (car: bookcarsTypes.Car): PaymentChoice[] => [
  ...(car.supplier.payLater ? ['payLater' as const] : []),
  ...(onlinePaymentEnabled && car.deposit > 0 ? ['payDeposit' as const, 'payOnline' as const] : []),
  ...(onlinePaymentEnabled ? ['payInFull' as const] : []),
]

interface CheckoutFlowProps {
  car: bookcarsTypes.Car
  criteria: SearchCriteria
  pickupLocation: bookcarsTypes.Location
  dropOffLocation: bookcarsTypes.Location
  availability: Availability
  user?: bookcarsTypes.User
}

const CheckoutFlow = ({ car: initialCar, criteria, pickupLocation, dropOffLocation, availability, user }: CheckoutFlowProps) => {
  const navigate = useNavigate()
  const { reCaptchaLoaded, generateReCaptchaToken } = useRecaptchaContext() as RecaptchaContextType

  const [car, setCar] = useState(initialCar)
  const [reviewing, setReviewing] = useState(false)
  const [options, setOptions] = useState(() => getDefaultOptions(initialCar))
  const paymentChoices = getPaymentChoices(car)
  const [paymentChoice, setPaymentChoice] = useState<PaymentChoice | undefined>(paymentChoices[0])
  const [license, setLicense] = useState<string | null>(user?.license || null)
  const [licenseError, setLicenseError] = useState(false)
  const [tosAccepted, setTosAccepted] = useState(false)
  const [tosError, setTosError] = useState(false)
  const [recaptchaError, setRecaptchaError] = useState(false)
  const [priceChanged, setPriceChanged] = useState(false)
  const [failure, setFailure] = useState<CheckoutFailure | null>(availability === 'available' ? null : 'conflict')
  const [paymentFailed, setPaymentFailed] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [pendingPayment, setPendingPayment] = useState<CheckoutResult>()
  const submittingRef = useRef(false)
  const headingRef = useRef<HTMLHeadingElement>(null)

  const form = useForm<BookingFormFields>({
    resolver: zodResolver(createBookingSchema(car.minimumAge, !user, !!options.additionalDriver)) as any,
    mode: 'onTouched',
    defaultValues: { driver: EMPTY_PERSON, additionalDriver: EMPTY_PERSON },
  })

  const quote = getQuote(car, criteria.from, criteria.to, options)
  const checkoutUrl = buildCarUrl('/checkout', car._id, criteria)

  useEffect(() => {
    track('booking_started', { rental_days: bookcarsHelper.days(criteria.from, criteria.to), car_range: initialCar.range })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const goToStep = (review: boolean) => {
    setReviewing(review)
    window.scrollTo(0, 0)
    setTimeout(() => headingRef.current?.focus(), 0)
  }

  const handleDetails = () => {
    if (car.supplier.licenseRequired && !license) {
      setLicenseError(true)
      return
    }
    track('checkout_started', { rental_days: quote.days })
    goToStep(true)
  }

  const openConfirmation = ({ bookingId, sessionId }: CheckoutResult) => {
    // The session ID gives access to the booking of a guest: it stays out of the URL
    navigate('/booking-confirmation', { replace: true, state: { bookingId, sessionId, paymentChoice } })
  }

  const handlePlaceBooking = async () => {
    // A ref, because two clicks can happen before the disabled state is rendered
    if (submittingRef.current || !paymentChoice) {
      return
    }
    if (!user && !tosAccepted) {
      setTosError(true)
      return
    }

    submittingRef.current = true
    setSubmitting(true)
    setFailure(null)
    setPriceChanged(false)
    setPaymentFailed(false)
    setRecaptchaError(false)

    try {
      if (env.RECAPTCHA_ENABLED) {
        const token = reCaptchaLoaded ? await generateReCaptchaToken() : ''
        if (!token || !(await helper.verifyReCaptcha(token))) {
          setRecaptchaError(true)
          return
        }
      }

      // The backend stores its own price: never let the customer accept an outdated one
      const latestCar = await CarService.getCar(car._id)
      const latestQuote = getQuote(latestCar, criteria.from, criteria.to, options)
      if (latestQuote.total !== quote.total || latestQuote.deposit !== quote.deposit) {
        setCar(latestCar)
        setPriceChanged(true)
        return
      }

      track('payment_attempted', { payment_choice: paymentChoice })
      const result = await placeBooking({ car, criteria, options, paymentChoice, people: form.getValues(), user, license })

      if (paymentChoice === 'payLater') {
        openConfirmation(result)
      } else {
        setPendingPayment(result)
      }
    } catch (err) {
      console.error(err)
      setFailure(getFailure(err))
    } finally {
      submittingRef.current = false
      setSubmitting(false)
    }
  }

  const handleCancel = async () => {
    try {
      if (pendingPayment) {
        // Otherwise the temporary booking is deleted later by a TTL index
        await BookingService.deleteTempBooking(pendingPayment.bookingId, pendingPayment.sessionId)
      }
      if (!user && license) {
        await UserService.deleteTempLicense(license)
      }
    } catch (err) {
      console.error(err)
    } finally {
      navigate(buildCarUrl('/car', car._id, criteria))
    }
  }

  const otherCars = <Button component={Link} to={`/search?${buildSearchParams(criteria)}`} variant="contained">{strings.OTHER_CARS}</Button>
  const selectedOptions = quote.extras.map(({ key }) => optionLabels()[key]).join(', ')

  if (failure === 'conflict') {
    return (
      <Alert tone="warning" title={submitting || reviewing ? strings.CONFLICT_TITLE : strings.NOT_AVAILABLE} action={otherCars}>
        {reviewing ? strings.CONFLICT_TEXT : strings.NOT_AVAILABLE_TEXT}
      </Alert>
    )
  }

  return (
    <>
      <Stepper label={strings.CHECKOUT_PROGRESS} current={reviewing ? 1 : 0} steps={[strings.STEP_DETAILS, strings.STEP_REVIEW, strings.STEP_DONE]} />
      <div className="bk-columns bk-columns--summary">
        <div className="bk-stack">
          <h1 ref={headingRef} tabIndex={-1} className="bk-title">{reviewing ? strings.STEP_REVIEW : checkoutStrings.BOOKING_HEADING}</h1>

          {!reviewing ? (
            <form onSubmit={form.handleSubmit(handleDetails)} noValidate className="bk-stack">
              <Card title={strings.EXTRAS}>
                <OptionSelector car={car} value={options} onChange={setOptions} />
              </Card>

              <Card title={strings.CONTACT_AND_DRIVER}>
                {user ? (
                  <DetailList items={[
                    { label: strings.SIGNED_IN_AS, value: user.fullName },
                    { label: commonStrings.EMAIL, value: user.email },
                    ...(user.phone ? [{ label: commonStrings.PHONE, value: user.phone }] : []),
                  ]}
                  />
                ) : (
                  <>
                    <PersonFields form={form} name="driver" />
                    <SocialLogin reloadPage />
                  </>
                )}
              </Card>

              {options.additionalDriver && (
                <Card title={optionLabels().additionalDriver}>
                  <PersonFields form={form} name="additionalDriver" />
                </Card>
              )}

              {car.supplier.licenseRequired && (
                <Card title={commonStrings.DRIVER_LICENSE}>
                  <DriverLicense
                    user={user}
                    variant="outlined"
                    onUpload={(filename) => {
                      setLicense(filename)
                      setLicenseError(!filename)
                    }}
                    onDelete={() => setLicense(null)}
                  />
                  {licenseError && <FormHelperText error role="alert">{checkoutStrings.LICENSE_REQUIRED}</FormHelperText>}
                </Card>
              )}

              <Button type="submit" variant="contained" size="large">{strings.CONTINUE}</Button>
            </form>
          ) : (
            <>
              <Card title={strings.CONTACT_AND_DRIVER}>
                <DetailList items={[
                  { label: commonStrings.FULL_NAME, value: user?.fullName ?? form.getValues('driver.fullName') },
                  { label: commonStrings.EMAIL, value: user?.email ?? form.getValues('driver.email') },
                  { label: commonStrings.PHONE, value: (user ? user.phone : form.getValues('driver.phone')) || '—' },
                  { label: strings.EXTRAS, value: selectedOptions || '—' },
                  ...(options.additionalDriver ? [{ label: optionLabels().additionalDriver, value: form.getValues('additionalDriver.fullName') }] : []),
                ]}
                />
                {!pendingPayment && <Button variant="outlined" onClick={() => goToStep(false)} disabled={submitting} className="bk-edit">{strings.BACK_TO_DETAILS}</Button>}
              </Card>

              <Card title={checkoutStrings.PAYMENT_OPTIONS}>
                <PaymentMethod choices={paymentChoices} value={paymentChoice} disabled={submitting || !!pendingPayment} onChange={setPaymentChoice} />
              </Card>

              <Card title={strings.CONDITIONS}>
                <DetailList items={[
                  { label: strings.CANCEL_POLICY, value: options.cancellation ? strings.CANCEL_INCLUDED : strings.CANCEL_NOT_INCLUDED },
                  { label: checkoutStrings.PICK_UP_CHECKLIST_ARRIVE_ON_TIME_TITLE, value: checkoutStrings.PICK_UP_CHECKLIST_ARRIVE_ON_TIME_CONTENT },
                  { label: checkoutStrings.PICK_UP_CHECKLIST_DOCUMENTS_TITLE, value: checkoutStrings.PICK_UP_CHECKLIST_DOCUMENTS_CONTENT },
                ]}
                />
                {!user && (
                  <div className="bk-tos">
                    <FormControlLabel
                      control={(
                        <Checkbox
                          checked={tosAccepted}
                          onChange={(_e, checked) => {
                            setTosAccepted(checked)
                            setTosError(false)
                          }}
                        />
                      )}
                      label={commonStrings.TOS}
                    />
                    <Link to="/tos" target="_blank">{headerStrings.TOS}</Link>
                    {tosError && <FormHelperText error role="alert">{commonStrings.TOS_ERROR}</FormHelperText>}
                  </div>
                )}
              </Card>

              {priceChanged && <Alert tone="warning">{strings.PRICE_CHANGED}</Alert>}
              {recaptchaError && <Alert tone="danger">{commonStrings.RECAPTCHA_ERROR}</Alert>}
              {paymentFailed && <Alert tone="danger">{checkoutStrings.PAYMENT_FAILED}</Alert>}
              {failure === 'unknown' && <Alert tone="danger" title={strings.CHECKOUT_FAILED}>{strings.CHECKOUT_RETRY}</Alert>}
              {failure === 'accountExists' && (
                <Alert
                  tone="danger"
                  title={strings.CHECKOUT_FAILED}
                  action={<Button component={Link} to={`/sign-in?next=${encodeURIComponent(checkoutUrl)}`} variant="contained">{headerStrings.SIGN_IN}</Button>}
                >
                  {strings.ACCOUNT_EXISTS}
                </Alert>
              )}

              {pendingPayment?.clientSecret && (
                <EmbeddedCheckoutProvider stripe={stripePromise} options={{ clientSecret: pendingPayment.clientSecret }}>
                  <EmbeddedCheckout />
                </EmbeddedCheckoutProvider>
              )}

              {pendingPayment && !isStripe && (
                <PayPalButtons
                  createOrder={() => PayPalService.createOrder(
                    pendingPayment.bookingId,
                    splitPayment(quote, paymentChoice!).now,
                    env.BASE_CURRENCY,
                    bookcarsHelper.truncateString(car.name, PayPalService.ORDER_NAME_MAX_LENGTH),
                    bookcarsHelper.truncateString(`${car.name} - ${formatDateTime(criteria.from)} - ${formatDateTime(criteria.to)}`, PayPalService.ORDER_DESCRIPTION_MAX_LENGTH),
                  )}
                  onApprove={async (data, actions) => {
                    try {
                      await actions.order?.capture()
                      const status = await PayPalService.checkOrder(pendingPayment.bookingId, data.orderID)
                      if (status === 200) {
                        openConfirmation(pendingPayment)
                      } else {
                        setPaymentFailed(true)
                      }
                    } catch (err) {
                      console.error(err)
                      setPaymentFailed(true)
                    }
                  }}
                  onError={() => setPaymentFailed(true)}
                />
              )}

              {!pendingPayment && (
                <Button variant="contained" size="large" onClick={handlePlaceBooking} disabled={submitting || !paymentChoice} aria-busy={submitting}>
                  {submitting
                    ? <CircularProgress color="inherit" size={24} aria-label={commonStrings.PLEASE_WAIT} />
                    : paymentChoice === 'payLater' ? strings.PLACE_BOOKING : strings.GO_TO_PAYMENT}
                </Button>
              )}
            </>
          )}
          <Button variant="text" onClick={handleCancel} disabled={submitting}>{commonStrings.CANCEL}</Button>
        </div>

        <aside className="bk-sticky" aria-label={strings.BOOKING_SUMMARY}>
          <Card title={car.name}>
            <BookingSummary
              car={car}
              criteria={criteria}
              pickupLocation={pickupLocation}
              dropOffLocation={dropOffLocation}
              quote={quote}
              paymentChoice={reviewing ? paymentChoice : undefined}
            />
          </Card>
        </aside>
      </div>
    </>
  )
}

const loadCheckout = async (carId: string, criteria: SearchCriteria) => {
  const car = await CarService.getCar(carId)
  const [availability, pickupLocation, dropOffLocation] = await Promise.all([
    checkAvailability(car, criteria),
    LocationService.getLocation(criteria.pickupLocationId),
    LocationService.getLocation(criteria.dropOffLocationId),
  ])
  return { car, availability, pickupLocation, dropOffLocation }
}

const Checkout = () => {
  const [params] = useSearchParams()
  const { user, userLoaded } = useUserContext() as UserContextType
  const carId = parseCarId(params)
  const criteria = parseCriteria(params)

  const request = useRequest(
    carId && criteria && userLoaded ? params.toString() : null,
    () => loadCheckout(carId!, criteria!),
  )

  if (!carId || !criteria) {
    return <NoMatch />
  }

  return (
    <Layout strict={false}>
      <div className="bk-page">
        {user?.blacklisted ? (
          <Unauthorized />
        ) : request.error ? (
          <ErrorState
            title={strings.ERROR_TITLE}
            text={strings.ERROR_TEXT}
            action={<Button variant="contained" onClick={request.retry}>{strings.RETRY}</Button>}
          />
        ) : request.data ? (
          <CheckoutFlow key={user?._id ?? 'guest'} {...request.data} criteria={criteria} user={user ?? undefined} />
        ) : (
          <div className="bk-stack" aria-busy="true"><Skeleton height={32} /><Skeleton height={360} /></div>
        )}
      </div>
      <Footer />
    </Layout>
  )
}

export default Checkout
