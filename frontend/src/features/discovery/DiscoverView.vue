<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { catalog } from '../../services/api/catalog'
import { useAsync } from '../../composables/useAsync'
import { useDebouncedValue } from '../../composables/useDebouncedValue'
import AsyncState from '../../components/AsyncState.vue'
import ShortlistPagination from '../../components/ShortlistPagination.vue'
import ProgramCard from '../../components/ProgramCard.vue'
import SearchableFilter from '../../components/SearchableFilter.vue'
import '../../styles/discover-search-polish.css'
import WorkspaceHero from '../../components/WorkspaceHero.vue'
import type { ProgramSummary } from '../../types/api'

/** Program search with debounced query, shareable filter state and server pagination. */

const route = useRoute()
const router = useRouter()

const SORT_OPTIONS = [
  ['name', 'Name'],
  ['deadline', 'Application deadline'],
  ['tuition', 'Tuition'],
  ['country', 'Country'],
]
const PAGE_SIZES = [12, 24, 48]
const requestedSize = Number(route.query.page_size)
const pageSize = ref(PAGE_SIZES.includes(requestedSize) ? requestedSize : PAGE_SIZES[0])
const infiniteScroll = ref(route.query.scroll === '1')
const profilePreview = reactive({ enabled: false })
const includeDemo = reactive({ enabled: route.query.demo !== '0' })

// ------------------------------------------------------- shareable filter state

const filters = reactive({
  q: typeof route.query.q === 'string' ? route.query.q : '',
  country: typeof route.query.country === 'string' ? route.query.country : '',
  field: typeof route.query.field === 'string' ? route.query.field : '',
  degree_level: typeof route.query.degree_level === 'string' ? route.query.degree_level : '',
  language: typeof route.query.language === 'string' ? route.query.language : '',
  sort: (typeof route.query.sort === 'string' ? route.query.sort : 'name') as
    | 'name'
    | 'deadline'
    | 'tuition'
    | 'country',
  order: (typeof route.query.order === 'string' ? route.query.order : 'asc') as 'asc' | 'desc',
  page: !infiniteScroll.value && typeof route.query.page === 'string' && /^[1-9]\d{0,8}$/.test(route.query.page)
    ? Number(route.query.page) : 1,
})

const debouncedQuery = useDebouncedValue(computed(() => filters.q), 350)

const countriesState = useAsync(() => catalog.countries(), { immediate: true })
const countryOptions = computed(() =>
  (countriesState.data.value?.items ?? []).map((country) => ({
    value: country.code,
    label: country.name,
  })),
)

// All active fields are loaded from the database; never truncate to popular categories.
const fieldsState = useAsync(() => catalog.fields(), { immediate: true })
const fieldOptions = computed(() =>
  (fieldsState.data.value?.items ?? []).map((field) => ({
    value: field.key,
    label: field.display_name,
  })),
)

function fetchPage(page: number) {
  return profilePreview.enabled
    ? catalog.profilePreview({ page, page_size: pageSize.value })
    : catalog.programs({
      include_demo: includeDemo.enabled || undefined,
      q: debouncedQuery.value.trim() || undefined,
      country: filters.country || undefined,
      field: filters.field || undefined,
      degree_level: filters.degree_level || undefined,
      language: filters.language || undefined,
      sort: filters.sort,
      order: filters.order,
      page,
      page_size: pageSize.value,
    })
}
const results = useAsync(() => fetchPage(filters.page), { immediate: true })
const extraItems = ref<ProgramSummary[]>([])
const appendedPage = ref(1)
const loadingMore = ref(false)
const moreError = ref(false)
const loadSentinel = ref<HTMLElement | null>(null)
let queryRevision = 0
const displayedItems = computed(() => [
  ...(results.data.value?.items ?? []),
  ...(infiniteScroll.value ? extraItems.value : []),
])
const hasMore = computed(() => appendedPage.value < (results.data.value?.total_pages ?? 0))
const searchKey = computed(() => JSON.stringify([
  profilePreview.enabled, includeDemo.enabled, debouncedQuery.value.trim(), filters.country,
  filters.field, filters.degree_level, filters.language, filters.sort, filters.order,
  pageSize.value, infiniteScroll.value,
]))

const hasFilters = computed(
  () => Boolean(filters.q || filters.country || filters.field || filters.degree_level || filters.language),
)

// keep the URL in sync so results are shareable (UI doc section 5)
function syncUrl() {
  void router.replace({
    query: {
      q: debouncedQuery.value.trim() || undefined,
      country: filters.country || undefined,
      field: filters.field || undefined,
      degree_level: filters.degree_level || undefined,
      language: filters.language || undefined,
      sort: filters.sort !== 'name' ? filters.sort : undefined,
      order: filters.order !== 'asc' ? filters.order : undefined,
      demo: includeDemo.enabled ? undefined : '0',
      scroll: infiniteScroll.value ? '1' : undefined,
      page_size: pageSize.value !== PAGE_SIZES[0] ? String(pageSize.value) : undefined,
      page: filters.page > 1 ? String(filters.page) : undefined,
    },
  })
}

