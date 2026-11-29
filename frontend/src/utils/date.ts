/** Dates are always German, independent of the browser language (docs/STYLEGUIDE.md). */
const LOCALE = 'de-DE'

/**
 * Format a date-only string (YYYY-MM-DD) or ISO datetime as a German date: 03.11.2026
 */
export function formatDate(dateString: string | undefined | null): string {
  if (!dateString) return ''
  const date = new Date(dateString.length === 10 ? dateString + 'T00:00:00' : dateString)
  return date.toLocaleDateString(LOCALE, { year: 'numeric', month: '2-digit', day: '2-digit' })
}

/**
 * Format an ISO datetime as German date and time: 03.11.2026, 16:09
 */
export function formatDateTime(dateString: string | undefined | null): string {
  if (!dateString) return ''
  return new Date(dateString).toLocaleString(LOCALE, {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const pad = (n: number) => String(n).padStart(2, '0')

/** Local calendar date as the API expects it: YYYY-MM-DD. */
export function toApiDate(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/** Local date and time for datetime-local inputs: YYYY-MM-DDTHH:MM. */
export function toLocalDateTimeInput(date: Date): string {
  return `${toApiDate(date)}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/** Today's local date as YYYY-MM-DD. */
export function todayApiDate(): string {
  return toApiDate(new Date())
}
