import React, { useRef, useState } from 'react'
import { Button } from '@mui/material'
import {
  DirectionsCar as FleetIcon,
  PriceCheck as PriceIcon,
  Speed as MileageIcon,
  SupportAgent as SupportIcon,
} from '@mui/icons-material'
import L from 'leaflet'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { ErrorState, Skeleton } from ':design-system'
import env from '@/config/env.config'
import { strings as flowStrings } from '@/lang/flow'
import { strings } from '@/lang/home'
import * as LocationService from '@/services/LocationService'
import * as helper from '@/utils/helper'
import { useRequest } from '@/utils/useRequest'
import FaqList from '@/components/FaqList'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'
import Map from '@/components/Map'
import SearchForm from '@/components/SearchForm'

import Maxi from '@/assets/img/maxi.png'
import Midi from '@/assets/img/midi.png'
import Mini from '@/assets/img/mini.png'

const { CarRange } = bookcarsTypes

const Home = () => {
  const searchRef = useRef<HTMLDivElement>(null)
  const [pickupLocation, setPickupLocation] = useState('')
  const [range, setRange] = useState<bookcarsTypes.CarRange>()
  const locations = useRequest('locations', LocationService.getLocationsWithPosition)

  const goToSearch = () => {
    searchRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    searchRef.current?.querySelector('input')?.focus({ preventScroll: true })
  }

  const selectLocation = (id: string) => {
    setPickupLocation(id)
    goToSearch()
  }

  const reasons = [
    { icon: <PriceIcon />, title: strings.WHY_CHARGES_TITLE, text: strings.WHY_CHARGES },
    { icon: <FleetIcon />, title: strings.WHY_FLEET_TITLE, text: strings.WHY_FLEET },
    { icon: <MileageIcon />, title: strings.WHY_MILEAGE_TITLE, text: strings.WHY_MILEAGE },
    { icon: <SupportIcon />, title: strings.WHY_SERVICE_TITLE, text: strings.WHY_SERVICE },
  ]

  const ranges = [
    { value: CarRange.Mini, image: Mini },
    { value: CarRange.Midi, image: Midi },
    { value: CarRange.Maxi, image: Maxi },
  ]

  return (
    <Layout strict={false}>
      <section className="bk-hero">
        <div className="bk-hero__inner">
          <h1>{strings.COVER}</h1>
          <p>{flowStrings.HERO_TEXT}</p>
          <div className="bk-search-box" ref={searchRef}>
            {range && (
              <p className="bk-search-range">
                {helper.getCarRange(range)}
                <Button size="small" onClick={() => setRange(undefined)}>{flowStrings.CLEAR_FILTERS}</Button>
              </p>
            )}
            <SearchForm pickupLocation={pickupLocation} ranges={range ? [range] : bookcarsHelper.getAllRanges()} />
          </div>
        </div>
      </section>

      <div className="bk-page bk-home">
        <section aria-labelledby="reasons">
          <h2 id="reasons">{strings.WHY_TITLE}</h2>
          <ul className="bk-reasons">
            {reasons.map(({ icon, title, text }) => (
              <li key={title}>{icon}<div><h3>{title}</h3><p>{text}</p></div></li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="locations">
          <h2 id="locations">{flowStrings.BROWSE_BY_LOCATION}</h2>
          {locations.error ? (
            <ErrorState
              title={flowStrings.ERROR_TITLE}
              text={flowStrings.ERROR_TEXT}
              action={<Button variant="contained" onClick={locations.retry}>{flowStrings.RETRY}</Button>}
            />
          ) : !locations.data ? (
            <Skeleton height={48} />
          ) : (
            <>
              <div className="bk-chips">
                {locations.data.map((location) => (
                  <Button key={location._id} variant="outlined" onClick={() => selectLocation(location._id)}>{location.name}</Button>
                ))}
              </div>
              <div className="bk-map">
                <Map
                  position={new L.LatLng(env.MAP_LATITUDE, env.MAP_LONGITUDE)}
                  initialZoom={env.MAP_ZOOM}
                  locations={locations.data}
                  onSelelectPickUpLocation={selectLocation}
                />
              </div>
            </>
          )}
        </section>

        <section aria-labelledby="ranges">
          <h2 id="ranges">{strings.CAR_SIZE_TITLE}</h2>
          <p className="bk-muted">{strings.CAR_SIZE_TEXT}</p>
          <div className="bk-ranges">
            {ranges.map(({ value, image }) => (
              <article key={value} className="ds-card">
                <img src={image} alt="" loading="lazy" />
                <h3>{helper.getCarRange(value)}</h3>
                <Button
                  variant="outlined"
                  fullWidth
                  aria-label={`${strings.SEARCH_FOR_CAR}: ${helper.getCarRange(value)}`}
                  onClick={() => {
                    setRange(value)
                    goToSearch()
                  }}
                >
                  {strings.SEARCH_FOR_CAR}
                </Button>
              </article>
            ))}
          </div>
        </section>

        <FaqList />
      </div>

      <Footer />
    </Layout>
  )
}

export default Home
