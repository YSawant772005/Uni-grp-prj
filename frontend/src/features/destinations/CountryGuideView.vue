<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { catalog } from '../../services/api/catalog'
import { useAsync } from '../../composables/useAsync'
import { formatDate, truncate } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import WorkspaceHero from '../../components/WorkspaceHero.vue'

const route = useRoute()
const code = computed(() => String(route.params.countryCode).toUpperCase())

const countryState = useAsync(() => catalog.country(code.value), { immediate: true })
watch(code, () => void countryState.run())

const country = computed(() => countryState.data.value)

/** A rule is stale when its last check is older than ~120 days. */
function isStale(lastChecked: string | null): boolean {
  if (!lastChecked) return true
  return Date.now() - new Date(lastChecked).getTime() > 120 * 24 * 60 * 60 * 1000
}
</script>

<template>
  <AsyncState
    :loading="countryState.loading.value"
    :error="countryState.error.value"
    :empty="!country"
    empty-title="Country guide not found"
    empty-hint="Check the country code or browse all destinations."
    @retry="countryState.run"
  >
    <template #empty-action>
      <RouterLink to="/destinations" class="btn">All destinations</RouterLink>
    </template>

    <div v-if="country" class="stack">
      <RouterLink to="/destinations">← All destinations</RouterLink>
      <WorkspaceHero
        eyebrow="Destination guide"
        :title="`Studying in ${country.name}`"
        description="Find programmes, check entry and visa requirements, and build a budget before you apply."
      >
        <template v-if="country.region" #meta><span>{{ country.region }}</span></template>
        <template #actions>
          <RouterLink class="btn" :to="{ path: '/discover', query: { country: country.code } }">
            Browse programmes
          </RouterLink>
        </template>
      </WorkspaceHero>

      <section class="card stack-sm" aria-labelledby="planning-heading">
        <h2 id="planning-heading">Plan your studies in {{ country.name }}</h2>
        <p class="muted">This checklist is a starting point, not a statement of local requirements.</p>
        <ol class="guide-checklist">
          <li>
            <h3>Choose a recognised programme</h3>
            <p>Check recognition with the national education authority and confirm deadlines, teaching language, and application documents on the university’s website. Demo listings are fictional.</p>
          </li>
          <li>
            <h3>Check visas and work permissions</h3>
            <p>Ask the destination’s immigration authority or embassy which rules apply to your citizenship and programme. Check student visas, work during study, and post-study options separately.</p>
          </li>
          <li>
            <h3>Build a budget before applying</h3>
            <p>Check tuition and deposits with the university. Add current rent, food, transport, insurance, and travel costs. Don’t rely on part-time work to cover your budget.</p>
          </li>
        </ol>
      </section>

      <section class="card stack-sm" aria-labelledby="sources-heading">
        <h2 id="sources-heading">Where to check</h2>
        <p v-if="!country.official_study_url || !country.official_immigration_url" class="muted">
          <template v-if="!country.official_study_url && !country.official_immigration_url">
            We haven’t recorded a national study or immigration portal for {{ country.name }} yet.
            Start with the university’s international office and the destination’s embassy or consulate.
          </template>
          <template v-else-if="!country.official_study_url">
            We haven’t recorded a national study portal yet. Start with the university’s international office.
          </template>
          <template v-else>
            We haven’t recorded a national immigration portal yet. Check with the destination’s embassy or consulate.
          </template>
        </p>
        <div class="row guide-links">
          <a
            v-if="country.official_study_url"
            class="btn btn-sm"
            :href="country.official_study_url"
            target="_blank"
            rel="noopener noreferrer"
          >Official study portal ↗</a>
          <a
            v-if="country.official_immigration_url"
            class="btn btn-sm btn-quiet"
            :href="country.official_immigration_url"
            target="_blank"
            rel="noopener noreferrer"
          >Immigration authority ↗</a>
          <a class="btn btn-sm btn-quiet" href="https://databrowser.uis.unesco.org/" target="_blank" rel="noopener noreferrer">
            UNESCO education statistics ↗
          </a>
        </div>
        <p class="muted small">UNESCO provides education statistics, not admissions or visa rules.</p>
      </section>

      <!-- official rules -->
      <section class="card">
        <h2>Official rules (study & post-study work)</h2>
        <p class="muted small" style="margin-top: 0">
          Each rule links its government source and shows when it was last checked. Rules change -
          always confirm on the official page before making decisions.
        </p>
        <div v-if="country.official_rules.length" class="table-wrap">
          <table class="data">
            <thead>
              <tr>
                <th>Rule</th>
                <th>Summary</th>
                <th>Effective</th>
                <th>Last checked</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rule in country.official_rules" :key="rule.id">
                <td>
                  <a v-if="rule.official_url" :href="rule.official_url" target="_blank" rel="noopener noreferrer">
                    {{ rule.title }}
                  </a>
                  <template v-else>{{ rule.title }}</template>
                  <div><span class="badge badge-neutral">{{ rule.rule_type }}</span></div>
                </td>
                <td class="small">{{ rule.summary ? truncate(rule.summary, 220) : '—' }}</td>
                <td class="small">
                  {{ rule.effective_from ? formatDate(rule.effective_from) : '—' }}
                  <template v-if="rule.effective_to"> → {{ formatDate(rule.effective_to) }}</template>
                </td>
                <td class="small">
                  <div class="row">
                    <StatusBadge :status="isStale(rule.last_checked_at) ? 'stale' : 'fresh'" />
                    <span>{{ rule.last_checked_at ? formatDate(rule.last_checked_at) : 'never' }}</span>
                  </div>
                  <span v-if="rule.freshness_note" class="small muted">{{ rule.freshness_note }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="muted">No country-specific rules are documented here yet. This does not mean that a visa or work permit is not required.</p>
      </section>

      <!-- cities -->
      <section class="card">
        <h2>Cities</h2>
        <div v-if="country.cities.length" class="grid">
          <article v-for="city in country.cities" :key="city.id" class="card card-flat">
            <RouterLink :to="`/destinations/${country.code}/${city.slug}`">
              <h3 style="margin: 0">{{ city.name }}</h3>
            </RouterLink>
            <p v-if="city.admin_region" class="small muted" style="margin: 0">{{ city.admin_region }}</p>
            <RouterLink class="btn btn-sm" :to="`/destinations/${country.code}/${city.slug}`">
              Living costs & details
            </RouterLink>
          </article>
        </div>
        <p v-else class="muted">
          No city profiles are recorded yet. For budgeting, ask your university for local estimates and compare them with current housing and transport prices.
        </p>
      </section>
    </div>
  </AsyncState>
</template>

<style scoped>
.guide-checklist { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); gap: 12px; padding: 0; margin: 0; list-style: none; counter-reset: study-step; }
.guide-checklist li { counter-increment: study-step; padding: 16px; border: 1px solid #dbece3; border-radius: 14px; background: #f4faf7; }
.guide-checklist li::before { content: counter(study-step, decimal-leading-zero); color: #086b50; font-weight: 800; font-size: .8rem; }
.guide-checklist h3 { margin: 5px 0 6px; font-size: 1rem; }
.guide-checklist p { margin: 0; color: #4e695f; font-size: .87rem; line-height: 1.55; }
.guide-links { flex-wrap: wrap; }
</style>
