<script setup lang="ts">
import { computed, onBeforeUnmount, shallowRef, watch } from 'vue'
import type { RepairListItem } from '@/api/types'
import { api } from '@/api/client'
import RepairCard from '@/components/RepairCard.vue'
import CountBadge from '@/components/ui/CountBadge.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useAuthStore } from '@/stores/authStore'
import { isClosedRepairStatus } from '@/domain/repairStatus'
import { errorMessage } from '@/utils/errors'
import { personName } from '@/utils/person'

const authStore = useAuthStore()
const fullName = computed(() => personName(authStore.currentUser))

type RepairSectionKey = 'in_progress' | 'completed'

const assignedRepairs = shallowRef<RepairListItem[]>([])
const repairsLoading = shallowRef(false)
const repairsError = shallowRef('')
const activeRepairTab = shallowRef<RepairSectionKey>('in_progress')
let active = true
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
      repairsError.value = errorMessage(cause, 'Reparaturen konnten nicht geladen werden.')
    }
  } finally {
    if (active && revision === repairRequestRevision) repairsLoading.value = false
  }
}

watch(
  () => authStore.currentUser?.id,
  () => void loadAssignedRepairs(),
  { immediate: true }
)

onBeforeUnmount(() => {
  active = false
  repairRequestRevision += 1
})
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader
      title="Mein Profil"
      subtitle="Persönliche Daten und zugewiesene Reparaturen"
      banner
      icon="mdi-account"
    >
      <template #actions>
        <v-btn :to="{ name: 'AccountSettings' }" variant="tonal" prepend-icon="mdi-account-cog">
          Kontoeinstellungen
        </v-btn>
      </template>
    </PageHeader>

    <v-card class="profile-summary mb-6">
      <v-card-text class="profile-summary__content">
        <UserAvatar
          :size="96"
          :label="`Avatar von ${fullName}`"
          :src="authStore.currentUser?.avatar_url"
        />
        <div class="profile-summary__identity">
          <h2 class="text-title-large">{{ fullName }}</h2>
          <div class="text-body-medium text-medium-emphasis">
            @{{ authStore.currentUser?.username }}
          </div>
          <a :href="`mailto:${authStore.currentUser?.email}`" class="profile-summary__email">
            <v-icon icon="mdi-email" size="small" />
            {{ authStore.currentUser?.email }}
          </a>
        </div>
        <v-spacer />
        <div class="profile-summary__role">
          <v-icon :icon="authStore.isAdmin ? 'mdi-shield-account' : 'mdi-account-wrench'" />
          <span>{{ authStore.isAdmin ? 'Administrator' : 'Reparateur' }}</span>
        </div>
      </v-card-text>
    </v-card>

    <section aria-labelledby="assigned-repairs-heading" :aria-busy="repairsLoading">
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
  </v-container>
</template>

<style scoped>
.profile-summary__content {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 20px;
  padding: 28px;
}

.profile-summary__identity {
  min-width: 0;
}

.profile-summary__identity h2 {
  margin-bottom: 2px;
}

.profile-summary__email {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
}

.profile-summary__role {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

@media (max-width: 600px) {
  .profile-summary__content {
    padding: 20px;
  }

  .profile-summary__role {
    flex-basis: 100%;
    margin-left: 116px;
  }
}
</style>
