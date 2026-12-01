<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { catalog } from '../../services/api/catalog'
import { useAsync } from '../../composables/useAsync'
import AsyncState from '../../components/AsyncState.vue'
import ShortlistPagination from '../../components/ShortlistPagination.vue'
import WorkspaceHero from '../../components/WorkspaceHero.vue'

const PAGE_SIZES = [12, 24, 48]
const route = useRoute()
const router = useRouter()
const countriesState = useAsync(() => catalog.countries(), { immediate: true })
const query = computed({
  get: () => typeof route.query.q === 'string' ? route.query.q : '',
  set: (value: string) => {
    void router.replace({ query: { ...route.query, q: value || undefined, page: undefined } })
  },
})
const infiniteScroll = computed({
  get: () => route.query.scroll === '1',
  set: (enabled: boolean) => {
    void router.replace({ query: { ...route.query, scroll: enabled ? '1' : undefined, page: undefined } })
  },
})
const officialOnly = computed({
  get: () => route.query.official === '1',
  set: (enabled: boolean) => {
    void router.replace({ query: { ...route.query, official: enabled ? '1' : undefined, page: undefined } })
  },
})
const pageSize = computed(() => {
  const size = typeof route.query.page_size === 'string' ? Number(route.query.page_size) : 0
  return PAGE_SIZES.includes(size) ? size : PAGE_SIZES[0]
})
const countries = computed(() => countriesState.data.value?.items ?? [])
const countriesWithOfficialLinks = computed(() => countries.value.filter(
  (country) => country.official_study_url || country.official_immigration_url,
))
const matches = computed(() => {
  const pool = officialOnly.value ? countriesWithOfficialLinks.value : countries.value
  const term = query.value.trim().toLowerCase()
  if (!term) return pool
  const codeMatch = countries.value.find((country) => country.code.toLowerCase() === term)
  if (codeMatch) return pool.filter((country) => country.code === codeMatch.code)
  return pool.filter((country) => country.name.toLowerCase().includes(term))
})
const totalPages = computed(() => Math.max(1, Math.ceil(matches.value.length / pageSize.value)))
const page = computed(() => {
  const value = route.query.page
  const requested = typeof value === 'string' && /^[1-9]\d{0,8}$/.test(value) ? Number(value) : 1
  return Math.min(requested, totalPages.value)
})
const loadedPages = ref(1)
const sentinel = ref<HTMLElement | null>(null)
const visibleCountries = computed(() => infiniteScroll.value
  ? matches.value.slice(0, loadedPages.value * pageSize.value)
  : matches.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const hasMore = computed(() => infiniteScroll.value && loadedPages.value < totalPages.value)

watch([query, pageSize, infiniteScroll, officialOnly], () => { loadedPages.value = 1 })

function clearFilters() {
  void router.replace({ query: { ...route.query, q: undefined, official: undefined, page: undefined } })
}

function setPage(next: number) {
  void router.push({ query: { ...route.query, page: next > 1 ? String(next) : undefined } })
}

function setPageSize(size: number) {
  void router.replace({
    query: { ...route.query, page: undefined, page_size: size === PAGE_SIZES[0] ? undefined : String(size) },
  })
}

function showMore() {
  if (hasMore.value) loadedPages.value++
}

watch([sentinel, hasMore, loadedPages], ([target, more], _, onCleanup) => {
  if (!target || !more || typeof IntersectionObserver === 'undefined') return
  const observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) {
      observer.disconnect()
      showMore()
    }
  }, { rootMargin: '160px' })
  observer.observe(target)
  onCleanup(() => observer.disconnect())
}, { flush: 'post' })
</script>

