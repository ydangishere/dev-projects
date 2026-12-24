import React from 'react'
import { Alert, Card, PageHeader } from ':design-system'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/dashboard'
import Layout from '@/components/Layout'

/** Read-only: documents the rules enforced by the backend. There is no API to manage staff or roles. */
const Staff = () => {
  const rows = [
    [strings.PERM_BOOKINGS, strings.PERM_ALL, strings.PERM_OWN, strings.PERM_NO],
    [strings.PERM_CANCEL, strings.PERM_ALL, strings.PERM_OWN, strings.PERM_OWN],
    [strings.PERM_CARS, strings.PERM_ALL, strings.PERM_OWN, strings.PERM_NO],
    [strings.PERM_LOCATIONS, strings.PERM_ALL, strings.PERM_OWN, strings.PERM_NO],
    [strings.PERM_SUPPLIERS, strings.PERM_ALL, strings.PERM_NO, strings.PERM_NO],
    [strings.PERM_SETTINGS, strings.PERM_ALL, strings.PERM_NO, strings.PERM_NO],
  ]

  return (
    <Layout strict>
      <div className="bk-page">
        <PageHeader title={strings.STAFF} />
        <Alert tone="warning" title={strings.STAFF_NOTICE_TITLE}>{strings.STAFF_NOTICE}</Alert>
        <Card>
          <div className="bk-table-wrap">
            <table className="bk-table">
              <thead>
                <tr>
                  <th scope="col">{strings.STAFF_ACTION}</th>
                  <th scope="col">{commonStrings.RECORD_TYPE_ADMIN}</th>
                  <th scope="col">{commonStrings.RECORD_TYPE_SUPPLIER}</th>
                  <th scope="col">{commonStrings.RECORD_TYPE_USER}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(([action, ...access]) => (
                  <tr key={action}>
                    <th scope="row">{action}</th>
                    {access.map((value, index) => <td key={index}>{value}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </Layout>
  )
}

export default Staff
