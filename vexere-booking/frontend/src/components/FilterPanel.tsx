import React from 'react'
import { Button, Checkbox, FormControlLabel, FormGroup, Radio, RadioGroup } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import env from '@/config/env.config'
import { strings as multimediaStrings } from '@/lang/car-multimedia-filter'
import { strings as ratingStrings } from '@/lang/car-rating-filter'
import { strings as seatsStrings } from '@/lang/car-seats-filter'
import { strings as specsStrings } from '@/lang/car-specs'
import { strings as carStrings } from '@/lang/cars'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as helper from '@/utils/helper'
import { countFilters, NO_FILTERS, SearchFilters } from '@/utils/searchQuery'

type ListKey = 'suppliers' | 'ranges' | 'carType' | 'gearbox' | 'mileage' | 'fuelPolicy' | 'multimedia'
type NumberKey = 'seats' | 'deposit' | 'rating'
interface Option<T> { value: T, label: string }

interface FilterPanelProps {
  filters: SearchFilters
  suppliers: bookcarsTypes.User[]
  onChange: (filters: SearchFilters) => void
}

const { CarMultimedia, GearboxType, Mileage } = bookcarsTypes

const Group = ({ title, children }: { title: string, children: React.ReactNode }) => (
  <fieldset className="bk-filter">
    <legend>{title}</legend>
    {children}
  </fieldset>
)

/** Controlled filters: the values come from the URL, this component only renders and edits them. */
const FilterPanel = ({ filters, suppliers, onChange }: FilterPanelProps) => {
  const renderList = (key: ListKey, title: string, options: Option<string>[]) => (
    <Group title={title}>
      <FormGroup>
        {options.map(({ value, label }) => (
          <FormControlLabel
            key={value}
            label={label}
            control={(
              <Checkbox
                size="small"
                checked={filters[key].includes(value)}
                onChange={(_e, checked) => onChange({
                  ...filters,
                  [key]: checked ? [...filters[key], value] : filters[key].filter((item) => item !== value),
                })}
              />
            )}
          />
        ))}
      </FormGroup>
    </Group>
  )

  const renderNumber = (key: NumberKey, title: string, options: Option<number>[]) => (
    <Group title={title}>
      <RadioGroup value={filters[key]} onChange={(_e, value) => onChange({ ...filters, [key]: Number(value) })} aria-label={title}>
        {[{ value: -1, label: commonStrings.ANY }, ...options].map(({ value, label }) => (
          <FormControlLabel key={value} value={value} label={label} control={<Radio size="small" />} />
        ))}
      </RadioGroup>
    </Group>
  )

  return (
    <div className="bk-filters">
      <Button variant="outlined" fullWidth disabled={countFilters(filters) === 0} onClick={() => onChange(NO_FILTERS)}>
        {strings.CLEAR_FILTERS}
      </Button>

      {renderList('ranges', commonStrings.TYPE, bookcarsHelper.getAllRanges().map((value) => ({ value, label: helper.getCarRange(value) })))}
      {renderNumber('seats', seatsStrings.SEATS, [
        { value: 2, label: seatsStrings.TWO },
        { value: 4, label: seatsStrings.FOUR },
        { value: 5, label: seatsStrings.FIVE },
        { value: 6, label: seatsStrings.FIVE_PLUS },
      ])}
      {renderList('gearbox', carStrings.GEARBOX, Object.values(GearboxType).map((value) => ({ value, label: helper.getGearboxType(value) })))}
      {renderList('carType', carStrings.ENGINE, bookcarsHelper.getAllCarTypes().map((value) => ({ value, label: helper.getCarType(value) })))}
      {!env.HIDE_SUPPLIERS && renderList('suppliers', commonStrings.SUPPLIER, suppliers.map((supplier) => ({ value: supplier._id as string, label: supplier.fullName })))}
      {renderNumber('deposit', strings.REFUNDABLE_DEPOSIT, [
        { value: env.DEPOSIT_FILTER_VALUE_1, label: carStrings.LESS_THAN_VALUE_1 },
        { value: env.DEPOSIT_FILTER_VALUE_2, label: carStrings.LESS_THAN_VALUE_2 },
        { value: env.DEPOSIT_FILTER_VALUE_3, label: carStrings.LESS_THAN_VALUE_3 },
      ])}
      {renderList('mileage', carStrings.MILEAGE, [
        { value: Mileage.Limited, label: carStrings.LIMITED },
        { value: Mileage.Unlimited, label: carStrings.UNLIMITED },
      ])}
      {renderList('fuelPolicy', carStrings.FUEL_POLICY, bookcarsHelper.getAllFuelPolicies().map((value) => ({ value, label: helper.getFuelPolicy(value) })))}
      <Group title={specsStrings.CAR_SPECS}>
        <FormGroup>
          <FormControlLabel
            label={specsStrings.AIRCON}
            control={<Checkbox size="small" checked={filters.aircon} onChange={(_e, aircon) => onChange({ ...filters, aircon })} />}
          />
          <FormControlLabel
            label={specsStrings.MORE_THAN_FOOR_DOORS}
            control={<Checkbox size="small" checked={filters.moreThanFourDoors} onChange={(_e, moreThanFourDoors) => onChange({ ...filters, moreThanFourDoors })} />}
          />
        </FormGroup>
      </Group>
      {renderList('multimedia', multimediaStrings.MULTIMEDIA, [
        { value: CarMultimedia.Touchscreen, label: multimediaStrings.TOUCHSCREEN },
        { value: CarMultimedia.Bluetooth, label: multimediaStrings.BLUETOOTH },
        { value: CarMultimedia.AndroidAuto, label: multimediaStrings.ANDROID_AUTO },
        { value: CarMultimedia.AppleCarPlay, label: multimediaStrings.APPLE_CAR_PLAY },
      ])}
      {renderNumber('rating', ratingStrings.RATING, [
        { value: 4, label: ratingStrings.RATING_4 },
        { value: 3, label: ratingStrings.RATING_3 },
        { value: 2, label: ratingStrings.RATING_2 },
        { value: 1, label: ratingStrings.RATING_1 },
      ])}
    </div>
  )
}

export default FilterPanel
