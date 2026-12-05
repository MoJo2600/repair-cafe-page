<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { useToast } from '@/composables/useToast'
import { useRepairStore } from '@/stores/repairStore'
import { useConfigStore } from '@/stores/configStore'
import { isRepairReadyForPickup, normalizeRepairStatus } from '@/domain/repairStatus'
import { errorMessage } from '@/utils/errors'
import type { RepairListItem } from '@/api/types'
import RepairCard from '@/components/RepairCard.vue'
import { useQrScanner } from '@/composables/useQrScanner'
import CountBadge from '@/components/ui/CountBadge.vue'
import PersonLabel from '@/components/ui/PersonLabel.vue'
import RepairNumber from '@/components/ui/RepairNumber.vue'
import RepairMeta from '@/components/ui/RepairMeta.vue'
import ReparateurRequiredDialog from '@/components/ReparateurRequiredDialog.vue'

const router = useRouter()
const repairStore = useRepairStore()
const toast = useToast()
const { mdAndUp } = useDisplay()

type SectionKey = 'open' | 'in_progress' | 'pickup'
const configStore = useConfigStore()
const repairHandoverEnabled = computed(() => configStore.repairHandoverEnabled)
const readyForPickupRepairs = computed(() =>
  repairHandoverEnabled.value
    ? repairStore.repairs
      .filter(isRepairReadyForPickup)
      .sort((a, b) => (a.closed_at ?? '').localeCompare(b.closed_at ?? ''))
    : []
)

const sections = computed(() => [
  {
    key: 'open' as SectionKey,
    title: 'Offen',
    icon: 'mdi-clipboard-text-clock',
    emptyText: 'Keine offenen Reparaturen',
    repairs: repairStore.openRepairs,
  },
  {
    key: 'in_progress' as SectionKey,
    title: 'In Bearbeitung',
    icon: 'mdi-wrench-clock',
    emptyText: 'Keine Reparaturen in Bearbeitung',
    repairs: repairStore.inProgressRepairs,
  },
  ...(repairHandoverEnabled.value
    ? [
      {
        key: 'pickup' as SectionKey,
        title: 'Zur Abholung bereit',
        icon: 'mdi-package-variant',
        emptyText: 'Keine Geräte warten auf Abholung',
        repairs: readyForPickupRepairs.value,
      },
    ]
    : []),
])
const activeTab = shallowRef<SectionKey>('open')
const visibleSections = computed(() => sections.value.filter((s) => s.key === activeTab.value))
// Skeletons only on the first load; background refreshes keep the cards
const initialLoading = computed(() => repairStore.loading && repairStore.repairs.length === 0)

const nextRepair = computed(() => repairStore.nextRepair)
onMounted(async () => {
  await Promise.all([
    repairStore.fetchRepairs(),
    configStore.loadFeatures().catch((err) => {
      toast.error(errorMessage(err, 'Funktionen konnten nicht geladen werden'))
    }),
  ])
  repairStore.startAutoRefresh()
})

onUnmounted(() => {
  repairStore.stopAutoRefresh()
})

// ── Start repair (assign repairer, Offen -> In Bearbeitung) ──────────────────
const startRepairDialog = shallowRef(false)
const { openScanner } = useQrScanner()
const selectedRepair = ref<RepairListItem | null>(null)
const startingRepair = shallowRef(false)
const startRepairUserId = ref<number | null>(null)

function openStartRepairDialog(repair: RepairListItem) {
  selectedRepair.value = repair
  startRepairUserId.value = null
  startRepairDialog.value = true
}

async function confirmStartRepair(userId: number) {
  const repair = selectedRepair.value
  if (!repair) return

  startingRepair.value = true
  try {
    await repairStore.transitionRepairStatus({
      repairId: repair.id,
      fromStatus: normalizeRepairStatus(repair.status),
      toStatus: 'In Bearbeitung',
      user_id: userId,
    })
    toast.success('Reparatur wurde gestartet')
    startRepairDialog.value = false
    void router.push(`/edit/${repair.qr_token}`)
  } catch (error) {
    console.error('Error starting repair:', error)
    toast.error('Fehler beim Starten der Reparatur')
  } finally {
    startingRepair.value = false
  }
}
</script>

