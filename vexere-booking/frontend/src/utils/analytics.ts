import ga4 from 'react-ga4'
import env from '@/config/env.config'

/**
 * UX events of the booking journey. Parameters must never contain personal data
 * (names, emails, phones, booking or user IDs).
 */
export interface AnalyticsEvents {
  search_submitted: { rental_days: number, same_location: boolean }
  filter_applied: { filter_count: number, result_count: number }
  listing_selected: { position: number, car_range: string }
  booking_started: { rental_days: number, car_range: string }
  checkout_started: { rental_days: number }
  payment_attempted: { payment_choice: string }
  booking_confirmed: { payment_choice: string, status: string }
  booking_cancelled: { stage: 'requested' }
}

/** Sends the event to Google Analytics when it is enabled, otherwise only logs it in development. */
export const track = <E extends keyof AnalyticsEvents>(event: E, params: AnalyticsEvents[E]) => {
  if (env.GOOGLE_ANALYTICS_ENABLED) {
    const client: typeof ga4 = (ga4 as any).default || ga4
    client.event(event, params)
  } else if (!env.isProduction) {
    console.debug('[analytics]', event, params)
  }
}
