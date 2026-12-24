import * as bookcarsTypes from ':bookcars-types'
import * as bookcarsHelper from ':bookcars-helper'
import { createState, DEMO_EMAILS, DemoState, LANGUAGES } from './seed'

/**
 * In-browser stand-in for the backend, used ONLY by the static demo build (VITE_DEMO=true).
 *
 * It answers the API calls of both web apps with fictional data kept in localStorage.
 * It is not a backend: nothing reaches a server, there is no payment, no email and no real access control.
 * Endpoints that cannot be imitated honestly answer 501.
 */

const { AppType, BookingStatus, CarSort, UserType } = bookcarsTypes

const STORAGE_KEY = 'bookxere-demo'
const LATENCY = 120
const MAX_AGE = 7 * 24 * 60 * 60 * 1000
const RESERVED = [BookingStatus.Deposit, BookingStatus.Paid, BookingStatus.PaidInFull, BookingStatus.Reserved]
const SESSION_KEYS = { [AppType.Frontend]: 'bc-fe-user', [AppType.Admin]: 'bc-be-user' }

class DemoError extends Error {
  status: number

  constructor(status: number, message = '') {
    super(message)
    this.status = status
  }
}

interface Reply { status: number, data: any }
interface Context { db: DemoState, params: string[], keyword: string, sessionId: string, body: any, user: any, app: string }
type Handler = (context: Context) => Reply | void

const ok = (data: any = ''): Reply => ({ status: 200, data })
const noContent = (): Reply => ({ status: 204, data: '' })

const load = (): DemoState => {
  try {
    const db = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null') as DemoState | null
    if (db && Date.now() - db.createdAt < MAX_AGE) {
      return db
    }
  } catch (err) {
    console.error(err)
  }
  return createState()
}

const save = (db: DemoState) => localStorage.setItem(STORAGE_KEY, JSON.stringify(db))

/** Forget everything the visitor did in the demo, in both apps. */
export const resetDemo = () => {
  localStorage.removeItem(STORAGE_KEY)
  Object.values(SESSION_KEYS).forEach((key) => localStorage.removeItem(key))
}

// Starts with a letter: axios would turn an all-digit identifier into a number
const newId = () => `e${Array.from(crypto.getRandomValues(new Uint8Array(12)), (byte) => byte.toString(16).padStart(2, '0')).join('').slice(1)}`

const byId = (list: any[], id?: string) => list.find((item) => item._id === id)
const idOf = (value: any): string => value?._id ?? value
const contains = (keyword: string, ...values: (string | undefined)[]) => values.some((value) => value?.toLowerCase().includes(keyword.toLowerCase()))
const compare = (a: string, b: string) => a.localeCompare(b, 'vi')

const paginate = (list: any[], page: string, size: string) => {
  const start = (Number(page) - 1) * Number(size)
  return [{ resultData: list.slice(start, start + Number(size)), pageInfo: list.length > 0 ? [{ totalRecords: list.length }] : [] }]
}

const requireUser = ({ user }: Context) => {
  if (!user) {
    throw new DemoError(401)
  }
  return user
}

const requireStaff = (context: Context) => {
  const user = requireUser(context)
  if (user.type === UserType.User) {
    throw new DemoError(403)
  }
  return user
}

const requireAdmin = (context: Context) => {
  if (requireUser(context).type !== UserType.Admin) {
    throw new DemoError(403)
  }
}

const requireItem = (item: any) => {
  if (!item) {
    throw new DemoError(400, 'Not found')
  }
  return item
}

/** Staff of a supplier only work on the records of that supplier. */
const requireOwner = (context: Context, supplierId: string) => {
  const user = requireStaff(context)
  if (user.type === UserType.Supplier && user._id !== supplierId) {
    throw new DemoError(403)
  }
}

// Shapes returned by the API ------------------------------------------------

const nameIn = (item: any, language: string) => (item.values.find((value: any) => value.language === language) ?? item.values[0]).value

