<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { catalog } from '../../services/api/catalog'
import { finance } from '../../services/api/finance'
import { useAsync } from '../../composables/useAsync'
import { useDebouncedValue } from '../../composables/useDebouncedValue'
import { useAuthStore } from '../../stores/auth'
import { formatMoney, formatDate, humanize } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import PaginationBar from '../../components/PaginationBar.vue'
import PlanningHero from '../../components/PlanningHero.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import type { ScholarshipDetail } from '../../types/api'

const route = useRoute()
const auth = useAuthStore()

type Tab = 'scholarships' | 'funding' | 'matches'
const activeTab = ref<Tab>((['scholarships', 'funding', 'matches'] as string[]).includes(String(route.query.tab)) ? (String(route.query.tab) as Tab) : 'scholarships')
const search = ref(typeof route.query.q === 'string' ? route.query.q : '')
const country = ref(typeof route.query.country === 'string' ? route.query.country : '')
const fundingType = ref('')
const page = ref(1)
const debouncedSearch = useDebouncedValue(search, 350)

const countriesState = useAsync(() => catalog.countries(), { immediate: true })
const countryNames = computed(() => new Map(countriesState.data.value?.items.map(({ code, name }) => [code, name])))

const scholarships = useAsync(
  () =>
    activeTab.value === 'scholarships'
      ? catalog.scholarships({ q: debouncedSearch.value.trim() || undefined, country: country.value || undefined, page: page.value, page_size: 10 })
      : Promise.resolve(null),
  { immediate: true },
)

const funding = useAsync(
  () =>
    activeTab.value === 'funding'
      ? catalog.funding({ opportunity_type: fundingType.value || undefined, q: debouncedSearch.value.trim() || undefined, country: country.value || undefined, page: page.value, page_size: 10 })
      : Promise.resolve(null),
  { immediate: true },
)

const matches = useAsync(
  () => (activeTab.value === 'matches' ? finance.scholarshipMatches() : Promise.resolve(null)),
  { immediate: true },
)

watch([activeTab, debouncedSearch, country, fundingType], () => {
  page.value = 1
})
watch([activeTab, page, debouncedSearch, country, fundingType], () => {
  void scholarships.run()
  void funding.run()
  if (activeTab.value === 'matches') void matches.run()
})

function selectTab(tab: Tab) {
  activeTab.value = tab
}

// -------------------------------------------------------------- expandable detail

const expanded = ref<string | null>(null)
const detail = useAsync(
  () => (expanded.value ? catalog.scholarship(expanded.value) : Promise.resolve(null)),
  { immediate: false },
)

function toggleDetail(id: string) {
  if (expanded.value === id) {
    expanded.value = null
    return
  }
  expanded.value = id
  void detail.run()
}

function amountText(s: { amount: { min: number | null; max: number | null; currency: string; status: string } }): string {
  const { min, max, currency } = s.amount
  if (min === null && max === null) return 'Not published'
  if (min !== null && max !== null && min !== max) return `${formatMoney(min, currency)} - ${formatMoney(max, currency)}`
  return formatMoney(min ?? max, currency)
}

function rules(detailItem: ScholarshipDetail | null): { label: string; expectation: string }[] {
  if (!detailItem) return []
  return detailItem.eligibility_rules.map((rule) => ({
    label: humanize(rule.rule_key),
    expectation: `${humanize(rule.operator)} ${typeof rule.expected_value === 'object' ? JSON.stringify(rule.expected_value) : String(rule.expected_value ?? '')}${rule.is_mandatory ? ' (mandatory)' : ''}`,
  }))
}

const FUNDING_TYPES = ['grant', 'fellowship', 'exam_scheme', 'government_scheme', 'other']
const isDemoSource = (url: string | null | undefined) => /^https?:\/\/example\.invalid(?:\/|$)/i.test(url ?? '')
</script>

