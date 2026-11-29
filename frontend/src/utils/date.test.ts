import { describe, expect, it } from 'vitest'
import { formatDate, toApiDate, toLocalDateTimeInput } from './date'

describe('date helpers', () => {
  it('formats API dates with zero padding in local time', () => {
    const date = new Date(2026, 0, 5, 7, 3)
    expect(toApiDate(date)).toBe('2026-01-05')
    expect(toLocalDateTimeInput(date)).toBe('2026-01-05T07:03')
  })

  it('round-trips a date-only string through the German format', () => {
    expect(formatDate('2026-11-03')).toBe('03.11.2026')
    expect(formatDate(null)).toBe('')
  })
})
