import React, { useState } from 'react'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { Alert, Card, EmptyState, KpiCard, PageHeader } from ':design-system'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/dashboard'
import * as BookingInsightsService from '@/services/BookingInsightsService'
import * as UserService from '@/services/UserService'
import { groupBookings, isConfirmed, Period, summarize } from '@/utils/bookingMetrics'
import * as helper from '@/utils/helper'
import { useRequest } from '@/utils/useRequest'
import GroupTable from '@/components/GroupTable'
import Layout from '@/components/Layout'
import LoadError from '@/components/LoadError'
import PeriodSelect from '@/components/PeriodSelect'

const byMonth = (booking: bookcarsTypes.Booking) => {
  const from = new Date(booking.from)
  const month = `${from.getMonth() + 1}`.padStart(2, '0')
  return { key: `${from.getFullYear()}-${month}`, label: `${month}/${from.getFullYear()}` }
}

const byCar = (booking: bookcarsTypes.Booking) => {
  const car = booking.car as bookcarsTypes.Car
  return { key: car._id, label: car.name }
}

const bySupplier = (booking: bookcarsTypes.Booking) => {
  const supplier = booking.supplier as bookcarsTypes.User
  return { key: supplier._id as string, label: supplier.fullName }
}

const byStatus = (booking: bookcarsTypes.Booking) => ({ key: booking.status, label: helper.getBookingStatus(booking.status) })

const Reports = () => {
  const { user } = useUserContext() as UserContextType
  const [period, setPeriod] = useState<Period>('last90')
  const { data, error, retry } = useRequest(user ? `${user._id}-${period}` : null, () => BookingInsightsService.getPeriodBookings(user!, period))

  const summary = data ? summarize(data.bookings) : undefined
  const confirmed = data ? data.bookings.filter(isConfirmed) : []
  const money = (value = 0) => bookcarsHelper.formatPrice(Math.round(value), commonStrings.CURRENCY, UserService.getLanguage())

  return (
    <Layout strict>
      <div className="bk-page">
        <PageHeader
          title={strings.REPORTS}
          description={strings.REPORTS_TEXT}
          actions={<PeriodSelect value={period} onChange={setPeriod} />}
        />

        {error ? <LoadError onRetry={retry} /> : (
          <>
            {data?.partial && (
              <Alert tone="warning">{strings.formatString(strings.LIMIT_REACHED, BookingInsightsService.MAX_BOOKINGS) as string}</Alert>
            )}
            <div className="ds-kpi-grid">
              <KpiCard label={strings.KPI_VALUE} hint={strings.KPI_VALUE_HINT} value={money(summary?.value)} loading={!summary} />
              <KpiCard label={strings.KPI_CONFIRMED} hint={strings.KPI_CONFIRMED_HINT} value={summary?.confirmed} loading={!summary} />
              <KpiCard label={strings.KPI_AVERAGE} hint={strings.KPI_AVERAGE_HINT} value={money(summary?.average)} loading={!summary} />
            </div>

            {data && data.bookings.length === 0 && <EmptyState title={strings.NO_DATA} />}

            {data && data.bookings.length > 0 && (
              <div className="bk-report-grid">
                <Card title={strings.BY_MONTH}>
                  <GroupTable label={strings.MONTH} groups={groupBookings(confirmed, byMonth).sort((a, b) => a.key.localeCompare(b.key))} />
                </Card>
                {helper.admin(user) && (
                  <Card title={strings.BY_SUPPLIER}>
                    <GroupTable label={commonStrings.SUPPLIER} groups={groupBookings(confirmed, bySupplier)} />
                  </Card>
                )}
                <Card title={strings.BY_CAR}>
                  <GroupTable label={strings.CAR} groups={groupBookings(confirmed, byCar)} />
                </Card>
                <Card title={`${strings.BY_STATUS} (${strings.ALL_STATUSES.toLowerCase()})`}>
                  <GroupTable label={commonStrings.STATUS} groups={groupBookings(data.bookings, byStatus)} />
                </Card>
              </div>
            )}
          </>
        )}
      </div>
    </Layout>
  )
}

export default Reports
