import React from 'react'
import { MenuItem, TextField } from '@mui/material'
import { strings } from '@/lang/dashboard'
import { Period, PERIODS } from '@/utils/bookingMetrics'

interface PeriodSelectProps {
  value: Period
  onChange: (value: Period) => void
}

const PeriodSelect = ({ value, onChange }: PeriodSelectProps) => {
  const labels: Record<Period, string> = {
    next30: strings.PERIOD_NEXT_30,
    last30: strings.PERIOD_LAST_30,
    last90: strings.PERIOD_LAST_90,
    last365: strings.PERIOD_LAST_365,
  }

  return (
    <TextField select size="small" label={strings.PERIOD} value={value} onChange={(e) => onChange(e.target.value as Period)} sx={{ minWidth: 180 }}>
      {PERIODS.map((period) => <MenuItem key={period} value={period}>{labels[period]}</MenuItem>)}
    </TextField>
  )
}

export default PeriodSelect
