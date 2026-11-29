<script setup lang="ts">
/** Label printer (CUPS) settings; changes apply to the next print without a restart. */
import { onMounted, ref } from 'vue'
import type { VForm } from 'vuetify/components'
import { api } from '@/api/client'
import type { LabelPrinterSettings } from '@/api/types'
import { useToast } from '@/composables/useToast'
import { useConfigStore } from '@/stores/configStore'
import { errorMessage } from '@/utils/errors'

const toast = useToast()
const configStore = useConfigStore()

const form = ref<Required<LabelPrinterSettings>>({
  enabled: false,
  printer_name: '',
  cups_server: '',
})
const formRef = ref<InstanceType<typeof VForm> | null>(null)
const loading = ref(false)
const saving = ref(false)

// Same character sets as the backend (values are passed to `lp` as arguments)
const queueRule = (v: string) =>
  /^[A-Za-z0-9_.-]*$/.test(v) || 'Nur Buchstaben, Ziffern, „_“, „.“ und „-“'
const serverRule = (v: string) =>
  /^[A-Za-z0-9_.:[\]-]*$/.test(v) || 'Format: Hostname oder IP, optional mit :Port'
const requiredWhenEnabled = (v: string) =>
  !form.value.enabled || v.trim().length > 0 || 'Pflichtfeld, solange der Druck aktiv ist'

function apply(settings: LabelPrinterSettings) {
  form.value = {
    enabled: settings.enabled ?? false,
    printer_name: settings.printer_name ?? '',
    cups_server: settings.cups_server ?? '',
  }
}

async function load() {
  loading.value = true
  try {
    apply(await api.getLabelPrinterSettings())
  } catch (err) {
    toast.error(errorMessage(err, 'Druckereinstellungen konnten nicht geladen werden'))
  } finally {
    loading.value = false
  }
}

async function save() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: true }
  if (!valid) return
  saving.value = true
  try {
    apply(
      await api.updateLabelPrinterSettings({
        enabled: form.value.enabled,
        printer_name: form.value.printer_name.trim(),
        cups_server: form.value.cups_server.trim(),
      })
    )
    configStore.clear()
    toast.success('Druckereinstellungen gespeichert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern der Druckereinstellungen'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <v-card class="mb-6" :loading="loading">
    <v-card-title>Etikettendrucker</v-card-title>
    <v-form ref="formRef" @submit.prevent="save">
      <v-card-text>
        <p class="mb-4">
          Druckt QR-Etiketten über CUPS. Der Drucker muss auf dem Server bzw. dem Druckserver
          eingerichtet sein (siehe docs/CUPS_NETWORK_SETUP.md).
        </p>
        <v-switch
          v-model="form.enabled"
          label="Etikettendruck aktivieren"
          color="primary"
          hint="Zeigt den Button „Etikett drucken“ bei den Reparaturen."
          persistent-hint
          class="mb-4"
        />
        <v-row class="ga-4">
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="form.printer_name"
              label="Druckerwarteschlange"
              placeholder="SLP650"
              hint="Name der CUPS-Warteschlange (lpstat -p)"
              persistent-hint
              :rules="[queueRule, requiredWhenEnabled]"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="form.cups_server"
              label="CUPS-Druckserver (optional)"
              placeholder="192.168.178.223:631"
              hint="Leer: CUPS des Servers (eingebundener Socket)"
              persistent-hint
              :rules="[serverRule]"
            />
          </v-col>
        </v-row>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn type="submit" color="primary" variant="flat" :loading="saving">Speichern</v-btn>
      </v-card-actions>
    </v-form>
  </v-card>
</template>
