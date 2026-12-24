import { format } from 'date-fns'
import * as bookcarsHelper from ':bookcars-helper'
import * as UserService from '@/services/UserService'
import { getDateLocale } from '@/utils/dateLocale'

const FORMATS: Record<string, string> = {
  fr: 'eee d LLL yyyy HH:mm',
  es: 'eee, d LLL yyyy HH:mm',
  de: 'eee, d LLL yyyy HH:mm',
  pt: 'eee, d LLL yyyy HH:mm',
  it: 'eee, d LLL yyyy HH:mm',
  zh: 'yyyy年M月d日 eee HH:mm',
  ja: 'yyyy年M月d日 eee HH:mm',
  vi: 'HH:mm, eee dd/MM/yyyy',
}

export const formatDateTime = (date: Date | string) => {
  const language = UserService.getLanguage()
  return bookcarsHelper.capitalize(format(new Date(date), FORMATS[language] || 'eee, d LLL yyyy, p', { locale: getDateLocale(language) }))
}
