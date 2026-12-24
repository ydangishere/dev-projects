import React from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { StatusBadge } from ':design-system'
import env from '@/config/env.config'
import { strings as carStrings } from '@/lang/cars'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as UserService from '@/services/UserService'
import * as helper from '@/utils/helper'
import { getOptionPrice, getQuote } from '@/utils/carPricing'
import { buildCarUrl, SearchCriteria } from '@/utils/searchQuery'
import { useMoney } from '@/utils/useMoney'
import CarSpecs from '@/components/CarSpecs'

interface ListingCardProps {
  car: bookcarsTypes.Car
  criteria: SearchCriteria
  onSelect: () => void
}

const ListingCard = ({ car, criteria, onSelect }: ListingCardProps) => {
  const money = useMoney()
  const quote = getQuote(car, criteria.from, criteria.to)
  const cancellation = getOptionPrice(car, 'cancellation')

  return (
    <article className="bk-listing ds-card">
      <img src={bookcarsHelper.joinURL(env.CDN_CARS, car.image)} alt={car.name} className="bk-listing__img" loading="lazy" />

      <div className="bk-listing__body">
        <h2>{car.name}</h2>
        {!env.HIDE_SUPPLIERS && <p className="bk-muted">{car.supplier.fullName}</p>}
        {!!car.rating && car.rating >= 1 && <p>{`${strings.RATING}: ${car.rating.toFixed(1)}/5`}</p>}
        <CarSpecs car={car} />
        <ul className="bk-terms">
          <li>
            {`${carStrings.CANCELLATION}: ${cancellation === null
              ? strings.NOT_OFFERED
              : cancellation === 0
                ? strings.FREE
                : `+${money.format(cancellation)}/${strings.PER_BOOKING}`}`}
          </li>
          <li>{`${carStrings.FUEL_POLICY}: ${helper.getFuelPolicy(car.fuelPolicy)}`}</li>
          {quote.deposit > 0 && <li>{`${carStrings.DEPOSIT}: ${money.format(quote.deposit)}`}</li>}
        </ul>
      </div>

      <div className="bk-listing__price">
        <span className="bk-muted">{`${strings.TOTAL_FOR} ${helper.getDaysShort(UserService.getLanguage(), quote.days)}`}</span>
        <strong>{money.format(quote.total)}</strong>
        <span className="bk-muted">{`${money.format(quote.total / quote.days)}${commonStrings.DAILY}`}</span>
        {car.comingSoon && <StatusBadge tone="neutral">{carStrings.COMING_SOON}</StatusBadge>}
        <Button
          component={Link}
          to={buildCarUrl('/car', car._id, criteria)}
          variant={car.comingSoon ? 'outlined' : 'contained'}
          onClick={onSelect}
          aria-label={`${strings.VIEW_DETAILS}: ${car.name}`}
        >
          {strings.VIEW_DETAILS}
        </Button>
      </div>
    </article>
  )
}

export default ListingCard