<template>
  <div class="guide-directory">
    <WorkspaceHero
      class="guide-hero"
      eyebrow="GradOrbit · Study abroad"
      title="Destination guides"
      description="Compare where you could study, what to check before applying, and where to find official guidance."
    >
      <template v-if="countries.length" #meta>
        <span>{{ countries.length }} country guides</span>
        <span>{{ countriesWithOfficialLinks.length }} with official links</span>
      </template>
      <template #actions>
        <div class="guide-hero-art" aria-hidden="true">
          <div class="guide-hero-orbit"></div>
          <div class="guide-hero-globe">
            <svg viewBox="0 0 88 88" fill="none" stroke="currentColor" stroke-width="1.4">
              <circle cx="44" cy="44" r="37" /><ellipse cx="44" cy="44" rx="17" ry="37" />
              <path d="M7 44h74M13 24c17 12 45 12 62 0M13 64c17-12 45-12 62 0" />
            </svg>
          </div>
          <span class="guide-hero-spark">✦</span>
          <span class="guide-hero-spark guide-hero-spark-small">✧</span>
        </div>
      </template>
    </WorkspaceHero>

    <AsyncState
      :loading="countriesState.loading.value"
      :error="countriesState.error.value"
      :empty="!countriesState.data.value?.items.length"
      empty-title="No destinations loaded yet"
      empty-hint="The destination catalogue is populated by reviewed data - check back soon."
      @retry="countriesState.run"
    >
      <div class="guide-browser">
        <div class="guide-toolbar">
          <div class="guide-search">
            <label for="destination-search">Find a country</label>
            <div class="guide-search-field">
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="5.5" /><path d="m15 15 4 4" /></svg>
              <input id="destination-search" v-model="query" type="search" placeholder="Country name or code" />
            </div>
          </div>
          <div class="guide-controls">
            <label class="guide-filter" :class="{ 'guide-filter-active': officialOnly }">
              <input v-model="officialOnly" type="checkbox" />
              Official links only
            </label>
            <label class="guide-scroll-toggle">
              <input v-model="infiniteScroll" type="checkbox" role="switch" />
              <span class="guide-switch-track" aria-hidden="true"></span>
              <span>Infinite scroll</span>
            </label>
          </div>
        </div>
        <section class="guide-results" aria-labelledby="guide-results-heading">
          <div class="guide-results-head">
            <h2 id="guide-results-heading">Browse countries</h2>
            <span class="guide-result-count" role="status">
              {{ matches.length }} {{ matches.length === 1 ? 'guide' : 'guides' }}{{ query.trim() || officialOnly ? ' found' : '' }}
            </span>
          </div>
          <div v-if="matches.length" class="guide-grid">
            <article v-for="country in visibleCountries" :key="country.code" class="guide-card" :class="{ 'guide-card-sourced': country.official_study_url || country.official_immigration_url }">
              <div class="guide-card-top">
                <span class="guide-code" aria-hidden="true">{{ country.code }}</span>
                <span class="guide-coverage" :class="{ 'guide-coverage-official': country.official_study_url || country.official_immigration_url }">
                  {{ country.official_study_url || country.official_immigration_url ? 'Official links' : 'Planning checklist' }}
                </span>
              </div>
              <h3 class="guide-card-title">{{ country.name }}</h3>
              <p class="guide-card-meta">
                <template v-if="country.region">{{ country.region }} · </template>
                {{ country.city_count ? `${country.city_count} city ${country.city_count === 1 ? 'profile' : 'profiles'}` : 'No city profiles yet' }}
              </p>
              <p v-if="country.demo_university_count" class="guide-card-demo">
                {{ country.demo_university_count }} fictional {{ country.demo_university_count === 1 ? 'university' : 'universities' }}
              </p>
              <div class="guide-card-actions">
                <RouterLink class="guide-open" :to="`/destinations/${country.code}`" :aria-label="`Open guide for ${country.name}`">
                  Open guide <span aria-hidden="true">→</span>
                </RouterLink>
                <a
                  v-if="country.official_study_url"
                  class="guide-official"
                  :href="country.official_study_url"
                  :aria-label="`Official study site for ${country.name} (opens in a new tab)`"
                  target="_blank"
                  rel="noopener noreferrer"
                >Study site <span aria-hidden="true">↗</span></a>
              </div>
            </article>
          </div>
          <div v-else class="guide-empty">
            <p><strong>No matching guides.</strong> Try another country or clear your filters.</p>
            <button class="btn btn-sm" type="button" @click="clearFilters">Clear filters</button>
          </div>
          <ShortlistPagination
            v-if="!infiniteScroll"
            label="Destination guides"
            :page="page"
            :page-size="pageSize"
            :page-sizes="PAGE_SIZES"
            :total-items="matches.length"
            @update:page="setPage"
            @update:page-size="setPageSize"
          />
          <div v-else-if="matches.length" class="guide-scroll-footer">
            <p class="small muted" role="status">
              Showing {{ visibleCountries.length }} of {{ matches.length }} {{ matches.length === 1 ? 'guide' : 'guides' }}
            </p>
            <button v-if="hasMore" ref="sentinel" class="btn btn-sm" type="button" @click="showMore">Show more guides</button>
          </div>
        </section>
      </div>
    </AsyncState>
  </div>
