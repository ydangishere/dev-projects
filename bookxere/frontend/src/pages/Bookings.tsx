import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, MenuItem, Pagination, TextField } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { EmptyState, ErrorState, PageHeader, Skeleton } from ':design-system'
import env from '@/config/env.config'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import * as BookingService from '@/services/BookingService'
import * as SupplierService from '@/services/SupplierService'
import { formatDateTime } from '@/utils/formatDate'
import * as helper from '@/utils/helper'
import { useMoney } from '@/utils/useMoney'
import { useRequest } from '@/utils/useRequest'
import BookingStatusBadge from '@/components/BookingStatusBadge'
import Footer from '@/components/Footer'
import Layout from '@/components/Layout'

const PAGE_SIZE = 10

const loadBookings = async (user: bookcarsTypes.User | null, status: string, page: number) => {
  const suppliers = bookcarsHelper.flattenSuppliers(await SupplierService.getAllSuppliers())
  const statuses = status ? [status] : helper.getBookingStatuses().map(({ value }) => value)
  const result = await BookingService.getBookings({ suppliers, statuses, user: user?._id }, page, PAGE_SIZE)
  const pageInfo = result?.[0]?.pageInfo
  return {
    bookings: result?.[0]?.resultData ?? [],
    total: Array.isArray(pageInfo) && pageInfo.length > 0 ? pageInfo[0].totalRecords : 0,
  }
}

const Bookings = () => {
  const { user } = useUserContext() as UserContextType
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const money = useMoney()

  const { data, error, loading, retry } = useRequest(user ? `${user._id}-${status}-${page}` : null, () => loadBookings(user, status, page))

  const pageCount = Math.ceil((data?.total ?? 0) / PAGE_SIZE)

  return (
    <Layout strict>
      <div className="bk-page">
        <PageHeader
          title={strings.MY_BOOKINGS}
          description={strings.MY_BOOKINGS_TEXT}
          actions={(
            <TextField
              select
              size="small"
              label={commonStrings.STATUS}
              value={status}
              slotProps={{ select: { displayEmpty: true }, inputLabel: { shrink: true } }}
              sx={{ minWidth: 200 }}
              onChange={(e) => {
                setStatus(e.target.value)
                setPage(1)
              }}
            >
              <MenuItem value="">{strings.ALL_STATUSES}</MenuItem>
              {helper.getBookingStatuses().map(({ value, label }) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
            </TextField>
          )}
        />

        {error ? (
          <ErrorState title={strings.ERROR_TITLE} text={strings.ERROR_TEXT} action={<Button variant="contained" onClick={retry}>{strings.RETRY}</Button>} />
        ) : loading || !data ? (
          <div className="bk-stack" aria-busy="true">{[1, 2, 3].map((key) => <Skeleton key={key} height={130} />)}</div>
        ) : data.bookings.length === 0 ? (
          <div className="ds-card">
            <EmptyState
              title={status ? strings.NO_BOOKINGS_FILTERED : strings.NO_BOOKINGS}
              text={status ? undefined : strings.NO_BOOKINGS_TEXT}
              action={status
                ? <Button variant="outlined" onClick={() => setStatus('')}>{strings.ALL_STATUSES}</Button>
                : <Button component={Link} to="/" variant="contained">{strings.FIND_A_CAR}</Button>}
            />
          </div>
        ) : (
          <ul className="bk-stack bk-plain">
            {data.bookings.map((booking) => {
              const car = booking.car as bookcarsTypes.Car
              return (
                <li key={booking._id} className="bk-booking ds-card">
                  <img src={bookcarsHelper.joinURL(env.CDN_CARS, car.image)} alt="" loading="lazy" />
                  <div>
                    <h2>{car.name}</h2>
                    <p>{`${formatDateTime(booking.from)} → ${formatDateTime(booking.to)}`}</p>
                    <p className="bk-muted">{(booking.pickupLocation as bookcarsTypes.Location).name}</p>
                    <BookingStatusBadge status={booking.status} />
                    {booking.cancelRequest && <p className="bk-muted">{strings.CANCEL_REQUESTED}</p>}
                  </div>
                  <div className="bk-booking__end">
                    <strong>{money.format(booking.price!)}</strong>
                    <Button component={Link} to={`/booking?b=${booking._id}`} variant="outlined" aria-label={`${strings.VIEW_DETAILS}: ${car.name}`}>{strings.VIEW_DETAILS}</Button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}

        {pageCount > 1 && <Pagination className="bk-pagination" count={pageCount} page={page} onChange={(_e, value) => setPage(value)} />}
      </div>
      <Footer />
    </Layout>
  )
}

export default Bookings
