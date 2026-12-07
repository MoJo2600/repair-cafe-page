<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, shallowRef, watch } from 'vue'
import type { VForm } from 'vuetify/components'
import type { PinStatusResponse, ProfileUpdate, RepairListItem } from '@/api/types'
import { api } from '@/api/client'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import RepairCard from '@/components/RepairCard.vue'
import CountBadge from '@/components/ui/CountBadge.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useToast } from '@/composables/useToast'
import { isClosedRepairStatus } from '@/domain/repairStatus'
import { useAuthStore } from '@/stores/authStore'
import { errorMessage as getErrorMessage } from '@/utils/errors'
import { personName } from '@/utils/person'

const authStore = useAuthStore()
const toast = useToast()
const fullName = computed(() => personName(authStore.currentUser))

const profileFormRef = shallowRef<InstanceType<typeof VForm> | null>(null)
const profileEditing = shallowRef(false)
const profileSaving = shallowRef(false)
const profileFormError = shallowRef('')
const profileMode = shallowRef<boolean | null>(null)
const profileModeLoading = shallowRef(true)
const profileModeError = shallowRef('')
const profileForm = reactive({
  username: '',
  vorname: '',
  nachname: '',
  email: '',
  password: '',
  current_password: '',
})
const showProfilePassword = shallowRef(false)
const canEditProfile = computed(() => profileMode.value === false)

type RepairSectionKey = 'in_progress' | 'completed'

const assignedRepairs = shallowRef<RepairListItem[]>([])
const repairsLoading = shallowRef(false)
const repairsError = shallowRef('')
const activeRepairTab = shallowRef<RepairSectionKey>('in_progress')
let repairRequestRevision = 0

const repairSections = computed(() => [
  {
    key: 'in_progress' as const,
    title: 'In Bearbeitung',
    icon: 'mdi-wrench-clock',
    emptyText: 'Dir sind keine Reparaturen zugewiesen',
    repairs: assignedRepairs.value
      .filter((repair) => repair.status === 'In Bearbeitung')
      .sort((a, b) => a.id - b.id),
  },
  {
    key: 'completed' as const,
    title: 'Abgeschlossen',
    icon: 'mdi-check-circle',
    emptyText: 'Noch keine Reparaturen abgeschlossen',
    repairs: assignedRepairs.value
      .filter((repair) => isClosedRepairStatus(repair.status))
      .sort((a, b) => (b.closed_at ?? '').localeCompare(a.closed_at ?? '') || b.id - a.id),
  },
])
const visibleRepairSections = computed(() =>
  repairSections.value.filter((section) => section.key === activeRepairTab.value)
)

const status = shallowRef<PinStatusResponse | null>(null)
const loading = shallowRef(true)
const generating = shallowRef(false)
const confirmDialog = shallowRef(false)
const error = shallowRef('')
const newPin = shallowRef('')
const pinVisible = shallowRef(true)
let active = true

function clearPin() {
  newPin.value = ''
  pinVisible.value = true
}

function resetProfileForm() {
  const user = authStore.currentUser
  profileForm.username = user?.username ?? ''
  profileForm.vorname = user?.vorname ?? ''
  profileForm.nachname = user?.nachname ?? ''
  profileForm.email = user?.email ?? ''
  profileForm.password = ''
  profileForm.current_password = ''
  profileFormError.value = ''
  showProfilePassword.value = false
}

function startProfileEdit() {
  resetProfileForm()
  profileEditing.value = true
}

function cancelProfileEdit() {
  resetProfileForm()
  profileEditing.value = false
}

async function loadProfileMode() {
  profileModeLoading.value = true
  profileModeError.value = ''
  try {
    const result = await api.authConfig()
    if (active) profileMode.value = result.oidc_enabled
  } catch (cause) {
    if (active) {
      profileMode.value = null
      profileModeError.value = getErrorMessage(cause, 'Anmeldemodus konnte nicht geladen werden.')
    }
  } finally {
    if (active) profileModeLoading.value = false
  }
}

const required = (value: string) => Boolean(value.trim()) || 'Pflichtfeld'
const emailRule = (value: string) => /.+@.+\..+/.test(value) || 'Ungültige E-Mail'
const minPasswordLength = (value: string) => !value || value.length >= 8 || 'Mindestens 8 Zeichen'
const currentPasswordRequired = (value: string) =>
  !profileForm.password || Boolean(value) || 'Für ein neues Passwort erforderlich'

async function saveProfile() {
  const result = await profileFormRef.value?.validate()
  if (result && !result.valid) return

  profileSaving.value = true
  profileFormError.value = ''
  const payload: ProfileUpdate = {
    username: profileForm.username,
    vorname: profileForm.vorname,
    nachname: profileForm.nachname,
    email: profileForm.email,
  }
  if (profileForm.password) {
    payload.password = profileForm.password
    payload.current_password = profileForm.current_password
  }

  try {
    await authStore.updateProfile(payload)
    profileEditing.value = false
    resetProfileForm()
    toast.success('Profil aktualisiert')
  } catch (cause) {
    profileFormError.value = getErrorMessage(cause, 'Profil konnte nicht aktualisiert werden.')
  } finally {
    profileSaving.value = false
  }
}

