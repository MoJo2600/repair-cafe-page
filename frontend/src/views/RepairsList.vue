<template>
  <v-container fluid class="page-container">
    <PageHeader title="Reparaturliste">
      <template #actions>
        <v-btn variant="tonal" prepend-icon="mdi-refresh" :loading="loading" @click="loadRepairs()">
          Aktualisieren
        </v-btn>
        <v-btn color="primary" variant="flat" prepend-icon="mdi-plus" @click="createNewRepair">
          Neue Reparatur
        </v-btn>
      </template>
    </PageHeader>

    <!-- Filter row -->
    <v-row class="mb-2">
      <v-col cols="12" md="3">
        <v-text-field
          v-model="search"
          prepend-inner-icon="mdi-magnify"
          label="Suchen…"
          density="compact"
          clearable
          hide-details
        />
      </v-col>
      <v-col cols="12" md="3">
        <v-select
          v-model="filterStatus"
          :items="statusFilterOptions"
          label="Status"
          density="compact"
          hide-details
        />
      </v-col>
      <v-col cols="12" md="3">
        <v-autocomplete
          v-model="assigneeFilterId"
          :items="userStore.userOptions"
          :loading="userStore.loading"
          item-title="title"
          item-value="value"
          label="Reparateur"
          prepend-inner-icon="mdi-account-wrench"
          density="compact"
          clearable
          hide-details
          @update:model-value="loadRepairs"
        />
      </v-col>
      <v-spacer />
      <v-col cols="auto" class="text-body-medium text-medium-emphasis align-self-center">
        {{ filteredRepairs.length }} von {{ totalCount }}
      </v-col>
    </v-row>

    <!-- Customer filter indicator -->
    <v-row v-if="customerFilter" class="mb-2">
      <v-col cols="auto">
        <v-chip
          closable
          color="primary"
          prepend-icon="mdi-account"
          @click:close="clearCustomerFilter"
        >
          {{ customerFilter.name }}
        </v-chip>
      </v-col>
    </v-row>

    <!-- Repairs table -->
    <v-card>
      <v-data-table
        :headers="headers"
        :items="filteredRepairs"
        :search="search"
        :custom-filter="customerNameFilter"
        :loading="loading"
        :items-per-page="10"
        :mobile="false"
        :hide-default-header="smAndDown"
        hover
        @click:row="(_e: MouseEvent, { item }: { item: Repair }) => editRepair(item)"
      >
        <!-- Small screens: one compact entry per repair instead of 12 columns -->
        <template v-if="smAndDown" #item="{ item }">
          <tr class="app-mobile-row" @click="editRepair(item)">
            <td :colspan="headers.length" class="py-3">
              <div class="d-flex align-start ga-3">
                <RepairNumber :id="item.id" :status="item.status" :size="40" />
                <div class="flex-grow-1 app-mobile-row__body">
                  <div class="text-title-medium">{{ item.geraet_art }}</div>
                  <RepairMeta
                    :status="item.status"
                    :category="item.repair_type?.name"
                    class="my-1"
                  />
                  <div
                    v-if="repairHandoverEnabled && isClosedRepairStatus(item.status)"
                    class="text-body-small mt-1"
                  >
                    {{
                      item.disposed_at
                        ? `Entsorgt am ${formatDate(item.disposed_at)}`
                        : item.handed_over_at
                          ? `Ausgehändigt am ${formatDate(item.handed_over_at)}`
                          : 'Zur Abholung bereit'
                    }}
                  </div>
                  <div class="d-flex flex-column ga-1 text-body-medium">
                    <PersonLabel :person="item.customer" role="customer" />
                    <PersonLabel v-if="item.user" :person="item.user" role="repairer" />
                  </div>
                  <div class="text-body-small text-medium-emphasis mt-1">
                    Angenommen am {{ formatDate(item.datum) }}
                    <template v-if="item.closed_at">
                      · abgeschlossen {{ formatDate(item.closed_at) }}</template
                    >
                  </div>
                </div>
                <v-menu v-if="labelPrinterEnabled || authStore.isAdmin" location="bottom end">
                  <template #activator="{ props: menuProps }">
                    <v-btn
                      v-bind="menuProps"
                      icon="mdi-dots-vertical"
                      variant="text"
                      aria-label="Weitere Aktionen"
                      @click.stop
                    />
                  </template>
                  <v-list>
                    <v-list-item
                      v-if="labelPrinterEnabled"
                      prepend-icon="mdi-printer"
                      title="Etikett drucken"
                      @click="printLabel(item.id)"
                    />
                    <v-list-item
                      v-if="authStore.isAdmin"
                      prepend-icon="mdi-delete"
                      title="Löschen"
                      base-color="error"
                      @click="deleteRepair(item.id)"
                    />
                  </v-list>
                </v-menu>
              </div>
            </td>
          </tr>
        </template>
        <template #item.status="{ item }">
          <StatusChip :status="item.status" />
        </template>

        <template #item.customer="{ item }">
          <PersonLabel :person="item.customer" role="customer" />
        </template>

        <template #item.user="{ item }">
          <PersonLabel v-if="item.user" :person="item.user" role="repairer" />
        </template>

        <template #item.repair_type="{ item }">
          <TagChip v-if="item.repair_type" :label="item.repair_type.name" />
        </template>

        <template #item.geraet_art="{ item }">
          {{ item.geraet_art }}
        </template>

        <template #item.status_detail="{ item }">
          {{ item.status_detail || '–' }}
        </template>

        <template v-if="repairHandoverEnabled" #item.handover="{ item }">
          <template v-if="isRepairDisposed(item)">
            <StatusChip label="Entsorgt" color="error" icon="mdi-delete" />
          </template>
          <template v-else-if="isRepairReadyForPickup(item)">
            <StatusChip label="Abholbereit" color="warning" icon="mdi-package-variant" />
          </template>
          <template v-else-if="isRepairHandedOver(item)">
            <StatusChip
              :label="formatDate(item.handed_over_at)"
              color="success"
              icon="mdi-package-check"
            />
          </template>
          <span v-else class="text-medium-emphasis">—</span>
        </template>

        <template #item.reparatur_dauer="{ item }">
          {{ item.reparatur_dauer ? `${item.reparatur_dauer} Min.` : '–' }}
        </template>

        <template #item.datum="{ item }">
          {{ formatDate(item.datum) }}
        </template>

        <template #item.closed_at="{ item }">
          {{ item.closed_at ? formatDateTime(item.closed_at) : '–' }}
        </template>

        <template #item.din_pruef="{ item }">
          <v-icon v-if="item.din_pruef" color="primary" size="small">mdi-check-circle</v-icon>
          <span v-else class="text-medium-emphasis">—</span>
        </template>

        <template #item.actions="{ item }">
          <TableRowActions
            primary-label="Öffnen"
            primary-icon="mdi-open-in-new"
            :has-secondary="labelPrinterEnabled || authStore.isAdmin"
            @primary="editRepair(item)"
          >
            <template v-if="labelPrinterEnabled || authStore.isAdmin" #secondary>
              <v-list-item
                v-if="labelPrinterEnabled"
                prepend-icon="mdi-printer"
                title="Etikett drucken"
                @click="printLabel(item.id)"
              />
              <v-list-item
                v-if="authStore.isAdmin"
                prepend-icon="mdi-delete"
                title="Löschen"
                base-color="error"
                @click="deleteRepair(item.id)"
              />
            </template>
          </TableRowActions>
        </template>

        <template #loading>
          <v-skeleton-loader type="table-row@10" />
        </template>

        <template #no-data>
          <v-empty-state
            icon="mdi-clipboard-search-outline"
            title="Keine Reparaturen gefunden"
            size="56"
          />
        </template>
      </v-data-table>
    </v-card>

    <!-- Delete Confirmation Dialog -->
    <ConfirmDialog
      v-model="deleteDialog"
      title="Reparatur löschen?"
      icon="mdi-delete-alert"
      :loading="deleting"
      @confirm="confirmDelete"
    >
      Möchten Sie die Reparatur <strong>#{{ deleteTargetId }}</strong> wirklich löschen? Diese
      Aktion kann nicht rückgängig gemacht werden.
    </ConfirmDialog>
  </v-container>
