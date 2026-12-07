<script setup lang="ts">
import { ref } from 'vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import DocumentTemplatesSettings from '@/components/DocumentTemplatesSettings.vue'
import GeneralSettings from '@/components/settings/GeneralSettings.vue'
import LoginSettings from '@/components/settings/LoginSettings.vue'
import WorkshopSettings from '@/components/settings/WorkshopSettings.vue'

const activeSection = ref<'general' | 'documents' | 'workshop' | 'login'>('general')
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader
      title="Einstellungen"
      subtitle="Organisation, Dokumente, Werkstatt und Anmeldung verwalten"
      banner
      icon="mdi-cog"
    />

    <v-tabs v-model="activeSection" class="mb-4" color="primary" grow show-arrows>
      <v-tab value="general" prepend-icon="mdi-cog">Allgemein</v-tab>
      <v-tab value="documents" prepend-icon="mdi-file-document-edit">Kundendokumente</v-tab>
      <v-tab value="workshop" prepend-icon="mdi-tools">Werkstatt</v-tab>
      <v-tab value="login" prepend-icon="mdi-shield-account">Anmeldung</v-tab>
    </v-tabs>

    <GeneralSettings v-if="activeSection === 'general'" />
    <DocumentTemplatesSettings v-else-if="activeSection === 'documents'" />
    <WorkshopSettings v-else-if="activeSection === 'workshop'" />
    <LoginSettings v-else />
  </v-container>
</template>
