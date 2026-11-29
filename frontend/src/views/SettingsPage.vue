<script setup lang="ts">
import { ref } from 'vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import DocumentTemplatesSettings from '@/components/DocumentTemplatesSettings.vue'
import GeneralSettings from '@/components/settings/GeneralSettings.vue'
import WorkshopSettings from '@/components/settings/WorkshopSettings.vue'

const activeSection = ref<'general' | 'documents' | 'workshop'>('general')
</script>

<template>
  <v-container fluid class="page-container">
    <PageHeader
      title="Einstellungen"
      subtitle="Organisation, Dokumente und Werkstattangaben verwalten"
    />

    <v-tabs v-model="activeSection" class="mb-4" color="primary" grow show-arrows>
      <v-tab value="general" prepend-icon="mdi-cog">Allgemein</v-tab>
      <v-tab value="documents" prepend-icon="mdi-file-document-edit">Kundendokumente</v-tab>
      <v-tab value="workshop" prepend-icon="mdi-tools">Werkstatt</v-tab>
    </v-tabs>

    <GeneralSettings v-if="activeSection === 'general'" />
    <DocumentTemplatesSettings v-else-if="activeSection === 'documents'" />
    <WorkshopSettings v-else />
  </v-container>
</template>
