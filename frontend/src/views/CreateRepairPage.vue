<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { api, asFormData } from '@/api/client'
import type { RepairCreate } from '@/api/types'
import { useToast } from '@/composables/useToast'
import { useConfigStore } from '@/stores/configStore'
import { errorMessage } from '@/utils/errors'
import { todayApiDate } from '@/utils/date'
import RepairSummaryCard from '@/components/RepairSummaryCard.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import CustomerStep from '@/components/create-repair/CustomerStep.vue'
import DeviceStep from '@/components/create-repair/DeviceStep.vue'
import DisclaimerStep from '@/components/create-repair/DisclaimerStep.vue'
import RepairCreatedStep from '@/components/create-repair/RepairCreatedStep.vue'
import type { CustomerFields, DeviceFields, DisclaimerMode } from '@/components/create-repair/types'

/**
 * New repair in five steps: customer, device, disclaimer (read and signed by the
 * customer, hence "Sie"), review, done. Helpers are addressed with "du".
 * The steps are components in components/create-repair; this page holds the
 * form state, the navigation and the save.
 */
const router = useRouter()
const toast = useToast()
const { smAndDown } = useDisplay()
const configStore = useConfigStore()

const STEPS = [
  { value: 1, title: 'Kunde' },
  { value: 2, title: 'Gerät' },
  { value: 3, title: 'Haftung' },
  { value: 4, title: 'Prüfen' },
  { value: 5, title: 'Fertig' },
]
const step = shallowRef(1)
/** Bumped by "Weitere Reparatur" to remount the steps with fresh state. */
const wizardRun = shallowRef(0)

// ── Form state ───────────────────────────────────────────────────────────────
const emptyCustomer = (): CustomerFields => ({ vorname: '', nachname: '', telefon: '', email: '' })
const emptyDevice = (): DeviceFields => ({
  datum: todayApiDate(),
  repair_type_id: null,
  repair_type: null,
  geraet_art: '',
  defekt_besch: '',
})

const customer = ref(emptyCustomer())
const customerId = ref<number | null>(null)
const device = ref(emptyDevice())
const devicePhoto = ref<File | null>(null)
const disclaimerMode = ref<DisclaimerMode>('sign')
const signature = ref<string | null>(null)
const disclaimerPdf = ref<File | null>(null)
const disclaimerVersionId = ref<number | null>(null)

const customerStep = ref<InstanceType<typeof CustomerStep> | null>(null)
const deviceStep = ref<InstanceType<typeof DeviceStep> | null>(null)
const disclaimerStep = ref<InstanceType<typeof DisclaimerStep> | null>(null)

onMounted(() => {
  // Failures leave the printer button hidden and the category list empty
  void Promise.allSettled([configStore.loadFeatures(), configStore.loadDropdowns()])
})

/** Values the disclaimer text is filled with. */
const disclaimerContext = computed(() => ({
  datum: device.value.datum,
  vorname: customer.value.vorname,
  nachname: customer.value.nachname,
  telefon: customer.value.telefon || null,
  email: customer.value.email || null,
  repair_type: device.value.repair_type?.name || null,
  geraet_art: device.value.geraet_art,
  defekt_besch: device.value.defekt_besch || null,
}))

// Review step: the entered data as the repair will look
const reviewData = computed(() => ({
  ...device.value,
  customer: customer.value,
  status: 'Offen' as const,
}))

// Device photo for the review step; object URL released when it changes
const reviewPhotoUrl = computed(() =>
  devicePhoto.value ? URL.createObjectURL(devicePhoto.value) : null
)
watch(reviewPhotoUrl, (_next, previous) => {
  if (previous) URL.revokeObjectURL(previous)
})
onUnmounted(() => {
  if (reviewPhotoUrl.value) URL.revokeObjectURL(reviewPhotoUrl.value)
})

// ── Navigation ───────────────────────────────────────────────────────────────
async function next() {
  if (step.value === 1 && !(await customerStep.value?.validate())) return
  if (step.value === 2) {
    if (!(await deviceStep.value?.validate())) return
    // The customer signs fresh for this repair
    signature.value = null
  }
  if (step.value === 3 && !disclaimerStep.value?.validate()) return
  step.value++
}

// ── Save (step 4) ────────────────────────────────────────────────────────────
const submitting = shallowRef(false)
const createdRepairId = ref<number | null>(null)
const createdRepairQrToken = ref<string | null>(null)

async function uploadExtras(repairId: number) {
  const problems: string[] = []
  if (disclaimerMode.value === 'upload' && disclaimerPdf.value) {
    try {
      await api.uploadRepairDisclaimer({ id: repairId }, { file: disclaimerPdf.value })
    } catch (err) {
      console.error('Error uploading disclaimer PDF:', err)
      problems.push('der Haftungsausschluss')
    }
  }
  if (devicePhoto.value) {
    try {
      await api.uploadRepairAttachments(
        { repairId },
        asFormData({ files: [devicePhoto.value], attachment_type: 'device_photo' })
      )
    } catch (err) {
      console.error('Error uploading device photo:', err)
      problems.push('das Gerätefoto')
    }
  }
  if (problems.length > 0) {
    // The repair exists; don't report the whole save as failed (risk of duplicates)
    const verb = problems.length === 1 ? 'konnte' : 'konnten'
    toast.warning(
      `Reparatur erstellt, aber ${problems.join(' und ')} ${verb} nicht hochgeladen werden. ` +
        'Bitte in der Reparatur erneut hochladen.',
      8000
    )
  }
}

