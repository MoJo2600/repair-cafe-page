<script setup lang="ts">
import {
  computed,
  onBeforeUnmount,
  onMounted,
  reactive,
  shallowRef,
  useTemplateRef,
  watch,
} from 'vue'
import type { VForm } from 'vuetify/components'
import type { PinStatusResponse, ProfileUpdate } from '@/api/types'
import { api } from '@/api/client'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useAuthStore } from '@/stores/authStore'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'
import { personName } from '@/utils/person'

type SettingsTab = 'account' | 'security'

const authStore = useAuthStore()
const toast = useToast()
const activeTab = shallowRef<SettingsTab>('account')
const active = shallowRef(true)

const profileMode = shallowRef<boolean | null>(null)
const profileModeLoading = shallowRef(true)
const profileModeError = shallowRef('')
const canEditProfile = computed(() => profileMode.value === false)
const profileFormRef = shallowRef<InstanceType<typeof VForm> | null>(null)
const profileSaving = shallowRef(false)
const profileError = shallowRef('')
const profileForm = reactive({
  username: '',
  vorname: '',
  nachname: '',
  email: '',
})
const avatarPreviewUrl = shallowRef<string | null>(null)
const avatarSaving = shallowRef(false)
const avatarError = shallowRef('')
const avatarInput = useTemplateRef<HTMLInputElement>('avatarInput')
const displayedAvatar = computed(
  () => avatarPreviewUrl.value ?? authStore.currentUser?.avatar_url ?? null
)

const passwordFormRef = shallowRef<InstanceType<typeof VForm> | null>(null)
const passwordSaving = shallowRef(false)
const passwordError = shallowRef('')
const showNewPassword = shallowRef(false)
const passwordForm = reactive({
  current_password: '',
  password: '',
  confirmation: '',
})

const pinStatus = shallowRef<PinStatusResponse | null>(null)
const pinLoading = shallowRef(true)
const pinGenerating = shallowRef(false)
const pinError = shallowRef('')
const confirmPinReplacement = shallowRef(false)
const newPin = shallowRef('')
const pinVisible = shallowRef(true)

const required = (value: string) => Boolean(value.trim()) || 'Pflichtfeld'
const emailRule = (value: string) => /.+@.+\..+/.test(value) || 'Ungültige E-Mail'
const minPasswordLength = (value: string) => value.length >= 8 || 'Mindestens 8 Zeichen'
const passwordMatches = (value: string) =>
  value === passwordForm.password || 'Passwörter stimmen nicht überein'
const acceptedAvatarTypes = ['image/png', 'image/jpeg', 'image/webp']

function resetProfileForm() {
  const user = authStore.currentUser
  profileForm.username = user?.username ?? ''
  profileForm.vorname = user?.vorname ?? ''
  profileForm.nachname = user?.nachname ?? ''
  profileForm.email = user?.email ?? ''
  profileError.value = ''
}

function resetPasswordForm() {
  passwordForm.current_password = ''
  passwordForm.password = ''
  passwordForm.confirmation = ''
  passwordError.value = ''
  showNewPassword.value = false
}

function clearPin() {
  newPin.value = ''
  pinVisible.value = true
}

async function loadProfileMode() {
  profileModeLoading.value = true
  profileModeError.value = ''
  try {
    const result = await api.authConfig()
    if (active.value) profileMode.value = result.oidc_enabled
  } catch (cause) {
    if (active.value) {
      profileMode.value = null
      profileModeError.value = errorMessage(cause, 'Anmeldemodus konnte nicht geladen werden.')
    }
  } finally {
    if (active.value) profileModeLoading.value = false
  }
}

async function saveProfile() {
  const result = await profileFormRef.value?.validate()
  if (result && !result.valid) return

  profileSaving.value = true
  profileError.value = ''
  const payload: ProfileUpdate = {
    username: profileForm.username,
    vorname: profileForm.vorname,
    nachname: profileForm.nachname,
    email: profileForm.email,
  }

  try {
    await authStore.updateProfile(payload)
    resetProfileForm()
    toast.success('Kontodaten aktualisiert')
  } catch (cause) {
    profileError.value = errorMessage(cause, 'Kontodaten konnten nicht aktualisiert werden.')
  } finally {
    profileSaving.value = false
  }
}

function clearAvatarPreview() {
  if (avatarPreviewUrl.value) URL.revokeObjectURL(avatarPreviewUrl.value)
  avatarPreviewUrl.value = null
}

