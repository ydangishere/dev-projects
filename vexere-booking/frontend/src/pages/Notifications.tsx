import React, { useState } from 'react'
import * as bookcarsTypes from ':bookcars-types'
import { PageHeader } from ':design-system'
import { strings } from '@/lang/header'
import Layout from '@/components/Layout'
import NotificationList from '@/components/NotificationList'

const Notifications = () => {
  const [user, setUser] = useState<bookcarsTypes.User>()

  const onLoad = async (_user?: bookcarsTypes.User) => {
    setUser(_user)
  }

  return (
    <Layout onLoad={onLoad} strict>
      <div className="bk-page">
        <PageHeader title={strings.NOTIFICATIONS} />
        <NotificationList user={user} />
      </div>
    </Layout>
  )
}

export default Notifications
