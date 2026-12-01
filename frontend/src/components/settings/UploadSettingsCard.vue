<script setup lang="ts">
/** Upload size limits in MB; apply to the next upload. */
import { onMounted, ref } from 'vue'
import type { VForm } from 'vuetify/components'
import { api } from '@/api/client'
import type { UploadSettings } from '@/api/types'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

type Field = keyof UploadSettings

interface FieldSpec {
  key: Field
  label: string
  hint: string
  // Same bounds as UploadSettings in app/schemas.py (the backend enforces them)
  max: number
}

const FIELDS: FieldSpec[] = [
  {
    key: 'attachment_max_mb',
    label: 'Anhang (pro Datei)',
    hint: 'Fotos, Videos und PDFs an Reparaturen',
    max: 100,
  },
  {
    key: 'request_max_mb',
    label: 'Upload insgesamt',
    hint: 'Alle Dateien eines Uploads zusammen, auch Logo und PDF-Vorlagen',
    max: 100,
  },
  {
    key: 'celebration_sound_max_mb',
    label: 'Jubelton',
    hint: 'MP3-Datei für das Dashboard',
    max: 20,
  },
]

const emit = defineEmits<{ saved: [settings: UploadSettings] }>()

const toast = useToast()

const form = ref<Partial<Record<Field, number>>>({})
const formRef = ref<InstanceType<typeof VForm> | null>(null)
const loading = ref(false)
const saving = ref(false)

function rangeRule(spec: FieldSpec) {
  return (v: number | string | null | undefined) => {
    const n = Number(v)
    return (
      (v !== '' && v != null && Number.isInteger(n) && n >= 1 && n <= spec.max) ||
      `Ganze Zahl von 1 bis ${spec.max}`
    )
  }
}

const totalRule = (v: number | string) =>
  Number(v) >= Number(form.value.attachment_max_mb ?? 0) ||
  'Mindestens so groß wie ein einzelner Anhang'

async function load() {
  loading.value = true
  try {
    form.value = { ...(await api.getUploadSettings()) }
  } catch (err) {
    toast.error(errorMessage(err, 'Upload-Limits konnten nicht geladen werden'))
  } finally {
    loading.value = false
  }
}

async function save() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: true }
  if (!valid) return
  saving.value = true
  try {
    const changes = Object.fromEntries(
      Object.entries(form.value).map(([key, value]) => [key, Number(value)])
    )
    const saved = await api.updateUploadSettings(changes)
    form.value = { ...saved }
    emit('saved', saved)
    toast.success('Upload-Limits gespeichert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern der Upload-Limits'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <v-card class="mb-6" :loading="loading">
    <v-card-title>Upload-Limits</v-card-title>
    <v-form ref="formRef" @submit.prevent="save">
      <v-card-text>
        <p class="mb-4">
          Maximale Dateigrößen. Höchstens 100 MB, so viel lässt auch der Webserver (und Cloudflare
          im kostenlosen Tarif) durch.
        </p>
        <v-row>
          <v-col v-for="spec in FIELDS" :key="spec.key" cols="12" sm="4">
            <v-text-field
              v-model.number="form[spec.key]"
              type="number"
              :label="spec.label"
              suffix="MB"
              :min="1"
              :max="spec.max"
              :hint="spec.hint"
              persistent-hint
              :rules="
                spec.key === 'request_max_mb' ? [rangeRule(spec), totalRule] : [rangeRule(spec)]
              "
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
