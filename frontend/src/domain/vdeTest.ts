/*
 * VDE test form (DIN VDE 0701/0702) → API payload.
 */
import type { VdeTestCreate } from '@/api/types'
import type { VdeFormData } from '@/components/VdeTestDialog.vue'

/**
 * Empty strings and unanswered checks become "not sent"; the datetime-local
 * value (local time) is sent as UTC ISO, like the server-generated timestamps.
 */
export function toVdeTestCreate(repairId: number, form: VdeFormData): VdeTestCreate {
  return {
    repair_id: repairId,
    created_at: form.created_at ? new Date(form.created_at).toISOString() : undefined,
    prufer_user_id: form.prufer_user_id ?? undefined,
    electrician: form.electrician || undefined,
    pruefgeraet_name: form.pruefgeraet_name || undefined,
    pruefgeraet_serial: form.pruefgeraet_serial || undefined,
    sichtpruefung_gehaeuse: form.sichtpruefung_gehaeuse ?? undefined,
    sichtpruefung_kabel: form.sichtpruefung_kabel ?? undefined,
    sichtpruefung_stecker: form.sichtpruefung_stecker ?? undefined,
    sichtpruefung_zugentlastung: form.sichtpruefung_zugentlastung ?? undefined,
    sichtpruefung_sicherheit: form.sichtpruefung_sicherheit ?? undefined,
    schutzklasse: form.schutzklasse || undefined,
    schutzleiter_pruefung: form.schutzleiter_pruefung ?? undefined,
    isolationspruefung: form.isolationspruefung ?? undefined,
    ableitstrom_pruefung: form.ableitstrom_pruefung ?? undefined,
    gesamtergebnis: form.gesamtergebnis!,
    bemerkungen: form.bemerkungen || undefined,
  }
}