</template>

<script setup lang="ts">
import RepairNumber from '@/components/ui/RepairNumber.vue'
import RepairMeta from '@/components/ui/RepairMeta.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { useDisplay } from 'vuetify'
import { personName } from '@/utils/person'
import PageHeader from '@/components/ui/PageHeader.vue'
import PersonLabel from '@/components/ui/PersonLabel.vue'
import StatusChip from '@/components/ui/StatusChip.vue'
import TableRowActions from '@/components/ui/TableRowActions.vue'
import TagChip from '@/components/ui/TagChip.vue'
import { api } from '@/api/client'
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import { useConfigStore } from '@/stores/configStore'
import { useUserStore } from '@/stores/userStore'
import { usePrintLabel } from '@/composables/usePrintLabel'
import type { Repair } from '@/api/types'
import { formatDate, formatDateTime } from '@/utils/date'
import {
  isOpenRepairStatus,
  isClosedRepairStatus,
  isRepairReadyForPickup,
  isRepairHandedOver,
  isRepairDisposed,
} from '@/domain/repairStatus'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

const toast = useToast()

const router = useRouter()
const { smAndDown } = useDisplay()
const route = useRoute()
const authStore = useAuthStore()
const userStore = useUserStore()

const repairs = ref<Repair[]>([])
const loading = ref(false)
const totalCount = ref(0)
let loadRevision = 0

