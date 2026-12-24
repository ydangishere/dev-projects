import React from 'react'
import { Checkbox, FormControlLabel } from '@mui/material'
import * as bookcarsTypes from ':bookcars-types'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'
import { CAR_OPTIONS, getOptionPrice } from '@/utils/carPricing'
import { optionLabels } from '@/utils/optionLabels'
import { useMoney } from '@/utils/useMoney'

interface OptionSelectorProps {
  car: bookcarsTypes.Car
  value: bookcarsTypes.CarOptions
  onChange: (value: bookcarsTypes.CarOptions) => void
}

const OptionSelector = ({ car, value, onChange }: OptionSelectorProps) => {
  const money = useMoney()

  return (
    <ul className="bk-options">
      {CAR_OPTIONS.map(({ key, perDay }) => {
        const price = getOptionPrice(car, key)
        // An included option is always on, except the additional driver whose details are needed
        const locked = price === null || (price === 0 && key !== 'additionalDriver')
        return (
          <li key={key}>
            <FormControlLabel
              disabled={locked}
              control={<Checkbox checked={!!value[key]} onChange={(_e, checked) => onChange({ ...value, [key]: checked })} />}
              label={optionLabels()[key]}
            />
            <span className={price === null ? 'bk-muted' : ''}>
              {price === null
                ? strings.NOT_OFFERED
                : price === 0
                  ? strings.FREE
                  : `+${money.format(price)}${perDay ? commonStrings.DAILY : `/${strings.PER_BOOKING}`}`}
            </span>
          </li>
        )
      })}
    </ul>
  )
}

export default OptionSelector
