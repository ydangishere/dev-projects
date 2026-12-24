import { strings } from '@/lang/cars'
import { CarOptionKey } from '@/utils/carPricing'

/** A function, because the language can change after this module is loaded. */
export const optionLabels = (): Record<CarOptionKey, string> => ({
  cancellation: strings.CANCELLATION,
  amendments: strings.AMENDMENTS,
  theftProtection: strings.THEFT_PROTECTION,
  collisionDamageWaiver: strings.COLLISION_DAMAGE_WAVER,
  fullInsurance: strings.FULL_INSURANCE,
  additionalDriver: strings.ADDITIONAL_DRIVER,
})
