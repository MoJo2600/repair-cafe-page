<script setup lang="ts">
import { api } from '@/api/client'
import { attachmentUrl } from '@/api/documents'
import { onMounted, ref, shallowRef, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import type { PruefgeraetResponse, Repair } from '@/api/types'
import {
  getRepairStatusColor,
  getRepairStatusDetailOptions,
  getRepairStatusIcon,
  isClosedRepairStatus,
  normalizeRepairStatus,
} from '@/domain/repairStatus'
import { useUserStore } from '@/stores/userStore'
import { useConfigStore } from '@/stores/configStore'
import { usePrintLabel } from '@/composables/usePrintLabel'
import { useRepairHandover } from '@/composables/useRepairHandover'
import { toVdeTestCreate } from '@/domain/vdeTest'
import { downloadBlob } from '@/utils/files'
import { useRepairDetail } from '@/composables/useRepairDetail'
import { useRepairStatusTransition } from '@/composables/useRepairStatusTransition'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'
import RepairSummaryCard from '@/components/RepairSummaryCard.vue'
import CountBadge from '@/components/ui/CountBadge.vue'
import RepairActivityTimeline from '@/components/RepairActivityTimeline.vue'
import RepairAttachmentsPanel from '@/components/RepairAttachmentsPanel.vue'
import RepairAssigneeSelect from '@/components/RepairAssigneeSelect.vue'
import LogEntryDialog from '@/components/LogEntryDialog.vue'
import EditLogDialog from '@/components/EditLogDialog.vue'
import ReparateurRequiredDialog from '@/components/ReparateurRequiredDialog.vue'
import RepairCompletionDialog from '@/components/RepairCompletionDialog.vue'
import RepairNotRepairableDialog from '@/components/RepairNotRepairableDialog.vue'
import AbbruchSignatureDialog from '@/components/AbbruchSignatureDialog.vue'
import VdeTestDialog, { type VdeFormData } from '@/components/VdeTestDialog.vue'
import RepairStatusPanel from '@/components/repair-work/RepairStatusPanel.vue'
import RepairMobileActionBar from '@/components/repair-work/RepairMobileActionBar.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import type { QuickAction } from '@/components/repair-work/types'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const toast = useToast()
// Side panel from md up; tabs and a bottom action bar on phones and portrait tablets
const { mdAndUp } = useDisplay()
const contentTab = shallowRef<'activity' | 'attachments'>('activity')

// ── Repair data ───────────────────────────────────────────────────────────────
const selectedRepairStatus = ref('')
const selectedStatusDetail = ref('')
const vdeInitialPruferUserId = ref<number | null>(null)

const {
  loading,
  error,
  repair,
  logs,
  attachments,
  latestVdeTests,
  lastVdeTestPassed,
  threadEntries,
  hasVdeTest,
  loggedDuration,
  logAttachments,
  reloadRepair,
  reloadLogs,
  reloadVdeTests,
  reloadAttachments,
} = useRepairDetail(() => route.params.qrToken as string | undefined, {
  onLoaded(loaded) {
    selectedRepairStatus.value = loaded.status || 'Offen'
    selectedStatusDetail.value = loaded.status_detail || ''
    vdeInitialPruferUserId.value = loaded.user_id ?? null
  },
})

// Newest device photo for the summary
const devicePhotoUrl = computed(() => {
  const newest = attachments.value
    .filter((a) => a.attachment_type === 'device_photo' && a.content_type.startsWith('image/'))
    .reduce<{ id: number } | null>((best, a) => (!best || a.id > best.id ? a : best), null)
  return newest && repair.value ? attachmentUrl(repair.value.id, newest.id) : null
})

const currentRepairStatus = computed(() => normalizeRepairStatus(repair.value?.status))
const attachmentCounts = computed(() =>
  Object.fromEntries(Object.entries(logAttachments.value).map(([id, list]) => [id, list.length]))
)

watch(selectedRepairStatus, (newStatus) => {
  const allowedDetails = getRepairStatusDetailOptions(newStatus)
  if (selectedStatusDetail.value && !allowedDetails.includes(selectedStatusDetail.value)) {
    selectedStatusDetail.value = ''
  }
})

// ── Data that does not depend on the opened repair ────────────────────────────
const pruefgeraete = ref<PruefgeraetResponse[]>([])
const configStore = useConfigStore()
const labelPrinterEnabled = computed(() => configStore.labelPrinterEnabled)
const repairHandoverEnabled = computed(() => configStore.repairHandoverEnabled)

onMounted(() => {
  void Promise.all([
    api
      .getPruefgeraete()
      .then((devices) => {
        pruefgeraete.value = devices
      })
      .catch((err) => toast.error(errorMessage(err, 'Prüfgeräte konnten nicht geladen werden'))),
    userStore.loaded ? Promise.resolve() : userStore.fetchUsers(),
    configStore
      .loadFeatures()
      .catch((err) => toast.error(errorMessage(err, 'Funktionen konnten nicht geladen werden'))),
  ])
})

// ── Dialogs ───────────────────────────────────────────────────────────────────
const logDialog = shallowRef(false)
const editLogDialog = shallowRef(false)
const editingLogId = ref<number | null>(null)
const editingLog = computed(() => logs.value.find((l) => l.id === editingLogId.value) ?? null)
const vdeDialog = shallowRef(false)
const disposalDialog = shallowRef(false)
const vdeDialogMode = ref<'manual' | 'close'>('manual')

// A different repair was opened (e.g. QR scan from this page)
watch(
  () => route.params.qrToken,
  () => {
    logDialog.value = false
    editLogDialog.value = false
    vdeDialog.value = false
    disposalDialog.value = false
  }
)

function openEditLogDialog(logId: number) {
  editingLogId.value = logId
  editLogDialog.value = true
}

function openVdeDialog() {
  vdeDialogMode.value = 'manual'
  vdeInitialPruferUserId.value = repair.value?.user_id ?? null
  vdeDialog.value = true
}

function openVdeDialogForCloseFlow(preFilledPruferUserId?: number | null) {
  vdeDialogMode.value = 'close'
  vdeInitialPruferUserId.value = preFilledPruferUserId ?? repair.value?.user_id ?? null
  vdeDialog.value = true
}

function returnToRepairCompletion() {
  if (vdeDialogMode.value === 'close') {
    completionDialog.value = true
  }
}

// ── Status transitions ────────────────────────────────────────────────────────
const {
  savingStatus,
  transitionDialog,
  transitionUserId,
  completionDialog,
  completionData,
  notRepairableDialog,
  abbruchSignatureDialog,
  bestNextStatus,
  forwardNextStatuses,
  backwardNextStatuses,
  handleCloseRepair,
  closeRepair,
  confirmTransitionWithReparateur,
  confirmRepairCompletion,
  confirmNotRepairable,
  confirmAbbruchSignature,
} = useRepairStatusTransition({
  repairRecord: repair,
  selectedRepairStatus,
  selectedStatusDetail,
  currentRepairStatus,
  hasVdeTest,
  lastVdeTestPassed,
  suggestedRepairDuration: loggedDuration,
  loadRepairLogs: reloadLogs,
  onNeedsVdeTest: openVdeDialogForCloseFlow,
  onCancellationSigned: () => {
    void reloadAttachments()
  },
})

// ── Child component events ────────────────────────────────────────────────────
function onRepairFieldsUpdated(fields: Partial<Repair>) {
  if (repair.value) repair.value = { ...repair.value, ...fields }
  // Reload for derived data the form doesn't have (e.g. the category name)
  void reloadRepair()
}

function onAssigned(userId: number | null) {
  if (!repair.value) return
  repair.value.user_id = userId ?? undefined
  repair.value.user = userId ? userStore.getUserById(userId) : undefined
  void reloadLogs()
}

function onLogsChanged() {
  void Promise.all([reloadRepair(), reloadLogs(), reloadAttachments()])
}

// ── Actions ───────────────────────────────────────────────────────────────────
const { printLabel: printRepairLabel, printing: printingLabel } = usePrintLabel()

function printLabel() {
  if (repair.value) void printRepairLabel(repair.value.id)
}
const savingVde = shallowRef(false)
const { savingHandover, toggleHandover, toggleDisposal } = useRepairHandover(repair, reloadLogs)
async function confirmDisposal() {
  if (await toggleDisposal()) disposalDialog.value = false
}
const visibleThreadEntries = computed(() =>
  repairHandoverEnabled.value
    ? threadEntries.value
    : threadEntries.value.filter((entry) => entry.type !== 'handover_change')
)

const quickActions = computed<QuickAction[]>(() => [
  {
    key: 'log',
    title: 'Neuer Logeintrag',
    icon: 'mdi-note-plus',
    loading: false,
    run: () => {
      logDialog.value = true
    },
  },
  {
    key: 'vde',
    title: 'VDE-Test protokollieren',
    icon: 'mdi-flash',
    loading: false,
    run: openVdeDialog,
  },
  ...((repairHandoverEnabled.value || repair.value?.disposed_at) &&
  isClosedRepairStatus(repair.value?.status)
    ? [
        {
          key: 'handover',
          title: repair.value?.disposed_at
            ? 'Entsorgung zurücksetzen'
            : repair.value?.handed_over_at
              ? 'Zur Abholung zurücksetzen'
              : 'An Kunden ausgehändigt',
          icon: repair.value?.disposed_at
            ? 'mdi-undo'
            : repair.value?.handed_over_at
              ? 'mdi-package-variant-closed-remove'
              : 'mdi-package-check',
          loading: savingHandover.value,
          run: () => void (repair.value?.disposed_at ? toggleDisposal() : toggleHandover()),
          ...(!repair.value?.disposed_at && !repair.value?.handed_over_at
            ? {
                secondaryAction: {
                  key: 'disposal',
                  title: 'Gerät als entsorgt protokollieren',
                  icon: 'mdi-delete',
                  loading: savingHandover.value,
                  run: () => {
                    disposalDialog.value = true
                  },
                },
              }
            : {}),
        },
      ]
    : []),
  ...(labelPrinterEnabled.value
    ? [
        {
          key: 'label',
          title: 'Label drucken',
          icon: 'mdi-printer',
          loading: printingLabel.value,
          run: () => void printLabel(),
        },
      ]
    : []),
])

const attachmentsPanelProps = computed(() => ({
  repairId: repair.value!.id,
  attachments: attachments.value,
}))

async function downloadVdePdf(testId: number) {
  if (!repair.value) return
  const repairId = repair.value.id
  try {
    const pdf = await api.getVdeTestPdf({ repairId, testId }, { format: 'blob' })
    downloadBlob(pdf, `vde_pruefprotokoll_${repairId}_${testId}.pdf`)
  } catch {
    toast.error('Fehler beim Erzeugen des PDF')
  }
}

async function handleVdeSubmit(payload: VdeFormData) {
  if (!repair.value) return
  savingVde.value = true
  try {
    const vdeResponse = await api.createVdeTest(
      { repairId: repair.value.id },
      toVdeTestCreate(repair.value.id, payload)
    )
    if (vdeResponse.reply !== 'done') {
      toast.error('Fehler beim Speichern des VDE Tests')
      return
    }

    await reloadVdeTests()
    vdeDialog.value = false

    if (vdeDialogMode.value === 'manual') {
      toast.success('VDE-Test erfolgreich protokolliert')
      return
    }

    if (!payload.gesamtergebnis) {
      selectedRepairStatus.value = repair.value.status || 'In Bearbeitung'
      toast.warning(
        'VDE-Test nicht bestanden. Die Reparatur kann nicht als repariert abgeschlossen werden. ' +
          'Bitte weiterarbeiten oder den Status auf "Nicht Repariert" setzen.'
      )
      return
    }

    await closeRepair('Repariert')
  } catch (err) {
    console.error('Error saving VDE test:', err)
    toast.error('Fehler beim Speichern: ' + errorMessage(err, 'Unbekannter Fehler'))
  } finally {
    savingVde.value = false
  }
}
</script>

<template>
  <v-container fluid class="page-container pb-16">
    <div v-if="loading" class="d-flex align-center ga-3 pa-4">
      <v-progress-circular indeterminate color="primary"></v-progress-circular>
      <span>Lade Reparaturdaten...</span>
    </div>

    <v-alert v-else-if="error" type="error" class="ma-4">{{ error }}</v-alert>

    <template v-else-if="repair">
      <v-btn variant="text" prepend-icon="mdi-arrow-left" class="mb-2" @click="router.back()">
        Zurück
      </v-btn>

      <v-row class="align-start">
        <!-- Main column: summary, activity, attachments -->
        <v-col cols="12" md="8">
          <RepairSummaryCard
            :repair-data="repair"
            :vde-tests="latestVdeTests"
            :logged-duration="loggedDuration"
            :photo-url="devicePhotoUrl"
            :handover-enabled="repairHandoverEnabled"
            :show-status="false"
            @updated="onRepairFieldsUpdated"
            @photo-changed="reloadAttachments"
          />

          <!-- Small screens: the side panel's assignee moves here -->
          <v-card v-if="!mdAndUp" class="mb-4">
            <v-card-text>
              <div
                class="mobile-current-status mb-4"
                :style="{ color: `rgb(var(--v-theme-${getRepairStatusColor(repair.status)}))` }"
              >
                <div class="text-body-small text-medium-emphasis">Aktueller Status</div>
                <div class="d-flex align-center ga-2 text-title-large font-weight-bold">
                  <v-icon :icon="getRepairStatusIcon(repair.status)" />
                  {{ repair.status }}
                </div>
              </div>
              <RepairAssigneeSelect
                :repair-id="repair.id"
                :assignee-id="repair.user_id ?? null"
                @assigned="onAssigned"
              />
            </v-card-text>
          </v-card>

          <template v-if="mdAndUp">
            <RepairActivityTimeline
              :entries="visibleThreadEntries"
              :attachment-counts="attachmentCounts"
              @edit-log="openEditLogDialog"
              @download-vde="downloadVdePdf"
            />
            <RepairAttachmentsPanel
              v-bind="attachmentsPanelProps"
              class="mt-6"
              @changed="reloadAttachments"
            />
          </template>

          <!-- Small screens: one section at a time -->
          <template v-else>
            <v-tabs v-model="contentTab" grow class="mb-4">
              <v-tab value="activity" prepend-icon="mdi-history">Verlauf</v-tab>
              <v-tab value="attachments" prepend-icon="mdi-paperclip">
                Anhänge
                <CountBadge v-if="attachments.length" :count="attachments.length" />
              </v-tab>
            </v-tabs>
            <RepairActivityTimeline
              v-if="contentTab === 'activity'"
              :show-title="false"
              :entries="visibleThreadEntries"
              :attachment-counts="attachmentCounts"
              @edit-log="openEditLogDialog"
              @download-vde="downloadVdePdf"
            />
            <RepairAttachmentsPanel
              v-else
              v-bind="attachmentsPanelProps"
              :show-title="false"
              @changed="reloadAttachments"
            />
          </template>
        </v-col>

        <!-- Side panel (md+): stays in view while scrolling -->
        <v-col v-if="mdAndUp" cols="12" md="4" class="side-panel">
          <RepairStatusPanel
            :repair-id="repair.id"
            :status="repair.status"
            :assignee-id="repair.user_id ?? null"
            :forward-statuses="forwardNextStatuses"
            :backward-statuses="backwardNextStatuses"
            :best-next-status="bestNextStatus"
            :saving-status="savingStatus"
            :actions="quickActions"
            @transition="handleCloseRepair"
            @assigned="onAssigned"
          />
        </v-col>
      </v-row>

      <!-- Small screens: actions within thumb reach -->
      <RepairMobileActionBar
        v-if="!mdAndUp"
        :forward-statuses="forwardNextStatuses"
        :backward-statuses="backwardNextStatuses"
        :best-next-status="bestNextStatus"
        :saving-status="savingStatus"
        :actions="quickActions"
        @transition="handleCloseRepair"
      />
    </template>

    <template v-if="repair">
      <LogEntryDialog v-model="logDialog" :repair-id="repair.id" @saved="onLogsChanged" />

      <EditLogDialog
        v-model="editLogDialog"
        :repair-id="repair.id"
        :log="editingLog"
        :attachments="editingLogId ? (logAttachments[editingLogId] ?? []) : []"
        @changed="onLogsChanged"
      />
    </template>

    <ReparateurRequiredDialog
      v-model="transitionDialog"
      v-model:user-id="transitionUserId"
      title="Reparatur starten"
      message="Für den Wechsel von 'Offen' zu 'In Bearbeitung' muss ein Reparateur angegeben werden."
      confirm-text="Weiter"
      @confirm="confirmTransitionWithReparateur"
    />

    <ConfirmDialog
      v-model="disposalDialog"
      title="Entsorgung protokollieren?"
      confirm-label="Entsorgung protokollieren"
      icon="mdi-delete"
      :loading="savingHandover"
      @confirm="confirmDisposal"
    >
      Das Gerät wird als entsorgt und nicht mehr als abholbereit markiert. Das Zurücksetzen
      korrigiert nur den Eintrag und macht die Entsorgung nicht rückgängig.
    </ConfirmDialog>

    <RepairCompletionDialog
      v-model="completionDialog"
      v-model:description="completionData.description"
      v-model:duration="completionData.duration"
      v-model:needs-vde-test="completionData.needsVdeTest"
      :suggested-duration="loggedDuration"
      :has-any-vde-test="hasVdeTest"
      :last-vde-test-passed="lastVdeTestPassed"
      :loading="savingStatus"
      @confirm="confirmRepairCompletion"
    />

    <RepairNotRepairableDialog
      v-model="notRepairableDialog"
      :suggested-duration="loggedDuration"
      :loading="savingStatus"
      @confirm="confirmNotRepairable"
    />

    <AbbruchSignatureDialog
      v-model="abbruchSignatureDialog"
      :repair-id="repair?.id"
      :loading="savingStatus"
      @confirm="confirmAbbruchSignature"
    />

    <VdeTestDialog
      v-model="vdeDialog"
      :saving="savingVde"
      :repair-id="repair?.id"
      :selected-repair-status="selectedRepairStatus"
      :required-for-status="vdeDialogMode === 'close'"
      :confirm-text="
        vdeDialogMode === 'close' ? 'VDE speichern & Reparatur abschliessen' : 'VDE speichern'
      "
      :cancel-text="vdeDialogMode === 'close' ? 'Zurück zum Abschluss' : 'Abbrechen'"
      :initial-prufer-user-id="vdeInitialPruferUserId"
      :users="userStore.users"
      :pruefgeraete="pruefgeraete"
      @cancel="returnToRepairCompletion"
      @submit="handleVdeSubmit"
    />
  </v-container>
</template>

<style scoped>
.side-panel {
  position: sticky;
  top: calc(var(--v-layout-top, 0px) + 16px);
}

.mobile-current-status {
  padding-left: 12px;
  border-left: 4px solid currentColor;
}
</style>
