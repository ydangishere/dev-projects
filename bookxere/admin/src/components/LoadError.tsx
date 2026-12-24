import React from 'react'
import { Button } from '@mui/material'
import { ErrorState } from ':design-system'
import { strings } from '@/lang/dashboard'

const LoadError = ({ onRetry }: { onRetry: () => void }) => (
  <ErrorState
    title={strings.ERROR_TITLE}
    text={strings.ERROR_TEXT}
    action={<Button variant="contained" onClick={onRetry}>{strings.RETRY}</Button>}
  />
)

export default LoadError
