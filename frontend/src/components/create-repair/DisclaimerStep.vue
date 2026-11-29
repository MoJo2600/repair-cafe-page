<script setup lang="ts">
import { nextTick, onMounted, ref, shallowRef, watch } from 'vue'
import { api } from '@/api/client'
import { sessionFetch } from '@/api/session'
import type { DocumentTemplateResponse } from '@/api/types'
import { errorMessage } from '@/utils/errors'
import DocumentPreview from '@/components/DocumentPreview.vue'
import SignaturePad from '@/components/SignaturePad.vue'
import type { DisclaimerMode } from './types'

/**
 * Wizard step 3: the customer reads the active disclaimer (filled with the data
 * entered so far) and signs it, or a signed PDF is attached instead. Addressed
 * with "Sie" because the customer reads it.
 */
const props = defineProps<{
  /** Values the disclaimer text is filled with. */
  context: Record<string, string | null>
  /** The step is shown; the preview only loads while it is. */
  active: boolean
}>()
const mode = defineModel<DisclaimerMode>('mode', { required: true })
const signature = defineModel<string | null>('signature', { required: true })
const pdfFile = defineModel<File | null>('pdfFile', { required: true })
/** Disclaimer version the customer signs; null until it is loaded. */
const versionId = defineModel<number | null>('versionId', { required: true })

const template = ref<DocumentTemplateResponse | null>(null)
const previewHtml = shallowRef('')
const previewLoading = shallowRef(false)
const previewError = shallowRef('')
const signatureError = shallowRef('')
const pdfError = shallowRef('')
const pdfFileInput = ref<{ $el: HTMLElement } | null>(null)
let previewRequest = 0

async function loadActiveDisclaimer() {
  try {
    template.value = (await api.getActiveDocumentTemplate({ role: 'disclaimer' })).data
    versionId.value = template.value.active_version_id ?? null
  } catch (err) {
    versionId.value = null
    previewError.value =
      'Der Haftungsausschluss konnte nicht geladen werden: ' +
      errorMessage(err, 'Unbekannter Fehler')
  }
}

async function loadPreview() {
  const id = versionId.value
  if (!props.active || !template.value || !id) return
  const requestId = ++previewRequest
  previewLoading.value = true
  previewError.value = ''
  try {
    const response = await sessionFetch(`/api/document-templates/${template.value.id}/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ version_id: id, context: props.context }),
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const html = await response.text()
    if (requestId === previewRequest) previewHtml.value = html
  } catch (err) {
    if (requestId === previewRequest) {
      previewError.value =
        'Vorschau konnte nicht geladen werden: ' + errorMessage(err, 'Unbekannter Fehler')
    }
  } finally {
    if (requestId === previewRequest) previewLoading.value = false
  }
}

onMounted(loadActiveDisclaimer)
watch(() => [props.active, versionId.value, props.context], loadPreview)

watch(signature, (value) => {
  if (value) signatureError.value = ''
})

// Switch to upload mode and immediately open the native file picker
function openPdfDialog() {
  mode.value = 'upload'
  void nextTick(() => pdfFileInput.value?.$el.querySelector('input')?.click())
}

defineExpose({
  /** The customer has signed or a signed PDF is attached; shows what is missing. */
  validate(): boolean {
    if (mode.value === 'sign') {
      if (!versionId.value || previewError.value) {
        signatureError.value = 'Der Haftungsausschluss ist noch nicht verfügbar'
        return false
      }
      if (!signature.value) signatureError.value = 'Bitte unterschreiben Sie, um fortzufahren'
      return !!signature.value
    }
    if (!pdfFile.value) pdfError.value = 'Bitte eine unterschriebene PDF-Datei wählen'
    return !!pdfFile.value
  },
})
</script>

<template>
  <p class="text-body-medium mb-3">
    Bitte lesen Sie die Bedingungen und bestätigen Sie diese mit Ihrer Unterschrift.
  </p>
  <v-alert v-if="previewError" type="error" variant="tonal" class="mb-4">
    {{ previewError }}
  </v-alert>
  <DocumentPreview v-else :html="previewHtml" :loading="previewLoading" class="mb-2" />
  <p v-if="template?.active_version" class="text-body-small text-medium-emphasis text-right mb-4">
    Dokumentversion {{ template.active_version.version_number }}
  </p>

  <v-btn-toggle v-model="mode" mandatory color="primary" variant="outlined" class="mb-4">
    <v-btn value="sign" prepend-icon="mdi-draw">Unterschreiben</v-btn>
    <v-btn value="upload" prepend-icon="mdi-upload" @click="openPdfDialog">PDF hochladen</v-btn>
  </v-btn-toggle>

  <template v-if="mode === 'sign'">
    <p class="text-body-medium mb-2">
      Mit meiner Unterschrift bestätige ich die Bedingungen und habe die Datenschutzerklärung
      gelesen und verstanden.
    </p>
    <SignaturePad v-model="signature" :width="900" :height="260" :error="signatureError" />
  </template>
  <v-file-input
    v-else
    ref="pdfFileInput"
    v-model="pdfFile"
    label="Unterschriebene PDF-Datei"
    accept=".pdf,application/pdf"
    prepend-icon="mdi-file-pdf-box"
    :error-messages="pdfError"
    show-size
    @update:model-value="pdfError = ''"
  />
</template>
