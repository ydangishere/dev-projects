import React from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@mui/material'
import { strings } from '@/lang/about'
import Layout from '@/components/Layout'
import Footer from '@/components/Footer'

import '@/assets/css/about.css'

const About = () => {
  const navigate = useNavigate()

  const onLoad = () => { }

  return (
    <Layout onLoad={onLoad} strict={false}>
      <div className="about">
        <h1>{strings.TITLE1}</h1>
        <h3>{strings.SUBTITLE1}</h3>
        <p>{strings.CONTENT1}</p>

        <h2>{strings.TITLE2}</h2>
        <h3>{strings.SUBTITLE2}</h3>
        <p>{strings.CONTENT2}</p>

        <Button
          variant="contained"
          className="btn-primary"
          aria-label="Find deal"
          onClick={() => navigate('/')}
        >
          {strings.FIND_DEAL}
        </Button>
      </div>

      <Footer />
    </Layout>
  )
}

export default About
