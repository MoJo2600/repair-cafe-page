import { shallowRef, type Ref } from 'vue'
import { api } from '@/api/client'
import type { Repair } from '@/api/types'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

/**
 * Record that a closed repair was handed back to the customer, or undo it.
 * The repair is replaced by the server's version; `onChanged` reloads what else
 * shows the change (the activity log).
 */
export function useRepairHandover(repair: Ref<Repair | null>, onChanged: () => Promise<void>) {
  const toast = useToast()
  const saving = shallowRef(false)

  async function toggleHandover() {
    if (!repair.value || saving.value) return
    saving.value = true
    const resetting = Boolean(repair.value.handed_over_at)
    try {
      const response = resetting
        ? await api.resetRepairHandover({ id: repair.value.id })
        : await api.recordRepairHandover({ id: repair.value.id })
      repair.value = response.data
      await onChanged()
      toast.success(
        resetting
          ? 'Gerät ist wieder zur Abholung bereit'
          : 'Ausgabe an den Kunden wurde protokolliert'
      )
    } catch (err) {
      toast.error('Fehler beim Speichern der Ausgabe: ' + errorMessage(err, 'Unbekannter Fehler'))
    } finally {
      saving.value = false
    }
  }

  async function toggleDisposal(): Promise<boolean> {
    if (!repair.value || saving.value) return false
    const repairId = repair.value.id
    const resetting = Boolean(repair.value.disposed_at)
    saving.value = true
    try {
      const response = resetting
        ? await api.resetRepairDisposal({ id: repairId })
        : await api.recordRepairDisposal({ id: repairId })
      if (repair.value?.id === repairId) {
        repair.value = response.data
        await onChanged()
      }
      toast.success(resetting ? 'Entsorgung wurde zurückgesetzt' : 'Entsorgung wurde protokolliert')
      return true
    } catch (err) {
      toast.error(
        'Fehler beim Speichern der Entsorgung: ' + errorMessage(err, 'Unbekannter Fehler')
      )
      return false
    } finally {
      saving.value = false
    }
  }

  return { savingHandover: saving, toggleHandover, toggleDisposal }
}
