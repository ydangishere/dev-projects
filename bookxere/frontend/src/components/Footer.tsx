import React from 'react'
import { Link } from 'react-router-dom'
import { BrandLogo } from ':design-system'
import env from '@/config/env.config'
import { strings as flowStrings } from '@/lang/flow'
import { strings } from '@/lang/footer'
import NewsletterForm from '@/components/NewsletterForm'

const Footer = () => {
  const sections = [
    {
      title: strings.RENT,
      links: [
        { to: '/locations', label: strings.LOCATIONS },
        ...(env.HIDE_SUPPLIERS ? [] : [{ to: '/suppliers', label: strings.SUPPLIERS }]),
      ],
    },
    {
      title: strings.SUPPORT,
      links: [
        { to: '/faq', label: strings.FAQ },
        { to: '/contact', label: strings.CONTACT },
      ],
    },
    {
      title: strings.CORPORATE,
      links: [
        { to: '/about', label: strings.ABOUT },
        { to: '/tos', label: strings.TOS },
        { to: '/privacy', label: strings.PRIVACY_POLICY },
        { to: '/cookie-policy', label: strings.COOKIE_POLICY },
      ],
    },
  ]

  return (
    <footer className="bk-footer">
      <div className="bk-footer__inner">
        <div className="bk-footer__about">
          <BrandLogo name={env.WEBSITE_NAME} />
          <p>{flowStrings.DISCLAIMER}</p>
          <a href={`mailto:${env.CONTACT_EMAIL}`}>{env.CONTACT_EMAIL}</a>
        </div>
        {sections.map(({ title, links }) => (
          <nav key={title} aria-label={title}>
            <h2>{title}</h2>
            <ul>{links.map(({ to, label }) => <li key={to}><Link to={to}>{label}</Link></li>)}</ul>
          </nav>
        ))}
        <NewsletterForm />
      </div>
      <p className="bk-footer__copyright">{`${strings.COPYRIGHT_PART1}${strings.COPYRIGHT_PART2}`}</p>
    </footer>
  )
}

export default Footer
