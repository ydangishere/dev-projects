import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'

/**
 * What the customer is looking for. It lives in the URL, so that results, listings
 * and checkout survive a reload, the back button and sharing.
 */
export interface SearchCriteria {
  pickupLocationId: string
  dropOffLocationId: string
  from: Date
  to: Date
}

/** An empty list, `false` or -1 means "no restriction". */
export interface SearchFilters {
  suppliers: string[]
  ranges: string[]
  carType: string[]
  gearbox: string[]
  mileage: string[]
  fuelPolicy: string[]
  multimedia: string[]
  aircon: boolean
  moreThanFourDoors: boolean
  deposit: number
  rating: number
  seats: number
}

export const NO_FILTERS: SearchFilters = {
  suppliers: [],
  ranges: [],
  carType: [],
  gearbox: [],
  mileage: [],
  fuelPolicy: [],
  multimedia: [],
  aircon: false,
  moreThanFourDoors: false,
  deposit: -1,
  rating: -1,
  seats: -1,
}

const OBJECT_ID = /^[\da-f]{24}$/i

/** Accepted values of the list filters. Anything else found in the URL is ignored. */
const LIST_VALUES: Record<string, string[]> = {
  ranges: Object.values(bookcarsTypes.CarRange),
  carType: Object.values(bookcarsTypes.CarType),
  gearbox: Object.values(bookcarsTypes.GearboxType),
  mileage: Object.values(bookcarsTypes.Mileage),
  fuelPolicy: Object.values(bookcarsTypes.FuelPolicy),
  multimedia: Object.values(bookcarsTypes.CarMultimedia),
}

const parseDate = (value: string | null) => {
  const date = value ? new Date(value) : null
  return date && !Number.isNaN(date.getTime()) ? date : null
}

export const parseCriteria = (params: URLSearchParams): SearchCriteria | null => {
  const pickupLocationId = params.get('pickup') ?? ''
  const dropOffLocationId = params.get('dropoff') || pickupLocationId
  const from = parseDate(params.get('from'))
  const to = parseDate(params.get('to'))

  if (!OBJECT_ID.test(pickupLocationId) || !OBJECT_ID.test(dropOffLocationId) || !from || !to || to <= from) {
    return null
  }
  return { pickupLocationId, dropOffLocationId, from, to }
}

export const parseFilters = (params: URLSearchParams): SearchFilters => {
  const list = (key: string) => (params.get(key) ?? '').split(',').filter((value) => LIST_VALUES[key].includes(value))
  const number = (key: string) => {
    const value = Number(params.get(key))
    return params.has(key) && Number.isFinite(value) && value > 0 ? value : -1
  }

  return {
    suppliers: (params.get('suppliers') ?? '').split(',').filter((value) => OBJECT_ID.test(value)),
    ranges: list('ranges'),
    carType: list('carType'),
    gearbox: list('gearbox'),
    mileage: list('mileage'),
    fuelPolicy: list('fuelPolicy'),
    multimedia: list('multimedia'),
    aircon: params.get('aircon') === '1',
    moreThanFourDoors: params.get('moreThanFourDoors') === '1',
    deposit: number('deposit'),
    rating: number('rating'),
    seats: number('seats'),
  }
}

export const parseSort = (params: URLSearchParams): bookcarsTypes.CarSort => {
  const sort = params.get('sort') as bookcarsTypes.CarSort
  return Object.values(bookcarsTypes.CarSort).includes(sort) ? sort : bookcarsTypes.CarSort.PriceAsc
}

export const parsePage = (params: URLSearchParams) => Math.max(1, Math.trunc(Number(params.get('page'))) || 1)

export const criteriaToParams = (criteria: SearchCriteria) => new URLSearchParams({
  pickup: criteria.pickupLocationId,
  dropoff: criteria.dropOffLocationId,
  from: criteria.from.toISOString(),
  to: criteria.to.toISOString(),
})

export const buildSearchParams = (
  criteria: SearchCriteria,
  filters: SearchFilters = NO_FILTERS,
  sort = bookcarsTypes.CarSort.PriceAsc,
  page = 1,
) => {
  const params = criteriaToParams(criteria)
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) {
      if (value.length > 0) {
        params.set(key, value.join(','))
      }
    } else if (value === true) {
      params.set(key, '1')
    } else if (typeof value === 'number' && value > -1) {
      params.set(key, String(value))
    }
  }
  if (sort !== bookcarsTypes.CarSort.PriceAsc) {
    params.set('sort', sort)
  }
  if (page > 1) {
    params.set('page', String(page))
  }
  return params
}

/** URL of a page that needs a car and a rental period: listing detail and checkout. */
export const buildCarUrl = (path: '/car' | '/checkout', carId: string, criteria: SearchCriteria) => {
  const params = criteriaToParams(criteria)
  params.set('car', carId)
  return `${path}?${params}`
}

export const parseCarId = (params: URLSearchParams) => {
  const id = params.get('car') ?? ''
  return OBJECT_ID.test(id) ? id : null
}

export const countFilters = (filters: SearchFilters) => Object.values(filters).filter((value) => (
  Array.isArray(value) ? value.length > 0 : value !== false && value !== -1
)).length

/** Translate the criteria and filters into the payload of the existing search API. */
export const buildCarsPayload = (criteria: SearchCriteria, filters: SearchFilters, allSupplierIds: string[]): bookcarsTypes.GetCarsPayload => ({
  pickupLocation: criteria.pickupLocationId,
  from: criteria.from,
  to: criteria.to,
  suppliers: filters.suppliers.length > 0 ? filters.suppliers : allSupplierIds,
  carType: filters.carType.length > 0 ? filters.carType : bookcarsHelper.getAllCarTypes(),
  gearbox: filters.gearbox.length > 0 ? filters.gearbox : Object.values(bookcarsTypes.GearboxType),
  mileage: filters.mileage.length > 0 ? filters.mileage : Object.values(bookcarsTypes.Mileage),
  fuelPolicy: filters.fuelPolicy.length > 0 ? filters.fuelPolicy : bookcarsHelper.getAllFuelPolicies(),
  ranges: filters.ranges.length > 0 ? filters.ranges : bookcarsHelper.getAllRanges(),
  multimedia: filters.multimedia,
  carSpecs: { aircon: filters.aircon, moreThanFourDoors: filters.moreThanFourDoors },
  deposit: filters.deposit,
  rating: filters.rating,
  seats: filters.seats,
  includeComingSoonCars: true,
})
