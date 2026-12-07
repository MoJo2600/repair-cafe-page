<script setup lang="ts">
import { personName } from '@/utils/person'
import { computed, shallowRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { useAuthStore } from '@/stores/authStore'
import { useToast } from '@/composables/useToast'
import UserAvatar from '@/components/ui/UserAvatar.vue'

/**
 * Main navigation, by screen size:
 * - lg and up: side menu with labels
 * - md (e.g. tablet landscape): narrow rail, icon above label
 * - smaller: bottom navigation on the main pages; the full menu (admin pages,
 *   profile, logout) opens as an overlay via `open` (app bar menu button)
 */
const open = defineModel<boolean>('open', { default: false })

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const toast = useToast()
const { smAndDown, md } = useDisplay()

interface NavItem {
  title: string
  icon: string
  to: string
}

const mainItems: NavItem[] = [
  { title: 'Übersicht', icon: 'mdi-home', to: '/' },
  { title: 'Dashboard', icon: 'mdi-view-dashboard', to: '/dashboard' },
  { title: 'Reparaturen', icon: 'mdi-format-list-bulleted', to: '/repairs' },
  { title: 'Kunden', icon: 'mdi-account-group', to: '/customers' },
]
const adminItems: NavItem[] = [
  { title: 'Benutzer', icon: 'mdi-account-cog', to: '/users' },
  { title: 'Einstellungen', icon: 'mdi-cog', to: '/settings' },
]
// Detail pages (e.g. a repair) have their own back button and bottom action bar;
// the bottom navigation would only take their space
const showBottomNav = computed(
  () => smAndDown.value && mainItems.some((item) => item.to === route.path)
)

const items = computed(() => (authStore.isAdmin ? [...mainItems, ...adminItems] : mainItems))

const currentUserName = computed(() => personName(authStore.currentUser))

// The overlay drawer is only used on small screens; larger ones show a permanent one
const drawerOpen = computed({
  get: () => !smAndDown.value || open.value,
  set: (value: boolean) => {
    open.value = value
  },
})

const loggingOut = shallowRef(false)

function closeNavigation() {
  open.value = false
}

async function logout() {
  if (loggingOut.value) return
  loggingOut.value = true
  try {
    await authStore.logout()
    await router.replace({ name: 'Login' })
  } catch {
    toast.error('Abmelden fehlgeschlagen. Bitte erneut versuchen.')
  } finally {
    loggingOut.value = false
  }
}
</script>

<template>
  <v-navigation-drawer
    v-model="drawerOpen"
    class="app-navigation"
    :permanent="!smAndDown"
    :temporary="smAndDown"
    :width="md ? 112 : 240"
  >
    <v-list nav>
      <template v-for="item in items" :key="item.to">
        <!-- Rail: icon above label, large touch target -->
        <v-list-item v-if="md" :to="item.to" class="rail-item" min-height="64">
          <div class="d-flex flex-column align-center ga-1 py-1">
            <v-icon :icon="item.icon" />
            <span class="text-body-small text-center">{{ item.title }}</span>
          </div>
        </v-list-item>
        <v-list-item
          v-else
          :to="item.to"
          :prepend-icon="item.icon"
          :title="item.title"
          min-height="48"
          @click="open = false"
        />
      </template>
    </v-list>

    <template #append>
      <v-divider />
      <v-list v-if="authStore.currentUser" nav aria-label="Benutzerkonto">
        <v-menu location="right" offset="8">
          <template #activator="{ props: menuProps }">
            <v-list-item
              v-if="md"
              v-bind="menuProps"
              class="rail-item"
              min-height="64"
              :aria-label="`Kontomenü für ${currentUserName}`"
            >
              <div class="d-flex flex-column align-center ga-1 py-1">
                <UserAvatar
                  :size="36"
                  :label="currentUserName"
                  :src="authStore.currentUser.avatar_url"
                />
                <span class="text-body-small text-center">Profil</span>
              </div>
            </v-list-item>
            <v-list-item
              v-else
              v-bind="menuProps"
              min-height="64"
              :aria-label="`Kontomenü für ${currentUserName}`"
            >
              <template #prepend>
                <UserAvatar
                  :size="40"
                  :label="currentUserName"
                  :src="authStore.currentUser.avatar_url"
                />
              </template>
              <v-list-item-title>{{ currentUserName }}</v-list-item-title>
              <v-list-item-subtitle>{{ authStore.currentUser.username }}</v-list-item-subtitle>
              <template #append>
                <v-icon icon="mdi-menu-down" size="small" />
              </template>
            </v-list-item>
          </template>
          <v-card min-width="260" elevation="8">
            <v-card-text class="account-menu__identity">
              <UserAvatar
                :size="48"
                :label="currentUserName"
                :src="authStore.currentUser.avatar_url"
              />
              <div>
                <div class="text-title-small">{{ currentUserName }}</div>
                <div class="text-body-small text-medium-emphasis">
                  {{ authStore.currentUser.username }}
                </div>
              </div>
            </v-card-text>
            <v-divider />
            <v-list density="compact">
              <v-list-item
                :to="{ name: 'Profile' }"
                prepend-icon="mdi-account"
                title="Mein Profil"
                @click="closeNavigation"
              />
              <v-list-item
                :to="{ name: 'AccountSettings' }"
                prepend-icon="mdi-account-cog"
                title="Kontoeinstellungen"
                @click="closeNavigation"
              />
              <v-divider class="my-1" />
              <v-list-item
                prepend-icon="mdi-logout"
                title="Abmelden"
                :disabled="loggingOut"
                @click="logout"
              />
            </v-list>
          </v-card>
        </v-menu>
      </v-list>
    </template>
  </v-navigation-drawer>

  <v-bottom-navigation v-if="showBottomNav" grow>
    <v-btn v-for="item in mainItems" :key="item.to" :to="item.to" :value="item.to">
      <v-icon :icon="item.icon" />
      <span>{{ item.title }}</span>
    </v-btn>
  </v-bottom-navigation>
</template>

<style scoped>
.app-navigation {
  border-inline-end: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.app-navigation :deep(.v-list) {
  padding: 12px;
}

.navigation-brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 20px 12px 12px;
  text-align: center;
  font-weight: 650;
  overflow-wrap: anywhere;
}

.app-navigation :deep(.v-list-item) {
  border-radius: 10px;
  margin-block-end: 4px;
}

.app-navigation :deep(.v-list-item--active) {
  color: rgb(var(--v-theme-on-primary));
  background: rgb(var(--v-theme-primary));
}

.rail-item {
  justify-content: center;
  padding-inline: 4px;
}

/* German labels are long; wrap with hyphenation instead of clipping */
.rail-item .text-body-small {
  hyphens: auto;
  overflow-wrap: anywhere;
  line-height: 1.2;
}

.account-menu__identity {
  display: flex;
  align-items: center;
  gap: 12px;
}
</style>
