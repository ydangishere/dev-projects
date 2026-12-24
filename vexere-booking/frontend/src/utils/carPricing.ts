import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'

export type CarOptionKey = 'cancellation' | 'amendments' | 'theftProtection' | 'collisionDamageWaiver' | 'fullInsurance' | 'additionalDriver'

/** Options sold with a car. `perDay` mirrors calculateTotalPrice, which stays the only source of the total. */
export const CAR_OPTIONS: { key: CarOptionKey, perDay: boolean }[] = [
  { key: 'cancellation', perDay: false },
  { key: 'amendments', perDay: false },
  { key: 'theftProtection', perDay: true },
  { key: 'collisionDamageWaiver', perDay: true },
  { key: 'fullInsurance', perDay: true },
  { key: 'additionalDriver', perDay: true },
]

export type PaymentChoice = 'payLater' | 'payDeposit' | 'payOnline' | 'payInFull'

const applyRate = (car: bookcarsTypes.Car, amount: number) => amount * (1 + (car.supplier.priceChangeRate || 0) / 100)

/** Unit price of an option: null when not offered, 0 when included. */
export const getOptionPrice = (car: bookcarsTypes.Car, key: CarOptionKey) => {
  const price = Number(car[key])
  return price < 0 || Number.isNaN(price) ? null : applyRate(car, price)
}

/** Options included for free. An additional driver is never preselected: it needs that person's details. */
export const getDefaultOptions = (car: bookcarsTypes.Car): bookcarsTypes.CarOptions => ({
  cancellation: car.cancellation === 0,
  amendments: car.amendments === 0,
  theftProtection: car.theftProtection === 0,
  collisionDamageWaiver: car.collisionDamageWaiver === 0,
  fullInsurance: car.fullInsurance === 0,
  additionalDriver: false,
})

/** Deposit asked at pick-up, not part of the rental price. */
export const getDeposit = (car: bookcarsTypes.Car) => (car.deposit > 0 ? applyRate(car, car.deposit) : 0)

export const getQuote = (car: bookcarsTypes.Car, from: Date, to: Date, options?: bookcarsTypes.CarOptions) => {
  const days = bookcarsHelper.days(from, to)
  const rate = car.supplier.priceChangeRate || 0
  const extras = CAR_OPTIONS
    .filter(({ key }) => options?.[key])
    .map(({ key, perDay }) => ({ key, price: (getOptionPrice(car, key) ?? 0) * (perDay ? days : 1) }))

  return {
    days,
    rental: bookcarsHelper.calculateTotalPrice(car, from, to, rate),
    extras,
    total: bookcarsHelper.calculateTotalPrice(car, from, to, rate, options),
    deposit: getDeposit(car),
  }
}

export type Quote = ReturnType<typeof getQuote>

/** Split of the money between now and pick-up. Mirrors getPaymentAmount of the backend. */
export const splitPayment = ({ total, deposit }: Quote, choice: PaymentChoice) => {
  const now = {
    payLater: 0,
    payDeposit: deposit,
    payOnline: total,
    payInFull: total + deposit,
  }[choice]
  return { now: Number(now.toFixed(2)), atPickUp: Number((total + deposit - now).toFixed(2)) }
}
