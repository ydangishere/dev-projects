import React from 'react'
import {
  AccountTree as GearboxIcon,
  AcUnit as AirconIcon,
  LocalGasStation as FuelIcon,
  Person as SeatsIcon,
  Speed as MileageIcon,
} from '@mui/icons-material'
import * as bookcarsTypes from ':bookcars-types'
import { strings as carStrings } from '@/lang/cars'
import * as UserService from '@/services/UserService'
import * as helper from '@/utils/helper'

/** Short list of facts used to compare cars. */
const CarSpecs = ({ car }: { car: bookcarsTypes.Car }) => (
  <ul className="bk-specs">
    <li><SeatsIcon />{`${car.seats} ${carStrings.SEATS_TOOLTIP_2}`}</li>
    <li><GearboxIcon />{helper.getGearboxType(car.gearbox)}</li>
    {car.type !== bookcarsTypes.CarType.Unknown && <li><FuelIcon />{helper.getCarType(car.type)}</li>}
    {car.aircon && <li><AirconIcon />{carStrings.AIRCON_TOOLTIP}</li>}
    <li><MileageIcon />{helper.getMileage(car.mileage, UserService.getLanguage())}</li>
  </ul>
)

export default CarSpecs
