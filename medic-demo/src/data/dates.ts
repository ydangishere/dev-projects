const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const two = (n: number) => String(n).padStart(2, '0');
type D = string | Date | undefined;
/** Date-only strings are read as local days, so a birthday never shifts with the time zone. */
export const toDate = (d: D) => (d instanceof Date ? d : new Date(d && d.length === 10 ? `${d}T00:00` : (d ?? NaN)));
export const fmtDay = (d: D) => { const x = toDate(d); return Number.isNaN(+x) ? 'No date' : `${x.getDate()} ${MONTHS[x.getMonth()]}`; };
export const fmtDate = (d: D) => { const x = toDate(d); return Number.isNaN(+x) ? 'No date' : `${fmtDay(x)} ${x.getFullYear()}`; };
export const fmtTime = (d: D) => { const x = toDate(d); return `${two(x.getHours())}:${two(x.getMinutes())}`; };
export const weekday = (d: D) => DAYS[toDate(d).getDay()];
/** yyyy-mm-dd in local time, for date inputs and day comparison. */
export const isoDay = (d: D) => { const x = toDate(d); return `${x.getFullYear()}-${two(x.getMonth() + 1)}-${two(x.getDate())}`; };
export const addDays = (d: D, n: number) => { const x = new Date(toDate(d)); x.setDate(x.getDate() + n); return x; };
export const startOfWeek = (d: D) => { const x = toDate(isoDay(d)); return addDays(x, -((x.getDay() + 6) % 7)); };
export const minutesSince = (d: D, now = new Date()) => Math.max(0, Math.floor((+now - +toDate(d)) / 60000));
export const ageOn = (birth: D, now = new Date()) => {
  const b = toDate(birth);
  return now.getFullYear() - b.getFullYear() - (now.getMonth() < b.getMonth() || (now.getMonth() === b.getMonth() && now.getDate() < b.getDate()) ? 1 : 0);
};
