<script setup lang="ts">
/**
 * Which requests come from the workshop: only there PIN lock/unlock and the
 * idle lock are offered, and SSO asks for a fresh login (shared PCs).
 */
import { onMounted, ref } from 'vue'
import type { VForm } from 'vuetify/components'
import { api } from '@/api/client'
import type { WorkshopNetworkResponse } from '@/api/types'
import StatusChip from '@/components/ui/StatusChip.vue'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

const toast = useToast()

const state = ref<WorkshopNetworkResponse | null>(null)
const form = ref({ cloudflare_is_external: true, workshop_networks: '' })
const formRef = ref<InstanceType<typeof VForm> | null>(null)
const loading = ref(false)
const saving = ref(false)

// Rough client check; the backend parses every range exactly
const rangesRule = (v: string) =>
  v
    .split(/[,;\n]/)
    .map((part) => part.trim())
    .filter(Boolean)
    .every((part) => /^[0-9A-Fa-f.:]+(\/\d{1,3})?$/.test(part)) ||
  'IP-Bereiche in CIDR-Schreibweise, z. B. 192.168.178.0/24'

function apply(value: WorkshopNetworkResponse) {
  state.value = value
  form.value = {
    cloudflare_is_external: value.cloudflare_is_external ?? true,
    workshop_networks: value.workshop_networks ?? '',
  }
}

async function load() {
  loading.value = true
  try {
    apply(await api.getWorkshopNetworkSettings())
  } catch (err) {
    toast.error(errorMessage(err, 'Werkstattnetz konnte nicht geladen werden'))
  } finally {
    loading.value = false
  }
}

async function save() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: true }
  if (!valid) return
  saving.value = true
  try {
    apply(await api.updateWorkshopNetworkSettings(form.value))
    toast.success('Werkstattnetz gespeichert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern des Werkstattnetzes'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <v-card class="mb-6" :loading="loading">
    <v-card-title>Werkstattnetz</v-card-title>
    <v-form ref="formRef" @submit.prevent="save">
      <v-card-text>
        <p class="mb-4">
          Nur im Werkstattnetz gibt es Sperren und Entsperren per PIN und die automatische Sperre,
          und SSO verlangt dort jedes Mal eine neue Anmeldung (gemeinsam genutzte PCs). Von
          außerhalb ist das abgeschaltet, weil die PIN z. B. auch ein Türcode sein kann.
        </p>
        <v-switch
          v-model="form.cloudflare_is_external"
          label="Zugriffe über Cloudflare gelten als extern"
          color="primary"
          hint="Für den Zugang über einen Cloudflare-Tunnel oder Cloudflare Access. Ohne Cloudflare hat der Schalter keine Wirkung."
          persistent-hint
          class="mb-4"
        />
        <v-textarea
          v-model="form.workshop_networks"
          label="IP-Bereiche des Werkstattnetzes (optional)"
          placeholder="192.168.178.0/24"
          rows="2"
          auto-grow
          hint="Kommagetrennt in CIDR-Schreibweise. Leer: jede Adresse zählt zur Werkstatt (außer über Cloudflare, falls oben aktiv)."
          persistent-hint
          :rules="[rangesRule]"
        />
        <v-alert v-if="state" variant="tonal" class="mt-6" density="compact">
          <div class="d-flex align-center flex-wrap ga-2">
            <span>
              Ihre Verbindung: <strong>{{ state.current_ip }}</strong>
            </span>
            <StatusChip
              :label="state.current_is_workshop ? 'Werkstatt' : 'Extern'"
              :color="state.current_is_workshop ? 'success' : undefined"
              :icon="state.current_is_workshop ? 'mdi-check' : 'mdi-close'"
            />
          </div>
          <div class="text-body-small mt-1">Nach dem Speichern mit den neuen Regeln geprüft.</div>
        </v-alert>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn type="submit" color="primary" variant="flat" :loading="saving">Speichern</v-btn>
      </v-card-actions>
    </v-form>
  </v-card>
</template>