const toSupplier = (db: DemoState, id: string) => {
  const { _id, fullName, avatar, payLater, licenseRequired, priceChangeRate } = byId(db.users, id)
  return { _id, fullName, avatar, payLater, licenseRequired, priceChangeRate }
}

const toCountry = (country: any, language: string) => country && ({ ...country, name: nameIn(country, language) })

const toLocation = (db: DemoState, id: string, language: string): any => {
  const location = byId(db.locations, id)
  return location && {
    ...location,
    name: nameIn(location, language),
    country: toCountry(byId(db.countries, location.country), language),
    parentLocation: location.parentLocation ? toLocation(db, location.parentLocation, language) : undefined,
  }
}

const toCar = (db: DemoState, car: any) => ({ ...car, supplier: toSupplier(db, car.supplier) })

const toBooking = (db: DemoState, booking: any, language: string) => {
  const { _id, fullName, avatar } = byId(db.users, booking.driver)
  return {
    ...booking,
    supplier: toSupplier(db, booking.supplier),
    car: toCar(db, byId(db.cars, booking.car)),
    driver: { _id, fullName, avatar },
    pickupLocation: toLocation(db, booking.pickupLocation, language),
    dropOffLocation: toLocation(db, booking.dropOffLocation, language),
  }
}

const toSession = ({ _id, email, fullName, language, enableEmailNotifications, blacklisted, avatar }: any) => (
  { _id, email, fullName, language, enableEmailNotifications, blacklisted, avatar }
)

// Rules shared by several endpoints -----------------------------------------

const matchesFilters = (car: any, filters: any) => {
  const { carType, gearbox, mileage, fuelPolicy, deposit, carSpecs, ranges, multimedia, rating, seats, availability } = filters
  const mileageType = car.mileage === -1 ? bookcarsTypes.Mileage.Unlimited : bookcarsTypes.Mileage.Limited
  const availabilityType = car.available ? bookcarsTypes.Availablity.Available : bookcarsTypes.Availablity.Unavailable
  return (!carType || carType.includes(car.type))
    && (!gearbox || gearbox.includes(car.gearbox))
    && (!mileage || mileage.includes(mileageType))
    && (!fuelPolicy || fuelPolicy.includes(car.fuelPolicy))
    && (!ranges || ranges.includes(car.range))
    && (!Array.isArray(availability) || availability.includes(availabilityType))
    && (!(deposit > -1) || deposit === 0 || car.deposit <= deposit)
    && (!carSpecs?.aircon || car.aircon)
    && (!carSpecs?.moreThanFourDoors || car.doors > 4)
    && (!carSpecs?.moreThanFiveSeats || car.seats > 5)
    && (multimedia ?? []).every((option: string) => car.multimedia.includes(option))
    && (!(rating > 0) || car.rating >= rating)
    && (!(seats > 0) || (seats === 6 ? car.seats > 5 : car.seats === seats))
}

const hasConflict = (db: DemoState, booking: any) => (
  !!byId(db.cars, booking.car)?.blockOnPay && db.bookings.some((other) => (
    other._id !== booking._id
    && other.car === booking.car
    && RESERVED.includes(other.status)
    && new Date(other.from) < new Date(booking.to)
    && new Date(other.to) > new Date(booking.from)
  ))
)

const assertNoConflict = (db: DemoState, booking: any) => {
  if (RESERVED.includes(booking.status) && hasConflict(db, booking)) {
    throw new DemoError(409, 'The car is already booked for these dates')
  }
}

const searchCars = ({ db, body }: Context) => {
  if (!body.from || !body.to) {
    throw new DemoError(400, 'Dates are required')
  }
  const days = bookcarsHelper.days(new Date(body.from), new Date(body.to))
  return db.cars.filter((car) => {
    const supplier = byId(db.users, car.supplier)
    return car.locations.some((id: string) => id === body.pickupLocation || byId(db.locations, id)?.parentLocation === body.pickupLocation)
      && car.available
      && !car.fullyBooked
      && !supplier.blacklisted
      && (!supplier.minimumRentalDays || supplier.minimumRentalDays <= days)
      && matchesFilters(car, body)
      && !hasConflict(db, { car: car._id, from: body.from, to: body.to })
  })
}

