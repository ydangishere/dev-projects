import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'

/**
 * FICTIONAL data of the static demo. Mirrors backend/scripts/seed-demo-vi.ts, which seeds a real database.
 * Dates are relative to the first visit, so the demo never looks outdated.
 */

const { BookingStatus, CarMultimedia, CarRange, CarType, FuelPolicy, GearboxType, UserType } = bookcarsTypes

export const LANGUAGES = ['vi', 'en', 'fr', 'es', 'de', 'pt', 'it', 'zh', 'ja']

/** Public on purpose: it opens fictional accounts that only exist in the visitor's browser. */
export const DEMO_PASSWORD = 'demo1234'

/** Account that each app signs in to by default. */
export const DEMO_EMAILS = { frontend: 'customer@demo.test', admin: 'admin@demo.test' }

export interface DemoState {
  createdAt: number
  users: any[]
  countries: any[]
  locations: any[]
  cars: any[]
  bookings: any[]
  notifications: any[]
  bankDetails: any
  settings: any
}

const DAY = 24 * 60 * 60 * 1000
const K = 1000

const seedId = (kind: number, index: number) => `d${kind}${(index + 1).toString(16).padStart(22, '0')}`

export const toValues = (name: string) => LANGUAGES.map((language) => ({ _id: `d9${language}`, language, value: name }))

const PLACES: [string, number, number][] = [
  ['TP. Hồ Chí Minh', 10.7769, 106.7009],
  ['Hà Nội', 21.0285, 105.8542],
  ['Đà Nẵng', 16.0544, 108.2022],
  ['Đà Lạt', 11.9404, 108.4583],
  ['Nha Trang', 12.2388, 109.1967],
]

const SUPPLIERS = ['Nhà xe An Bình (mẫu)', 'Nhà xe Biển Xanh (mẫu)', 'Nhà xe Cao Nguyên (mẫu)']

// supplier and locations are indexes in the lists above
const CARS = [
  { supplier: 0, locations: [0, 1], name: 'Volkswagen Golf (mẫu)', image: 'volkswagen-golf.jpg', range: CarRange.Mini, type: CarType.Gasoline, gearbox: GearboxType.Manual, seats: 5, dailyPrice: 650 * K, weeklyPrice: 4200 * K, deposit: 3000 * K, mileage: 250, cancellation: 0, theftProtection: 40 * K, collisionDamageWaiver: 60 * K, fullInsurance: 120 * K, additionalDriver: 50 * K, fuelPolicy: FuelPolicy.FullToFull, blockOnPay: true },
  { supplier: 0, locations: [0, 2], name: 'Toyota Camry (mẫu)', image: 'toyota-camry.jpg', range: CarRange.Mini, type: CarType.Gasoline, gearbox: GearboxType.Automatic, seats: 5, dailyPrice: 1200 * K, discountedDailyPrice: 1100 * K, deposit: 5000 * K, mileage: 300, cancellation: 100 * K, theftProtection: 60 * K, collisionDamageWaiver: 90 * K, fullInsurance: 180 * K, additionalDriver: 80 * K, fuelPolicy: FuelPolicy.FullToFull, blockOnPay: true },
  { supplier: 1, locations: [0, 2, 4], name: 'Tesla Model 3 (mẫu)', image: 'tesla-model-3.jpg', range: CarRange.Mini, type: CarType.Electric, gearbox: GearboxType.Automatic, seats: 5, dailyPrice: 1600 * K, deposit: 8000 * K, mileage: 200, cancellation: 0, theftProtection: 0, collisionDamageWaiver: 120 * K, fullInsurance: 220 * K, additionalDriver: 0, fuelPolicy: FuelPolicy.LikeForLike, blockOnPay: true },
  { supplier: 1, locations: [0, 2, 4], name: 'Xe nhỏ 4 chỗ, số tự động (mẫu)', image: 'mini.png', range: CarRange.Mini, type: CarType.Gasoline, gearbox: GearboxType.Automatic, seats: 4, dailyPrice: 580 * K, deposit: 2000 * K, mileage: 200, cancellation: 50 * K, theftProtection: 30 * K, collisionDamageWaiver: 50 * K, fullInsurance: -1, additionalDriver: 50 * K, fuelPolicy: FuelPolicy.LikeForLike, blockOnPay: true },
  { supplier: 1, locations: [0, 2, 4], name: 'SUV 5 chỗ, số tự động (mẫu)', image: 'midi.png', range: CarRange.Midi, type: CarType.Gasoline, gearbox: GearboxType.Automatic, seats: 5, dailyPrice: 950 * K, weeklyPrice: 6000 * K, deposit: 4000 * K, mileage: -1, cancellation: 0, theftProtection: 50 * K, collisionDamageWaiver: 80 * K, fullInsurance: 150 * K, additionalDriver: 60 * K, fuelPolicy: FuelPolicy.FullToFull, blockOnPay: true },
  { supplier: 2, locations: [0, 3], name: 'SUV 7 chỗ, máy dầu (mẫu)', image: 'midi.png', range: CarRange.Midi, type: CarType.Diesel, gearbox: GearboxType.Automatic, seats: 7, dailyPrice: 1300 * K, deposit: 5000 * K, mileage: 300, cancellation: -1, theftProtection: 60 * K, collisionDamageWaiver: 90 * K, fullInsurance: 190 * K, additionalDriver: 80 * K, fuelPolicy: FuelPolicy.FullToFull, blockOnPay: true },
  { supplier: 2, locations: [0, 3], name: 'Xe van 9 chỗ (mẫu)', image: 'maxi.png', range: CarRange.Maxi, type: CarType.Diesel, gearbox: GearboxType.Manual, seats: 9, dailyPrice: 1800 * K, deposit: 6000 * K, mileage: -1, cancellation: 200 * K, theftProtection: 80 * K, collisionDamageWaiver: 120 * K, fullInsurance: 250 * K, additionalDriver: 100 * K, fuelPolicy: FuelPolicy.FullToFull, blockOnPay: true },
  { supplier: 2, locations: [1, 3], name: 'Xe nhỏ 5 chỗ, số sàn (mẫu)', image: 'mini.png', range: CarRange.Mini, type: CarType.Gasoline, gearbox: GearboxType.Manual, seats: 5, dailyPrice: 520 * K, deposit: 2000 * K, mileage: 200, cancellation: 0, theftProtection: 30 * K, collisionDamageWaiver: 50 * K, fullInsurance: 100 * K, additionalDriver: 50 * K, fuelPolicy: FuelPolicy.FullToFull, blockOnPay: true },
]

