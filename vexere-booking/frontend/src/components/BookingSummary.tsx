import React from 'react'
import * as bookcarsTypes from ':bookcars-types'
import { DetailList, PriceBreakdown, PriceLine } from ':design-system'
import env from '@/config/env.config'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as UserService from '@/services/UserService'
import { optionLabels } from '@/utils/optionLabels'
import { PaymentChoice, Quote, splitPayment } from '@/utils/carPricing'
import { formatDateTime } from '@/utils/formatDate'
import * as helper from '@/utils/helper'
import { SearchCriteria } from '@/utils/searchQuery'
import { useMoney } from '@/utils/useMoney'

interface BookingSummaryProps {
  car: bookcarsTypes.Car
  criteria: SearchCriteria
  pickupLocation: bookcarsTypes.Location
  dropOffLocation: bookcarsTypes.Location
  quote: Quote
  /** When known, shows what is paid now and at pick-up. */
  paymentChoice?: PaymentChoice
}

const BookingSummary = ({ car, criteria, pickupLocation, dropOffLocation, quote, paymentChoice }: BookingSummaryProps) => {
  const money = useMoney()
  const days = helper.getDaysShort(UserService.getLanguage(), quote.days)
  const payment = paymentChoice && splitPayment(quote, paymentChoice)

  const lines: PriceLine[] = [
    { label: `${strings.RENTAL} (${days})`, value: money.format(quote.rental) },
    ...quote.extras.map(({ key, price }) => ({ label: optionLabels()[key], value: price === 0 ? strings.FREE : money.format(price) })),
  ]

  return (
    <div className="bk-stack">
      <DetailList
        items={[
          { label: commonStrings.PICK_UP_LOCATION, value: `${pickupLocation.name} · ${formatDateTime(criteria.from)}` },
          { label: commonStrings.DROP_OFF_LOCATION, value: `${dropOffLocation.name} · ${formatDateTime(criteria.to)}` },
          ...(env.HIDE_SUPPLIERS ? [] : [{ label: commonStrings.SUPPLIER, value: car.supplier.fullName }]),
        ]}
      />
      <PriceBreakdown
        lines={lines}
        total={{ label: strings.TOTAL, value: money.format(quote.total) }}
        note={strings.PRICE_CHECK_NOTE}
      />
      {(quote.deposit > 0 || payment) && (
        <dl className="ds-price">
          {quote.deposit > 0 && <div className="ds-price__row"><dt>{strings.REFUNDABLE_DEPOSIT}</dt><dd>{money.format(quote.deposit)}</dd></div>}
          {payment && (
            <>
              <div className="ds-price__row"><dt>{strings.PAY_NOW}</dt><dd><strong>{money.format(payment.now)}</strong></dd></div>
              <div className="ds-price__row"><dt>{strings.PAY_AT_PICK_UP}</dt><dd><strong>{money.format(payment.atPickUp)}</strong></dd></div>
            </>
          )}
        </dl>
      )}
      {quote.deposit > 0 && <p className="ds-price__note">{strings.DEPOSIT_NOTE}</p>}
      {money.converted && <p className="ds-price__note">{`${strings.ESTIMATED_CURRENCY} ${env.BASE_CURRENCY}.`}</p>}
    </div>
  )
}

export default BookingSummary