const countBySupplier = (db: DemoState, cars: any[]) => (
  db.users
    .map((user) => ({ _id: user._id, fullName: user.fullName, avatar: user.avatar, carCount: cars.filter((car) => car.supplier === user._id).length }))
    .filter(({ carCount }) => carCount > 0)
    .sort((a, b) => compare(a.fullName, b.fullName))
)

const listSuppliers = (db: DemoState, keyword = '') => (
  db.users
    .filter((user) => user.type === UserType.Supplier && contains(keyword, user.fullName))
    .map(({ _id, fullName, avatar }) => ({ _id, fullName, avatar }))
    .sort((a, b) => compare(a.fullName, b.fullName))
)

const notify = (db: DemoState, users: string[], booking: string, message: string) => {
  users.forEach((user) => db.notifications.push({ _id: newId(), user, message, booking, isRead: false, createdAt: new Date().toISOString() }))
}

const notifyStaff = (db: DemoState, booking: any, message: string) => (
  notify(db, [booking.supplier, ...db.users.filter((user) => user.type === UserType.Admin).map((user) => user._id)], booking._id, message)
)

const notifyDriver = (db: DemoState, booking: any) => notify(db, [booking.driver], booking._id, `Trạng thái đơn ${booking._id} đã thay đổi.`)

const toBookingRecord = (booking: any) => {
  const record = { ...booking }
  for (const key of ['supplier', 'car', 'driver', 'pickupLocation', 'dropOffLocation']) {
    record[key] = idOf(booking[key])
  }
  return record
}

const toCarRecord = ({ loggedUser, dateBasedPrices, ...car }: any) => ({
  ...car,
  supplier: idOf(car.supplier),
  locations: car.locations.map(idOf),
  dateBasedPrices: (dateBasedPrices ?? []).map((price: any) => ({ ...price, _id: price._id ?? newId() })),
  updatedAt: new Date().toISOString(),
})

const mergeValues = (names: { language: string, name: string }[]) => (
  LANGUAGES.map((language) => ({ _id: `d9${language}`, language, value: (names.find((name) => name.language === language) ?? names[0]).name }))
)

const isNameFree = (list: any[], { language, name }: any) => (
  list.some((item) => nameIn(item, language).toLowerCase() === String(name).trim().toLowerCase()) ? noContent() : ok()
)

/** Never keep a password, even in the browser of the visitor. */
const withoutPassword = ({ password, ...user }: any) => user

const addUser = (db: DemoState, data: any) => {
  const email = data.email?.trim().toLowerCase()
  if (email && db.users.some((user) => user.email === email)) {
    throw new DemoError(400, 'An account already exists for this email')
  }
  const user = {
    active: true,
    verified: true,
    blacklisted: false,
    enableEmailNotifications: true,
    payLater: true,
    licenseRequired: false,
    language: 'vi',
    type: UserType.User,
    ...withoutPassword(data),
    _id: newId(),
    email,
    createdAt: new Date().toISOString(),
  }
  db.users.push(user)
  return user
}

const removeUsers = (db: DemoState, ids: string[]) => {
  const isRemoved = (id: string) => ids.includes(id)
  db.users = db.users.filter((user) => !isRemoved(user._id))
  db.cars = db.cars.filter((car) => !isRemoved(car.supplier))
  db.bookings = db.bookings.filter((booking) => !isRemoved(booking.supplier) && !isRemoved(booking.driver))
  db.notifications = db.notifications.filter((notification) => !isRemoved(notification.user))
}

// Endpoints -----------------------------------------------------------------

const readNotifications = (isRead: boolean): Handler => (context) => {
  const user = requireUser(context)
  context.db.notifications.filter((item) => item.user === user._id && context.body.ids.includes(item._id)).forEach((item) => { item.isRead = isRead })
}

