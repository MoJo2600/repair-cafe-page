import { api } from '@/api/client'
import type { DropdownConfigResponse, FeaturesResponse } from '@/api/types'
import { defineStore } from 'pinia'
import { computed, shallowRef } from 'vue'

/**
 * Feature flags and dropdown values, loaded once and shared by all pages.
 * Cleared on lock / user change (usePinSession) and invalidated by the settings
 * page after an admin changed them.
 */
export const useConfigStore = defineStore('config', () => {
  const features = shallowRef<FeaturesResponse | null>(null)
  const dropdowns = shallowRef<DropdownConfigResponse | null>(null)
  let featuresRequest: Promise<FeaturesResponse> | null = null
  let dropdownsRequest: Promise<DropdownConfigResponse> | null = null
  /** Bumped by clear(): responses of requests started before are dropped. */
  let revision = 0

  const labelPrinterEnabled = computed(() => features.value?.label_printer ?? false)
  const repairHandoverEnabled = computed(() => features.value?.repair_handover ?? false)
  const repairTypes = computed(() => dropdowns.value?.repair_type ?? [])

  /** Cached value, or one shared request; a failed request is not cached. */
  function cached<T>(
    current: T | null,
    pending: Promise<T> | null,
    fetch: () => Promise<T>,
    store: (value: T) => void,
    setPending: (request: Promise<T> | null) => void
  ): Promise<T> {
    if (current) return Promise.resolve(current)
    if (pending) return pending
    const startedAt = revision
    const request = fetch()
      .then((value) => {
        if (startedAt === revision) store(value)
        return value
      })
      .finally(() => {
        if (startedAt === revision) setPending(null)
      })
    setPending(request)
    return request
  }

  function loadFeatures(): Promise<FeaturesResponse> {
    return cached(
      features.value,
      featuresRequest,
      () => api.getFeatures(),
      (value) => (features.value = value),
      (request) => (featuresRequest = request)
    )
  }

  function loadDropdowns(): Promise<DropdownConfigResponse> {
    return cached(
      dropdowns.value,
      dropdownsRequest,
      () => api.getDropdownConfig(),
      (value) => (dropdowns.value = value),
      (request) => (dropdownsRequest = request)
    )
  }

  function clear() {
    revision += 1
    features.value = null
    dropdowns.value = null
    featuresRequest = null
    dropdownsRequest = null
  }

  return {
    features,
    dropdowns,
    labelPrinterEnabled,
    repairHandoverEnabled,
    repairTypes,
    loadFeatures,
    loadDropdowns,
    clear,
  }
})
