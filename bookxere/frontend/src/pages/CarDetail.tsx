import React, { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Button, Dialog, DialogContent, DialogTitle } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { Alert, Card, DetailList, ErrorState, Skeleton, StatusBadge } from ':design-system'
import env from '@/config/env.config'
import { strings as carStrings } from '@/lang/cars'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import { checkAvailability } from '@/services/AvailabilityService'
import * as CarService from '@/services/CarService'
import * as LocationService from '@/services/LocationService'
import * as UserService from '@/services/UserService'
import { CAR_OPTIONS, getDeposit, getOptionPrice, getQuote } from '@/utils/carPricing'
import * as helper from '@/utils/helper'
import { optionLabels } from '@/utils/optionLabels'
import { buildCarUrl, buildSearchParams, parseCarId, parseCriteria, SearchCriteria } from '@/utils/searchQuery'
import { useMoney } from '@/utils/useMoney'
import { useRequest } from '@/utils/useRequest'
import BookingSummary from '@/components/BookingSummary'
import CarSpecs from '@/components/CarSpecs'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'
import SearchForm from '@/components/SearchForm'
import NoMatch from './NoMatch'

const loadAvailability = async (car: bookcarsTypes.Car, criteria: SearchCriteria) => {
  const [status, pickupLocation, dropOffLocation] = await Promise.all([
    checkAvailability(car, criteria),
    LocationService.getLocation(criteria.pickupLocationId),
    LocationService.getLocation(criteria.dropOffLocationId),
  ])
  return { status, pickupLocation, dropOffLocation }
}

const CarDetail = () => {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [periodOpen, setPeriodOpen] = useState(false)
  const money = useMoney()

  const carId = parseCarId(params)
  const criteria = parseCriteria(params)

  const carRequest = useRequest(carId, () => CarService.getCar(carId!))
  const car = carRequest.data

  const availability = useRequest(
    car && criteria ? params.toString() : null,
    () => loadAvailability(car!, criteria!),
  )

  if (!carId || (!carRequest.loading && !carRequest.error && !car)) {
    return <NoMatch />
  }

  const periodForm = (
    <SearchForm
      pickupLocation={criteria?.pickupLocationId}
      dropOffLocation={criteria?.dropOffLocationId}
      from={criteria?.from}
      to={criteria?.to}
      submitLabel={strings.CHECK_AVAILABILITY}
      onCancel={criteria ? () => setPeriodOpen(false) : undefined}
      onSearch={(value) => {
        setPeriodOpen(false)
        navigate(buildCarUrl('/car', carId, value), { replace: true })
      }}
    />
  )

  return (
    <Layout strict={false}>
      <div className="bk-page">
        {carRequest.error ? (
          <ErrorState
            title={strings.ERROR_TITLE}
            text={strings.ERROR_TEXT}
            action={<Button variant="contained" onClick={carRequest.retry}>{strings.RETRY}</Button>}
          />
        ) : !car ? (
          <div className="bk-stack" aria-busy="true"><Skeleton height={40} width="50%" /><Skeleton height={320} /></div>
        ) : (
          <>
            {criteria && <Link to={`/search?${buildSearchParams(criteria)}`} className="bk-back">{`← ${strings.OTHER_CARS}`}</Link>}
            <div className="bk-columns bk-columns--summary">
              <div className="bk-stack">
                <Card>
                  <h1 className="bk-title">{car.name}</h1>
                  {!env.HIDE_SUPPLIERS && <p className="bk-muted">{`${commonStrings.SUPPLIER}: ${car.supplier.fullName}`}</p>}
                  <img src={bookcarsHelper.joinURL(env.CDN_CARS, car.image)} alt={car.name} className="bk-hero-img" />
                  <CarSpecs car={car} />
                </Card>

                <Card title={strings.CONDITIONS}>
                  <DetailList
                    items={[
                      { label: carStrings.MILEAGE, value: helper.getMileage(car.mileage, UserService.getLanguage()) },
                      { label: carStrings.FUEL_POLICY, value: helper.getFuelPolicyTooltip(car.fuelPolicy) },
                      { label: strings.MINIMUM_AGE, value: `${car.minimumAge} ${strings.YEARS}` },
                      { label: strings.LICENSE, value: car.supplier.licenseRequired ? strings.LICENSE_REQUIRED : strings.LICENSE_AT_PICK_UP },
                      { label: carStrings.DEPOSIT, value: money.format(getDeposit(car)) },
                    ]}
                  />
                </Card>

                <Card title={strings.EXTRAS}>
                  <dl className="ds-price">
                    {CAR_OPTIONS.map(({ key, perDay }) => {
                      const price = getOptionPrice(car, key)
                      return (
                        <div className="ds-price__row" key={key}>
                          <dt>{optionLabels()[key]}</dt>
                          <dd>
                            {price === null
                              ? strings.NOT_OFFERED
                              : price === 0
                                ? strings.FREE
                                : `+${money.format(price)}${perDay ? commonStrings.DAILY : `/${strings.PER_BOOKING}`}`}
                          </dd>
                        </div>
                      )
                    })}
                  </dl>
                </Card>
              </div>

              <aside className="bk-sticky" aria-label={strings.AVAILABILITY}>
                <Card title={strings.AVAILABILITY}>
                  {!criteria ? (
                    <div className="bk-search-box bk-search-box--narrow">{periodForm}</div>
                  ) : availability.error ? (
                    <ErrorState
                      title={strings.ERROR_TITLE}
                      text={strings.ERROR_TEXT}
                      action={<Button variant="contained" onClick={availability.retry}>{strings.RETRY}</Button>}
                    />
                  ) : !availability.data ? (
                    <div className="bk-stack" aria-busy="true"><Skeleton height={28} /><Skeleton height={180} /></div>
                  ) : (
                    <div className="bk-stack">
                      {availability.data.status === 'available'
                        ? <div role="status"><StatusBadge tone="success">{strings.AVAILABLE}</StatusBadge></div>
                        : (
                          <Alert tone="warning" title={availability.data.status === 'comingSoon' ? carStrings.COMING_SOON : strings.NOT_AVAILABLE}>
                            {availability.data.status === 'comingSoon' ? strings.COMING_SOON_TEXT : strings.NOT_AVAILABLE_TEXT}
                          </Alert>
                        )}
                      <BookingSummary
                        car={car}
                        criteria={criteria}
                        pickupLocation={availability.data.pickupLocation}
                        dropOffLocation={availability.data.dropOffLocation}
                        quote={getQuote(car, criteria.from, criteria.to)}
                      />
                      {availability.data.status === 'available'
                        ? <Button component={Link} to={buildCarUrl('/checkout', car._id, criteria)} variant="contained" fullWidth>{strings.CONTINUE_BOOKING}</Button>
                        : <Button component={Link} to={`/search?${buildSearchParams(criteria)}`} variant="contained" fullWidth>{strings.OTHER_CARS}</Button>}
                      <Button variant="outlined" fullWidth onClick={() => setPeriodOpen(true)}>{strings.CHANGE_PERIOD}</Button>
                    </div>
                  )}
                </Card>
              </aside>
            </div>
          </>
        )}
      </div>

      <Dialog open={periodOpen} onClose={() => setPeriodOpen(false)} maxWidth="lg" fullWidth>
        <DialogTitle>{strings.CHANGE_PERIOD}</DialogTitle>
        <DialogContent><div className="bk-search-box bk-search-box--plain">{periodForm}</div></DialogContent>
      </Dialog>

      <Footer />
    </Layout>
  )
}

export default CarDetail