const routes: [string, string, Handler][] = [
  // Session and users
  // Any email and password open the demo: an unknown email gets the sample account of the app
  ['post', 'sign-in/:type', ({ db, params: [type], body }) => {
    const isAllowed = (user: any) => user && (type === AppType.Admin) === (user.type !== UserType.User)
    const email = String(body.email).trim().toLowerCase()
    const found = db.users.find((user) => user.email === email)
    const sample = db.users.find((user) => user.email === DEMO_EMAILS[type as keyof typeof DEMO_EMAILS])
    const user = [found, sample, db.users.find(isAllowed)].find(isAllowed)
    return user ? ok(toSession(user)) : noContent()
  }],
  ['post', 'sign-out', () => undefined],
  ['post', 'validate-access-token', (context) => { requireUser(context) }],
  ['post', 'validate-email', () => undefined],
  ['post', 'sign-up', ({ db, body }) => { addUser(db, { ...body, type: UserType.User }) }],
  ['get', 'user/:id', (context) => {
    const user = requireUser(context)
    if (user.type === UserType.User && user._id !== context.params[0]) {
      throw new DemoError(403)
    }
    const found = byId(context.db.users, context.params[0])
    return found ? ok(found) : noContent()
  }],
  ['post', 'users/:page/:size', (context) => {
    requireStaff(context)
    const { db, body, keyword, params: [page, size] } = context
    const users = db.users.filter((user) => body.types.includes(user.type) && user._id !== body.user && contains(keyword, user.fullName, user.email))
    return ok(paginate(users.sort((a, b) => compare(a.fullName, b.fullName)), page, size))
  }],
  ['post', 'create-user', (context) => {
    requireStaff(context)
    addUser(context.db, context.body)
  }],
  ['post', 'update-user', (context) => {
    const user = requireUser(context)
    const { _id, email, type, ...data } = withoutPassword(context.body)
    if (user.type === UserType.User && user._id !== _id) {
      throw new DemoError(403)
    }
    Object.assign(requireItem(byId(context.db.users, _id)), data, user.type === UserType.Admin && type ? { type } : {})
  }],
  ['post', 'update-language', (context) => { requireUser(context).language = context.body.language }],
  ['post', 'update-email-notifications', (context) => { requireUser(context).enableEmailNotifications = context.body.enableEmailNotifications }],
  ['post', 'delete-users', (context) => {
    requireAdmin(context)
    removeUsers(context.db, context.body)
  }],
  ['get', 'has-password/:id', () => ok()],

  // Suppliers
  ['get', 'all-suppliers', ({ db }) => ok(listSuppliers(db).filter(({ avatar }) => avatar))],
  ['get', 'suppliers/:page/:size', ({ db, keyword, params: [page, size] }) => ok(paginate(listSuppliers(db, keyword), page, size))],
  ['get', 'supplier/:id', ({ db, params: [id] }) => {
    const supplier = byId(db.users, id)
    return supplier ? ok({ ...supplier, contracts: supplier.contracts ?? [] }) : noContent()
  }],
  ['post', 'frontend-suppliers', (context) => ok(countBySupplier(context.db, searchCars(context)))],
  ['post', 'admin-suppliers', ({ db, body }) => ok(countBySupplier(db, db.cars.filter((car) => matchesFilters(car, body))))],
  ['post', 'validate-supplier', ({ db, body }) => (
    db.users.some((user) => user.type === UserType.Supplier && user.fullName.toLowerCase() === body.fullName.trim().toLowerCase()) ? noContent() : ok()
  )],
  ['put', 'update-supplier', (context) => {
    const { _id, ...data } = context.body
    requireOwner(context, _id)
    return ok(Object.assign(requireItem(byId(context.db.users, _id)), data))
  }],
  ['delete', 'delete-supplier/:id', (context) => {
    requireAdmin(context)
    removeUsers(context.db, context.params)
  }],

  // Countries and locations
  ['get', 'countries/:page/:size/:language', ({ db, keyword, params: [page, size, language] }) => (
    ok(paginate(db.countries.map((country) => toCountry(country, language)).filter(({ name }) => contains(keyword, name)), page, size))
  )],
  ['get', 'countries-with-locations/:language/:imageRequired/:minLocations', ({ db, keyword, params: [language, imageRequired, minLocations] }) => (
    ok(db.countries
      .map((country) => ({
        ...toCountry(country, language),
        locations: db.locations
          .filter((location) => location.country === country._id && (imageRequired !== 'true' || location.image))
          .map((location) => ({ ...location, name: nameIn(location, language) })),
      }))
      .filter(({ name, locations }) => contains(keyword, name) && locations.length >= Number(minLocations)))
  )],
  ['get', 'country/:id/:language', ({ db, params: [id, language] }) => ok(toCountry(requireItem(byId(db.countries, id)), language))],
  ['get', 'check-country/:id', ({ db, params: [id] }) => (db.locations.some((location) => location.country === id) ? ok() : noContent())],
  ['post', 'validate-country', ({ db, body }) => isNameFree(db.countries, body)],
  ['post', 'create-country', (context) => {
    requireStaff(context)
    context.db.countries.push({ _id: newId(), values: mergeValues(context.body.names) })
  }],
  ['put', 'update-country/:id', (context) => {
    requireAdmin(context)
    requireItem(byId(context.db.countries, context.params[0])).values = mergeValues(context.body)
  }],
  ['delete', 'delete-country/:id', (context) => {
    requireAdmin(context)
    context.db.countries = context.db.countries.filter(({ _id }) => _id !== context.params[0])
  }],
  ['get', 'locations/:page/:size/:language', ({ db, keyword, params: [page, size, language] }) => (
    ok(paginate(
      db.locations.map(({ _id }) => toLocation(db, _id, language)).filter(({ name }) => contains(keyword, name)).sort((a, b) => compare(a.name, b.name)),
      page,
      size,
    ))
  )],
  ['get', 'locations-with-position/:language', ({ db, params: [language] }) => (
    ok(db.locations.filter(({ latitude, longitude }) => latitude && longitude).map((location) => ({ ...location, name: nameIn(location, language) })))
  )],
  ['get', 'location/:id/:language', ({ db, params: [id, language] }) => {
    const location = toLocation(db, id, language)
    return location ? ok(location) : noContent()
  }],
  ['get', 'location-id/:name/:language', ({ db, params: [name, language] }) => {
    const location = db.locations.find((item) => nameIn(item, language).toLowerCase() === name.toLowerCase())
    return location ? ok(location._id) : noContent()
  }],
  ['get', 'check-location/:id', ({ db, params: [id] }) => (db.cars.some((car) => car.locations.includes(id)) ? ok() : noContent())],
  ['post', 'validate-location', ({ db, body }) => isNameFree(db.locations, body)],
  ['post', 'create-location', (context) => {
    requireStaff(context)
    const { names, ...data } = context.body
    context.db.locations.push({ parkingSpots: [], ...data, image: undefined, _id: newId(), values: mergeValues(names) })
  }],
  ['put', 'update-location/:id', (context) => {
    requireStaff(context)
    const { names, ...data } = context.body
    const [id] = context.params
    Object.assign(requireItem(byId(context.db.locations, id)), data, { values: mergeValues(names) })
    return ok(toLocation(context.db, id, context.user.language))
  }],
  ['delete', 'delete-location/:id', (context) => {
    requireStaff(context)
    context.db.locations = context.db.locations.filter(({ _id }) => _id !== context.params[0])
  }],

  // Cars
  ['post', 'frontend-cars/:page/:size', (context) => {
    const { db, body, params: [page, size] } = context
    const direction = body.sort === CarSort.PriceDesc ? -1 : 1
    const cars = searchCars(context)
      .filter((car) => (!body.suppliers || body.suppliers.includes(car.supplier)) && (!body.car || body.car === car._id) && (body.includeComingSoonCars || !car.comingSoon))
      .sort((a, b) => (body.sort === CarSort.SeatsDesc ? b.seats - a.seats : 0) || direction * (a.dailyPrice - b.dailyPrice))
    return ok(paginate(cars.map((car) => toCar(db, car)), page, size))
  }],
  ['post', 'cars/:page/:size', (context) => {
    requireStaff(context)
    const { db, body, keyword, params: [page, size] } = context
    const cars = db.cars
      .filter((car) => body.suppliers.includes(car.supplier) && contains(keyword, car.name, car.licensePlate) && matchesFilters(car, body))
      .sort((a, b) => compare(b.updatedAt, a.updatedAt))
    return ok(paginate(cars.map((car) => toCar(db, car)), page, size))
  }],
  ['post', 'booking-cars/:page/:size', ({ db, body, keyword, params: [page, size] }) => (
    ok(paginate(
      db.cars.filter((car) => car.supplier === body.supplier && car.locations.includes(body.pickupLocation) && car.available && contains(keyword, car.name)).map((car) => toCar(db, car)),
      page,
      size,
    )[0].resultData)
  )],
  ['get', 'car/:id/:language', ({ db, params: [id, language] }) => {
    const car = byId(db.cars, id)
    return car ? ok({ ...toCar(db, car), locations: car.locations.map((location: string) => toLocation(db, location, language)) }) : noContent()
  }],
  ['get', 'check-car/:id', ({ db, params: [id] }) => (db.bookings.some((booking) => booking.car === id) ? ok() : noContent())],
  ['get', 'validate-license-plate/:plate', ({ db, params: [plate] }) => (db.cars.some((car) => car.licensePlate === plate) ? noContent() : ok())],
  ['get', 'validate-license-plate/:id/:plate', ({ db, params: [id, plate] }) => (db.cars.some((car) => car._id !== id && car.licensePlate === plate) ? noContent() : ok())],
  ['post', 'create-car', (context) => {
    requireOwner(context, idOf(context.body.supplier))
    const car = { trips: 0, ...toCarRecord(context.body), _id: newId() }
    context.db.cars.push(car)
    return ok(car)
  }],
  ['put', 'update-car', (context) => {
    const car = requireItem(byId(context.db.cars, context.body._id))
    requireOwner(context, car.supplier)
    const { image, ...data } = toCarRecord(context.body)
    Object.assign(car, data)
  }],
  ['delete', 'delete-car/:id', (context) => {
    const { db, params: [id] } = context
    requireOwner(context, requireItem(byId(db.cars, id)).supplier)
    db.cars = db.cars.filter((car) => car._id !== id)
    db.bookings = db.bookings.filter((booking) => booking.car !== id)
  }],
  // Files are not kept: a new car gets the picture of the sample cars
  ['post', 'create-car-image', () => ok('mini.png')],
  ['post', 'delete-temp-car-image/:image', () => undefined],

  // Bookings
  ['post', 'checkout', (context) => {
    const { db, body, user } = context
    if (!body.payLater) {
      throw new DemoError(501, 'Online payment is not available in the demo')
    }
    const input = toBookingRecord(body.booking)
    const existing = db.bookings.find((booking) => booking.sessionId === body.sessionId)
    if (existing) {
      return ok({ bookingId: existing._id })
    }
    const car = requireItem(byId(db.cars, input.car))
    if (hasConflict(db, input)) {
      throw new DemoError(409, 'The car is already booked for these dates')
    }
    const supplier = byId(db.users, car.supplier)
    const driver = user ?? addUser(db, { ...body.driver, verified: false, active: false })
    const booking = {
      ...input,
      _id: newId(),
      supplier: car.supplier,
      driver: driver._id,
      _additionalDriver: body.additionalDriver,
      sessionId: body.sessionId,
      status: BookingStatus.Pending,
      cancelRequest: false,
      price: bookcarsHelper.calculateTotalPrice(car, new Date(input.from), new Date(input.to), supplier.priceChangeRate || 0, input),
      createdAt: new Date().toISOString(),
    }
    db.bookings.push(booking)
    notifyStaff(db, booking, `${driver.fullName} đã đặt đơn ${booking._id}.`)
    return ok({ bookingId: booking._id })
  }],
  ['post', 'bookings/:page/:size/:language', (context) => {
    const user = requireUser(context)
    const { db, body, params: [page, size, language] } = context
    const { from, to, dateBetween, pickupLocation, dropOffLocation, keyword } = body.filter ?? {}
    const suppliers = user.type === UserType.Supplier ? [user._id] : body.suppliers
    const dayStart = new Date(dateBetween ?? 0).setHours(0, 0, 0, 0)
    const dayEnd = new Date(dateBetween ?? 0).setHours(23, 59, 59, 999)
    const bookings = db.bookings
      .filter((booking) => (
        suppliers.includes(booking.supplier)
        && body.statuses.includes(booking.status)
        && (user.type !== UserType.User || booking.driver === user._id)
        && (!body.car || booking.car === body.car)
        && (!dateBetween || (new Date(booking.from).getTime() <= dayEnd && new Date(booking.to).getTime() >= dayStart))
        && (dateBetween || !from || new Date(booking.from) >= new Date(from))
        && (!to || new Date(booking.to) <= new Date(to))
        && (!pickupLocation || booking.pickupLocation === pickupLocation)
        && (!dropOffLocation || booking.dropOffLocation === dropOffLocation)
      ))
      .map((booking) => toBooking(db, booking, language))
      .filter((booking) => !keyword || booking._id === keyword || contains(keyword, booking.supplier.fullName, booking.driver.fullName, booking.car.name))
      .sort((a, b) => compare(b.createdAt, a.createdAt))
    return ok(paginate(bookings, page, size))
  }],
  ['get', 'booking/:id/:language', ({ db, user, sessionId, params: [id, language] }) => {
    const booking = byId(db.bookings, id)
    if (!booking) {
      return noContent()
    }
    const isAllowed = (sessionId && booking.sessionId === sessionId) || user?.type === UserType.Admin || [booking.driver, booking.supplier].includes(user?._id)
    if (!isAllowed) {
      throw new DemoError(403)
    }
    return ok(toBooking(db, booking, language))
  }],
  ['get', 'booking-id/:sessionId', ({ db, params: [sessionId] }) => {
    const booking = db.bookings.find((item) => item.sessionId === sessionId)
    return booking ? ok(booking._id) : noContent()
  }],
  ['post', 'create-booking', (context) => {
    const { db, body } = context
    const booking = { cancelRequest: false, ...toBookingRecord(body.booking), _id: newId(), createdAt: new Date().toISOString() }
    requireOwner(context, booking.supplier)
    if (body.additionalDriver) {
      booking._additionalDriver = body.additionalDriver
    }
    assertNoConflict(db, booking)
    db.bookings.push(booking)
    return ok(booking)
  }],
  ['put', 'update-booking', (context) => {
    const { db, body } = context
    const booking = requireItem(byId(db.bookings, body.booking._id))
    requireOwner(context, booking.supplier)
    const updated = { ...booking, ...toBookingRecord(body.booking), _additionalDriver: body.additionalDriver }
    assertNoConflict(db, updated)
    const hasNewStatus = updated.status !== booking.status
    Object.assign(booking, updated)
    if (hasNewStatus) {
      notifyDriver(db, booking)
    }
  }],
  ['post', 'update-booking-status', (context) => {
    const user = requireStaff(context)
    const { db, body: { ids, status } } = context
    const bookings = db.bookings.filter((booking) => ids.includes(booking._id) && (user.type === UserType.Admin || booking.supplier === user._id))
    bookings.forEach((booking) => {
      if (booking.status !== status) {
        assertNoConflict(db, { ...booking, status })
        booking.status = status
        notifyDriver(db, booking)
      }
    })
  }],
  ['post', 'delete-bookings', (context) => {
    const user = requireStaff(context)
    context.db.bookings = context.db.bookings.filter((booking) => !context.body.includes(booking._id) || (user.type === UserType.Supplier && booking.supplier !== user._id))
  }],
  ['post', 'cancel-booking/:id', (context) => {
    const user = requireUser(context)
    const booking = byId(context.db.bookings, context.params[0])
    if (!booking?.cancellation || booking.cancelRequest) {
      return noContent()
    }
    if (user.type !== UserType.Admin && ![booking.driver, booking.supplier].includes(user._id)) {
      throw new DemoError(403)
    }
    booking.cancelRequest = true
    notifyStaff(context.db, booking, `${byId(context.db.users, booking.driver).fullName} đã yêu cầu hủy đơn ${booking._id}.`)
    return ok()
  }],

  // Notifications
  ['get', 'notification-counter/:userId', (context) => {
    const user = requireUser(context)
    return ok({ user: user._id, count: context.db.notifications.filter((item) => item.user === user._id && !item.isRead).length })
  }],
  ['get', 'notifications/:userId/:page/:size', (context) => {
    const user = requireUser(context)
    const { db, params: [, page, size] } = context
    return ok(paginate(db.notifications.filter((item) => item.user === user._id).sort((a, b) => compare(b.createdAt, a.createdAt)), page, size))
  }],
  ['post', 'mark-notifications-as-read/:userId', readNotifications(true)],
  ['post', 'mark-notifications-as-unread/:userId', readNotifications(false)],
  ['post', 'delete-notifications/:userId', (context) => {
    const user = requireUser(context)
    context.db.notifications = context.db.notifications.filter((item) => item.user !== user._id || !context.body.ids.includes(item._id))
  }],

  // Settings
  ['get', 'settings', ({ db }) => ok(db.settings)],
  ['put', 'update-settings', (context) => {
    requireAdmin(context)
    return ok(Object.assign(context.db.settings, context.body))
  }],
  ['get', 'bank-details', ({ db }) => ok(db.bankDetails)],
]

