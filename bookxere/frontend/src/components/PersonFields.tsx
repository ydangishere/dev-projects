import React from 'react'
import { Controller, UseFormReturn } from 'react-hook-form'
import { FormControl, FormHelperText, TextField } from '@mui/material'
import { strings as commonStrings } from '@/lang/common'
import { strings as checkoutStrings } from '@/lang/checkout'
import { BookingFormFields } from '@/models/BookingForm'
import * as UserService from '@/services/UserService'
import DatePicker from '@/components/DatePicker'

interface PersonFieldsProps {
  form: UseFormReturn<BookingFormFields>
  name: 'driver' | 'additionalDriver'
}

/** Identity and contact fields of a driver. */
const PersonFields = ({ form: { control, formState: { errors } }, name }: PersonFieldsProps) => {
  const isMainDriver = name === 'driver'

  const renderText = (field: 'fullName' | 'email' | 'phone', label: string, type: string, autoComplete: string, hint?: string) => (
    <Controller
      control={control}
      name={`${name}.${field}`}
      render={({ field: { ref, ...input } }) => (
        <TextField
          {...input}
          inputRef={ref}
          id={`${name}-${field}`}
          label={label}
          type={type}
          required
          fullWidth
          autoComplete={isMainDriver ? autoComplete : 'off'}
          error={!!errors[name]?.[field]}
          helperText={errors[name]?.[field]?.message || hint}
        />
      )}
    />
  )

  return (
    <div className="bk-fields">
      {renderText('fullName', commonStrings.FULL_NAME, 'text', 'name')}
      {renderText('email', commonStrings.EMAIL, 'email', 'email', isMainDriver ? checkoutStrings.EMAIL_INFO : undefined)}
      {renderText('phone', commonStrings.PHONE, 'tel', 'tel', isMainDriver ? checkoutStrings.PHONE_INFO : undefined)}
      <Controller
        control={control}
        name={`${name}.birthDate`}
        render={({ field: { ref, value, onChange } }) => (
          <FormControl fullWidth error={!!errors[name]?.birthDate}>
            <DatePicker
              ref={ref}
              label={commonStrings.BIRTH_DATE}
              variant="outlined"
              required
              value={value}
              maxDate={new Date()}
              onChange={(date) => onChange(date ?? undefined)}
              language={UserService.getLanguage()}
            />
            <FormHelperText>{errors[name]?.birthDate?.message}</FormHelperText>
          </FormControl>
        )}
      />
    </div>
  )
}

export default PersonFields
