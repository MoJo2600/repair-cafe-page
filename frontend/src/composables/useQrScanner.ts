import { shallowRef } from 'vue'

// One scanner for the whole app, mounted in App.vue. Shared module state so any
// page can open it.
const open = shallowRef(false)
/** Becomes true on the first open; App.vue loads the dialog (and jsQR) only then. */
const requested = shallowRef(false)

export function useQrScanner() {
  function openScanner() {
    requested.value = true
    open.value = true
  }
  return { open, requested, openScanner }
}