async function submit() {
  if (!disclaimerStep.value?.validate()) {
    step.value = 3
    return
  }
  const signing = disclaimerMode.value === 'sign'
  submitting.value = true
  try {
    const payload: RepairCreate = {
      datum: device.value.datum,
      vorname: customer.value.vorname,
      nachname: customer.value.nachname,
      telefon: customer.value.telefon || null,
      email: customer.value.email || null,
      repair_type_id: device.value.repair_type_id!,
      geraet_art: device.value.geraet_art,
      defekt_besch: device.value.defekt_besch,
      customer_id: customerId.value,
      unterschrift: signing ? signature.value : null,
      disclaimer_template_version_id: signing ? disclaimerVersionId.value : null,
    }
    const response = await api.createRepair(payload)
    if (response.reply !== 'done' || !response.id) {
      toast.error('Fehler beim Speichern der Reparatur')
      return
    }
    createdRepairId.value = response.id
    createdRepairQrToken.value = response.data?.qr_token ?? null
    signature.value = null
    await uploadExtras(response.id)
    toast.success('Reparatur erstellt')
    step.value = 5
  } catch (err) {
    console.error('Error submitting repair:', err)
    toast.error('Fehler beim Speichern der Reparatur: ' + errorMessage(err, 'Unbekannter Fehler'))
  } finally {
    submitting.value = false
  }
}

// ── Done (step 5) ────────────────────────────────────────────────────────────
function createAnother() {
  customer.value = emptyCustomer()
  customerId.value = null
  device.value = emptyDevice()
  devicePhoto.value = null
  disclaimerMode.value = 'sign'
  signature.value = null
  disclaimerPdf.value = null
  disclaimerVersionId.value = null
  createdRepairId.value = null
  createdRepairQrToken.value = null
  wizardRun.value++
  step.value = 1
}
</script>

<template>
  <v-container fluid class="page-container pb-16">
    <PageHeader title="Neue Reparatur" banner icon="mdi-plus" />

    <!-- The mobile stepper shows numbers only; name the current step -->
    <div v-if="smAndDown" class="text-title-medium mb-2">
      Schritt {{ step }} von {{ STEPS.length }} · {{ STEPS[step - 1]?.title }}
    </div>
    <v-stepper
      :key="wizardRun"
      v-model="step"
      :items="STEPS"
      :mobile="smAndDown"
      hide-actions
      flat
      border
      class="repair-stepper"
    >
      <template #[`item.1`]>
        <CustomerStep ref="customerStep" v-model="customer" v-model:customer-id="customerId" />
      </template>

      <template #[`item.2`]>
        <DeviceStep
          ref="deviceStep"
          v-model="device"
          v-model:photo="devicePhoto"
          :repair-types="configStore.repairTypes"
          :active="step === 2"
        />
      </template>

      <template #[`item.3`]>
        <DisclaimerStep
          ref="disclaimerStep"
          v-model:mode="disclaimerMode"
          v-model:signature="signature"
          v-model:pdf-file="disclaimerPdf"
          v-model:version-id="disclaimerVersionId"
          :context="disclaimerContext"
          :active="step === 3"
        />
      </template>

      <template #[`item.4`]>
        <RepairSummaryCard :repair-data="reviewData" :photo-url="reviewPhotoUrl" />
        <div class="d-flex flex-wrap ga-4 text-body-medium text-medium-emphasis">
          <span>
            <v-icon
              :icon="disclaimerMode === 'sign' ? 'mdi-draw' : 'mdi-file-pdf-box'"
              size="small"
            />
            {{ disclaimerMode === 'sign' ? 'Unterschrieben' : 'Unterschriebene PDF' }}
          </span>
        </div>
      </template>

      <template #[`item.5`]>
        <RepairCreatedStep
          v-if="createdRepairId !== null"
          :repair-id="createdRepairId"
          :qr-token="createdRepairQrToken"
          :label-printer-enabled="configStore.labelPrinterEnabled"
        />
      </template>
    </v-stepper>

    <!-- Actions within thumb reach -->
    <div class="app-action-bar repair-wizard-actions d-flex align-center ga-2">
      <template v-if="step < 5">
        <v-btn variant="text" size="large" @click="router.back()">Abbrechen</v-btn>
        <v-spacer />
        <v-btn v-if="step > 1" variant="tonal" size="large" @click="step--">Zurück</v-btn>
        <v-btn v-if="step < 4" color="primary" variant="flat" size="large" @click="next"
          >Weiter</v-btn
        >
        <v-btn
          v-else
          color="primary"
          variant="flat"
          size="large"
          prepend-icon="mdi-content-save"
          :loading="submitting"
          @click="submit"
        >
          Speichern
        </v-btn>
      </template>
      <template v-else>
        <v-btn variant="text" size="large" to="/">Zur Übersicht</v-btn>
        <v-spacer />
        <v-btn
          color="primary"
          variant="flat"
          size="large"
          prepend-icon="mdi-plus"
          @click="createAnother"
        >
          Weitere Reparatur
        </v-btn>
      </template>
    </div>
  </v-container>
</template>

<style scoped>
.repair-stepper {
  border-radius: 12px;
}

.repair-wizard-actions {
  margin-top: 16px;
  padding: 16px 20px;
  border: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 12px;
  box-shadow:
    rgba(145, 158, 171, 0.12) 0 0 2px,
    rgba(145, 158, 171, 0.08) 0 8px 16px -8px;
}

:deep(.v-stepper-window) {
  padding: 24px;
  margin-inline: 0;
  overflow: visible;
}

@media (max-width: 959px) {
  .repair-wizard-actions {
    margin-inline: -16px;
    border-inline: 0;
    border-radius: 0;
  }

  :deep(.v-stepper-window) {
    padding: 20px 16px;
  }
}
</style>
