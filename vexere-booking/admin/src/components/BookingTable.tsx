import React from 'react'
import { Link } from 'react-router-dom'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/dashboard'
import * as UserService from '@/services/UserService'
import BookingStatus from './BookingStatus'

const formatDate = (date: Date) => new Date(date).toLocaleString(UserService.getLanguage(), {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

/** Short read-only list. The bookings page has the full table. */
const BookingTable = ({ bookings }: { bookings: bookcarsTypes.Booking[] }) => (
  <div className="bk-table-wrap">
    <table className="bk-table">
      <thead>
        <tr>
          <th scope="col">{strings.PICK_UP}</th>
          <th scope="col">{strings.CAR}</th>
          <th scope="col">{strings.CUSTOMER}</th>
          <th scope="col">{commonStrings.STATUS}</th>
          <th scope="col" className="bk-num">{strings.PRICE}</th>
          <th scope="col"><span className="ds-visually-hidden">{strings.OPEN}</span></th>
        </tr>
      </thead>
      <tbody>
        {bookings.map((booking) => {
          const car = (booking.car as bookcarsTypes.Car).name
          return (
            <tr key={booking._id}>
              <td>{formatDate(booking.from)}</td>
              <td>{car}</td>
              <td>{(booking.driver as bookcarsTypes.User).fullName}</td>
              <td><BookingStatus value={booking.status} showIcon /></td>
              <td className="bk-num">{bookcarsHelper.formatPrice(booking.price ?? 0, commonStrings.CURRENCY, UserService.getLanguage())}</td>
              <td><Link to={`/update-booking?b=${booking._id}`} aria-label={`${strings.OPEN}: ${car}`}>{strings.OPEN}</Link></td>
            </tr>
          )
        })}
      </tbody>
    </table>
  </div>
)

export default BookingTable
