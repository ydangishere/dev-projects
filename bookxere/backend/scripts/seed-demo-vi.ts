/**
 * Vietnamese demo data (VND): FICTIONAL suppliers, cars, customers and bookings, all labelled "(mẫu)".
 *
 * Runs only with NODE_ENV=development and only into a database without suppliers,
 * so that it never mixes demo records with existing data.
 */
import 'dotenv/config'
import fs from 'node:fs/promises'
import path from 'node:path'
import url from 'node:url'
import mongoose from 'mongoose'
import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import * as env from '../src/config/env.config'
import * as databaseHelper from '../src/utils/databaseHelper'
import * as authHelper from '../src/utils/authHelper'
import * as helper from '../src/utils/helper'
import * as logger from '../src/utils/logger'
import Booking from '../src/models/Booking'
import Car from '../src/models/Car'
import Country from '../src/models/Country'
import Location from '../src/models/Location'
import LocationValue from '../src/models/LocationValue'
import User from '../src/models/User'

const { BookingStatus, CarMultimedia, CarRange, CarType, FuelPolicy, GearboxType, UserType } = bookcarsTypes

// Same documented development password as seed-dev.ts, never used outside local databases
const PASSWORD = process.env.SEED_DEV_PASSWORD || 'B00kC4r5'
const DAY = 24 * 60 * 60 * 1000

const LOCATIONS = [
  { name: 'TP. Hồ Chí Minh', latitude: 10.7769, longitude: 106.7009 },
  { name: 'Hà Nội', latitude: 21.0285, longitude: 105.8542 },
  { name: 'Đà Nẵng', latitude: 16.0544, longitude: 108.2022 },
  { name: 'Đà Lạt', latitude: 11.9404, longitude: 108.4583 },
  { name: 'Nha Trang', latitude: 12.2388, longitude: 109.1967 },
]

const SUPPLIERS = [
  { email: 'supplier-a@demo.test', fullName: 'Nhà xe An Bình (mẫu)', licenseRequired: false },
  { email: 'supplier-b@demo.test', fullName: 'Nhà xe Biển Xanh (mẫu)', licenseRequired: false },
  { email: 'supplier-c@demo.test', fullName: 'Nhà xe Cao Nguyên (mẫu)', licenseRequired: false },
]

const CUSTOMERS = [
  { email: 'customer@demo.test', fullName: 'Khách hàng mẫu 1' },
  { email: 'customer2@demo.test', fullName: 'Khách hàng mẫu 2' },
  { email: 'customer3@demo.test', fullName: 'Khách hàng mẫu 3' },
]

const K = 1000
const common = {
  aircon: true,
  doors: 4,
  minimumAge: 21,
  available: true,
  isDateBasedPrice: false,
  dateBasedPrices: [],
  trips: 0,
  amendments: 0,
  multimedia: [CarMultimedia.Bluetooth],
}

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

const IMAGE_FOLDERS = ['backend/scripts/img', 'frontend/src/assets/img']

const findRepositoryRoot = async () => {
  let folder = path.dirname(url.fileURLToPath(import.meta.url))
  while (!(await helper.pathExists(path.join(folder, 'docker-compose.local.yml')))) {
    const parent = path.dirname(folder)
    if (parent === folder) {
      throw new Error('Repository root not found')
    }
    folder = parent
  }
  return folder
}