function chooseAvatar() {
  avatarInput.value?.click()
}

async function uploadSelectedAvatar(event: Event) {
  const input = event.currentTarget as HTMLInputElement
  const file = input.files?.[0] ?? null
  input.value = ''
  if (!file) return

  avatarError.value = ''
  if (file.size > 5 * 1024 * 1024) {
    avatarError.value = 'Das Profilbild darf maximal 5 MB groß sein.'
    return
  }
  if (!acceptedAvatarTypes.includes(file.type)) {
    avatarError.value = 'Bitte ein PNG-, JPEG- oder WebP-Bild auswählen.'
    return
  }

  avatarSaving.value = true
  clearAvatarPreview()
  avatarPreviewUrl.value = URL.createObjectURL(file)
  try {
    await authStore.uploadAvatar(file)
    toast.success('Profilbild aktualisiert')
  } catch (cause) {
    avatarError.value = errorMessage(cause, 'Profilbild konnte nicht hochgeladen werden.')
  } finally {
    clearAvatarPreview()
    avatarSaving.value = false
  }
}

async function removeAvatar() {
  if (!authStore.currentUser?.avatar_url) return
  avatarSaving.value = true
  avatarError.value = ''
  try {
    await authStore.deleteAvatar()
    clearAvatarPreview()
    toast.success('Profilbild entfernt')
  } catch (cause) {
    avatarError.value = errorMessage(cause, 'Profilbild konnte nicht entfernt werden.')
  } finally {
    avatarSaving.value = false
  }
}

async function changePassword() {
  const result = await passwordFormRef.value?.validate()
  if (result && !result.valid) return

  passwordSaving.value = true
  passwordError.value = ''
  try {
    await authStore.updateProfile({
      password: passwordForm.password,
      current_password: passwordForm.current_password,
    })
    resetPasswordForm()
    toast.success('Passwort aktualisiert')
  } catch (cause) {
    passwordError.value = errorMessage(cause, 'Passwort konnte nicht aktualisiert werden.')
  } finally {
    passwordSaving.value = false
  }
}

async function loadPinStatus() {
  pinLoading.value = true
  pinError.value = ''
  try {
    const result = await api.pinStatus()
    if (active.value) pinStatus.value = result
  } catch (cause) {
    if (active.value) {
      pinStatus.value = null
      pinError.value = errorMessage(cause, 'PIN-Status konnte nicht geladen werden.')
    }
  } finally {
    if (active.value) pinLoading.value = false
  }
}

function requestPinGeneration() {
  if (pinStatus.value?.has_pin) confirmPinReplacement.value = true
  else void generatePin(false)
}

async function generatePin(replace: boolean) {
  if (pinGenerating.value) return
  pinGenerating.value = true
  pinError.value = ''
  clearPin()
  try {
    const result = await api.generatePin({ replace })
    if (!active.value || !authStore.isAuthenticated) return
    newPin.value = result.pin_code
    pinStatus.value = { mode: 'local', has_pin: true, can_generate: true }
    toast.success(replace ? 'PIN ersetzt' : 'PIN erstellt')
  } catch (cause) {
    if (active.value) {
      await loadPinStatus()
      toast.error(errorMessage(cause, 'PIN konnte nicht erstellt werden.'))
    }
  } finally {
    if (active.value) {
      pinGenerating.value = false
      confirmPinReplacement.value = false
    }
  }
}

watch(
  () => authStore.currentUser,
  () => resetProfileForm(),
  { immediate: true }
)
watch(
  () => authStore.isAuthenticated,
  (authenticated) => {
    if (!authenticated) clearPin()
  }
)