watch(searchKey, () => { filters.page = 1 })
watch([searchKey, () => filters.page], () => {
  queryRevision++
  extraItems.value = []
  appendedPage.value = 1
  loadingMore.value = false
  moreError.value = false
  syncUrl()
  void results.run()
})
watch(results.data, (data) => {
  if (data && filters.page > Math.max(1, data.total_pages)) {
    filters.page = Math.max(1, data.total_pages)
  }
})

async function loadMore() {
  if (!infiniteScroll.value || results.loading.value || loadingMore.value || !hasMore.value) return
  const revision = queryRevision
  loadingMore.value = true
  moreError.value = false
  try {
    const next = await fetchPage(appendedPage.value + 1)
    if (revision !== queryRevision) return
    const existing = new Set(displayedItems.value.map((item) => item.id))
    extraItems.value.push(...next.items.filter((item) => !existing.has(item.id)))
    appendedPage.value = next.page
    if (results.data.value) {
      results.data.value = { ...results.data.value, total_items: next.total_items, total_pages: next.total_pages }
    }
  } catch {
    if (revision === queryRevision) moreError.value = true
  } finally {
    if (revision === queryRevision) loadingMore.value = false
  }
}

watch([loadSentinel, loadingMore, moreError, hasMore], ([sentinel, pending, failed, more], _, onCleanup) => {
  if (!sentinel || pending || failed || !more || typeof IntersectionObserver === 'undefined') return
  const observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) void loadMore()
  }, { rootMargin: '160px' })
  observer.observe(sentinel)
  onCleanup(() => observer.disconnect())
}, { flush: 'post' })

function clearFilters() {
  filters.q = ''
  filters.country = ''
  filters.field = ''
  filters.degree_level = ''
  filters.language = ''
  filters.page = 1
}

function setPage(page: number) {
  filters.page = page
  window.scrollTo({ top: 0 })
}

// the search input writes to filters.q immediately (debounce applies to the request)
const searchInput = computed({
  get: () => filters.q,
  set: (value: string) => {
    filters.q = value
  },
})
</script>

