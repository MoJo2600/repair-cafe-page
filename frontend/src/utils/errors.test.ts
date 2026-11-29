import { describe, expect, it } from 'vitest'
import { errorMessage } from './errors'

describe('errorMessage', () => {
  it('uses the API error text', () => {
    expect(errorMessage({ body: { error: 'Not Found' } }, 'x')).toBe('Not Found')
  })

  it('adds validation details', () => {
    const err = {
      body: { error: 'Validation failed', details: ['nachname: too short', 'email: invalid'] },
    }
    expect(errorMessage(err, 'x')).toBe('Validation failed (nachname: too short; email: invalid)')
  })

  it('falls back to the message or the default', () => {
    expect(errorMessage(new Error('offline'), 'x')).toBe('offline')
    expect(errorMessage(null, 'Fehler')).toBe('Fehler')
  })
})
