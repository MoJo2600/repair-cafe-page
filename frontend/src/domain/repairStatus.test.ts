import { describe, expect, it } from 'vitest'
import {
  REPAIR_STATUSES,
  calculateRepairDurationFromLogs,
  canTransitionStatus,
  getRepairStatusDetailOptions,
  isClosedRepairStatus,
  isForwardRepairStatusTransition,
  isOpenRepairStatus,
  isRepairHandedOver,
  isRepairDisposed,
  isRepairReadyForPickup,
  normalizeRepairStatus,
  preferredNextStatus,
  requiresCancellationSignature,
  requiresReparateurForTransition,
  requiresVdeTestFor,
  type RepairStatus,
} from './repairStatus'
import type { RepairLog } from '@/api/types'

// Same table as app/tests/test_repair_status_rules.py (docs/ARCHITECTURE.md)
const ALLOWED: Array<[RepairStatus, RepairStatus]> = [
  ['Offen', 'In Bearbeitung'],
  ['In Bearbeitung', 'Offen'],
  ['In Bearbeitung', 'Repariert'],
  ['In Bearbeitung', 'Nicht Repariert'],
  ['Repariert', 'Offen'],
  ['Repariert', 'In Bearbeitung'],
  ['Nicht Repariert', 'Offen'],
  ['Nicht Repariert', 'In Bearbeitung'],
]

const PAIRS = REPAIR_STATUSES.flatMap((from) =>
  REPAIR_STATUSES.filter((to) => to !== from).map((to) => [from, to] as const)
)

describe('canTransitionStatus', () => {
  it.each(PAIRS)('%s → %s matches the backend table', (from, to) => {
    const allowed = ALLOWED.some(([a, b]) => a === from && b === to)
    expect(canTransitionStatus(from, to)).toBe(allowed)
  })

  it.each(REPAIR_STATUSES)('keeping %s is always allowed', (status) => {
    expect(canTransitionStatus(status, status)).toBe(true)
  })
})

describe('transition helpers', () => {
  it('only starting work needs a repairer', () => {
    for (const [from, to] of PAIRS) {
      expect(requiresReparateurForTransition(from, to)).toBe(
        from === 'Offen' && to === 'In Bearbeitung'
      )
    }
  })

  it('forward transitions are start and finish', () => {
    const forward = PAIRS.filter(([from, to]) => isForwardRepairStatusTransition(from, to))
    expect(forward).toEqual([
      ['Offen', 'In Bearbeitung'],
      ['In Bearbeitung', 'Repariert'],
      ['In Bearbeitung', 'Nicht Repariert'],
    ])
  })
})

describe('status groups', () => {
  it.each([
    ['Offen', true, false],
    ['In Bearbeitung', true, false],
    ['Repariert', false, true],
    ['Nicht Repariert', false, true],
  ] as const)('%s: open=%s closed=%s', (status, open, closed) => {
    expect(isOpenRepairStatus(status)).toBe(open)
    expect(isClosedRepairStatus(status)).toBe(closed)
  })

  it('treats unknown or missing status as Offen', () => {
    expect(normalizeRepairStatus(undefined)).toBe('Offen')
    expect(normalizeRepairStatus('Kaputt')).toBe('Offen')
    expect(isOpenRepairStatus('Kaputt')).toBe(true)
  })

  it('only Nicht Repariert has status details', () => {
    expect(getRepairStatusDetailOptions('Nicht Repariert')).toEqual([
      'Nicht moeglich',
      'Abbruch',
      'Wartezeit zu lang',
    ])
    for (const status of ['Offen', 'In Bearbeitung', 'Repariert']) {
      expect(getRepairStatusDetailOptions(status)).toEqual([])
    }
  })
})

describe('handover', () => {
  it('a closed repair without handover is ready for pickup', () => {
    expect(isRepairReadyForPickup({ status: 'Repariert', handed_over_at: null })).toBe(true)
    expect(isRepairReadyForPickup({ status: 'Nicht Repariert' })).toBe(true)
    expect(isRepairHandedOver({ status: 'Repariert', handed_over_at: null })).toBe(false)
  })

  it('a handed-over repair is no longer ready for pickup', () => {
    const repair = { status: 'Repariert', handed_over_at: '2026-11-02T10:00:00Z' }
    expect(isRepairReadyForPickup(repair)).toBe(false)
    expect(isRepairHandedOver(repair)).toBe(true)
  })

  it('a disposed repair is neither ready for pickup nor handed over', () => {
    const repair = { status: 'Nicht Repariert', disposed_at: '2026-11-02T10:00:00Z' }
    expect(isRepairReadyForPickup(repair)).toBe(false)
    expect(isRepairHandedOver(repair)).toBe(false)
    expect(isRepairDisposed(repair)).toBe(true)
    expect(isRepairDisposed({ ...repair, status: 'Offen' })).toBe(false)
  })

  it('open repairs are neither', () => {
    const repair = { status: 'In Bearbeitung', handed_over_at: '2026-11-02T10:00:00Z' }
    expect(isRepairReadyForPickup(repair)).toBe(false)
    expect(isRepairHandedOver(repair)).toBe(false)
  })
})

it('sums the duration of all log entries', () => {
  const logs = [{ reparatur_dauer: 15 }, { reparatur_dauer: 0 }, { reparatur_dauer: 30 }]
  expect(calculateRepairDurationFromLogs(logs as RepairLog[])).toBe(45)
})

describe('next steps', () => {
  it('suggests starting, then finishing the work', () => {
    expect(preferredNextStatus('Offen')).toBe('In Bearbeitung')
    expect(preferredNextStatus('In Bearbeitung')).toBe('Repariert')
    expect(preferredNextStatus('Repariert')).toBeNull()
    expect(preferredNextStatus('Nicht Repariert')).toBeNull()
  })

  it('every suggestion is an allowed transition', () => {
    for (const status of REPAIR_STATUSES) {
      const next = preferredNextStatus(status)
      if (next) expect(canTransitionStatus(status, next)).toBe(true)
    }
  })

  it('asks for a VDE test when repaired or cancelled by the customer', () => {
    expect(requiresVdeTestFor('Repariert')).toBe(true)
    expect(requiresVdeTestFor('Nicht Repariert', 'Abbruch')).toBe(true)
    expect(requiresVdeTestFor('Nicht Repariert', 'Nicht moeglich')).toBe(false)
    expect(requiresVdeTestFor('In Bearbeitung')).toBe(false)
  })

  it('only a customer cancellation needs a signature', () => {
    expect(requiresCancellationSignature('Abbruch')).toBe(true)
    expect(requiresCancellationSignature('Wartezeit zu lang')).toBe(false)
    expect(requiresCancellationSignature(undefined)).toBe(false)
  })
})