<template>
  <v-container fluid class="page-container pb-16">
    <!-- Next repair to start -->
    <v-card color="primary" class="next-repair-card mb-6">
      <v-card-item prepend-icon="mdi-tools" title="Nächste Reparatur" />
      <v-card-text>
        <v-skeleton-loader v-if="initialLoading" type="list-item-avatar-two-line" color="transparent" />
        <v-list-item v-else-if="nextRepair" class="px-0" :title="nextRepair.geraet_art">
          <template #prepend>
            <RepairNumber :id="nextRepair.id" :status="nextRepair.status" class="mr-4" />
          </template>

          <div class="d-flex flex-column ga-2 mt-2">
            <RepairMeta :category="nextRepair.repair_type?.name" />
            <PersonLabel :person="nextRepair.customer" role="customer" />
          </div>
        </v-list-item>
        <div v-else class="text-title-medium">Keine offenen Reparaturen vorhanden</div>
      </v-card-text>
      <v-card-actions v-if="nextRepair" class="pa-4 pt-0">
        <v-btn color="surface" variant="flat" size="large" prepend-icon="mdi-play-circle" :block="!mdAndUp"
          @click="openStartRepairDialog(nextRepair)">
          Zuweisen und starten
        </v-btn>
      </v-card-actions>
    </v-card>

    <v-tabs v-model="activeTab" class="mb-4" color="primary" grow show-arrows>
      <v-tab v-for="section in sections" :key="section.key" :value="section.key" :prepend-icon="section.icon">
        {{ section.title }}
        <CountBadge :count="section.repairs.length" />
      </v-tab>
    </v-tabs>

    <v-row>
      <v-col v-for="section in visibleSections" :key="section.key" cols="12">
        <v-row v-if="initialLoading" density="compact">
          <v-col v-for="n in 2" :key="n" cols="12">
            <v-skeleton-loader type="list-item-avatar-two-line, actions" />
          </v-col>
        </v-row>

        <v-empty-state v-else-if="section.repairs.length === 0" :icon="section.icon" :title="section.emptyText"
          size="64" />

        <v-row v-else>
          <v-col v-for="repair in section.repairs" :key="repair.id" cols="12" sm="6" xl="3">
            <RepairCard :repair="repair" @start="openStartRepairDialog" />
          </v-col>
        </v-row>
      </v-col>
    </v-row>

    <!-- On large screens the app bar's "+" is enough -->
    <v-fab v-if="!mdAndUp" icon="mdi-plus" color="success" size="large" location="bottom end" app
      aria-label="Neue Reparatur" @click="router.push('/create-repair')" />
    <v-fab v-if="!mdAndUp" class="scanner-fab" icon="mdi-qrcode-scan" color="primary" size="large" location="bottom end"
      app aria-label="QR-Code scannen" @click="openScanner" />

    <ReparateurRequiredDialog v-model="startRepairDialog" v-model:user-id="startRepairUserId" title="Reparatur starten"
      message="Für den Wechsel von 'Offen' zu 'In Bearbeitung' muss ein Reparateur angegeben werden."
      confirm-text="Reparatur starten" :loading="startingRepair" @confirm="confirmStartRepair">
      <template #context>
        <v-alert v-if="selectedRepair" type="info" variant="tonal" class="mb-4">
          <div><strong>Reparatur ID:</strong> {{ selectedRepair.id }}</div>
          <div><strong>Gerät:</strong> {{ selectedRepair.geraet_art }}</div>
          <div>
            <strong>Kunde:</strong> {{ selectedRepair.customer?.vorname }}
            {{ selectedRepair.customer?.nachname }}
          </div>
        </v-alert>
      </template>
    </ReparateurRequiredDialog>
  </v-container>
</template>

<style scoped>
.next-repair-card {
  background: linear-gradient(135deg, rgb(var(--v-theme-primary)), #315fd4);
  border: 0;
  box-shadow: 0 16px 32px -20px rgba(63, 111, 232, 0.9);
}

.scanner-fab :deep(.v-fab__container) {
  margin-inline-end: 84px;
}
</style>
