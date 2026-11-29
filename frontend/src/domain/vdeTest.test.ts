import { describe, expect, it } from 'vitest'
import { toVdeTestCreate } from './vdeTest'
import type { VdeFormData } from '@/components/VdeTestDialog.vue'

const EMPTY: VdeFormData = {
  created_at: '',
  prufer_user_id: null,
  electrician: '',
  pruefgeraet_name: '',
  pruefgeraet_serial: '',
  sichtpruefung_gehaeuse: null,
  sichtpruefung_kabel: null,
  sichtpruefung_stecker: null,
  sichtpruefung_zugentlastung: null,
  sichtpruefung_sicherheit: null,
  schutzklasse: '',
  schutzleiter_pruefung: null,
  isolationspruefung: null,
  ableitstrom_pruefung: null,
  gesamtergebnis: true,
  bemerkungen: '',
}

describe('toVdeTestCreate', () => {
  it('leaves out empty and unanswered fields', () => {
    const payload = toVdeTestCreate(7, EMPTY)

    expect(payload.repair_id).toBe(7)
    expect(payload.gesamtergebnis).toBe(true)
    expect(Object.entries(payload).filter(([, v]) => v !== undefined)).toEqual([
      ['repair_id', 7],
      ['gesamtergebnis', true],
    ])
  })

  it('keeps answered checks, also when they failed', () => {
    const payload = toVdeTestCreate(7, {
      ...EMPTY,
      sichtpruefung_kabel: false,
      schutzleiter_pruefung: true,
      schutzklasse: 'I',
      gesamtergebnis: false,
    })

    expect(payload).toMatchObject({
      sichtpruefung_kabel: false,
      schutzleiter_pruefung: true,
      schutzklasse: 'I',
      gesamtergebnis: false,
    })
  })

  it('sends the local test time as UTC', () => {
    const payload = toVdeTestCreate(7, { ...EMPTY, created_at: '2026-11-03T14:30' })

    expect(payload.created_at).toBe(new Date('2026-11-03T14:30').toISOString())
  })
})