export const createState = (): DemoState => {
  const now = Date.now()
  const stamp = new Date(now).toISOString()
  const account = { language: 'vi', active: true, verified: true, blacklisted: false, enableEmailNotifications: true, payLater: true, licenseRequired: false, createdAt: stamp }

  const admin = { ...account, _id: seedId(1, 0), email: 'admin@demo.test', fullName: 'Quản trị viên mẫu', type: UserType.Admin }
  const suppliers = SUPPLIERS.map((fullName, index) => ({
    ...account, _id: seedId(2, index), email: `supplier-${'abc'[index]}@demo.test`, fullName, phone: '0900000000', type: UserType.Supplier, avatar: `supplier-${'abc'[index]}.svg`,
  }))
  const customers = [1, 2, 3].map((n, index) => ({
    ...account, _id: seedId(3, index), email: `customer${n === 1 ? '' : n}@demo.test`, fullName: `Khách hàng mẫu ${n}`, phone: '0900000001', type: UserType.User, birthDate: new Date(1995, 0, 1).toISOString(),
  }))

  const country = { _id: seedId(4, 0), values: toValues('Việt Nam') }
  const locations = PLACES.map(([name, latitude, longitude], index) => ({
    _id: seedId(5, index), country: country._id, latitude, longitude, values: toValues(name), parkingSpots: [],
  }))

  const cars = CARS.map(({ supplier, locations: carLocations, ...car }, index) => ({
    aircon: true,
    doors: 4,
    minimumAge: 21,
    available: true,
    fullyBooked: false,
    comingSoon: false,
    isDateBasedPrice: false,
    dateBasedPrices: [],
    trips: 0,
    amendments: 0,
    multimedia: [CarMultimedia.Bluetooth],
    ...car,
    _id: seedId(6, index),
    supplier: suppliers[supplier]._id,
    locations: carLocations.map((location) => locations[location]._id),
    updatedAt: stamp,
  }))

  // Each car gets back-to-back slots of 6 days, from 54 days ago to 24 days ahead, so demo bookings never overlap
  const today = new Date(now)
  today.setHours(10, 0, 0, 0)
  const pastStatuses = [BookingStatus.PaidInFull, BookingStatus.Paid, BookingStatus.Cancelled, BookingStatus.PaidInFull, BookingStatus.Reserved]
  const futureStatuses = [BookingStatus.Pending, BookingStatus.Paid, BookingStatus.Pending, BookingStatus.Deposit, BookingStatus.Reserved]
  const bookings: any[] = []
  let n = 0
  for (const [carIndex, car] of cars.entries()) {
    for (let slot = -9; slot < 4; slot += 1) {
      n += 1
      if ((n * 7 + carIndex) % 3 === 0) {
        continue
      }
      const from = new Date(today.getTime() + slot * 6 * DAY)
      const to = new Date(from.getTime() + (2 + (n % 4)) * DAY)
      const status = (slot < 0 ? pastStatuses : futureStatuses)[n % 5]
      const options = { cancellation: car.cancellation >= 0 && n % 2 === 0, amendments: true, fullInsurance: car.fullInsurance > 0 && n % 4 === 0 }
      bookings.push({
        ...options,
        _id: seedId(7, n),
        supplier: car.supplier,
        car: car._id,
        driver: customers[n % customers.length]._id,
        pickupLocation: car.locations[0],
        dropOffLocation: car.locations[0],
        from: from.toISOString(),
        to: to.toISOString(),
        status,
        price: bookcarsHelper.calculateTotalPrice(car as unknown as bookcarsTypes.Car, from, to, 0, options),
        cancelRequest: false,
        isDeposit: status === BookingStatus.Deposit,
        isPayedInFull: status === BookingStatus.PaidInFull,
        createdAt: new Date(Math.min(from.getTime() - (3 + (n % 9)) * DAY, now - n * 60 * 1000)).toISOString(),
      })
    }
  }

  return {
    createdAt: now,
    users: [admin, ...suppliers, ...customers],
    countries: [country],
    locations,
    cars,
    bookings,
    notifications: [],
    bankDetails: null,
    settings: { _id: seedId(8, 0), minPickupHours: 1, minRentalHours: 1, minPickupDropoffHour: 0, maxPickupDropoffHour: 23 },
  }
}