async function loadAssignedRepairs() {
  const userId = authStore.currentUser?.id
  const revision = ++repairRequestRevision
  if (!userId) {
    assignedRepairs.value = []
    repairsLoading.value = false
    repairsError.value = ''
    return
  }

  repairsLoading.value = true
  repairsError.value = ''
  try {
    const result = await api.listRepairs({ user_id: userId })
    if (active && revision === repairRequestRevision) {
      assignedRepairs.value = result.data ?? []
    }
  } catch (cause) {
    if (active && revision === repairRequestRevision) {
      assignedRepairs.value = []
      repairsError.value = getErrorMessage(cause, 'Reparaturen konnten nicht geladen werden.')
    }
  } finally {
    if (active && revision === repairRequestRevision) repairsLoading.value = false
  }
}

async function loadStatus() {
  loading.value = true
  error.value = ''
  try {
    const result = await api.pinStatus()
    if (active) status.value = result
  } catch {
    if (active) {
      status.value = null
      error.value = 'PIN-Status konnte nicht geladen werden.'
    }
  } finally {
    if (active) loading.value = false
  }
}

function requestGeneration() {
  if (status.value?.has_pin) confirmDialog.value = true
  else void generate(false)
}

async function generate(replace: boolean) {
  if (generating.value) return
  generating.value = true
  error.value = ''
  clearPin()
  try {
    const result = await api.generatePin({ replace })
    if (!active || !authStore.isAuthenticated) return
    newPin.value = result.pin_code
    status.value = { mode: 'local', has_pin: true, can_generate: true }
    toast.success(replace ? 'PIN ersetzt' : 'PIN erstellt')
  } catch (err) {
    if (active) {
      await loadStatus()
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
  () => authStore.currentUser?.id,
  () => void loadAssignedRepairs(),
  { immediate: true }
)
watch(
  () => authStore.isAuthenticated,
  (authenticated) => {
    if (!authenticated) clearPin()
  }
)
watch(
  () => authStore.currentUser,
  (user) => {
    if (user && !profileEditing.value) resetProfileForm()
  },
  { immediate: true }
)
onMounted(() => {
  void loadStatus()
  void loadProfileMode()
})
onBeforeUnmount(() => {
  active = false
  repairRequestRevision += 1
  clearPin()
})
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader title="Mein Profil">
      <template v-if="canEditProfile && !profileEditing" #actions>
        <v-btn variant="tonal" prepend-icon="mdi-pencil" @click="startProfileEdit">
          Daten bearbeiten
        </v-btn>
      </template>
    </PageHeader>

    <v-alert v-if="profileModeError" type="error" variant="tonal" class="mb-4" role="alert">
      <div class="d-flex flex-wrap align-center justify-space-between ga-3">
        <span>{{ profileModeError }}</span>
        <v-btn variant="text" prepend-icon="mdi-refresh" @click="loadProfileMode">
          Erneut laden
        </v-btn>
      </div>
    </v-alert>

    <v-card v-if="profileEditing" class="mb-4">
      <v-card-title>Profildaten bearbeiten</v-card-title>
      <v-card-text>
        <v-alert
          v-if="profileFormError"
          type="error"
          variant="tonal"
          density="compact"
          class="mb-4"
          role="alert"
        >
          {{ profileFormError }}
        </v-alert>
        <v-form ref="profileFormRef" @submit.prevent="saveProfile">
          <v-row density="compact">
            <v-col cols="12">
              <v-text-field
                v-model="profileForm.username"
                label="Benutzername *"
                :rules="[required]"
                autocomplete="username"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field
                v-model="profileForm.vorname"
                label="Vorname *"
                :rules="[required]"
                autocomplete="given-name"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field
                v-model="profileForm.nachname"
                label="Nachname *"
                :rules="[required]"
                autocomplete="family-name"
              />
            </v-col>
            <v-col cols="12">
              <v-text-field
                v-model="profileForm.email"
                label="E-Mail *"
                type="email"
                :rules="[required, emailRule]"
                autocomplete="email"
              />
            </v-col>
            <v-col cols="12">
              <v-text-field
                v-model="profileForm.password"
                label="Neues Passwort (leer lassen = unverändert)"
                :type="showProfilePassword ? 'text' : 'password'"
                :append-inner-icon="showProfilePassword ? 'mdi-eye-off' : 'mdi-eye'"
                :rules="[minPasswordLength]"
                autocomplete="new-password"
                @click:append-inner="showProfilePassword = !showProfilePassword"
              />
            </v-col>
            <v-col v-if="profileForm.password" cols="12">
              <v-text-field
                v-model="profileForm.current_password"
                label="Aktuelles Passwort *"
                type="password"
                :rules="[currentPasswordRequired]"
                autocomplete="current-password"
              />
            </v-col>
          </v-row>
        </v-form>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn variant="text" :disabled="profileSaving" @click="cancelProfileEdit">
          Abbrechen
        </v-btn>
        <v-btn color="primary" :loading="profileSaving" @click="saveProfile">Speichern</v-btn>
      </v-card-actions>
    </v-card>

    <v-card v-else class="mb-4">
      <v-card-text>
        <dl class="profile-details">
          <div>
            <dt class="text-body-small text-medium-emphasis">Name</dt>
            <dd>{{ fullName }}</dd>
          </div>
          <div>
            <dt class="text-body-small text-medium-emphasis">Benutzername</dt>
            <dd>{{ authStore.currentUser?.username }}</dd>
          </div>
          <div>
            <dt class="text-body-small text-medium-emphasis">E-Mail</dt>
            <dd>{{ authStore.currentUser?.email }}</dd>
          </div>
        </dl>
        <p v-if="profileMode" class="text-body-medium text-medium-emphasis mt-4 mb-0">
          Profildaten werden durch den Identitätsanbieter verwaltet.
        </p>
      </v-card-text>
    </v-card>

    <section class="mb-4" aria-labelledby="assigned-repairs-heading" :aria-busy="repairsLoading">
      <h2 id="assigned-repairs-heading" class="text-title-large mb-4">Meine Reparaturen</h2>

      <v-alert v-if="repairsError" type="error" variant="tonal" class="mb-4" role="alert">
        <div class="d-flex flex-wrap align-center justify-space-between ga-3">
          <span>{{ repairsError }}</span>
          <v-btn variant="text" prepend-icon="mdi-refresh" @click="loadAssignedRepairs">
            Erneut laden
          </v-btn>
        </div>
      </v-alert>

      <template v-else>
        <v-tabs v-model="activeRepairTab" class="mb-4" color="primary" grow show-arrows>
          <v-tab
            v-for="section in repairSections"
            :key="section.key"
            :value="section.key"
            :prepend-icon="section.icon"
          >
            {{ section.title }}
            <CountBadge :count="section.repairs.length" />
          </v-tab>
        </v-tabs>

        <v-row v-if="repairsLoading" density="compact">
          <v-col v-for="n in 2" :key="n" cols="12" lg="6">
            <v-skeleton-loader type="list-item-avatar-two-line, actions" />
          </v-col>
        </v-row>

        <v-row v-else>
          <v-col v-for="section in visibleRepairSections" :key="section.key" cols="12">
            <v-empty-state
              v-if="section.repairs.length === 0"
              :icon="section.icon"
              :title="section.emptyText"
              size="56"
            />
            <v-row v-else>
              <v-col v-for="repair in section.repairs" :key="repair.id" cols="12" lg="6">
                <RepairCard :repair="repair" />
              </v-col>
            </v-row>
          </v-col>
        </v-row>
      </template>
    </section>

    <v-card
      class="mb-4"
      :loading="loading"
      aria-labelledby="pin-heading"
      :aria-busy="loading || generating"
    >
      <v-card-title id="pin-heading">PIN</v-card-title>
      <v-card-text>
        <v-alert v-if="error" type="error" variant="tonal" class="mb-4" role="alert">{{
          error
        }}</v-alert>

        <template v-if="status && !loading">
          <div class="d-flex align-center ga-2 mb-4">
            <v-icon
              :icon="status.has_pin ? 'mdi-shield-check-outline' : 'mdi-shield-off-outline'"
            />
            <span>{{ status.has_pin ? 'PIN eingerichtet' : 'Keine PIN eingerichtet' }}</span>
          </div>
          <p v-if="status.mode === 'oidc'" class="text-body-medium text-medium-emphasis mb-0">
            PIN-Verwaltung: Identitaetsanbieter. Die PIN ist nur im dortigen Profil abrufbar.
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
          v-if="error && !loading"
          class="mt-4"
          variant="text"
          prepend-icon="mdi-refresh"
          @click="loadStatus"
        >
          Status erneut laden
        </v-btn>
      </v-card-text>
    </v-card>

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
      Die bisherige PIN wird ungueltig. Die neue PIN wird nur einmal angezeigt.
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
          <p class="text-body-medium">Nach dem Schliessen ist diese PIN nicht erneut abrufbar.</p>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn color="primary" prepend-icon="mdi-check" @click="clearPin">Schliessen</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<style scoped>
.profile-details {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr));
  gap: 20px;
}
.profile-details dd {
  overflow-wrap: anywhere;
}
.pin-value :deep(input) {
  font-family: monospace;
  font-size: 2rem;
  letter-spacing: 0;
}
</style>
