import React, { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button, IconButton, InputAdornment, MenuItem, TextField } from '@mui/material'
import { Search as SearchIcon } from '@mui/icons-material'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { PageHeader } from ':design-system'
import env from '@/config/env.config'
import { strings } from '@/lang/bookings'
import { strings as commonStrings } from '@/lang/common'
import { strings as dashboardStrings } from '@/lang/dashboard'
import * as SupplierService from '@/services/SupplierService'
import * as helper from '@/utils/helper'
import BookingList from '@/components/BookingList'
import DatePicker from '@/components/DatePicker'
import Layout from '@/components/Layout'

import '@/assets/css/bookings.css'

const parseDate = (value: string | null) => {
  const date = value ? new Date(`${value}T00:00:00`) : null
  return date && !Number.isNaN(date.getTime()) ? date : undefined
}

const toParam = (date: Date | null) => (
  date && !Number.isNaN(date.getTime())
    ? [date.getFullYear(), `${date.getMonth() + 1}`.padStart(2, '0'), `${date.getDate()}`.padStart(2, '0')].join('-')
    : ''
)

const Bookings = () => {
  const [params, setParams] = useSearchParams()
  const [user, setUser] = useState<bookcarsTypes.User>()
  const [allSuppliers, setAllSuppliers] = useState<bookcarsTypes.User[]>()
  const [keyword, setKeyword] = useState(params.get('q') ?? '')

  const admin = helper.admin(user)
  const status = params.get('status') ?? ''
  const supplier = params.get('supplier') ?? ''
  const q = params.get('q') ?? ''
  const from = params.get('from')
  const to = params.get('to')

  // The filters live in the URL: a filtered list can be shared and survives a reload
  const setParam = (name: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) {
      next.set(name, value)
    } else {
      next.delete(name)
    }
    setParams(next, { replace: true })
  }

  const statusOptions = helper.getBookingStatuses()
  const validStatus = statusOptions.some(({ value }) => value === status) ? status : ''

  // BookingList reloads when these references change
  const statuses = useMemo(
    () => (validStatus ? [validStatus] : helper.getBookingStatuses().map(({ value }) => value as string)),
    [validStatus],
  )
  const suppliers = useMemo(() => {
    if (!user || !allSuppliers) {
      return undefined
    }
    if (!helper.admin(user)) {
      return [user._id as string]
    }
    const ids = bookcarsHelper.flattenSuppliers(allSuppliers)
    return ids.includes(supplier) ? [supplier] : ids
  }, [user, allSuppliers, supplier])
  const filter = useMemo<bookcarsTypes.Filter | null>(() => {
    const end = parseDate(to)
    end?.setHours(23, 59, 59, 999)
    return q || from || to ? { keyword: q, from: parseDate(from), to: end } : null
  }, [q, from, to])
  const fromDate = useMemo(() => parseDate(from), [from])
  const toDate = useMemo(() => parseDate(to), [to])

  const onLoad = async (_user?: bookcarsTypes.User) => {
    if (_user) {
      try {
        setUser(_user)
        setAllSuppliers(await SupplierService.getAllSuppliers())
      } catch (err) {
        helper.error(err)
      }
    }
  }

  return (
    <Layout onLoad={onLoad} strict>
      {user && (
        <div className="bookings bk-bookings">
          <PageHeader
            title={dashboardStrings.BOOKINGS}
            description={dashboardStrings.BOOKINGS_TEXT}
            actions={<Button component={Link} to="/create-booking" variant="contained">{strings.NEW_BOOKING}</Button>}
          />

          <form
            className="bk-toolbar"
            role="search"
            onSubmit={(e) => {
              e.preventDefault()
              setParam('q', keyword.trim())
            }}
          >
            <TextField
              size="small"
              className="bk-toolbar__search"
              label={dashboardStrings.SEARCH_LABEL}
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              slotProps={{
                input: {
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton type="submit" edge="end" aria-label={commonStrings.SEARCH}><SearchIcon /></IconButton>
                    </InputAdornment>
                  ),
                },
              }}
            />
            <TextField
              select
              size="small"
              label={commonStrings.STATUS}
              value={validStatus}
              onChange={(e) => setParam('status', e.target.value)}
              slotProps={{ select: { displayEmpty: true }, inputLabel: { shrink: true } }}
            >
              <MenuItem value="">{dashboardStrings.ALL_STATUSES}</MenuItem>
              {statusOptions.map(({ value, label }) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
            </TextField>
            {admin && allSuppliers && (
              <TextField
                select
                size="small"
                label={commonStrings.SUPPLIER}
                value={allSuppliers.some(({ _id }) => _id === supplier) ? supplier : ''}
                onChange={(e) => setParam('supplier', e.target.value)}
                slotProps={{ select: { displayEmpty: true }, inputLabel: { shrink: true } }}
              >
                <MenuItem value="">{dashboardStrings.ALL_SUPPLIERS}</MenuItem>
                {allSuppliers.map(({ _id, fullName }) => <MenuItem key={_id} value={_id}>{fullName}</MenuItem>)}
              </TextField>
            )}
            <DatePicker size="small" label={dashboardStrings.PICK_UP_FROM} variant="outlined" value={fromDate} language={user.language} onChange={(date) => setParam('from', toParam(date))} />
            <DatePicker size="small" label={dashboardStrings.RETURN_BY} variant="outlined" value={toDate} language={user.language} onChange={(date) => setParam('to', toParam(date))} />
            {params.size > 0 && (
              <Button
                type="button"
                onClick={() => {
                  setKeyword('')
                  setParams({}, { replace: true })
                }}
              >
                {dashboardStrings.CLEAR_FILTERS}
              </Button>
            )}
          </form>

          <div className="bk-grid">
            <BookingList
              containerClassName="bookings"
              language={user.language}
              loggedUser={user}
              suppliers={suppliers}
              statuses={statuses}
              filter={filter}
              hideDates={env.isMobile}
              checkboxSelection={!env.isMobile}
            />
          </div>
        </div>
      )}
    </Layout>
  )
}

export default Bookings