</template>

<style scoped>
.guide-directory { display: grid; gap: 18px; width: min(100%, 1480px); margin-inline: auto; min-width: 0; }
.guide-directory .guide-hero {
  gap: 18px;
  background: radial-gradient(ellipse at 85% 90%, #218f7669, transparent 53%), linear-gradient(122deg, #103a33 0%, #154b43 64%, #185d51 100%);
}
.guide-hero-art { position: relative; display: grid; place-items: center; width: clamp(180px, 23vw, 310px); height: 134px; }
.guide-hero-globe { z-index: 1; display: grid; place-items: center; width: 104px; height: 104px; border: 1px solid #b1edd9a8; border-radius: 28px; background: linear-gradient(145deg, #eefff6, #85d9c2); box-shadow: inset 0 1px 0 #fff, 0 15px 26px #071e2870; color: #146550; rotate: -9deg; }
.guide-hero-globe svg { width: 72px; height: 72px; }
.guide-hero-orbit { position: absolute; inset: 24px 4%; border: 1px dashed #d0f6e57d; border-radius: 50%; rotate: -16deg; }
.guide-hero-orbit::after { content: ''; position: absolute; top: 50%; right: -4px; width: 8px; height: 8px; border-radius: 50%; background: #b6f6d6; box-shadow: 0 0 13px #adf8d6; }
.guide-hero-spark { position: absolute; top: 8px; right: 17%; color: #c1f7d5; font-size: 1.42rem; text-shadow: 0 0 15px #8bf1cd; }
.guide-hero-spark-small { top: auto; right: auto; bottom: 8px; left: 16%; color: #9cdecd; font-size: 1rem; }
.guide-browser, .guide-results { display: grid; gap: clamp(16px, 1.45vw, 24px); min-width: 0; }
.guide-toolbar { display: flex; align-items: end; justify-content: space-between; flex-wrap: wrap; gap: 12px 20px; padding: 15px 17px; border: 1px solid #d8e9e0; border-radius: 16px; background: #fff; box-shadow: 0 7px 18px #1c453408; }
.guide-search { display: grid; gap: 5px; flex: 1 1 235px; max-width: 485px; min-width: 0; }
.guide-search label { color: #224e40; font-size: .82rem; font-weight: 750; }
.guide-search-field { position: relative; }
.guide-search-field svg { position: absolute; z-index: 1; top: 50%; inset-inline-start: 12px; translate: 0 -50%; width: 19px; height: 19px; color: #477566; pointer-events: none; }
.guide-toolbar .guide-search input[type='search'] { width: 100%; min-width: 0; padding-inline-start: 38px; }
.guide-controls { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }
.guide-filter { display: inline-flex; align-items: center; gap: 7px; min-height: 42px; padding: 6px 10px; border: 1px solid #d8e9e0; border-radius: 10px; color: #235f4b; cursor: pointer; font-size: .81rem; font-weight: 750; }
.guide-filter input { width: 15px; height: 15px; margin: 0; accent-color: #08765a; }
.guide-filter-active { border-color: #9dd5bc; background: #eaf8ef; }
.guide-filter:focus-within { outline: 2px solid #087857; outline-offset: 2px; }
.guide-scroll-toggle { position: relative; display: inline-flex; align-items: center; gap: 9px; min-height: 42px; padding: 6px 11px; border: 1px solid #d8e9e0; border-radius: 10px; background: #f6faf8; color: #235f4b; cursor: pointer; font-size: .81rem; font-weight: 750; }
.guide-scroll-toggle input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: pointer; }
.guide-switch-track { position: relative; width: 34px; height: 19px; border-radius: 999px; background: #55766b; pointer-events: none; }
.guide-switch-track::after { content: ''; position: absolute; top: 3px; inset-inline-start: 3px; width: 13px; height: 13px; border-radius: 50%; background: #fff; }
.guide-scroll-toggle input:checked + .guide-switch-track { background: #07805e; }
.guide-scroll-toggle input:checked + .guide-switch-track::after { translate: 15px 0; }
.guide-scroll-toggle:focus-within { outline: 2px solid #087857; outline-offset: 2px; }
.guide-results-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 11px; }
.guide-directory .guide-results-head h2 { margin: 0; font-size: 1.18rem; color: #173e32; }
.guide-result-count { padding: 3px 9px; border-radius: 999px; background: #e6f4ec; color: #285b4a; font-size: .76rem; font-weight: 750; }
.guide-grid { display: grid; grid-template-columns: minmax(0, 1fr); gap: clamp(14px, 1.5vw, 24px); }
.guide-card { display: flex; flex-direction: column; min-width: 0; padding: clamp(17px, 1.5vw, 24px); border: 1px solid #d9e9e0; border-radius: 18px; background: linear-gradient(155deg, #f5fcf8, #fff 55%); box-shadow: 0 5px 15px #24543f0b; }
.guide-card-sourced { border-color: #b7decc; background: linear-gradient(155deg, #eaf8f1, #fff 58%); }
.guide-card:hover, .guide-card:focus-within { border-color: #91c9b4; box-shadow: 0 9px 23px #24543f17; }
.guide-card-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 14px; }
.guide-code { display: grid; place-items: center; width: 41px; height: 39px; border: 1px solid #bfe6d4; border-radius: 10px; background: linear-gradient(145deg, #edf9f3, #cfefdf); color: #16664d; font-size: .76rem; font-weight: 850; letter-spacing: .05em; }
.guide-coverage { padding: 3px 7px; border-radius: 999px; background: #eef3f0; color: #3f6255; font-size: .68rem; font-weight: 700; }
.guide-coverage-official { background: #ddf4e9; color: #0c644b; }
.guide-directory .guide-card-title { margin: 0 0 7px; font-size: 1.13rem; line-height: 1.3; color: #173f33; overflow-wrap: anywhere; }
.guide-card-meta, .guide-card-demo { margin: 0; color: #496b5f; font-size: .82rem; line-height: 1.5; }
.guide-card-demo { margin-top: 5px; }
.guide-card-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; margin-top: auto; padding-top: 17px; }
.guide-open, .guide-official { display: inline-flex; align-items: center; gap: 7px; min-height: 38px; font-size: .8rem; font-weight: 750; }
.guide-open { justify-content: space-between; padding: 4px 9px; border: 1px solid #cce8db; border-radius: 8px; background: #edf8f2; color: #085b45; }
.guide-open:only-child { flex: 1 1 auto; }
.guide-open:hover { background: #d9f1e5; color: #084f3c; text-decoration: none; }
.guide-official { color: #215f4d; }
.guide-card-actions a:focus-visible { outline: 2px solid #087857; outline-offset: 2px; }
.guide-empty, .guide-scroll-footer { margin: 0; padding: 12px 15px; border: 1px solid #d8e9e0; border-radius: 13px; background: #f8fcfa; color: #47685c; }
.guide-empty { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 14px; }
.guide-empty p { margin: 0; }
.guide-scroll-footer { display: flex; justify-content: center; align-items: center; flex-wrap: wrap; gap: 10px; }
.guide-scroll-footer p { margin: 0; }
@media (min-width: 510px) { .guide-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (min-width: 780px) { .guide-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (min-width: 1080px) { .guide-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
@media (max-width: 640px) {
  .guide-hero-art { width: 132px; height: 79px; }
  .guide-hero-globe { width: 61px; height: 61px; border-radius: 17px; }
  .guide-hero-globe svg { width: 44px; height: 44px; }
  .guide-hero-orbit { inset-block: 12px; }
  .guide-hero-spark { top: 0; right: 8%; font-size: .95rem; }
  .guide-hero-spark-small { top: auto; right: auto; left: 8%; bottom: 0; font-size: .75rem; }
}
@media (prefers-reduced-motion: no-preference) {
  .guide-hero-globe { animation: guide-float 5.2s ease-in-out infinite; }
  .guide-hero-orbit { animation: guide-orbit 16s linear infinite; }
  .guide-card { animation: guide-enter .28s ease-out both; transition: translate .2s, border-color .2s, box-shadow .2s; }
  .guide-card:hover { translate: 0 -2px; }
  .guide-switch-track::after { transition: translate .18s ease; }
}
@keyframes guide-enter { from { opacity: .65; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }
@keyframes guide-float { 0%, 100% { translate: 0 2px; rotate: -9deg; } 50% { translate: 0 -7px; rotate: -4deg; } }
@keyframes guide-orbit { to { rotate: 344deg; } }
</style>
