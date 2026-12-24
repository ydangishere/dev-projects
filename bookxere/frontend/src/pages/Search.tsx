import React, { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Button, Dialog, DialogContent, DialogTitle, Drawer, MenuItem, Pagination, TextField } from '@mui/material'
import { Edit as EditIcon, Tune as FiltersIcon } from '@mui/icons-material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { EmptyState, ErrorState, Skeleton } from ':design-system'
import env from '@/config/env.config'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as CarService from '@/services/CarService'
import * as LocationService from '@/services/LocationService'
import * as SupplierService from '@/services/SupplierService'
import { track } from '@/utils/analytics'
import { formatDateTime } from '@/utils/formatDate'
import {
  buildCarsPayload,
  buildSearchParams,
  countFilters,
  NO_FILTERS,
  parseCriteria,
  parseFilters,
  parsePage,
  parseSort,
  SearchCriteria,
  SearchFilters,
} from '@/utils/searchQuery'
import { useMoney } from '@/utils/useMoney'
import { useRequest } from '@/utils/useRequest'
import FilterPanel from '@/components/FilterPanel'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'
import ListingCard from '@/components/ListingCard'
import SearchForm from '@/components/SearchForm'

const { CarSort } = bookcarsTypes

const loadContext = async (criteria: SearchCriteria) => {
  const [suppliers, pickup, dropOff] = await Promise.all([
    SupplierService.getAllSuppliers(),
    LocationService.getLocation(criteria.pickupLocationId),
    LocationService.getLocation(criteria.dropOffLocationId),
  ])
  return { suppliers, pickup, dropOff }
}

const loadCars = async (payload: bookcarsTypes.GetCarsPayload, page: number) => {
  const data = await CarService.getCars(payload, page, env.CARS_PAGE_SIZE)
  const pageInfo = data?.[0]?.pageInfo
  return {
    cars: data?.[0]?.resultData ?? [],
    total: Array.isArray(pageInfo) && pageInfo.length > 0 ? pageInfo[0].totalRecords : 0,
  }
}

