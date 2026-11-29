/** Form state of the new-repair wizard (CreateRepairPage), split by step. */

export interface CustomerFields {
  vorname: string
  nachname: string
  telefon: string
  email: string
}

export interface DeviceFields {
  datum: string
  repair_type_id: number | null
  repair_type: { id: number; name: string } | null
  geraet_art: string
  defekt_besch: string
}

export type DisclaimerMode = 'sign' | 'upload'

export function requiredRule(message: string) {
  return (v: unknown) => !!v || message
}
