import React from 'react'
import * as bookcarsHelper from ':bookcars-helper'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/dashboard'
import * as UserService from '@/services/UserService'
import { BookingGroup } from '@/utils/bookingMetrics'

/** Count, value and share of the total value for each group. */
const GroupTable = ({ label, groups }: { label: string, groups: BookingGroup[] }) => {
  const total = groups.reduce((sum, group) => sum + group.value, 0)

  return (
    <div className="bk-table-wrap">
      <table className="bk-table">
        <thead>
          <tr>
            <th scope="col">{label}</th>
            <th scope="col" className="bk-num">{strings.COUNT}</th>
            <th scope="col" className="bk-num">{strings.PRICE}</th>
            <th scope="col" className="bk-num">{strings.SHARE}</th>
          </tr>
        </thead>
        <tbody>
          {groups.map((group) => (
            <tr key={group.key}>
              <th scope="row">{group.label}</th>
              <td className="bk-num">{group.count}</td>
              <td className="bk-num">{bookcarsHelper.formatPrice(group.value, commonStrings.CURRENCY, UserService.getLanguage())}</td>
              <td className="bk-num">{total > 0 ? `${Math.round((group.value / total) * 100)}%` : '–'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default GroupTable
