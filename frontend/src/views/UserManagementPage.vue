<script setup lang="ts">
import { api } from '@/api/client'
import type { AuthConfigResponse, UserCreate, UserResponse, UserUpdate } from '@/api/types'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import StatusChip from '@/components/ui/StatusChip.vue'
import TableRowActions from '@/components/ui/TableRowActions.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/stores/authStore'
import { errorMessage } from '@/utils/errors'
import { personName } from '@/utils/person'
import { computed, onMounted, ref, shallowRef } from 'vue'
import type { VForm } from 'vuetify/components'

interface UserForm {
  username: string
  vorname: string
  nachname: string
  email: string
  password: string
  is_admin: boolean
  is_active: boolean
  is_approved: boolean
}

type UserFilter = 'all' | 'active' | 'pending' | 'inactive'

const toast = useToast()
const authStore = useAuthStore()

const users = ref<UserResponse[]>([])
const loading = shallowRef(false)
const saving = shallowRef(false)
const search = shallowRef('')
const filterStatus = shallowRef<UserFilter>('active')
const authConfig = shallowRef<AuthConfigResponse | null>(null)
const configLoading = shallowRef(true)
const configError = shallowRef('')

const formDialog = shallowRef(false)
const deactivateDialog = shallowRef(false)
const approveDialog = shallowRef(false)
const rejectDialog = shallowRef(false)
const deactivateTarget = shallowRef<UserResponse | null>(null)
const approveTarget = shallowRef<UserResponse | null>(null)
const rejectTarget = shallowRef<UserResponse | null>(null)
const editingUser = shallowRef<UserResponse | null>(null)
const formError = shallowRef('')
const showPassword = shallowRef(false)
const formRef = shallowRef<InstanceType<typeof VForm> | null>(null)

const emptyForm = (): UserForm => ({
  username: '',
  vorname: '',
  nachname: '',
  email: '',
  password: '',
  is_admin: false,
  is_active: true,
  is_approved: true,
})
const form = ref<UserForm>(emptyForm())

const headers = [
  { title: 'Benutzername', key: 'username' },
  { title: 'Name', key: 'name', sortable: false },
  { title: 'E-Mail', key: 'email' },
  { title: 'Rolle', key: 'is_admin', sortable: false },
  { title: 'Status', key: 'is_active', sortable: false },
  { title: '', key: 'actions', sortable: false, align: 'end' as const },
]

const statusFilterOptions: { title: string; value: UserFilter }[] = [
  { title: 'Alle', value: 'all' },
  { title: 'Aktiv', value: 'active' },
  { title: 'Freigabe ausstehend', value: 'pending' },
  { title: 'Deaktiviert', value: 'inactive' },
]

const pendingCount = computed(() => users.value.filter((user) => !user.is_approved).length)
const oidcEnabled = computed(() => authConfig.value?.oidc_enabled ?? true)
const providerManagedForm = computed(() => editingUser.value?.is_oidc === true)
const usernameDisabled = computed(
  () => Boolean(editingUser.value) && (providerManagedForm.value || oidcEnabled.value)
)
const filteredUsers = computed(() => {
  let list = users.value
  if (filterStatus.value === 'active') {
    list = list.filter((user) => user.is_active && user.is_approved)
  } else if (filterStatus.value === 'pending') {
    list = list.filter((user) => !user.is_approved)
  } else if (filterStatus.value === 'inactive') {
    list = list.filter((user) => !user.is_active)
  }

  const query = search.value.trim().toLowerCase()
  if (!query) return list
  return list.filter(
    (user) =>
      user.username.toLowerCase().includes(query) ||
      (user.vorname ?? '').toLowerCase().includes(query) ||
      (user.nachname ?? '').toLowerCase().includes(query) ||
      user.email.toLowerCase().includes(query)
  )
})

const required = (value: string) => !!value?.trim() || 'Pflichtfeld'
const emailRule = (value: string) => /.+@.+\..+/.test(value) || 'Ungültige E-Mail'
const minLen8 = (value: string) => value?.length >= 8 || 'Mindestens 8 Zeichen'
const minLen8IfSet = (value: string) => !value || value.length >= 8 || 'Mindestens 8 Zeichen'