const Search = () => {
  const [params, setParams] = useSearchParams()
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const filtersChanged = useRef(false)
  const money = useMoney()

  const criteria = parseCriteria(params)
  const filters = parseFilters(params)
  const sort = parseSort(params)
  const page = parsePage(params)
  const filterCount = countFilters(filters)

  const context = useRequest(
    criteria && `${criteria.pickupLocationId}-${criteria.dropOffLocationId}`,
    () => loadContext(criteria!),
  )

  const supplierIds = bookcarsHelper.flattenSuppliers(context.data?.suppliers ?? [])
  const results = useRequest(
    criteria && context.data ? params.toString() : null,
    () => loadCars({ ...buildCarsPayload(criteria!, filters, supplierIds), sort }, page),
  )

  useEffect(() => {
    if (results.data && filtersChanged.current) {
      filtersChanged.current = false
      track('filter_applied', { filter_count: filterCount, result_count: results.data.total })
    }
  }, [results.data, filterCount])

  if (!criteria) {
    return (
      <Layout strict={false}>
        <div className="bk-page">
          <h1>{strings.INVALID_SEARCH_TITLE}</h1>
          <p className="bk-muted">{strings.INVALID_SEARCH_TEXT}</p>
          <div className="bk-search-box"><SearchForm /></div>
        </div>
      </Layout>
    )
  }

  const updateFilters = (value: SearchFilters) => {
    filtersChanged.current = true
    setParams(buildSearchParams(criteria, value, sort), { replace: true, preventScrollReset: true })
  }

  const error = context.error || results.error
  const loading = context.loading || results.loading
  const pageCount = Math.ceil((results.data?.total ?? 0) / env.CARS_PAGE_SIZE)
  const filterPanel = <FilterPanel filters={filters} suppliers={context.data?.suppliers ?? []} onChange={updateFilters} />

  return (
    <Layout strict={false}>
      <div className="bk-page">
        <div className="bk-search-summary ds-card">
          <div>
            <h1>{`${strings.RESULTS_TITLE} ${context.data?.pickup.name ?? '…'}`}</h1>
            <p className="bk-muted">
              {`${formatDateTime(criteria.from)} → ${formatDateTime(criteria.to)}`}
              {context.data && criteria.dropOffLocationId !== criteria.pickupLocationId && ` · ${commonStrings.DROP_OFF_LOCATION}: ${context.data.dropOff.name}`}
            </p>
          </div>
          <Button variant="outlined" startIcon={<EditIcon />} onClick={() => setSearchOpen(true)}>{strings.EDIT_SEARCH}</Button>
        </div>

        <div className="bk-columns bk-columns--filters">
          <aside className="bk-filters-aside" aria-label={strings.FILTERS}>
            <h2>{strings.FILTERS}</h2>
            {filterPanel}
          </aside>

          <section aria-label={strings.RESULTS_TITLE}>
            <div className="bk-toolbar">
              <p role="status">{loading ? commonStrings.LOADING : `${results.data?.total ?? 0} ${strings.RESULTS_COUNT}`}</p>
              <Button variant="outlined" startIcon={<FiltersIcon />} className="bk-filters-button" onClick={() => setFiltersOpen(true)}>
                {filterCount > 0 ? `${strings.FILTERS} (${filterCount})` : strings.FILTERS}
              </Button>
              <TextField
                select
                size="small"
                label={strings.SORT}
                value={sort}
                onChange={(e) => setParams(buildSearchParams(criteria, filters, e.target.value as bookcarsTypes.CarSort), { replace: true, preventScrollReset: true })}
              >
                <MenuItem value={CarSort.PriceAsc}>{strings.SORT_PRICE_ASC}</MenuItem>
                <MenuItem value={CarSort.PriceDesc}>{strings.SORT_PRICE_DESC}</MenuItem>
                <MenuItem value={CarSort.SeatsDesc}>{strings.SORT_SEATS_DESC}</MenuItem>
              </TextField>
            </div>

            {money.converted && <p className="bk-muted">{`${strings.ESTIMATED_CURRENCY} ${env.BASE_CURRENCY}.`}</p>}

            {error ? (
              <ErrorState
                title={strings.ERROR_TITLE}
                text={strings.ERROR_TEXT}
                action={<Button variant="contained" onClick={context.error ? context.retry : results.retry}>{strings.RETRY}</Button>}
              />
            ) : loading ? (
              <div className="bk-stack" aria-hidden="true">
                {[1, 2, 3].map((key) => <Skeleton key={key} height={220} />)}
              </div>
            ) : results.data!.cars.length === 0 ? (
              <div className="ds-card">
                <EmptyState
                  title={strings.EMPTY_TITLE}
                  text={strings.EMPTY_TEXT}
                  action={filterCount > 0
                    ? <Button variant="contained" onClick={() => updateFilters(NO_FILTERS)}>{strings.CLEAR_FILTERS}</Button>
                    : <Button variant="contained" onClick={() => setSearchOpen(true)}>{strings.EDIT_SEARCH}</Button>}
                />
              </div>
            ) : (
              <div className="bk-stack">
                {results.data!.cars.map((car, index) => (
                  <ListingCard
                    key={car._id}
                    car={car}
                    criteria={criteria}
                    onSelect={() => track('listing_selected', { position: (page - 1) * env.CARS_PAGE_SIZE + index + 1, car_range: car.range })}
                  />
                ))}
              </div>
            )}

            {pageCount > 1 && (
              <Pagination
                className="bk-pagination"
                count={pageCount}
                page={page}
                onChange={(_e, value) => {
                  setParams(buildSearchParams(criteria, filters, sort, value))
                  window.scrollTo(0, 0)
                }}
              />
            )}
          </section>
        </div>
      </div>

      <Drawer anchor="bottom" open={filtersOpen} onClose={() => setFiltersOpen(false)} slotProps={{ paper: { className: 'bk-sheet' } }}>
        <div className="bk-sheet__body">
          <h2>{strings.FILTERS}</h2>
          {filterPanel}
        </div>
        <div className="bk-sheet__footer">
          <Button variant="contained" fullWidth onClick={() => setFiltersOpen(false)}>
            {results.data ? `${strings.SHOW_RESULTS} (${results.data.total})` : strings.SHOW_RESULTS}
          </Button>
        </div>
      </Drawer>

      <Dialog open={searchOpen} onClose={() => setSearchOpen(false)} maxWidth="lg" fullWidth>
        <DialogTitle>{strings.EDIT_SEARCH}</DialogTitle>
        <DialogContent>
          <div className="bk-search-box bk-search-box--plain">
            <SearchForm
              pickupLocation={criteria.pickupLocationId}
              dropOffLocation={criteria.dropOffLocationId}
              from={criteria.from}
              to={criteria.to}
              onCancel={() => setSearchOpen(false)}
              onSearch={(value) => {
                setSearchOpen(false)
                setParams(buildSearchParams(value, filters, sort))
              }}
            />
          </div>
        </DialogContent>
      </Dialog>

      <Footer />
    </Layout>
  )
}

export default Search
