<script setup lang="ts">
/** Settings tab "Anmeldung": SSO, PIN ownership and login limits. */
import { ref } from 'vue'
import OidcSettingsCard from '@/components/settings/OidcSettingsCard.vue'
import PinModeCard from '@/components/settings/PinModeCard.vue'
import SecuritySettingsCard from '@/components/settings/SecuritySettingsCard.vue'

/** PIN mode depends on whether SSO is active: reload it after SSO changes. */
const pinModeKey = ref(0)
</script>

<template>
  <div>
    <OidcSettingsCard @saved="pinModeKey++" />
    <PinModeCard :key="pinModeKey" />
    <SecuritySettingsCard />
  </div>
</template>