const configStore = useConfigStore()
const labelPrinterEnabled = computed(() => configStore.labelPrinterEnabled)
const repairHandoverEnabled = computed(() => configStore.repairHandoverEnabled)
const { printLabel } = usePrintLabel()

const filterStatus = ref<'open' | 'pickup' | 'handed_over' | 'disposed' | 'closed' | 'all'>('open')
const search = ref('')
const customerFilter = ref<{ id: number; name: string } | null>(null)
const assigneeFilterId = ref<number | null>(null)

const statusFilterOptions = computed(() => [
  { title: 'Offen', value: 'open' },
  ...(repairHandoverEnabled.value
    ? [
        { title: 'Zur Abholung bereit', value: 'pickup' },
        { title: 'Ausgehändigt', value: 'handed_over' },
        { title: 'Entsorgt', value: 'disposed' },
      ]
    : []),
  { title: 'Geschlossen', value: 'closed' },
  { title: 'Alle', value: 'all' },
])

// Computed property to filter repairs based on status
const filteredRepairs = computed(() => {
  if (filterStatus.value === 'all') return repairs.value
  if (filterStatus.value === 'open') {
    return repairs.value.filter((repair) => isOpenRepairStatus(repair.status))
  }
  if (filterStatus.value === 'pickup') {
    return repairHandoverEnabled.value ? repairs.value.filter(isRepairReadyForPickup) : []
  }
  if (filterStatus.value === 'handed_over') {
    return repairHandoverEnabled.value ? repairs.value.filter(isRepairHandedOver) : []
  }
  if (filterStatus.value === 'disposed') {
    return repairHandoverEnabled.value ? repairs.value.filter(isRepairDisposed) : []
  }
  return repairs.value.filter((repair) => isClosedRepairStatus(repair.status))
})

function customerNameFilter(value: unknown, query: string, item?: { raw: Repair }): boolean {
  if (!query) return true
  const q = query.toLowerCase()
  if (item?.raw?.customer) {
    const fullName = personName(item.raw.customer).toLowerCase()
    if (fullName.includes(q)) return true
  }
  if (value == null) return false
  return String(value).toLowerCase().includes(q)
}

