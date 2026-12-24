// End-to-end check of the pay-later booking flow against the local development API with the demo data.
// Usage: node __scripts/smoke-booking-flow.mjs   (backend running, database filled by "npm run seed:demo-vi")
// The checkout API is rate limited: wait between two runs.
// It creates bookings and guest customers named "Smoke" in the development database, then deletes both.
import fs from 'node:fs'

const env = Object.fromEntries(
  fs.readFileSync(new URL('../backend/.env', import.meta.url), 'utf8')
    .split(/\r?\n/)
    .map((line) => /^(\w+)=(.*)$/.exec(line))
    .filter(Boolean)
    .map(([, key, value]) => [key, value.replace(/\s+#.*$/, '').replace(/^"(.*)"$/, '$1')]),
)
const API = `http://localhost:${env.BC_PORT}`
const PASSWORD = process.env.SEED_DEV_PASSWORD || /SEED_DEV_PASSWORD \|\| '([^']+)'/.exec(
  fs.readFileSync(new URL('../backend/scripts/seed-demo-vi.ts', import.meta.url), 'utf8'),
)[1]
const HOSTS = { admin: env.BC_ADMIN_HOST, frontend: env.BC_FRONTEND_HOST }

let failures = 0
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : `  -> ${detail}`}`)
  failures += ok ? 0 : 1
}

const client = (origin) => {
  const cookies = new Map()
  return async (method, path, body) => {
    const res = await fetch(API + path, {
      method,
      headers: { 'Content-Type': 'application/json', Origin: HOSTS[origin], Cookie: [...cookies].map((pair) => pair.join('=')).join('; ') },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    for (const value of res.headers.getSetCookie()) {
      const [, name, content] = /^([^=]+)=([^;]*)/.exec(value)
      cookies.set(name, content)
    }
    if (res.status === 429) {
      throw new Error(`${path}: rate limit reached, wait a few minutes before the next run`)
    }
    const text = await res.text()
    let data = text
    try {
      data = JSON.parse(text)
    } catch {
      // plain text answer
    }
    return { status: res.status, data }
  }
}

const signIn = async (origin, email) => {
  const call = client(origin)
  const { status } = await call('POST', `/api/sign-in/${origin}`, { email, password: PASSWORD })
  check(`sign in ${email}`, status === 200, status)
  return call
}

const guest = client('frontend')
const admin = await signIn('admin', env.BC_ADMIN_EMAIL)
const supplierA = await signIn('admin', 'supplier-a@demo.test')
const supplierB = await signIn('admin', 'supplier-b@demo.test')
const customer = await signIn('frontend', 'customer@demo.test')

const suppliers = (await guest('GET', '/api/all-suppliers')).data
const location = (await guest('GET', '/api/locations/1/10/vi/?s=Minh')).data[0].resultData[0]._id

// A random far-away period, so that repeated runs do not meet each other
const start = new Date(Date.UTC(2028, 0, 1 + Math.floor(Math.random() * 700), 3))
const from = start.toISOString()
const to = new Date(start.getTime() + 2 * 86400000).toISOString()
const search = {
  suppliers: suppliers.map(({ _id }) => _id),
  pickupLocation: location,
  carType: ['diesel', 'gasoline', 'electric', 'hybrid', 'plugInHybrid', 'unknown'],
  gearbox: ['automatic', 'manual'],
  mileage: ['limited', 'unlimited'],
  fuelPolicy: ['likeForlike', 'freeTank', 'fullToFull', 'FullToEmpty'],
  deposit: -1,
  from,
  to,
}
const found = await guest('POST', '/api/frontend-cars/1/30', search)
const cars = found.data[0]?.resultData ?? []
const isB = (car) => car.supplier._id === suppliers[1]._id
const car = cars.find(isB)
check('search returns cars of several suppliers', found.status === 200 && new Set(cars.map(({ supplier }) => supplier._id)).size > 1, found.status)

const run = Date.now()
const payload = (email, sessionId, overrides = {}) => ({
  driver: { fullName: 'Smoke Test', email, phone: '0900000009', birthDate: '1990-01-01T00:00:00.000Z', language: 'vi' },
  booking: {
    supplier: car.supplier._id, car: car._id, pickupLocation: location, dropOffLocation: location, from, to,
    status: 'pending', price: car.dailyPrice * 2, cancellation: true, amendments: true, ...overrides,
  },
  payLater: true,
  sessionId,
})
const cancellationPrice = car.cancellation > 0 ? car.cancellation : 0
const price = car.dailyPrice * 2 + cancellationPrice
const first = await guest('POST', '/api/checkout', payload(`smoke-a-${run}@demo.test`, `smoke-a-${run}`, { price }))
check('guest checkout is accepted', first.status === 200 && !!first.data.bookingId, JSON.stringify(first))
const retry = await guest('POST', '/api/checkout', payload(`smoke-a-${run}@demo.test`, `smoke-a-${run}`, { price }))
check('retry returns the same booking', retry.data.bookingId === first.data.bookingId, JSON.stringify(retry))
const existing = await guest('POST', '/api/checkout', payload('customer@demo.test', `smoke-x-${run}`, { price }))
check('guest with a registered email is refused', existing.status === 400, existing.status)
const second = await guest('POST', '/api/checkout', payload(`smoke-b-${run}@demo.test`, `smoke-b-${run}`, { price: 1 }))
const secondBooking = (await admin('GET', `/api/booking/${second.data.bookingId}/vi`)).data
check('server replaces a wrong client price', second.status === 200 && secondBooking.price === price, `${second.status} ${secondBooking.price}`)

const ids = [first.data.bookingId, second.data.bookingId].filter(Boolean)
const status = async (id) => (await admin('GET', `/api/booking/${id}/vi`)).data.status
check('pay-later booking is pending', await status(ids[0]) === 'pending')

const own = await supplierA('POST', '/api/bookings/1/100/vi', { suppliers: suppliers.map(({ _id }) => _id), statuses: ['pending', 'paid', 'reserved', 'deposit', 'paidInFull', 'cancelled', 'void'] })
check('supplier only lists own bookings', own.data[0].resultData.length > 0 && own.data[0].resultData.every(({ supplier }) => supplier._id === suppliers[0]._id))
await supplierA('POST', '/api/update-booking-status', { ids: [ids[0]], status: 'reserved' })
check('supplier cannot change the booking of another supplier', await status(ids[0]) === 'pending')
const byCustomer = await customer('POST', '/api/update-booking-status', { ids: [ids[0]], status: 'reserved' })
check('customer cannot change a status', byCustomer.status === 403 || byCustomer.status === 401, byCustomer.status)

const reserve = await supplierB('POST', '/api/update-booking-status', { ids: [ids[0]], status: 'reserved' })
check('supplier confirms own booking', reserve.status === 200 && await status(ids[0]) === 'reserved', reserve.status)
{
  const conflict = await supplierB('POST', '/api/update-booking-status', { ids: [ids[1]], status: 'reserved' })
  check('second booking of the same car and time is refused (409)', conflict.status === 409 && await status(ids[1]) === 'pending', conflict.status)
}
const after = (await guest('POST', '/api/frontend-cars/1/30', search)).data[0]?.resultData ?? []
check('reserved car leaves the search results', !after.some(({ _id }) => _id === car._id))
const late = await guest('POST', '/api/checkout', payload(`smoke-c-${run}@demo.test`, `smoke-c-${run}`, { price }))
check('checkout of a reserved car is refused (409)', late.status === 409, late.status)

const stranger = await customer('POST', `/api/cancel-booking/${ids[0]}`)
check('customer cannot cancel the booking of someone else', stranger.status === 403, stranger.status)
const anonymous = await guest('POST', `/api/cancel-booking/${ids[0]}`)
check('anonymous cancellation is refused', anonymous.status === 401 || anonymous.status === 403, anonymous.status)
const cancel = await supplierB('POST', `/api/cancel-booking/${ids[0]}`)
check('cancellation request is recorded', cancel.status === 200 && (await admin('GET', `/api/booking/${ids[0]}/vi`)).data.cancelRequest === true, cancel.status)

const guests = []
for (const id of ids) {
  const { driver } = (await admin('GET', `/api/booking/${id}/vi`)).data
  if (driver.fullName === 'Smoke Test') {
    guests.push(driver._id)
  }
}
const cleanup = await admin('POST', '/api/delete-bookings', [...ids, late.data?.bookingId].filter(Boolean))
const cleanupUsers = await admin('POST', '/api/delete-users', guests)
check('bookings and guests of this run are deleted', guests.length === ids.length && cleanup.status === 200 && cleanupUsers.status === 200, `${cleanup.status} ${cleanupUsers.status} ${guests.length}/${ids.length}`)
console.log(failures === 0 ? 'All checks passed' : `${failures} check(s) failed`)
process.exit(failures === 0 ? 0 : 1)
