<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import type { RepairListItem } from '@/api/types'
import { formatDateTime } from '@/utils/date'
import {
  getRepairStatusColor,
  getRepairStatusIcon,
  isClosedRepairStatus,
} from '@/domain/repairStatus'
import PersonLabel from '@/components/ui/PersonLabel.vue'
import RepairNumber from '@/components/ui/RepairNumber.vue'
import DevicePhoto from '@/components/ui/DevicePhoto.vue'
import RepairMeta from '@/components/ui/RepairMeta.vue'
import { attachmentUrl } from '@/api/documents'

/** A repair in the overview: tap the card to open it; the button runs its next step. */
const { repair, highlighted = false } = defineProps<{
  repair: RepairListItem
  highlighted?: boolean
}>()

const emit = defineEmits<{
  /** Open repair: assign a repairer and start it. */
  start: [repair: RepairListItem]
}>()

const router = useRouter()

function openRepair() {
  void router.push(`/edit/${repair.qr_token}`)
}

const isOpen = computed(() => repair.status === 'Offen')
const isClosed = computed(() => isClosedRepairStatus(repair.status))
const photoUrl = computed(() =>
  repair.device_photo_id ? attachmentUrl(repair.id, repair.device_photo_id) : null
)
</script>

<template>
  <v-card
    class="repair-card d-flex flex-column h-100"
    :class="{ 'repair-card--highlighted': highlighted }"
    border
    @click="openRepair"
  >
    <div class="repair-card-layout">
      <div class="repair-card-photo">
        <DevicePhoto :src="photoUrl" :category="repair.repair_type?.name" height="100%" />
      </div>

      <div class="repair-card-body d-flex flex-column">
        <v-card-item>
          <template #prepend>
            <RepairNumber :id="repair.id" :status="repair.status" />
          </template>
          <v-card-title class="text-title-large">{{ repair.geraet_art }}</v-card-title>
        </v-card-item>

        <v-card-text class="flex-grow-1 pt-0 d-flex flex-column ga-2">
          <!-- The section already says the status -->
          <RepairMeta :category="repair.repair_type?.name" />
          <div class="d-flex flex-column ga-1 text-body-medium">
            <PersonLabel :person="repair.customer" role="customer" />
            <PersonLabel v-if="repair.user" :person="repair.user" role="repairer" />
          </div>

          <p v-if="isOpen && repair.defekt_besch" class="line-clamp-2 text-body-medium">
            {{ repair.defekt_besch }}
          </p>

          <div v-if="!isOpen && repair.latest_log" class="text-body-medium">
            <p v-if="repair.latest_log.reparatur_besch" class="line-clamp-2">
              {{ repair.latest_log.reparatur_besch }}
            </p>
            <div class="text-body-small text-medium-emphasis">
              {{ formatDateTime(repair.latest_log.created_at) }}
              <template v-if="repair.latest_log.user">
                ·
                <PersonLabel :person="repair.latest_log.user" role="author" />
              </template>
            </div>
          </div>
        </v-card-text>

        <v-card-actions class="pa-4 pt-0">
          <v-btn
            v-if="isOpen"
            :color="getRepairStatusColor('In Bearbeitung')"
            variant="flat"
            size="large"
            :prepend-icon="getRepairStatusIcon('In Bearbeitung')"
            block
            @click.stop="emit('start', repair)"
          >
            Reparatur starten
          </v-btn>
          <v-btn
            v-else
            color="primary"
            variant="tonal"
            size="large"
            prepend-icon="mdi-clipboard-edit"
            block
            @click.stop="openRepair"
          >
            {{ isClosed ? 'Reparatur ansehen' : 'Weiter bearbeiten' }}
          </v-btn>
        </v-card-actions>
      </div>
    </div>
  </v-card>
</template>

<style scoped>
.repair-card {
  cursor: pointer;
  overflow: hidden;
  transition:
    transform 160ms ease,
    box-shadow 160ms ease,
    border-color 160ms ease;
}

.repair-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.5);
  box-shadow:
    rgba(var(--v-theme-primary), 0.12) 0 0 2px,
    rgba(var(--v-theme-primary), 0.14) 0 14px 28px -10px;
  transform: translateY(-2px);
}

.repair-card--highlighted {
  border: 2px solid rgb(var(--v-theme-primary));
  box-shadow:
    rgba(var(--v-theme-primary), 0.14) 0 0 0 1px,
    rgba(var(--v-theme-primary), 0.18) 0 12px 28px -12px;
}

.repair-card-layout {
  display: grid;
  grid-template-columns: minmax(120px, 34%) minmax(0, 1fr);
  min-height: 280px;
  height: 100%;
}

.repair-card-photo {
  min-height: 280px;
  padding: 8px 0 8px 8px;
}

.repair-card-body {
  min-width: 0;
}

.repair-card-body :deep(.v-card-title) {
  white-space: normal;
}

@media (prefers-reduced-motion: reduce) {
  .repair-card {
    transition: none;
  }

  .repair-card:hover {
    transform: none;
  }
}

.line-clamp-2 {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