/** Neutral monogram. The public APIs only list suppliers that have an avatar. */
const createAvatar = async (id: string, letter: string) => {
  const filename = `${id}.svg`
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="60" height="30" viewBox="0 0 60 30"><rect width="60" height="30" rx="4" fill="#0D347D"/><text x="30" y="21" font-family="sans-serif" font-size="17" font-weight="700" text-anchor="middle" fill="#fff">${letter}</text></svg>`
  await helper.mkdir(env.CDN_USERS)
  await fs.writeFile(path.join(env.CDN_USERS, filename), svg)
  return filename
}

const createLocationName = async (name: string) => {
  // Every language gets the same value: the names are not translated
  const values = await LocationValue.create(env.LANGUAGES.map((language) => ({ language, value: name })))
  return values.map((value) => value._id)
}

const main = async () => {
  if (process.env.NODE_ENV !== 'development') {
    throw new Error('Demo seed requires NODE_ENV=development.')
  }
  if (!(await databaseHelper.connect(env.DB_URI, env.DB_SSL, env.DB_DEBUG))) {
    throw new Error('MongoDB connection failed. Check BC_DB_URI in backend/.env.')
  }

  try {
    if (await User.exists({ type: UserType.Supplier })) {
      logger.info('The database already contains suppliers: demo seed skipped, nothing changed.')
      return
    }

    const root = await findRepositoryRoot()
    const password = await authHelper.hashPassword(PASSWORD)
    const account = { password, language: 'vi', active: true, verified: true, blacklisted: false }

    const suppliers = await User.create(SUPPLIERS.map((supplier) => ({ ...account, ...supplier, type: UserType.Supplier, payLater: true, phone: '0900000000' })))
    for (const [index, supplier] of suppliers.entries()) {
      supplier.avatar = await createAvatar(supplier._id.toString(), 'ABC'[index])
      await supplier.save()
    }
    const customers = await User.create(CUSTOMERS.map((customer) => ({ ...account, ...customer, type: UserType.User, phone: '0900000001', birthDate: new Date(1995, 0, 1) })))

    const country = await Country.create({ values: await createLocationName('Việt Nam') })
    const locations: mongoose.Types.ObjectId[] = []
    for (const { name, latitude, longitude } of LOCATIONS) {
      const location = await Location.create({ country: country._id, values: await createLocationName(name), latitude, longitude })
      locations.push(location._id)
    }

    await helper.mkdir(env.CDN_CARS)
    const cars: InstanceType<typeof Car>[] = []
    for (const { supplier, locations: carLocations, image, ...data } of CARS) {
      const car = new Car({ ...common, ...data, supplier: suppliers[supplier]._id, locations: carLocations.map((index) => locations[index]) })
      for (const folder of IMAGE_FOLDERS) {
        const source = path.join(root, folder, image)
        if (await helper.pathExists(source)) {
          car.image = `${car._id.toString()}${path.extname(image)}`
          await fs.copyFile(source, path.join(env.CDN_CARS, car.image))
          break
        }
      }
      await car.save()
      cars.push(car)
    }

    // Each car gets back-to-back slots of 6 days, from 54 days ago to 24 days ahead, so demo bookings never overlap
    const today = new Date()
    today.setHours(10, 0, 0, 0)
    const pastStatuses = [BookingStatus.PaidInFull, BookingStatus.Paid, BookingStatus.Cancelled, BookingStatus.PaidInFull, BookingStatus.Reserved]
    const futureStatuses = [BookingStatus.Pending, BookingStatus.Paid, BookingStatus.Pending, BookingStatus.Deposit, BookingStatus.Reserved]
    const bookings: Record<string, unknown>[] = []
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
        const createdAt = new Date(Math.min(from.getTime() - (3 + (n % 9)) * DAY, Date.now() - n * 60 * 1000))
        bookings.push({
          ...options,
          supplier: car.supplier,
          car: car._id,
          driver: customers[n % customers.length]._id,
          pickupLocation: car.locations[0],
          dropOffLocation: car.locations[0],
          from,
          to,
          status,
          price: bookcarsHelper.calculateTotalPrice(car.toObject() as unknown as bookcarsTypes.Car, from, to, 0, options),
          isDeposit: status === BookingStatus.Deposit,
          isPayedInFull: status === BookingStatus.PaidInFull,
          createdAt,
          updatedAt: createdAt,
        })
      }
    }
    await Booking.insertMany(bookings, { timestamps: false })

    logger.info(`Demo seed completed: ${suppliers.length} suppliers, ${cars.length} cars, ${locations.length} locations, ${bookings.length} bookings (all fictional).`)
  } finally {
    await databaseHelper.close()
  }
}

try {
  await main()
} catch (error) {
  logger.error('Demo seed failed:', error)
  process.exitCode = 1
}
