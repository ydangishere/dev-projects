import React from 'react'
import { DEMO_EMAILS, DEMO_PASSWORD } from ':demo-api/seed'
import { strings } from '@/lang/flow'

const handleReset = async () => {
  const { resetDemo } = await import(':demo-api')
  resetDemo()
  window.location.href = import.meta.env.BASE_URL
}

/** Shown only by the static demo: visitors must know that nothing here is real. */
const DemoBar = () => (
  <aside className="ds-demo-bar" aria-label={strings.DEMO}>
    <span>
      <strong>{strings.DEMO}</strong>
      {` ${strings.DEMO_TEXT} ${strings.DEMO_ACCOUNT} `}
      <code>{DEMO_EMAILS.frontend}</code>
      {' / '}
      <code>{DEMO_PASSWORD}</code>
    </span>
    <a href={`${import.meta.env.BASE_URL}admin/`}>{strings.DEMO_OTHER_APP}</a>
    <button type="button" onClick={handleReset}>{strings.DEMO_RESET}</button>
  </aside>
)

export default DemoBar