async function fetchUsers() {
  loading.value = true
  try {
    const response = await api.listUsers()
    users.value = response.data
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Laden der Benutzer'))
  } finally {
    loading.value = false
  }
}

async function loadAuthConfig() {
  configLoading.value = true
  configError.value = ''
  try {
    authConfig.value = await api.authConfig()
  } catch (err) {
    authConfig.value = null
    configError.value = errorMessage(err, 'Benutzerkonfiguration konnte nicht geladen werden.')
  } finally {
    configLoading.value = false
  }
}

function openCreateDialog() {
  editingUser.value = null
  form.value = emptyForm()
  formError.value = ''
  showPassword.value = false
  formDialog.value = true
}

function openEditDialog(user: UserResponse) {
  editingUser.value = user
  form.value = {
    username: user.username,
    vorname: user.vorname ?? '',
    nachname: user.nachname ?? '',
    email: user.email,
    password: '',
    is_admin: user.is_admin,
    is_active: user.is_active,
    is_approved: user.is_approved,
  }
  formError.value = ''
  showPassword.value = false
  formDialog.value = true
}

function onRowClick(_event: MouseEvent, { item }: { item: UserResponse }) {
  openEditDialog(item)
}

async function saveUser() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: false }
  if (!valid) return

  saving.value = true
  formError.value = ''

  try {
    if (editingUser.value) {
      const payload: UserUpdate = {
        is_admin: form.value.is_admin,
        is_active: form.value.is_active,
        is_approved: form.value.is_approved,
      }
      if (!providerManagedForm.value) {
        payload.vorname = form.value.vorname
        payload.nachname = form.value.nachname
        payload.email = form.value.email
        if (!oidcEnabled.value) payload.username = form.value.username
        if (form.value.password) payload.password = form.value.password
      }
      await api.updateUser({ userId: editingUser.value.id }, payload)
    } else {
      const payload: UserCreate = {
        username: form.value.username,
        vorname: form.value.vorname,
        nachname: form.value.nachname,
        email: form.value.email,
        password: form.value.password,
        is_admin: form.value.is_admin,
        is_active: true,
        is_approved: true,
      }
      await api.createUser(payload)
    }

    const edited = editingUser.value !== null
    formDialog.value = false
    await fetchUsers()
    toast.success(edited ? 'Benutzer aktualisiert' : 'Benutzer erstellt')
  } catch (err) {
    formError.value = errorMessage(err, 'Fehler beim Speichern')
  } finally {
    saving.value = false
  }
}

function confirmDeactivate(user: UserResponse) {
  deactivateTarget.value = user
  deactivateDialog.value = true
}

async function deactivate() {
  if (!deactivateTarget.value) return
  saving.value = true
  try {
    await api.deactivateUser({ userId: deactivateTarget.value.id })
    deactivateDialog.value = false
    await fetchUsers()
    toast.warning('Benutzer deaktiviert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Deaktivieren'))
  } finally {
    saving.value = false
  }
}

async function reactivate(user: UserResponse) {
  saving.value = true
  try {
    await api.updateUser({ userId: user.id }, { is_active: true })
    await fetchUsers()
    toast.success('Benutzer reaktiviert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Reaktivieren'))
  } finally {
    saving.value = false
  }
}

function confirmApprove(user: UserResponse) {
  approveTarget.value = user
  approveDialog.value = true
}

async function approve() {
  if (!approveTarget.value) return
  saving.value = true
  try {
    await api.updateUser({ userId: approveTarget.value.id }, { is_approved: true })
    approveDialog.value = false
    await fetchUsers()
    toast.success('Benutzer freigegeben')
  } catch (err) {
    toast.error(errorMessage(err, 'Benutzer konnte nicht freigegeben werden'))
  } finally {
    saving.value = false
  }
}

function confirmReject(user: UserResponse) {
  rejectTarget.value = user
  rejectDialog.value = true
}