onMounted(() => {
  void loadProfileMode()
  void loadPinStatus()
})
onBeforeUnmount(() => {
  active.value = false
  clearAvatarPreview()
  clearPin()
})
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader
      title="Kontoeinstellungen"
      subtitle="Persönliche Angaben und Sicherheit verwalten"
      banner
      icon="mdi-account-cog"
    />

    <v-tabs v-model="activeTab" class="mb-4" color="primary">
      <v-tab value="account" prepend-icon="mdi-account">Konto</v-tab>
      <v-tab value="security" prepend-icon="mdi-lock">Sicherheit</v-tab>
    </v-tabs>

    <v-alert v-if="profileModeError" type="error" variant="tonal" class="mb-4" role="alert">
      <div class="d-flex flex-wrap align-center justify-space-between ga-3">
        <span>{{ profileModeError }}</span>
        <v-btn variant="text" prepend-icon="mdi-refresh" @click="loadProfileMode">
          Erneut laden
        </v-btn>
      </div>
    </v-alert>

    <v-row v-if="activeTab === 'account'">
      <v-col cols="12" lg="4">
        <v-card class="h-100">
          <v-card-title>Profilbild</v-card-title>
          <v-card-text class="text-center">
            <input
              ref="avatarInput"
              class="avatar-input"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              :disabled="avatarSaving"
              @change="uploadSelectedAvatar"
            />
            <div class="avatar-frame">
              <UserAvatar
                :size="160"
                :label="`Avatar von ${personName(authStore.currentUser)}`"
                :src="displayedAvatar"
              />
              <v-btn
                v-if="authStore.currentUser?.avatar_url"
                class="avatar-remove"
                icon="mdi-delete"
                size="small"
                variant="flat"
                color="surface"
                :disabled="avatarSaving"
                aria-label="Profilbild entfernen"
                @click="removeAvatar"
              />
              <v-btn
                class="avatar-action"
                variant="flat"
                size="small"
                prepend-icon="mdi-image"
                :loading="avatarSaving"
                :disabled="avatarSaving"
                @click="chooseAvatar"
              >
                {{ authStore.currentUser?.avatar_url ? 'Foto ändern' : 'Foto hinzufügen' }}
              </v-btn>
            </div>
            <p class="text-body-medium text-medium-emphasis mt-5">
              PNG, JPEG oder WebP, maximal 5 MB. Das Bild wird quadratisch zugeschnitten.
            </p>
            <v-alert
              v-if="avatarError"
              type="error"
              variant="tonal"
              density="compact"
              class="text-start mt-3"
              role="alert"
            >
              {{ avatarError }}
            </v-alert>
          </v-card-text>
        </v-card>
      </v-col>

      <v-col cols="12" lg="8">
        <v-card class="h-100">
          <v-card-title>Persönliche Angaben</v-card-title>
          <v-card-subtitle>Kontaktdaten und Anzeigename bearbeiten</v-card-subtitle>
          <v-card-text>
            <v-alert
              v-if="profileMode"
              type="info"
              variant="tonal"
              class="mb-4"
              icon="mdi-shield-account"
            >
              Deine Profildaten werden durch den Identitätsanbieter verwaltet.
            </v-alert>
            <v-alert
              v-if="profileError"
              type="error"
              variant="tonal"
              density="compact"
              class="mb-4"
              role="alert"
            >
              {{ profileError }}
            </v-alert>
            <v-form ref="profileFormRef" @submit.prevent="saveProfile">
              <v-row density="compact">
                <v-col cols="12">
                  <v-text-field
                    v-model="profileForm.username"
                    label="Benutzername *"
                    :rules="[required]"
                    :disabled="!canEditProfile || profileModeLoading"
                    autocomplete="username"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="profileForm.vorname"
                    label="Vorname *"
                    :rules="[required]"
                    :disabled="!canEditProfile || profileModeLoading"
                    autocomplete="given-name"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="profileForm.nachname"
                    label="Nachname *"
                    :rules="[required]"
                    :disabled="!canEditProfile || profileModeLoading"
                    autocomplete="family-name"
                  />
                </v-col>
                <v-col cols="12">
                  <v-text-field
                    v-model="profileForm.email"
                    label="E-Mail *"
                    type="email"
                    :rules="[required, emailRule]"
                    :disabled="!canEditProfile || profileModeLoading"
                    autocomplete="email"
                  />
                </v-col>
              </v-row>
            </v-form>
          </v-card-text>
          <v-card-actions class="px-4 pb-4">
            <v-spacer />
            <v-btn
              color="primary"
              variant="flat"
              prepend-icon="mdi-content-save"
              :loading="profileSaving"
              :disabled="!canEditProfile || profileModeLoading"
              @click="saveProfile"
            >
              Änderungen speichern
            </v-btn>
          </v-card-actions>
        </v-card>
      </v-col>
    </v-row>

    <v-row v-else>
      <v-col cols="12" lg="6">
        <v-card class="h-100">
          <v-card-title>Passwort ändern</v-card-title>
          <v-card-subtitle>Passwort für die Anmeldung am Konto aktualisieren</v-card-subtitle>
          <v-card-text>
            <v-alert
              v-if="profileMode"
              type="info"
              variant="tonal"
              class="mb-4"
              icon="mdi-shield-account"
            >
              Das Passwort wird durch den Identitätsanbieter verwaltet.
            </v-alert>
            <v-alert
              v-if="passwordError"
              type="error"
              variant="tonal"
              density="compact"
              class="mb-4"
              role="alert"
            >
              {{ passwordError }}
            </v-alert>
            <v-form ref="passwordFormRef" @submit.prevent="changePassword">
              <v-text-field
                v-model="passwordForm.current_password"
                label="Aktuelles Passwort *"
                type="password"
                :rules="[required]"
                :disabled="!canEditProfile || profileModeLoading"
                autocomplete="current-password"
                class="mb-2"
              />
              <v-text-field
                v-model="passwordForm.password"
                label="Neues Passwort *"
                :type="showNewPassword ? 'text' : 'password'"
                :append-inner-icon="showNewPassword ? 'mdi-eye-off' : 'mdi-eye'"
                :rules="[required, minPasswordLength]"
                :disabled="!canEditProfile || profileModeLoading"
                autocomplete="new-password"
                class="mb-2"
                @click:append-inner="showNewPassword = !showNewPassword"
              />
              <v-text-field
                v-model="passwordForm.confirmation"
                label="Neues Passwort bestätigen *"
                :type="showNewPassword ? 'text' : 'password'"
                :rules="[required, passwordMatches]"
                :disabled="!canEditProfile || profileModeLoading"
                autocomplete="new-password"
              />
            </v-form>
          </v-card-text>
          <v-card-actions class="px-4 pb-4">
            <v-spacer />
            <v-btn
              color="primary"
              variant="flat"
              prepend-icon="mdi-lock"
              :loading="passwordSaving"
              :disabled="!canEditProfile || profileModeLoading"
              @click="changePassword"
            >
              Passwort ändern
            </v-btn>
          </v-card-actions>
        </v-card>
      </v-col>

      <v-col cols="12" lg="6">
        <v-card class="h-100" :loading="pinLoading" :aria-busy="pinLoading || pinGenerating">
          <v-card-title>PIN für die Werkstatt</v-card-title>
          <v-card-subtitle>PIN für die schnelle Anmeldung an geteilten Geräten</v-card-subtitle>
          <v-card-text>
            <v-alert
              v-if="pinError"
              type="error"
              variant="tonal"
              density="compact"
              class="mb-4"
              role="alert"
            >
              {{ pinError }}
            </v-alert>
            <template v-if="pinStatus && !pinLoading">
              <div class="d-flex align-center ga-2 mb-4">
                <v-icon
                  :icon="pinStatus.has_pin ? 'mdi-shield-check-outline' : 'mdi-shield-off-outline'"
                />
                <span>{{ pinStatus.has_pin ? 'PIN eingerichtet' : 'Keine PIN eingerichtet' }}</span>
              </div>
              <p
                v-if="pinStatus.mode === 'oidc'"
                class="text-body-medium text-medium-emphasis mb-0"
              >
                Die PIN wird vom Identitätsanbieter verwaltet und ist nur dort abrufbar.
              </p>
              <v-btn
                v-else-if="pinStatus.can_generate"
                color="primary"
                variant="tonal"
                :prepend-icon="pinStatus.has_pin ? 'mdi-refresh' : 'mdi-key-plus'"
                :loading="pinGenerating"
                :disabled="pinGenerating"
                @click="requestPinGeneration"
              >
                {{ pinStatus.has_pin ? 'PIN ersetzen' : 'PIN generieren' }}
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
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>

    <ConfirmDialog
      v-model="confirmPinReplacement"
      title="PIN ersetzen?"
      confirm-label="PIN ersetzen"
      confirm-icon="mdi-refresh"
      color="primary"
      :loading="pinGenerating"
      max-width="440"
      @confirm="generatePin(true)"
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
              <v-btn
                :icon="pinVisible ? 'mdi-eye-off' : 'mdi-eye'"
                :aria-label="pinVisible ? 'PIN verbergen' : 'PIN anzeigen'"
                variant="text"
                size="small"
                @click="pinVisible = !pinVisible"
              />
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
.pin-value :deep(input) {
  font-family: monospace;
  font-size: 2rem;
  letter-spacing: 0;
}

.avatar-input {
  display: none;
}

.avatar-frame {
  position: relative;
  width: 160px;
  margin-inline: auto;
}

.avatar-action {
  position: absolute;
  right: 50%;
  bottom: -8px;
  transform: translateX(50%);
  white-space: nowrap;
}

.avatar-remove {
  position: absolute;
  top: 4px;
  right: 4px;
}
</style>
