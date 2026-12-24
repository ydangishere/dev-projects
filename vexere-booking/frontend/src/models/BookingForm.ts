import { z } from 'zod'
import validator from 'validator'
import { intervalToDuration } from 'date-fns'
import * as helper from '@/utils/helper'
import { strings as commonStrings } from '@/lang/common'
import { strings } from '@/lang/flow'

const createPersonSchema = (minimumAge: number) => z.object({
  fullName: z.string().trim().min(1, strings.REQUIRED),
  email: z.string().trim().min(1, strings.REQUIRED).refine((value) => !value || validator.isEmail(value), commonStrings.EMAIL_NOT_VALID),
  phone: z.string().trim().min(1, strings.REQUIRED).refine((value) => !value || validator.isMobilePhone(value), commonStrings.PHONE_NOT_VALID),
  birthDate: z.date({ error: strings.REQUIRED }).refine(
    (date) => (intervalToDuration({ start: date, end: new Date() }).years ?? 0) >= minimumAge,
    helper.getBirthDateError(minimumAge),
  ),
})

/** A person is validated only when the booking needs that person's details. */
export const createBookingSchema = (minimumAge: number, needsDriver: boolean, needsAdditionalDriver: boolean) => {
  const person = createPersonSchema(minimumAge)
  return z.object({
    driver: needsDriver ? person : z.any(),
    additionalDriver: needsAdditionalDriver ? person : z.any(),
  })
}

export interface PersonFields {
  fullName: string
  email: string
  phone: string
  birthDate?: Date
}

export interface BookingFormFields {
  driver: PersonFields
  additionalDriver: PersonFields
}

export const EMPTY_PERSON: PersonFields = { fullName: '', email: '', phone: '' }