async function reject() {
  if (!rejectTarget.value) return
  saving.value = true
  try {
    await api.rejectRegistration({ userId: rejectTarget.value.id })
    rejectDialog.value = false
    await fetchUsers()
    toast.success('Registrierung abgelehnt')
  } catch (err) {
    toast.error(errorMessage(err, 'Registrierung konnte nicht abgelehnt werden'))
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void fetchUsers()
  void loadAuthConfig()
})
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader title="Benutzerverwaltung">
      <template #actions>
        <v-btn
          color="primary"
          variant="flat"
          prepend-icon="mdi-account-plus"
          @click="openCreateDialog"
        >
          Neuer Benutzer
        </v-btn>
      </template>
    </PageHeader>

    <v-alert
      v-if="pendingCount > 0"
      type="warning"
      variant="tonal"
      class="mb-4"
      icon="mdi-account-check"
    >
      {{ pendingCount }} {{ pendingCount === 1 ? 'Benutzer wartet' : 'Benutzer warten' }} auf
      Freigabe.
      <template #append>
        <v-btn variant="text" @click="filterStatus = 'pending'">Ansehen</v-btn>
      </template>
    </v-alert>
    <v-alert
      v-if="configError"
      type="error"
      variant="tonal"
      density="compact"
      class="mb-4"
      role="alert"
    >
      {{ configError }}
    </v-alert>

    <v-row class="mb-2">
      <v-col cols="12" sm="4">
        <v-text-field
          v-model="search"
          prepend-inner-icon="mdi-magnify"
          label="Suchen…"
          density="compact"
          clearable
          hide-details
        />
      </v-col>
      <v-col cols="12" sm="4">
        <v-select
          v-model="filterStatus"
          :items="statusFilterOptions"
          label="Status"
          density="compact"
          hide-details
          :loading="configLoading"
        />
      </v-col>
    </v-row>

    <v-card>
      <v-data-table
        :headers="headers"
        :items="filteredUsers"
        :loading="loading"
        item-value="id"
        hover
        @click:row="onRowClick"
      >
        <template #item.is_active="{ item }">
          <StatusChip
            v-if="!item.is_approved"
            label="Freigabe ausstehend"
            color="warning"
            icon="mdi-clock-outline"
          />
          <StatusChip v-else-if="item.is_active" label="Aktiv" color="success" icon="mdi-check" />
          <StatusChip v-else label="Deaktiviert" icon="mdi-cancel" />
        </template>

        <template #item.is_admin="{ item }">
          <StatusChip v-if="item.is_admin" label="Admin" icon="mdi-shield-account" />
          <span v-else class="text-medium-emphasis">–</span>
        </template>

        <template #item.name="{ item }">
          {{ personName(item) }}
        </template>

        <template #item.actions="{ item }">
          <TableRowActions primary-label="Bearbeiten" @primary="openEditDialog(item)">
            <template #secondary>
              <v-list-item
                v-if="!item.is_approved"
                prepend-icon="mdi-account-check"
                title="Benutzer freigeben"
                base-color="success"
                @click="confirmApprove(item)"
              />
              <v-list-item
                v-if="!item.is_approved && !item.is_oidc"
                prepend-icon="mdi-account-remove"
                title="Registrierung ablehnen"
                base-color="error"
                @click="confirmReject(item)"
              />
              <v-list-item
                v-if="item.is_active"
                prepend-icon="mdi-account-off"
                title="Benutzer deaktivieren"
                base-color="warning"
                :disabled="item.id === authStore.currentUser?.id"
                @click="confirmDeactivate(item)"
              />
              <v-list-item
                v-else
                prepend-icon="mdi-account-check"
                title="Benutzer reaktivieren"
                base-color="success"
                @click="reactivate(item)"
              />
            </template>
          </TableRowActions>
        </template>
      </v-data-table>
    </v-card>

    <v-dialog v-model="formDialog" max-width="520" persistent>
      <v-card>
        <v-card-title>{{ editingUser ? 'Benutzer bearbeiten' : 'Neuer Benutzer' }}</v-card-title>
        <v-card-text>
          <v-alert
            v-if="providerManagedForm"
            type="info"
            variant="tonal"
            density="compact"
            class="mb-4"
          >
            Name, E-Mail und Anmeldung dieses Kontos werden vom Identitätsanbieter verwaltet.
          </v-alert>
          <v-alert
            v-else-if="editingUser && oidcEnabled"
            type="info"
            variant="tonal"
            density="compact"
            class="mb-4"
          >
            SSO ist aktiv. Der Benutzername ist für bestehende Konten schreibgeschützt.
          </v-alert>
          <v-alert
            v-if="formError"
            type="error"
            variant="tonal"
            density="compact"
            class="mb-4"
            role="alert"
          >
            {{ formError }}
          </v-alert>
          <v-form ref="formRef" @submit.prevent="saveUser">
            <v-row density="compact">
              <v-col cols="12">
                <v-text-field
                  v-model="form.username"
                  label="Benutzername *"
                  :rules="[required]"
                  autocomplete="off"
                  :disabled="usernameDisabled"
                />
              </v-col>
              <v-col cols="6">
                <v-text-field
                  v-model="form.vorname"
                  label="Vorname *"
                  :rules="[required]"
                  :disabled="providerManagedForm"
                />
              </v-col>
              <v-col cols="6">
                <v-text-field
                  v-model="form.nachname"
                  label="Nachname *"
                  :rules="[required]"
                  :disabled="providerManagedForm"
                />
              </v-col>
              <v-col cols="12">
                <v-text-field
                  v-model="form.email"
                  label="E-Mail *"
                  :rules="[required, emailRule]"
                  type="email"
                  autocomplete="off"
                  :disabled="providerManagedForm"
                />
              </v-col>
              <v-col v-if="!providerManagedForm" cols="12">
                <v-text-field
                  v-model="form.password"
                  :label="editingUser ? 'Neues Passwort (leer lassen = unverändert)' : 'Passwort *'"
                  :type="showPassword ? 'text' : 'password'"
                  :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
                  :rules="editingUser ? [minLen8IfSet] : [required, minLen8]"
                  autocomplete="new-password"
                  @click:append-inner="showPassword = !showPassword"
                />
              </v-col>
              <v-col cols="6">
                <v-checkbox
                  v-model="form.is_admin"
                  label="Administrator"
                  hide-details
                  density="compact"
                />
              </v-col>
              <v-col v-if="editingUser" cols="6">
                <v-checkbox v-model="form.is_active" label="Aktiv" hide-details density="compact" />
              </v-col>
              <v-col v-if="editingUser" cols="12">
                <v-checkbox
                  v-model="form.is_approved"
                  label="Konto freigegeben"
                  hide-details
                  density="compact"
                />
              </v-col>
            </v-row>
          </v-form>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="saving" @click="formDialog = false">Abbrechen</v-btn>
          <v-btn color="primary" :loading="saving" @click="saveUser">Speichern</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <ConfirmDialog
      v-model="deactivateDialog"
      title="Benutzer deaktivieren"
      confirm-label="Deaktivieren"
      color="warning"
      :loading="saving"
      @confirm="deactivate"
    >
      Benutzer <strong>{{ deactivateTarget?.username }}</strong> wirklich deaktivieren? Der Benutzer
      kann sich danach nicht mehr anmelden.
    </ConfirmDialog>

    <ConfirmDialog
      v-model="approveDialog"
      title="Benutzer freigeben"
      confirm-label="Freigeben"
      confirm-icon="mdi-account-check"
      color="primary"
      :loading="saving"
      @confirm="approve"
    >
      Benutzer <strong>{{ approveTarget?.username }}</strong> freigeben? Das Konto kann sich danach
      anmelden.
    </ConfirmDialog>

    <ConfirmDialog
      v-model="rejectDialog"
      title="Registrierung ablehnen"
      confirm-label="Ablehnen"
      confirm-icon="mdi-account-remove"
      color="error"
      :loading="saving"
      @confirm="reject"
    >
      Registrierung von <strong>{{ rejectTarget?.username }}</strong> ablehnen? Das Konto wird
      endgültig gelöscht.
    </ConfirmDialog>
  </v-container>
</template>
