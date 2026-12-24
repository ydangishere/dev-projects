import * as bookcarsTypes from ':bookcars-types'
import env from '@/config/env.config'

/** The .env.example files ship placeholders: a feature that still has one must not be offered to customers. */
export const isConfigured = (value?: string) => !!value && value !== 'undefined' && !/^X+$/.test(value) && value !== 'PAYPAL_CLIENT_ID'

export const onlinePaymentEnabled = env.PAYMENT_GATEWAY === bookcarsTypes.PaymentGateway.Stripe
  ? env.STRIPE_PUBLISHABLE_KEY.startsWith('pk_')
  : isConfigured(env.PAYPAL_CLIENT_ID)
