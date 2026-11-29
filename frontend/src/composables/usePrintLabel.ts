import { computed, shallowRef } from 'vue'
import { api } from '@/api/client'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

/** Print a repair's label on the workshop printer, with toasts for the result. */
export function usePrintLabel() {
  const toast = useToast()
  /** Repair whose label is being printed, for a loading state on its button. */
  const printingId = shallowRef<number | null>(null)
  const printing = computed(() => printingId.value !== null)

  async function printLabel(repairId: number) {
    if (printingId.value !== null) return
    printingId.value = repairId
    try {
      const result = await api.printRepairLabel({ id: repairId }, {})
      toast.success(result.message || 'Etikett gedruckt')
    } catch (err) {
      toast.error(errorMessage(err, 'Fehler beim Drucken'))
    } finally {
      printingId.value = null
    }
  }

  return { printLabel, printing, printingId }
}
