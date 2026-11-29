<script setup lang="ts">
/** Settings tab "Werkstatt": label printer, repair types and test devices. */
import { onMounted, ref } from 'vue'
import type { VForm } from 'vuetify/components'
import { api } from '@/api/client'
import type { SettingCreate, SettingResponse } from '@/api/types'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import LabelPrinterSettingsCard from '@/components/settings/LabelPrinterSettingsCard.vue'
import SettingCategoryCard from '@/components/settings/SettingCategoryCard.vue'
import { useToast } from '@/composables/useToast'
import { useConfigStore } from '@/stores/configStore'
import { errorMessage } from '@/utils/errors'

type SettingCategory = SettingCreate['category']

const toast = useToast()
const configStore = useConfigStore()

// ── State ─────────────────────────────────────────────────────────────────────

const settings = ref<SettingResponse[]>([])
const loading = ref(false)
const saving = ref(false)

const formDialog = ref(false)
const formCategory = ref<SettingCategory>('repair_type')
const editingItem = ref<SettingResponse | null>(null)
const formError = ref<string | null>(null)
const formRef = ref<InstanceType<typeof VForm> | null>(null)

const form = ref({ name: '', serial_number: '', is_active: true })

const deleteDialog = ref(false)
const deletingItem = ref<SettingResponse | null>(null)

// ── Helpers ───────────────────────────────────────────────────────────────────

function required(v: string) {
  return (v && v.trim().length > 0) || 'Pflichtfeld'
}

function byCategory(category: SettingCategory): SettingResponse[] {
  return settings.value.filter((s) => s.category === category)
}

// ── Load ──────────────────────────────────────────────────────────────────────

async function loadSettings() {
  loading.value = true
  try {
    const res = await api.listAllSettings()
    settings.value = res.data ?? []
  } catch {
    toast.error('Fehler beim Laden der Einstellungen')
  } finally {
    loading.value = false
  }
}

// ── Create / Edit ─────────────────────────────────────────────────────────────

function openCreate(category: SettingCategory) {
  editingItem.value = null
  formCategory.value = category
  form.value = { name: '', serial_number: '', is_active: true }
  formError.value = null
  formDialog.value = true
}

function openEdit(item: SettingResponse) {
  editingItem.value = item
  formCategory.value = item.category as SettingCategory
  form.value = {
    name: item.name,
    serial_number: item.serial_number ?? '',
    is_active: item.is_active,
  }
  formError.value = null
  formDialog.value = true
}

function closeDialog() {
  formDialog.value = false
  editingItem.value = null
}

async function saveItem() {
  const validation = await formRef.value?.validate()
  if (!validation?.valid) return

  saving.value = true
  formError.value = null

  try {
    if (editingItem.value) {
      const res = await api.updateSetting(
        { settingId: editingItem.value.id },
        {
          name: form.value.name,
          serial_number: form.value.serial_number || null,
          is_active: form.value.is_active,
        }
      )
      const idx = settings.value.findIndex((s) => s.id === editingItem.value!.id)
      if (idx !== -1) settings.value[idx] = res.data
      toast.success('Eintrag gespeichert')
    } else {
      const res = await api.createSetting({
        category: formCategory.value,
        name: form.value.name,
        serial_number: form.value.serial_number || null,
      })
      settings.value.push(res.data)
      toast.success('Eintrag hinzugefügt')
    }
    configStore.clear()
    closeDialog()
  } catch (err) {
    formError.value = errorMessage(err, 'Fehler beim Speichern')
  } finally {
    saving.value = false
  }
}

// ── Delete ────────────────────────────────────────────────────────────────────

function confirmDelete(item: SettingResponse) {
  deletingItem.value = item
  deleteDialog.value = true
}

async function doDelete() {
  if (!deletingItem.value) return
  saving.value = true
  try {
    await api.deleteSetting({ settingId: deletingItem.value.id })
    settings.value = settings.value.filter((s) => s.id !== deletingItem.value!.id)
    configStore.clear()
    toast.success('Eintrag gelöscht')
    deleteDialog.value = false
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Löschen'))
  } finally {
    saving.value = false
  }
}

onMounted(loadSettings)
</script>

<template>
  <div>
    <LabelPrinterSettingsCard />
    <SettingCategoryCard
      title="Reparaturarten"
      :items="byCategory('repair_type')"
      :loading="loading"
      @create="openCreate('repair_type')"
      @edit="openEdit"
      @delete="confirmDelete"
    />
    <SettingCategoryCard
      title="Prüfgeräte"
      :items="byCategory('test_device')"
      :loading="loading"
      with-serial-number
      @create="openCreate('test_device')"
      @edit="openEdit"
      @delete="confirmDelete"
    />

    <!-- Add / Edit dialog -->
    <v-dialog v-model="formDialog" max-width="480" persistent>
      <v-card>
        <v-card-title>{{ editingItem ? 'Eintrag bearbeiten' : 'Neuer Eintrag' }}</v-card-title>
        <v-card-text>
          <v-alert v-if="formError" type="error" variant="tonal" density="compact" class="mb-4">
            {{ formError }}
          </v-alert>
          <v-form ref="formRef" @submit.prevent="saveItem">
            <v-text-field
              v-model="form.name"
              label="Name *"
              :rules="[required]"
              autofocus
              class="mb-2"
            />
            <v-text-field
              v-if="formCategory === 'test_device'"
              v-model="form.serial_number"
              label="Seriennummer"
            />
            <v-checkbox
              v-if="editingItem"
              v-model="form.is_active"
              label="Aktiv"
              density="comfortable"
            />
          </v-form>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="closeDialog">Abbrechen</v-btn>
          <v-btn color="primary" variant="flat" :loading="saving" @click="saveItem"
            >Speichern</v-btn
          >
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Delete confirm dialog -->
    <ConfirmDialog
      v-model="deleteDialog"
      title="Eintrag löschen?"
      :loading="saving"
      @confirm="doDelete"
      @after-leave="deletingItem = null"
    >
      Soll <strong>{{ deletingItem?.name }}</strong> wirklich gelöscht werden?
      <div
        v-if="deletingItem?.category === 'repair_type'"
        class="text-body-small text-medium-emphasis mt-1"
      >
        Reparaturarten die bereits Reparaturen zugewiesen sind, können nicht gelöscht werden.
        Deaktivieren Sie diese stattdessen.
      </div>
    </ConfirmDialog>
  </div>
</template>