const headers = computed(() => [
  { title: 'Nr.', key: 'id', sortable: true },
  { title: 'Status', key: 'status', sortable: true },
  { title: 'Gerät', key: 'geraet_art', sortable: true },
  { title: 'Kunde', key: 'customer', sortable: false },
  { title: 'Reparateur', key: 'user', sortable: false },
  { title: 'Kategorie', key: 'repair_type', sortable: false },
  { title: 'Abschlussgrund', key: 'status_detail', sortable: true },
  ...(repairHandoverEnabled.value ? [{ title: 'Übergabe', key: 'handover', sortable: false }] : []),
  { title: 'Dauer', key: 'reparatur_dauer', sortable: true },
  { title: 'Angenommen', key: 'datum', sortable: true },
  { title: 'Abgeschlossen', key: 'closed_at', sortable: true },
  { title: 'DIN', key: 'din_pruef', sortable: true },
  { title: '', key: 'actions', sortable: false },
])

const loadRepairs = async () => {
  const revision = ++loadRevision
  loading.value = true

  try {
    const response = await api.listRepairs({
      customer_id: customerFilter.value?.id,
      user_id: assigneeFilterId.value ?? undefined,
    })
    if (revision === loadRevision) {
      repairs.value = response.data || []
      totalCount.value = response.count || 0
    }
  } catch (err) {
    if (revision === loadRevision) {
      console.error('Error loading repairs:', err)
      toast.error(errorMessage(err, 'Fehler beim Laden der Reparaturen'))
    }
  } finally {
    if (revision === loadRevision) loading.value = false
  }
}

const editRepair = (item: Repair) => {
  if (item.qr_token) {
    router.push(`/edit/${item.qr_token}`)
  }
}

const createNewRepair = () => {
  router.push('/create-repair')
}

const deleteDialog = ref(false)
const deleteTargetId = ref<number | null>(null)
const deleting = ref(false)

const deleteRepair = (id?: number) => {
  if (!id) return
  deleteTargetId.value = id
  deleteDialog.value = true
}

const confirmDelete = async () => {
  if (!deleteTargetId.value) return
  deleting.value = true
  try {
    await api.deleteRepair({ id: deleteTargetId.value })
    deleteDialog.value = false
    toast.success('Reparatur gelöscht')
    await loadRepairs()
  } catch (err) {
    toast.error('Fehler beim Löschen: ' + (err as Error).message)
  } finally {
    deleting.value = false
    deleteTargetId.value = null
  }
}

function clearCustomerFilter() {
  customerFilter.value = null
  void loadRepairs()
}

onMounted(() => {
  const customerId = route.query.customer_id ? Number(route.query.customer_id) : undefined
  const customerName = route.query.customer_name as string | undefined
  if (customerId && customerName) {
    customerFilter.value = { id: customerId, name: customerName }
    filterStatus.value = 'all'
  } else if (route.query.customer) {
    search.value = route.query.customer as string
  }
  const assigneeId = Number(route.query.user_id)
  if (Number.isInteger(assigneeId) && assigneeId > 0) assigneeFilterId.value = assigneeId
  if (
    route.query.status === 'all' ||
    route.query.status === 'open' ||
    route.query.status === 'pickup' ||
    route.query.status === 'handed_over' ||
    route.query.status === 'disposed' ||
    route.query.status === 'closed'
  ) {
    filterStatus.value = route.query.status
  }
  void loadRepairs()
  if (!userStore.loaded) void userStore.fetchUsers()
  configStore
    .loadFeatures()
    .then(() => {
      if (
        !repairHandoverEnabled.value &&
        (filterStatus.value === 'pickup' ||
          filterStatus.value === 'handed_over' ||
          filterStatus.value === 'disposed')
      ) {
        filterStatus.value = 'closed'
      }
    })
    .catch((err) => {
      toast.error(errorMessage(err, 'Funktionen konnten nicht geladen werden'))
    })
})
</script>