<template>
  <div class="planning-workspace">
    <PlanningHero
      variant="funding"
      title="Scholarships and funding"
      description="Explore ways to fund your degree, check published deadlines and criteria, and compare them with your profile."
      :tags="['Scholarships', 'Grants and fellowships', 'Profile matching']"
    />

    <div class="planning-tabs" role="group" aria-label="Funding sections">
      <button type="button" :aria-pressed="activeTab === 'scholarships'" @click="selectTab('scholarships')">
        Scholarships
      </button>
      <button type="button" :aria-pressed="activeTab === 'funding'" @click="selectTab('funding')">
        Funding opportunities
      </button>
      <button type="button" :aria-pressed="activeTab === 'matches'" @click="selectTab('matches')">
        Match my profile
      </button>
    </div>

    <!-- filters -->
    <section v-if="activeTab !== 'matches'" class="card planning-panel planning-enter" aria-label="Filter funding">
      <span class="planning-kicker">Refine your search</span>
      <div class="planning-fields">
        <div class="field" style="margin-bottom: 0">
          <label for="fund-q">Search</label>
          <input id="fund-q" v-model="search" type="search" placeholder="Name or provider…" />
        </div>
        <div class="field" style="margin-bottom: 0">
          <label for="fund-country">Country</label>
          <select id="fund-country" v-model="country">
            <option value="">Any country</option>
            <option v-for="item in countriesState.data.value?.items ?? []" :key="item.code" :value="item.code">
              {{ item.name }}
            </option>
          </select>
        </div>
        <div v-if="activeTab === 'funding'" class="field" style="margin-bottom: 0">
          <label for="fund-type">Type</label>
          <select id="fund-type" v-model="fundingType">
            <option value="">Any type</option>
            <option v-for="type in FUNDING_TYPES" :key="type" :value="type">{{ humanize(type) }}</option>
          </select>
        </div>
      </div>
    </section>

    <!-- matches tab -->
    <section v-if="activeTab === 'matches'" class="stack">
      <div v-if="!auth.isAuthenticated" class="banner banner-info">
        <RouterLink :to="{ path: '/login', query: { redirect: route.fullPath } }">Log in</RouterLink>
        with a completed profile to check published scholarship rules against your answers.
      </div>
      <AsyncState
        v-else
        :loading="matches.loading.value"
        :error="matches.error.value"
        :empty="!matches.data.value?.items.length"
        empty-title="No scholarships to match"
        empty-hint="The catalogue has no scholarships yet - check back after the next data refresh."
        @retry="matches.run"
      >
        <div v-if="matches.data.value" class="stack">
          <p class="banner banner-info" style="margin: 0">{{ matches.data.value.note }}</p>
          <article v-for="match in matches.data.value.items" :key="match.scholarship_id" class="card planning-panel stack-sm">
            <div class="row-between">
              <h3 style="margin: 0">{{ match.name }}</h3>
              <span v-if="isDemoSource(match.official_url)" class="badge badge-neutral">Fictional demo · unverified</span>
              <StatusBadge v-else :status="match.match_status" />
            </div>
            <p class="small muted" style="margin: 0">
              {{ match.provider_name }} · {{ amountText({ amount: { ...match.amount, status: 'unknown' } }) }}
              <template v-if="match.deadline"> · deadline {{ formatDate(match.deadline) }}</template>
            </p>
            <ul class="timeline" style="margin: 4px 0 0">
              <li v-for="outcome in match.outcomes" :key="outcome.rule">
                <div class="row">
                  <StatusBadge :status="outcome.status" />
                  <strong class="small">{{ humanize(outcome.rule) }}</strong>
                </div>
                <p class="small muted" style="margin: 2px 0">{{ outcome.explanation }}</p>
              </li>
            </ul>
            <div v-if="match.unverified.length" class="row">
              <span v-for="item in match.unverified" :key="item" class="badge badge-info">
                unverified: {{ humanize(item) }}
              </span>
            </div>
            <a v-if="match.official_url && !isDemoSource(match.official_url)" class="btn btn-sm" :href="match.official_url" target="_blank" rel="noopener noreferrer">
              Official source ↗
            </a>
          </article>
        </div>
      </AsyncState>
    </section>

    <!-- scholarships tab -->
    <AsyncState
      v-else-if="activeTab === 'scholarships'"
      :loading="scholarships.loading.value"
      :error="scholarships.error.value"
      :empty="!scholarships.data.value?.items.length"
      empty-title="No scholarships match"
      empty-hint="Try a different search term or clear the country filter."
      @retry="scholarships.run"
    >
      <section v-if="scholarships.data.value" class="scholarship-results planning-enter" aria-labelledby="scholarship-results-heading">
        <div class="scholarship-results-head">
          <h2 id="scholarship-results-heading">Scholarship results</h2>
          <span class="scholarship-result-count">{{ scholarships.data.value.total_items.toLocaleString() }} found</span>
        </div>
        <article v-for="item in scholarships.data.value.items" :key="item.id" class="card planning-panel planning-lift scholarship-result">
          <div class="scholarship-result-main">
            <div class="scholarship-result-copy">
              <div class="scholarship-result-heading">
                <span class="scholarship-medal" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="12" cy="9" r="5.5" />
                    <path d="m8.2 13-2 8 5.8-3 5.8 3-2-8M12 6.8l.7 1.4 1.6.2-1.1 1.1.2 1.6-1.4-.8-1.4.8.2-1.6-1.1-1.1 1.6-.2z" />
                  </svg>
                </span>
                <div>
                  <span v-if="isDemoSource(item.official_url)" class="scholarship-demo-label"><span aria-hidden="true">✦</span> Fictional demo · unverified</span>
                  <StatusBadge v-else :status="item.status" />
                  <h3 class="scholarship-title">{{ item.name }}</h3>
                  <p class="scholarship-provider">{{ item.provider_name }}</p>
                </div>
              </div>
              <ul v-if="item.country_code || item.award_type || item.renewable || item.deadline" class="scholarship-facts" aria-label="Scholarship details">
                <li v-if="item.country_code">{{ countryNames.get(item.country_code) ?? item.country_code }}</li>
                <li v-if="item.award_type">{{ humanize(item.award_type) }}</li>
                <li v-if="item.renewable">Renewable</li>
                <li v-if="item.deadline" class="scholarship-deadline">
                  {{ isDemoSource(item.official_url) ? 'Sample deadline' : 'Deadline' }} · <time :datetime="item.deadline">{{ formatDate(item.deadline) }}</time>
                </li>
              </ul>
            </div>
            <div class="scholarship-award">
              <span>{{ isDemoSource(item.official_url) ? 'Sample award' : 'Award amount' }}</span>
              <strong>{{ amountText(item) }}</strong>
              <small v-if="isDemoSource(item.official_url)">Illustrative only · not an actual award</small>
            </div>
          </div>
          <div class="scholarship-actions">
            <button class="btn btn-sm scholarship-details-button" type="button" :aria-expanded="expanded === item.id" @click="toggleDetail(item.id)">
              {{ expanded === item.id ? 'Hide eligibility' : 'Show eligibility rules' }}
              <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 6 4 4 4-4" /></svg>
            </button>
            <a v-if="item.official_url && !isDemoSource(item.official_url)" class="btn btn-sm btn-quiet" :href="item.official_url" target="_blank" rel="noopener noreferrer">
              Official source ↗
            </a>
          </div>
          <div v-if="expanded === item.id" class="scholarship-rules">
            <AsyncState :loading="detail.loading.value" :error="detail.error.value" :empty="!detail.data.value" @retry="detail.run">
              <div v-if="detail.data.value" class="stack-sm">
                <div class="table-wrap">
                  <table class="data">
                    <thead>
                      <tr>
                        <th>Rule</th>
                        <th>{{ isDemoSource(item.official_url) ? 'Sample expectation' : 'Published expectation' }}</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="rule in rules(detail.data.value)" :key="rule.label">
                        <td>{{ rule.label }}</td>
                        <td class="small">{{ rule.expectation }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p v-if="detail.data.value.linked_program_ids.length" class="small muted" style="margin: 0">
                  Linked programmes: {{ detail.data.value.linked_program_ids.length }}
                </p>
                <p class="small muted" style="margin: 0">
                  {{ isDemoSource(item.official_url) ? 'These are fictional sample rules, not requirements you can apply under.' : 'Always confirm the current criteria on the provider’s official page before applying.' }}
                </p>
              </div>
            </AsyncState>
          </div>
        </article>
        <PaginationBar
          v-if="scholarships.data.value.total_pages > 1"
          :page="scholarships.data.value.page"
          :page-size="scholarships.data.value.page_size"
          :total-items="scholarships.data.value.total_items"
          :total-pages="scholarships.data.value.total_pages"
          @update:page="(next) => (page = next)"
        />
      </section>
    </AsyncState>

    <!-- funding tab -->
    <AsyncState
      v-else
      :loading="funding.loading.value"
      :error="funding.error.value"
      :empty="!funding.data.value?.items.length"
      empty-title="No funding opportunities match"
      empty-hint="Try a different filter."
      @retry="funding.run"
    >
      <div v-if="funding.data.value" class="stack planning-enter">
        <div class="planning-result-grid">
        <article v-for="item in funding.data.value.items" :key="item.id" class="card planning-panel planning-lift stack-sm">
          <div class="row-between">
            <h3 style="margin: 0">{{ item.name }}</h3>
            <span v-if="isDemoSource(item.official_url)" class="badge badge-neutral">Fictional demo · unverified</span>
            <StatusBadge v-else :status="item.status" />
          </div>
          <p class="small muted" style="margin: 0">
            {{ item.provider_name }} · {{ humanize(item.opportunity_type) }}
            <template v-if="item.deadline"> · deadline {{ formatDate(item.deadline) }}</template>
          </p>
          <p v-if="item.award_summary" class="small" style="margin: 0">{{ item.award_summary }}</p>
          <p class="small muted" style="margin: 0">
            Eligible: {{ item.eligible_countries.join(', ') || 'various' }} · levels:
            {{ item.study_levels.map(humanize).join(', ') || 'various' }}
          </p>
          <a v-if="item.official_url && !isDemoSource(item.official_url)" class="btn btn-sm" :href="item.official_url" target="_blank" rel="noopener noreferrer">
            Official source ↗
          </a>
        </article>
        </div>
        <PaginationBar
          :page="funding.data.value.page"
          :page-size="funding.data.value.page_size"
          :total-items="funding.data.value.total_items"
          :total-pages="funding.data.value.total_pages"
          @update:page="(next) => (page = next)"
        />
      </div>
    </AsyncState>

    <div class="planning-note">
      <p><strong>Check before applying.</strong> Deadlines and criteria can change. A profile match does not guarantee an award, and demo entries are not real funding opportunities.</p>
    </div>
  </div>
</template>

<style scoped>
.scholarship-results { display: grid; gap: 14px; min-width: 0; }
.scholarship-results-head { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.scholarship-results-head h2 { margin: 0; }
.scholarship-result-count { padding: 4px 9px; border-radius: 999px; background: #e5f4eb; color: #24644f; font-size: .76rem; font-weight: 750; }
.scholarship-result { position: relative; display: grid; gap: 16px; }
.scholarship-result::before { content: ''; position: absolute; top: 23px; bottom: 23px; left: 0; width: 3px; border-radius: 0 6px 6px 0; background: #50bc93; }
.scholarship-result-main { display: grid; grid-template-columns: minmax(0, 1fr) minmax(215px, 28%); gap: 18px; align-items: stretch; }
.scholarship-result-copy { display: flex; flex-direction: column; justify-content: center; gap: 12px; min-width: 0; }
.scholarship-result-heading { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 13px; align-items: center; }
.scholarship-medal { display: grid; place-items: center; width: 53px; aspect-ratio: 1; border-radius: 15px; color: #6b531b; background: linear-gradient(145deg, #fff9e5, #f2dfa1); border: 1px solid #ebd889; box-shadow: inset 0 1px 0 #fff, 0 5px 12px #5f481914; }
.scholarship-medal svg { width: 25px; height: 25px; }
.scholarship-result .scholarship-title { margin: 5px 0 2px; color: #133f31; font-size: clamp(1.16rem, 2vw, 1.5rem); letter-spacing: -.025em; line-height: 1.22; overflow-wrap: anywhere; }
.scholarship-provider { margin: 0; color: #526e62; font-size: .84rem; }
.scholarship-demo-label { display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border: 1px solid #e9d8aa; border-radius: 999px; background: #fcf4dc; color: #674f19; font-size: .72rem; font-weight: 740; }
.scholarship-facts { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; list-style: none; }
.scholarship-facts li { padding: 4px 9px; border: 1px solid #deece5; border-radius: 8px; background: #f5faf7; color: #315f50; font-size: .76rem; font-weight: 650; }
.scholarship-facts .scholarship-deadline { border-color: #cbe7dc; background: #eaf7f1; }
.scholarship-award { position: relative; isolation: isolate; display: grid; align-content: center; gap: 4px; overflow: hidden; min-width: 0; padding: 17px 18px; border-radius: 15px; background: linear-gradient(120deg, #103f34, #1b6350); color: #fff; }
.scholarship-award::before { content: ''; position: absolute; z-index: -1; inset: 0; background: repeating-radial-gradient(circle at 107% -10%, transparent 0 16px, #a6ebcf27 17px 18px, transparent 19px 28px); }
.scholarship-award > span { color: #c7efe0; font-size: .71rem; font-weight: 750; letter-spacing: .085em; text-transform: uppercase; }
.scholarship-award strong { font-size: clamp(1.14rem, 1.85vw, 1.65rem); line-height: 1.25; overflow-wrap: anywhere; }
.scholarship-award small { color: #d5f0e6; font-size: .75rem; }
.scholarship-actions { display: flex; flex-wrap: wrap; gap: 8px; padding-top: 13px; border-top: 1px solid #e5f0ea; }
.scholarship-details-button { display: inline-flex; align-items: center; gap: 7px; }
.scholarship-details-button svg { width: 15px; height: 15px; flex: none; }
.scholarship-details-button[aria-expanded='true'] svg { rotate: 180deg; }
.scholarship-rules { min-width: 0; padding: 12px; border: 1px solid #dfede5; border-radius: 12px; background: #f9fcfa; }
@media (prefers-reduced-motion: no-preference) {
  .scholarship-medal svg { animation: scholarship-medal-float 4.6s ease-in-out infinite; }
  .scholarship-details-button svg { transition: rotate .2s ease; }
  .scholarship-rules { animation: planning-enter .24s ease-out both; }
}
@keyframes scholarship-medal-float { 0%, 100% { translate: 0 1px; rotate: -4deg; } 50% { translate: 0 -2px; rotate: 4deg; } }
@media (max-width: 680px) {
  .scholarship-result-main { grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .scholarship-medal { width: 44px; }
  .scholarship-medal svg { width: 21px; height: 21px; }
}
</style>
