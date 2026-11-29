<script setup lang="ts">
import { ref } from 'vue'
import type { Directive } from 'vue'
import type { VForm } from 'vuetify/components'
import type { CustomerResponse } from '@/api/types'
import { useCustomerSearch } from '@/composables/useCustomerSearch'
import { requiredRule, type CustomerFields } from './types'

/** Wizard step 1: pick an existing customer or enter a new one. */
const customer = defineModel<CustomerFields>({ required: true })
/** Linked existing customer; null creates a new one on save. */
const customerId = defineModel<number | null>('customerId', { required: true })

const emailRules = [(v: string) => !v || /.+@.+\..+/.test(v) || 'E-Mail-Adresse ist ungültig']

// Keep password managers from filling the search with the helper's own login
const vPasswordManagerIgnore: Directive<HTMLElement> = {
  mounted(root) {
    const input = root.matches('input') ? root : root.querySelector('input')
    input?.setAttribute('data-bwignore', 'true')
    input?.setAttribute('data-lpignore', 'true')
    input?.setAttribute('data-1p-ignore', 'true')
  },
}

const { query, results, loading, menuOpen, loadAll, onSearchInput, itemProps } = useCustomerSearch()

function selectCustomer(selected: CustomerResponse | null) {
  customerId.value = selected?.id ?? null
  if (!selected) return
  customer.value = {
    vorname: selected.vorname,
    nachname: selected.nachname,
    telefon: selected.telefon ?? '',
    email: selected.email ?? '',
  }
}

const formRef = ref<InstanceType<typeof VForm> | null>(null)
defineExpose({
  async validate(): Promise<boolean> {
    return (await formRef.value?.validate())?.valid ?? false
  },
})
</script>

<template>
  <v-form ref="formRef">
    <v-autocomplete
      v-model:search="query"
      v-model:menu="menuOpen"
      v-password-manager-ignore
      :items="results"
      :item-props="itemProps"
      :loading="loading"
      label="Bestehenden Kunden suchen"
      placeholder="Name, Telefon oder E-Mail"
      prepend-inner-icon="mdi-account-search"
      name="repair-customer-search"
      autocomplete="off"
      spellcheck="false"
      clearable
      no-filter
      return-object
      :hide-no-data="query.length < 2"
      no-data-text="Kein Kunde gefunden"
      @click="loadAll"
      @update:search="onSearchInput"
      @update:model-value="selectCustomer"
    />
    <p class="text-body-small text-medium-emphasis mb-4">
      <template v-if="customerId">
        <v-icon icon="mdi-link-variant" size="small" /> Kunde verknüpft, Felder übernommen
      </template>
      <template v-else>Kein Kunde gewählt: beim Speichern wird ein neuer angelegt</template>
    </p>

    <v-row density="compact">
      <v-col cols="12" sm="6">
        <v-text-field
          v-model="customer.vorname"
          label="Vorname"
          :rules="[requiredRule('Vorname ist erforderlich')]"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-text-field
          v-model="customer.nachname"
          label="Nachname"
          :rules="[requiredRule('Nachname ist erforderlich')]"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-text-field v-model="customer.telefon" label="Telefon" type="tel" />
      </v-col>
      <v-col cols="12" sm="6">
        <v-text-field
          v-model="customer.email"
          label="E-Mail (optional)"
          type="email"
          :rules="emailRules"
        />
      </v-col>
    </v-row>
  </v-form>
</template>
