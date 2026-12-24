import React from 'react'
import { DEMO_EMAILS, DEMO_PASSWORD } from ':demo-api/seed'
import { strings } from '@/lang/dashboard'

const handleReset = async () => {
  const { resetDemo } = await import(':demo-api')
  resetDemo()
  window.location.href = import.meta.env.BASE_URL
}

interface DemoBarProps {
  /** Short version that fits in the header, where the older pages cannot cover it. */
  compact?: boolean
}

/** Shown only by the static demo: visitors must know that nothing here is real. */
const DemoBar = ({ compact }: DemoBarProps) => (
  <aside className={`ds-demo-bar${compact ? ' ds-demo-bar--compact' : ''}`} aria-label={strings.DEMO}>
    <span>
      <strong>{compact ? strings.DEMO_SHORT : strings.DEMO}</strong>
      {!compact && (
        <>
          {` ${strings.DEMO_TEXT} ${strings.DEMO_ACCOUNT} `}
          <code>{DEMO_EMAILS.admin}</code>
          {' / '}
          <code>{DEMO_PASSWORD}</code>
        </>
      )}
    </span>
    <a href={`${import.meta.env.BASE_URL}../`}>{strings.DEMO_OTHER_APP}</a>
    <button type="button" onClick={handleReset}>{strings.DEMO_RESET}</button>
  </aside>
)

export default DemoBar
