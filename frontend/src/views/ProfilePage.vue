<script setup lang="ts">
import { api } from '@/api/client'
import type { AuthConfigResponse, PinStatusResponse, ProfileUpdate } from '@/api/types'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/stores/authStore'
import { errorMessage as getErrorMessage } from '@/utils/errors'
import { computed, onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import type { VForm } from 'vuetify/components'

interface ProfileForm {
  username: string
  vorname: string
  nachname: string
  email: string
}

const authStore = useAuthStore()
const toast = useToast()
const profileFormRef = shallowRef<InstanceType<typeof VForm> | null>(null)
const profileForm = reactive<ProfileForm>({
  username: '',
  vorname: '',
  nachname: '',
  email: '',
})
const authConfig = shallowRef<AuthConfigResponse | null>(null)
const configLoading = shallowRef(true)
const configError = shallowRef('')
const profileSaving = shallowRef(false)
const profileSaveError = shallowRef('')

const providerManaged = computed(() => authStore.currentUser?.is_oidc === true)
const usernameReadonly = computed(
  () => providerManaged.value || authConfig.value?.oidc_enabled !== false
)
const profileConfigReady = computed(
  () => !configLoading.value && authConfig.value !== null && !configError.value
)
const profileDirty = computed(() => {
  const user = authStore.currentUser
  if (!user || providerManaged.value) return false
  return (
    (!usernameReadonly.value && profileForm.username !== user.username) ||
    profileForm.vorname !== (user.vorname ?? '') ||
    profileForm.nachname !== (user.nachname ?? '') ||
    profileForm.email !== user.email
  )
})

const required = (value: string) => !!value?.trim() || 'Pflichtfeld'
const validEmail = (value: string) => /.+@.+\..+/.test(value) || 'Gültige E-Mail erforderlich'

function syncProfileForm() {
  const user = authStore.currentUser
  profileForm.username = user?.username ?? ''
  profileForm.vorname = user?.vorname ?? ''
  profileForm.nachname = user?.nachname ?? ''
  profileForm.email = user?.email ?? ''
  profileSaveError.value = ''
}

async function loadAuthConfig() {
  configLoading.value = true
  configError.value = ''
  try {
    authConfig.value = await api.authConfig()
  } catch (err) {
    authConfig.value = null
    configError.value = getErrorMessage(err, 'Profilkonfiguration konnte nicht geladen werden.')
  } finally {
    configLoading.value = false
  }
}

async function saveProfile() {
  const { valid } = (await profileFormRef.value?.validate()) ?? { valid: false }
  if (!valid || !profileDirty.value || profileSaving.value || !profileConfigReady.value) return

  const user = authStore.currentUser
  if (!user || providerManaged.value) return

  const payload: ProfileUpdate = {}
  if (!usernameReadonly.value && profileForm.username !== user.username) {
    payload.username = profileForm.username
  }
  if (profileForm.vorname !== (user.vorname ?? '')) payload.vorname = profileForm.vorname
  if (profileForm.nachname !== (user.nachname ?? '')) payload.nachname = profileForm.nachname
  if (profileForm.email !== user.email) payload.email = profileForm.email

  profileSaving.value = true
  profileSaveError.value = ''
  const result = await authStore.updateProfile(payload)
  profileSaving.value = false

  if (result.success) {
    syncProfileForm()
    toast.success('Profil gespeichert')
  } else {
    profileSaveError.value = result.error ?? 'Profil konnte nicht gespeichert werden'
  }
}

const status = shallowRef<PinStatusResponse | null>(null)
const pinLoading = shallowRef(true)
const generating = shallowRef(false)
const confirmDialog = shallowRef(false)
const pinError = shallowRef('')
const newPin = shallowRef('')
const pinVisible = shallowRef(true)
let active = true

function clearPin() {
  newPin.value = ''
  pinVisible.value = true
}

async function loadPinStatus() {
  pinLoading.value = true
  pinError.value = ''
  try {
    const result = await api.pinStatus()
    if (active) status.value = result
  } catch {
    if (active) {
      status.value = null
      pinError.value = 'PIN-Status konnte nicht geladen werden.'
    }
  } finally {
    if (active) pinLoading.value = false
  }
}

function requestGeneration() {
  if (status.value?.has_pin) confirmDialog.value = true
  else void generate(false)
}

async function generate(replace: boolean) {
  if (generating.value) return
  generating.value = true
  pinError.value = ''
  clearPin()
  try {
    const result = await api.generatePin({ replace })
    if (!active || !authStore.isAuthenticated) return
    newPin.value = result.pin_code
    status.value = { mode: 'local', has_pin: true, can_generate: true }
    toast.success(replace ? 'PIN ersetzt' : 'PIN erstellt')
  } catch (err) {
    if (active) {
      await loadPinStatus()
      toast.error(
        getErrorMessage(
          err,
          'PIN konnte nicht erstellt werden. Bitte Status prüfen und erneut versuchen.'
        )
      )
    }
  } finally {
    if (active) {
      generating.value = false
      confirmDialog.value = false
    }
  }
}

watch(
  () => authStore.isAuthenticated,
  (authenticated) => {
    if (!authenticated) clearPin()
  }
)

onMounted(() => {
  syncProfileForm()
  void loadAuthConfig()
  void loadPinStatus()
})
onBeforeUnmount(() => {
  active = false
  clearPin()
})
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader title="Mein Profil" />

    <section class="profile-section mb-8" aria-labelledby="profile-heading">
      <h2 id="profile-heading" class="text-title-large mb-4">Profildaten</h2>

      <v-progress-linear
        v-if="configLoading"
        indeterminate
        color="primary"
        aria-label="Profilkonfiguration laden"
        class="mb-4"
      />
      <v-alert
        v-if="configError"
        type="error"
        variant="tonal"
        density="compact"
        class="mb-4"
        role="alert"
      >
        {{ configError }}
        <template #append>
          <v-btn variant="text" @click="loadAuthConfig">Erneut versuchen</v-btn>
        </template>
      </v-alert>
      <v-alert v-if="providerManaged" type="info" variant="tonal" density="compact" class="mb-4">
        Dieses Konto wird vom Identitätsanbieter verwaltet. Die Profildaten können hier nicht
        geändert werden.
      </v-alert>
      <v-alert
        v-else-if="authConfig?.oidc_enabled"
        type="info"
        variant="tonal"
        density="compact"
        class="mb-4"
      >
        SSO ist aktiv. Der Benutzername des lokalen Administratorkontos ist schreibgeschützt. Vor-
        und Nachname sowie E-Mail können weiterhin geändert werden.
      </v-alert>

      <v-alert
        v-if="profileSaveError"
        type="error"
        variant="tonal"
        density="compact"
        class="mb-4"
        role="alert"
      >
        {{ profileSaveError }}
      </v-alert>

      <v-form ref="profileFormRef" @submit.prevent="saveProfile">
        <v-row density="compact">
          <v-col cols="12" md="6">
            <v-text-field
              v-model="profileForm.username"
              label="Benutzername *"
              autocomplete="username"
              :rules="[required]"
              :readonly="usernameReadonly"
              :disabled="providerManaged"
            />
          </v-col>
          <v-col cols="12" md="6">
            <v-text-field
              v-model="profileForm.email"
              label="E-Mail *"
              type="email"
              autocomplete="email"
              :rules="[required, validEmail]"
              :disabled="providerManaged"
            />
          </v-col>
          <v-col cols="12" md="6">
            <v-text-field
              v-model="profileForm.vorname"
              label="Vorname *"
              autocomplete="given-name"
              :rules="[required]"
              :disabled="providerManaged"
            />
          </v-col>
          <v-col cols="12" md="6">
            <v-text-field
              v-model="profileForm.nachname"
              label="Nachname *"
              autocomplete="family-name"
              :rules="[required]"
              :disabled="providerManaged"
            />
          </v-col>
        </v-row>
        <div class="d-flex justify-end ga-2">
          <v-btn variant="text" :disabled="!profileDirty || profileSaving" @click="syncProfileForm">
            Zurücksetzen
          </v-btn>
          <v-btn
            type="submit"
            color="primary"
            prepend-icon="mdi-content-save"
            :loading="profileSaving"
            :disabled="!profileDirty || providerManaged || !profileConfigReady"
          >
            Profil speichern
          </v-btn>
        </div>
      </v-form>
    </section>

    <v-divider class="mb-6" />
    <section aria-labelledby="pin-heading" :aria-busy="pinLoading || generating">
      <h2 id="pin-heading" class="text-title-large mb-4">PIN</h2>
      <v-progress-linear
        v-if="pinLoading"
        indeterminate
        color="primary"
        aria-label="PIN-Status laden"
      />
      <v-alert v-if="pinError" type="error" variant="tonal" class="mb-4" role="alert">
        {{ pinError }}
      </v-alert>

      <template v-if="status && !pinLoading">
        <div class="d-flex align-center ga-2 mb-4">
          <v-icon :icon="status.has_pin ? 'mdi-shield-check-outline' : 'mdi-shield-off-outline'" />
          <span>{{ status.has_pin ? 'PIN eingerichtet' : 'Keine PIN eingerichtet' }}</span>
        </div>
        <p v-if="status.mode === 'oidc'" class="text-body-medium text-medium-emphasis">
          PIN-Verwaltung: Identitätsanbieter. Die PIN ist nur im dortigen Profil abrufbar.
        </p>
        <v-btn
          v-else-if="status.can_generate"
          color="primary"
          :prepend-icon="status.has_pin ? 'mdi-refresh' : 'mdi-key-plus'"
          :loading="generating"
          :disabled="generating"
          @click="requestGeneration"
        >
          {{ status.has_pin ? 'PIN ersetzen' : 'PIN generieren' }}
        </v-btn>
      </template>

      <v-btn
        v-if="pinError && !pinLoading"
        class="mt-4"
        variant="text"
        prepend-icon="mdi-refresh"
        @click="loadPinStatus"
      >
        Status erneut laden
      </v-btn>
    </section>

    <ConfirmDialog
      v-model="confirmDialog"
      title="PIN ersetzen?"
      confirm-label="PIN ersetzen"
      confirm-icon="mdi-refresh"
      color="primary"
      :loading="generating"
      max-width="440"
      @confirm="generate(true)"
    >
      Die bisherige PIN wird ungültig. Die neue PIN wird nur einmal angezeigt.
    </ConfirmDialog>

    <v-dialog :model-value="Boolean(newPin)" max-width="440" @update:model-value="clearPin">
      <v-card>
        <v-card-title class="text-wrap">Neue PIN</v-card-title>
        <v-card-text>
          <v-text-field
            :model-value="newPin"
            :type="pinVisible ? 'text' : 'password'"
            label="Einmalige PIN"
            readonly
            autocomplete="off"
            hide-details
            class="pin-value mb-4"
          >
            <template #append-inner>
              <v-tooltip :text="pinVisible ? 'PIN verbergen' : 'PIN anzeigen'">
                <template #activator="{ props }">
                  <v-btn
                    v-bind="props"
                    :icon="pinVisible ? 'mdi-eye-off' : 'mdi-eye'"
                    :aria-label="pinVisible ? 'PIN verbergen' : 'PIN anzeigen'"
                    variant="text"
                    size="small"
                    @click="pinVisible = !pinVisible"
                  />
                </template>
              </v-tooltip>
            </template>
          </v-text-field>
          <p class="text-body-medium">Nach dem Schließen ist diese PIN nicht erneut abrufbar.</p>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn color="primary" prepend-icon="mdi-check" @click="clearPin">Schließen</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<style scoped>
.profile-section {
  max-width: 900px;
}
.pin-value :deep(input) {
  font-family: monospace;
  font-size: 2rem;
  letter-spacing: 0;
}
</style>
