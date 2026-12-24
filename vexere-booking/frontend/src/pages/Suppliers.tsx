import React from 'react'
import { PageHeader } from ':design-system'
import { strings } from '@/lang/flow'
import Layout from '@/components/Layout'
import SupplierList from '@/components/SupplierList'
import Footer from '@/components/Footer'

import '@/assets/css/suppliers.css'

const Suppliers = () => {
  const onLoad = () => {
  }

  return (
    <Layout onLoad={onLoad} strict={false}>
      <div className="bk-page">
        <PageHeader title={strings.SUPPLIERS_TITLE} />
        <SupplierList />
      </div>
      <Footer />
    </Layout>
  )
}

export default Suppliers