<template>
  <div class="stack discover-page">
    <WorkspaceHero compact eyebrow="Explore worldwide" title="Discover programmes"
      description="Search by university, subject or destination. Use your shortlist to check how programmes match your profile." />

    <section class="card discover-filters" aria-label="Search and filters">
      <div class="discover-filter-intro">
        <div class="discover-filter-intro-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m3 17 6-10 5 7 3-4 4 7"/><path d="M3 20h18"/><circle cx="18" cy="5" r="2"/></svg>
        </div>
        <div>
          <h2>Find your programme</h2>
          <p>Search universities, countries and fields of study in one place.</p>
        </div>
        <span class="discover-filter-tag">GLOBAL CATALOGUE</span>
      </div>
      <div class="field discover-keyword">
        <label for="discover-q">Search</label>
        <input
          id="discover-q"
          v-model="searchInput"
          type="search"
          placeholder="Program, university or keyword…"
          autocomplete="off"
        />
      </div>
      <div class="grid discover-filter-grid">
        <div class="field" style="margin-bottom: 0">
          <label for="filter-country">Country</label>
          <SearchableFilter
            id="filter-country"
            v-model="filters.country"
            :options="countryOptions"
            :loading="countriesState.loading.value"
            :has-error="Boolean(countriesState.error.value)"
            any-label="Any country"
            search-placeholder="Search countries by name or code…"
            empty-message="No countries match your search."
            @retry="countriesState.run"
          />
        </div>
        <div class="field" style="margin-bottom: 0">
          <label for="filter-field">Field of study</label>
          <SearchableFilter
            id="filter-field"
            v-model="filters.field"
            :options="fieldOptions"
            :loading="fieldsState.loading.value"
            :has-error="Boolean(fieldsState.error.value)"
            any-label="Any field"
            search-placeholder="Search all fields of study…"
            empty-message="No fields match your search."
            @retry="fieldsState.run"
          />
        </div>
        <div class="field" style="margin-bottom: 0">
          <label for="filter-degree">Degree level</label>
          <select id="filter-degree" v-model="filters.degree_level">
            <option value="">All postgraduate degrees</option>
            <option value="masters">Master's</option>
            <option value="phd">PhD</option>
          </select>
        </div>
        <div class="field" style="margin-bottom: 0">
          <label for="filter-language">Language</label>
          <select id="filter-language" v-model="filters.language">
            <option value="">Any language</option>
            <option value="english">English</option>
            <option value="german">German</option>
            <option value="french">French</option>
            <option value="dutch">Dutch</option>
          </select>
        </div>
      </div>
      <div class="row-between discover-toolbar">
        <div class="row">
          <label for="filter-sort" class="small">Sort by</label>
          <select id="filter-sort" v-model="filters.sort" style="width: auto">
            <option v-for="[value, label] in SORT_OPTIONS" :key="value" :value="value">{{ label }}</option>
          </select>
          <select v-model="filters.order" aria-label="Sort direction" style="width: auto">
            <option value="asc">ascending</option>
            <option value="desc">descending</option>
          </select>
        </div>
        <button v-if="hasFilters" class="btn btn-sm" type="button" @click="clearFilters">Clear filters</button>
      </div>
      <div class="catalogue-options" role="group" aria-label="Catalogue options">
        <label class="catalogue-option">
          <input v-model="includeDemo.enabled" type="checkbox" />
          <span><strong>Include fictional demo programmes</strong><small>56,000 fictional universities. Listings are labelled and unverified.</small></span>
        </label>
        <label class="catalogue-option">
          <input v-model="profilePreview.enabled" type="checkbox" />
          <span><strong>Preview matches for my profile</strong><small>Unverified suggestions based on your preferences.</small></span>
        </label>
        <label class="catalogue-option">
          <input v-model="infiniteScroll" type="checkbox" />
          <span><strong>Infinite scroll</strong><small>Automatically load more programmes as you scroll. Turn off to use numbered pages.</small></span>
        </label>
      </div>
    </section>

    <AsyncState
      :loading="results.loading.value"
      :error="results.error.value"
      :empty="!results.data.value?.items.length"
      empty-title="No programs match"
      empty-hint="Try removing a filter or searching for something broader."
      @retry="results.run"
    >
      <template #empty-action>
        <button class="btn" type="button" @click="clearFilters">Clear filters</button>
      </template>

      <div v-if="results.data.value" class="stack">
        <p v-if="profilePreview.enabled" class="small" role="status">{{ (results.data.value as Awaited<ReturnType<typeof catalog.profilePreview>>).profile_match?.availability_note || `Profile matched candidates · ${results.data.value.total_items} preview listings. They are unverified and are not published recommendations.` }}</p>
        <div v-else class="discover-results-summary" aria-live="polite">
          <strong>{{ results.data.value.total_items.toLocaleString() }} programmes</strong>
          <span v-if="includeDemo.enabled && !filters.field">One subject per demo university. Choose a field to browse that subject.</span>
          <span v-if="includeDemo.enabled" class="discover-demo-label">Includes fictional listings</span>
        </div>
        <div class="grid discover-results-grid">
          <ProgramCard v-for="program in displayedItems" :key="program.id" :program="program" :preview="profilePreview.enabled" />
        </div>
        <ShortlistPagination
          v-if="!infiniteScroll"
          :page="results.data.value.page"
          :page-size="results.data.value.page_size"
          :total-items="results.data.value.total_items"
          :page-sizes="PAGE_SIZES"
          label="Programmes"
          @update:page="setPage"
          @update:page-size="pageSize = $event"
        />
        <div v-else class="scroll-controls">
          <p role="status">{{ displayedItems.length.toLocaleString() }} of {{ results.data.value.total_items.toLocaleString() }} programmes loaded</p>
          <p v-if="moreError" role="alert">Couldn’t load more programmes. Your current results are still here.</p>
          <button v-if="hasMore" class="btn btn-sm" type="button" :disabled="loadingMore" @click="loadMore">
            {{ loadingMore ? 'Loading…' : moreError ? 'Try again' : 'Load more programmes' }}
          </button>
          <span v-else class="small muted">You’ve reached the end of the results.</span>
          <div v-if="hasMore" ref="loadSentinel" class="scroll-sentinel" aria-hidden="true"></div>
        </div>
      </div>
    </AsyncState>

    <p class="small muted">
      Not sure where to start? Browse
      <RouterLink to="/destinations">destination guides</RouterLink> for official visa/work rules and
      living-cost context by country and city.
    </p>
  </div>
</template>

<style scoped>
.catalogue-options { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 270px), 1fr)); gap: 10px; margin-top: 16px; }
.catalogue-option { display: flex; align-items: flex-start; gap: 9px; padding: 11px 13px; border: 1px solid #dfebe3; border-radius: 10px; background: #f9fcfa; color: #244d3e; cursor: pointer; }
.catalogue-option:has(input:checked) { background: #edf8f1; border-color: #bcdcc9; }
.catalogue-option input { flex: 0 0 16px; width: 16px; height: 16px; margin: 2px 0 0; accent-color: #18765a; }
.catalogue-option strong, .catalogue-option small { display: block; }
.catalogue-option strong { font-size: .83rem; }
.catalogue-option small { margin-top: 3px; color: #4d6d5f; font-size: .75rem; line-height: 1.4; }
.discover-results-summary { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px 12px; color: #4c6f61; font-size: .79rem; }
.discover-results-summary strong { color: #204b3b; font-size: .97rem; }
.discover-demo-label { padding: 3px 7px; border-radius: 6px; background: #fff6e5; color: #755421; font-size: .73rem; font-weight: 690; }
.discover-results-grid:has(.programme-amenities[open]) { align-items: start; }
.scroll-controls { display: grid; justify-items: center; gap: 8px; padding: 12px 16px 4px; color: #416456; font-size: .82rem; text-align: center; }
.scroll-controls p { margin: 0; }
.scroll-sentinel { width: 100%; height: 1px; }
</style>
