import { useEffect, useMemo, useState } from 'react'
import * as bookcarsHelper from ':bookcars-helper'
import env from '@/config/env.config'
import * as PaymentService from '@/services/PaymentService'
import * as UserService from '@/services/UserService'

const symbolOf = (code: string) => env.CURRENCIES.find((currency) => currency.code === code)?.symbol || code

// Converted prices are rounded to 2 decimals: converting a large amount keeps the rate precise for currencies such as VND
const SAMPLE = 1_000_000

let ratePromise: Promise<number> | undefined

const getRate = () => {
  ratePromise ??= PaymentService.convertPrice(SAMPLE).then((value) => value / SAMPLE)
  return ratePromise
}

/**
 * Format amounts of the base currency in the currency chosen by the customer.
 * Falls back to the base currency if the exchange rate cannot be loaded.
 */
export const useMoney = () => {
  const currency = PaymentService.getCurrency()
  const isBase = currency === env.BASE_CURRENCY
  const [rate, setRate] = useState<number | null>(null)

  useEffect(() => {
    let active = true
    if (!isBase) {
      getRate()
        .then((value) => {
          if (active) {
            setRate(value)
          }
        })
        .catch(() => {
          ratePromise = undefined
        })
    }
    return () => {
      active = false
    }
  }, [isBase])

  return useMemo(() => {
    const converted = !isBase && rate !== null
    const symbol = symbolOf(converted ? currency : env.BASE_CURRENCY)
    return {
      converted,
      format: (amount: number) => bookcarsHelper.formatPrice(Number((amount * (converted ? rate : 1)).toFixed(2)), symbol, UserService.getLanguage()),
    }
  }, [currency, isBase, rate])
}
