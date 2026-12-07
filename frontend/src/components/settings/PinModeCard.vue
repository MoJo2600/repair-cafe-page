<script setup lang="ts">
/**
 * Who owns the PINs: this app (local) or the identity provider (oidc).
 * Switching deletes ALL stored PINs, so it needs an explicit confirmation.
 */
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api/client'
import type { PinModeResponse } from '@/api/types'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

type PinMode = PinModeResponse['mode']

const MODE_LABELS: Record<PinMode, string> = {
  local: 'In dieser Anwendung',
  oidc: 'Beim Identitätsanbieter (SSO)',
}

const toast = useToast()

const state = ref<PinModeResponse | null>(null)
const selected = ref<PinMode>('local')
const loading = ref(false)
const saving = ref(false)
const confirmOpen = ref(false)

const changed = computed(() => state.value !== null && selected.value !== state.value.mode)
const oidcOptionDisabled = computed(() => state.value !== null && !state.value.oidc_enabled)
const ssoMissing = computed(
  () => selected.value === 'oidc' && changed.value && oidcOptionDisabled.value
)

function apply(value: PinModeResponse) {
  state.value = value
  selected.value = value.mode
}

async function load() {
  loading.value = true
  try {
    apply(await api.getPinMode())
  } catch (err) {
    toast.error(errorMessage(err, 'PIN-Verwaltung konnte nicht geladen werden'))
  } finally {
    loading.value = false
  }
}

async function switchMode() {
  if (!state.value) return
  saving.value = true
  try {
    apply(
      await api.updatePinMode({
        mode: selected.value,
        current_mode: state.value.mode,
        confirm_delete_pins: true,
      })
    )
    confirmOpen.value = false
    toast.success('PIN-Verwaltung umgestellt, alle PINs wurden gelöscht')
  } catch (err) {
    confirmOpen.value = false
    toast.error(errorMessage(err, 'PIN-Verwaltung konnte nicht umgestellt werden'))
    await load()
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <v-card class="mb-4" :loading="loading">
    <v-card-title>PIN-Verwaltung</v-card-title>
    <v-card-text>
      <p class="mb-4">
        Mit ihrer PIN entsperren Helfende einen gesperrten Werkstatt-PC. Legen Sie fest, wo die PINs
        herkommen.
      </p>
      <v-radio-group v-model="selected" :disabled="!state" hide-details>
        <v-radio value="local" :label="MODE_LABELS.local" />
        <p class="text-body-small text-medium-emphasis ml-10 mb-3">
          Jede Person erzeugt ihre PIN selbst unter „Mein Profil“; sie wird einmalig angezeigt.
        </p>
        <v-radio value="oidc" :label="MODE_LABELS.oidc" :disabled="oidcOptionDisabled" />
        <p class="text-body-small text-medium-emphasis ml-10">
          Die PIN kommt bei jeder SSO-Anmeldung vom Anbieter (z. B. Türcode) und wird dort
          verwaltet.
        </p>
      </v-radio-group>
      <v-alert v-if="oidcOptionDisabled" type="warning" variant="tonal" class="mt-4">
        SSO ist nicht eingerichtet oder aktiviert. Aktivieren Sie SSO, bevor Sie die PIN-Verwaltung
        auf den Identitätsanbieter umstellen.
      </v-alert>
      <v-alert v-else-if="changed" type="error" variant="tonal" class="mt-4">
        Beim Umstellen werden alle {{ state?.pin_count }} gespeicherten PINs gelöscht.
      </v-alert>
    </v-card-text>
    <v-card-actions class="px-4 pb-4">
      <v-spacer />
      <v-btn
        color="error"
        variant="flat"
        prepend-icon="mdi-swap-horizontal"
        :disabled="!changed || ssoMissing"
        @click="confirmOpen = true"
      >
        Umstellen
      </v-btn>
    </v-card-actions>

    <ConfirmDialog
      v-model="confirmOpen"
      title="PIN-Verwaltung umstellen?"
      confirm-label="Umstellen und PINs löschen"
      icon="mdi-delete-alert"
      :loading="saving"
      max-width="480"
      @confirm="switchMode"
    >
      <p class="mb-3">
        Neu: <strong>{{ MODE_LABELS[selected] }}</strong>
      </p>
      <p class="mb-3">
        Alle <strong>{{ state?.pin_count }}</strong> gespeicherten PINs werden sofort gelöscht. Das
        lässt sich nicht rückgängig machen; Anmeldungen per SSO oder Passwort bleiben bestehen.
      </p>
      <p v-if="selected === 'local'">
        Danach muss jede Person unter „Mein Profil“ eine neue PIN erzeugen.
      </p>
      <p v-else>Danach erhält jede Person ihre PIN bei der nächsten SSO-Anmeldung.</p>
    </ConfirmDialog>
  </v-card>
</template>
