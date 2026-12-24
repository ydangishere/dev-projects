import React, { ReactNode, useState } from 'react'
import { Link } from 'react-router-dom'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { Alert, Card, KpiCard, PageHeader, Skeleton } from ':design-system'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/dashboard'
import * as BookingInsightsService from '@/services/BookingInsightsService'
import * as UserService from '@/services/UserService'
import { Period, summarize } from '@/utils/bookingMetrics'
import { useRequest } from '@/utils/useRequest'
import BookingTable from '@/components/BookingTable'
import Layout from '@/components/Layout'
import LoadError from '@/components/LoadError'
import PeriodSelect from '@/components/PeriodSelect'

const ROWS = 5

const Dashboard = () => {
  const { user } = useUserContext() as UserContextType
  const [period, setPeriod] = useState<Period>('next30')

  const activity = useRequest(user ? `${user._id}-${period}` : null, () => BookingInsightsService.getPeriodBookings(user!, period))
  const queue = useRequest(user ? `${user._id}` : null, () => BookingInsightsService.getWorkQueue(user!))

  const summary = activity.data ? summarize(activity.data.bookings) : undefined
  const money = (value = 0) => bookcarsHelper.formatPrice(value, commonStrings.CURRENCY, UserService.getLanguage())

  const renderQueue = (title: string, empty: string, bookings?: bookcarsTypes.Booking[], text?: string, link?: ReactNode) => (
    <Card title={bookings ? `${title} (${bookings.length})` : title}>
      {text && <p className="bk-muted">{text}</p>}
      {!bookings
        ? <Skeleton height={96} />
        : bookings.length === 0
          ? <p className="bk-muted">{empty}</p>
          : <BookingTable bookings={bookings.slice(0, ROWS)} />}
      {bookings && bookings.length > ROWS && link}
    </Card>
  )

  return (
    <Layout strict>
      <div className="bk-page">
        <PageHeader
          title={strings.OVERVIEW}
          description={strings.OVERVIEW_TEXT}
          actions={<PeriodSelect value={period} onChange={setPeriod} />}
        />

        {activity.data?.partial && (
          <Alert tone="warning">{strings.formatString(strings.LIMIT_REACHED, BookingInsightsService.MAX_BOOKINGS) as string}</Alert>
        )}

        {activity.error ? <LoadError onRetry={activity.retry} /> : (
          <div className="ds-kpi-grid">
            <KpiCard label={strings.KPI_TOTAL} hint={strings.KPI_TOTAL_HINT} value={summary?.total} loading={!summary} />
            <KpiCard label={strings.KPI_CONFIRMED} hint={strings.KPI_CONFIRMED_HINT} value={summary?.confirmed} loading={!summary} />
            <KpiCard label={strings.KPI_VALUE} hint={strings.KPI_VALUE_HINT} value={money(summary?.value)} loading={!summary} />
            <KpiCard label={strings.KPI_CANCELLED} hint={strings.KPI_CANCELLED_HINT} value={summary?.cancelled} loading={!summary} />
          </div>
        )}

        {queue.error ? <LoadError onRetry={queue.retry} /> : (
          <>
            {renderQueue(
              strings.PENDING_TITLE,
              strings.PENDING_EMPTY,
              queue.data?.pending,
              strings.PENDING_TEXT,
              <Link to="/bookings?status=pending">{strings.VIEW_ALL}</Link>,
            )}
            {renderQueue(strings.CANCEL_REQUESTS_TITLE, strings.CANCEL_REQUESTS_EMPTY, queue.data?.cancelRequests)}
            {renderQueue(
              strings.UPCOMING_TITLE,
              strings.UPCOMING_EMPTY,
              queue.data?.upcoming,
              undefined,
              <Link to="/bookings">{strings.VIEW_ALL}</Link>,
            )}
          </>
        )}
      </div>
    </Layout>
  )
}

export default Dashboard