const compiledRoutes = routes.map(([method, path, handler]) => ({
  method,
  handler,
  // Two apps, two spellings: "Notifications" and "notifications"
  pattern: new RegExp(`^/api/${path.replace(/:\w+/g, '([^/]+)')}/?$`, 'i'),
}))

const getSessionUser = (db: DemoState, app: string) => {
  try {
    const session = JSON.parse(localStorage.getItem(SESSION_KEYS[app as keyof typeof SESSION_KEYS]) ?? 'null')
    return byId(db.users, session?._id)
  } catch {
    return undefined
  }
}

const handle = (app: string, config: any): Reply => {
  const { pathname, searchParams } = new URL(String(config.url).trim(), 'https://demo.invalid')
  const method = String(config.method).toLowerCase()
  const route = compiledRoutes.find((item) => item.method === method && item.pattern.test(pathname))
  if (!route) {
    throw new DemoError(501, 'Not available in the demo')
  }

  const db = load()
  const reply = route.handler({
    db,
    app,
    params: route.pattern.exec(pathname)!.slice(1).map(decodeURIComponent),
    keyword: searchParams.get('s') ?? '',
    sessionId: searchParams.get('sessionId') ?? '',
    body: typeof config.data === 'string' ? JSON.parse(config.data) : config.data,
    user: getSessionUser(db, app),
  }) ?? ok()
  save(db)
  // A copy, as if it came from the network
  return { status: reply.status, data: reply.data === '' ? '' : JSON.parse(JSON.stringify(reply.data)) }
}

/** Axios adapter that answers in the browser instead of sending the request. */
export const createDemoAdapter = (app: string) => async (config: any): Promise<any> => {
  // The screens expect answers to arrive after a render, as they do over a network
  await new Promise((resolve) => { setTimeout(resolve, LATENCY) })
  try {
    const { status, data } = handle(app, config)
    return { status, data, statusText: '', headers: {}, config }
  } catch (err) {
    if (err instanceof DemoError) {
      const response = { status: err.status, data: err.message, statusText: '', headers: {}, config }
      throw Object.assign(new Error(`Demo: ${err.status} ${err.message}`), { isAxiosError: true, config, response })
    }
    throw err
  }
}
