import { nextTick, onScopeDispose, ref, shallowRef } from 'vue'
import { api } from '@/api/client'
import type { CustomerResponse } from '@/api/types'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'
import { personName } from '@/utils/person'

const SEARCH_DELAY_MS = 300
const MIN_QUERY_LENGTH = 2

/**
 * Customer lookup for an autocomplete: all customers while the field is empty,
 * a debounced server search from two characters on. Responses of outdated
 * requests are ignored.
 */
export function useCustomerSearch() {
  const toast = useToast()
  const query = shallowRef('')
  const results = ref<CustomerResponse[]>([])
  const loading = shallowRef(false)
  const menuOpen = shallowRef(false)
  let timer: ReturnType<typeof setTimeout> | null = null
  let latestRequest = 0

  function cancelPendingSearch() {
    if (timer) clearTimeout(timer)
    timer = null
  }

  /** All customers, e.g. when the empty field gets focus. */
  async function loadAll() {
    if (query.value.length >= MIN_QUERY_LENGTH) return
    if (results.value.length > 0) {
      menuOpen.value = true
      return
    }
    const requestId = ++latestRequest
    loading.value = true
    try {
      const response = await api.listCustomers()
      if (requestId === latestRequest) results.value = response.data ?? []
    } catch (err) {
      if (requestId === latestRequest) {
        results.value = []
        toast.error(errorMessage(err, 'Kunden konnten nicht geladen werden'))
      }
    } finally {
      if (requestId === latestRequest) loading.value = false
    }
    if (requestId === latestRequest && results.value.length > 0) {
      await nextTick()
      menuOpen.value = true
    }
  }

  function onSearchInput(text: string) {
    query.value = text
    cancelPendingSearch()
    const requestId = ++latestRequest
    loading.value = false
    if (!text || text.length < MIN_QUERY_LENGTH) {
      if (!text) void loadAll()
      else results.value = []
      return
    }
    timer = setTimeout(async () => {
      loading.value = true
      try {
        const response = await api.searchCustomers({ q: text })
        if (requestId === latestRequest) results.value = response.data
      } catch (err) {
        if (requestId === latestRequest) {
          results.value = []
          toast.error(errorMessage(err, 'Kunden konnten nicht gesucht werden'))
        }
      } finally {
        if (requestId === latestRequest) loading.value = false
      }
    }, SEARCH_DELAY_MS)
  }

  function reset() {
    cancelPendingSearch()
    latestRequest++
    query.value = ''
    results.value = []
    loading.value = false
  }

  /** v-autocomplete item-props: name, phone and e-mail. */
  function itemProps(customer: CustomerResponse) {
    return {
      title: personName(customer),
      subtitle: [customer.telefon, customer.email].filter(Boolean).join(' · '),
      prependIcon: 'mdi-account',
    }
  }

  onScopeDispose(cancelPendingSearch)

  return { query, results, loading, menuOpen, loadAll, onSearchInput, reset, itemProps }
}
