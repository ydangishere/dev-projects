import React from 'react'
import { FormControlLabel, Radio, RadioGroup } from '@mui/material'
import { Alert } from ':design-system'
import { strings as checkoutStrings } from '@/lang/checkout'
import { strings } from '@/lang/flow'
import { PaymentChoice } from '@/utils/carPricing'
import { onlinePaymentEnabled } from '@/utils/features'

interface PaymentMethodProps {
  choices: PaymentChoice[]
  value?: PaymentChoice
  disabled: boolean
  onChange: (value: PaymentChoice) => void
}

const PaymentMethod = ({ choices, value, disabled, onChange }: PaymentMethodProps) => {
  const labels: Record<PaymentChoice, [string, string]> = {
    payLater: [checkoutStrings.PAY_LATER, checkoutStrings.PAY_LATER_INFO],
    payDeposit: [checkoutStrings.PAY_DEPOSIT, checkoutStrings.PAY_DEPOSIT_INFO],
    payOnline: [checkoutStrings.PAY_ONLINE, checkoutStrings.PAY_ONLINE_INFO],
    payInFull: [checkoutStrings.PAY_IN_FULL, checkoutStrings.PAY_IN_FULL_INFO],
  }

  return (
    <div className="bk-stack">
      {choices.length === 0 && <Alert tone="danger">{strings.NO_PAYMENT_METHOD}</Alert>}
      <RadioGroup value={value ?? ''} onChange={(_e, choice) => onChange(choice as PaymentChoice)} aria-label={checkoutStrings.PAYMENT_OPTIONS}>
        {choices.map((choice) => (
          <FormControlLabel
            key={choice}
            value={choice}
            disabled={disabled}
            className="bk-choice"
            control={<Radio />}
            label={<><strong>{labels[choice][0]}</strong><span className="bk-muted">{labels[choice][1]}</span></>}
          />
        ))}
      </RadioGroup>
      {value === 'payLater' && <Alert tone="warning">{strings.PENDING_NOTE}</Alert>}
      {!onlinePaymentEnabled && <p className="bk-muted">{strings.ONLINE_PAYMENT_OFF}</p>}
    </div>
  )
}

export default PaymentMethod
