<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { profile as profileApi, recommendations } from '../../services/api/account'
import { isApiError } from '../../services/api/client'
import { useAsync } from '../../composables/useAsync'
import { useUiStore } from '../../stores/ui'
import { formatDateTime, formatNumber, humanize } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import PaginationBar from '../../components/PaginationBar.vue'
import WorkspaceHero from '../../components/WorkspaceHero.vue'

const router = useRouter()
const ui = useUiStore()

const runsState = useAsync(() => recommendations.listRuns(), { immediate: true })
const profileState = useAsync(() => profileApi.completeness(), { immediate: true })

const needsProfile = computed(() => profileState.data.value?.required_complete === false)
const runs = computed(() => runsState.data.value?.items ?? [])
const page = ref(1)
const pageSize = 8
const visibleRuns = computed(() => runs.value.slice((page.value - 1) * pageSize, page.value * pageSize))

const creating = ref(false)

async function createRun() {
  if (creating.value) return
  creating.value = true
  try {
    const run = await recommendations.createRun()
    void router.push(`/shortlist/${run.run_id}`)
  } catch (err) {
    if (isApiError(err) && err.status === 401) {
      void router.push({ path: '/login', query: { redirect: '/shortlist' } })
      return
    }
    ui.pushError(err)
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <div class="stack history-page">
    <WorkspaceHero eyebrow="Your study plans" title="Your shortlists" description="Revisit previous matches or build a fresh shortlist from your current profile. New shortlists don’t replace older results.">
      <template v-if="runs.length" #meta><span>{{ runs.length.toLocaleString() }} saved {{ runs.length === 1 ? 'shortlist' : 'shortlists' }}</span></template>
      <template #actions>
        <button class="btn" type="button" :disabled="creating" @click="createRun">{{ creating ? 'Generating…' : '＋ New shortlist' }}</button>
      </template>
    </WorkspaceHero>

    <div v-if="needsProfile" class="banner banner-warn">
      Your profile is missing required answers - a run now would leave gaps in eligibility and cost
      results. <RouterLink to="/onboarding">Finish onboarding</RouterLink> for better output.
    </div>

    <AsyncState
      :loading="runsState.loading.value"
      :error="runsState.error.value"
      :empty="!runsState.data.value?.items.length"
      empty-title="No shortlist runs yet"
      empty-hint="Generate a run to see Ambitious, Target and Safer-fit groups with explanations."
      @retry="runsState.run"
    >
      <section v-if="runs.length" class="history-panel" aria-labelledby="history-heading">
        <h2 id="history-heading">Shortlist history</h2>
        <RouterLink
          v-for="run in visibleRuns"
          :key="run.run_id"
          :to="`/shortlist/${run.run_id}`"
          class="history-item"
          :class="{ 'history-latest': run.run_id === runs[0]?.run_id }"
        >
          <div class="history-copy">
            <span class="history-meta">
              <span v-if="run.run_id === runs[0]?.run_id" class="history-latest-label">Latest</span>
              {{ run.status === 'succeeded' ? 'Completed' : humanize(run.status) }}
            </span>
            <strong>{{ formatDateTime(run.created_at) || 'Date unavailable' }}</strong>
            <small>Matching criteria: {{ run.ruleset_version ?? 'Not recorded' }}</small>
          </div>
          <div v-if="run.result_summary" class="history-tiers">
            <span v-for="(count, tier) in run.result_summary" :key="tier"><strong>{{ formatNumber(count, 0) }}</strong> {{ tier === 'safer_fit' ? 'Safer fit' : humanize(tier) }}</span>
          </div>
          <span class="history-open">View shortlist <span aria-hidden="true">→</span></span>
        </RouterLink>
        <PaginationBar v-if="runs.length > pageSize" v-model:page="page" :page-size="pageSize"
          :total-items="runs.length" :total-pages="Math.ceil(runs.length / pageSize)" />
      </section>
    </AsyncState>
  </div>
</template>

<style scoped>
.history-page { width: min(100%, 1360px); margin-inline: auto; gap: 18px; }
.history-panel { display: grid; gap: 8px; padding: clamp(14px, 2vw, 22px); border: 1px solid #d6e8df; border-radius: 16px; background: #fff; }
.history-panel h2 { margin: 0 0 5px; font-size: 1.05rem; }
.history-item { display: grid; grid-template-columns: minmax(155px, 1fr) auto auto; align-items: center; gap: 12px 22px; padding: 13px 14px; border: 1px solid #e1ebe5; border-radius: 11px; color: #214c3d; }
.history-item:hover { background: #f3faf6; border-color: #a9d6bf; text-decoration: none; }
.history-latest { background: #edf8f2; border-color: #c5e4d3; }
.history-copy { display: grid; gap: 4px; }
.history-meta, .history-copy small { color: #4d6e60; font-size: .74rem; }
.history-latest-label { display: inline-block; margin-inline-end: 5px; border-radius: 5px; padding: 1px 6px; background: #d6efe1; color: #185a42; font-weight: 740; }
.history-tiers { display: flex; flex-wrap: wrap; gap: 5px; }
.history-tiers span { padding: 4px 7px; border-radius: 6px; background: #eff5f1; font-size: .74rem; }
.history-open { justify-self: end; color: #1b664e; font-size: .77rem; font-weight: 730; white-space: nowrap; }
@media (max-width: 710px) {
  .history-item { grid-template-columns: minmax(0, 1fr) auto; }
  .history-tiers { grid-row: 2; grid-column: 1 / -1; }
}
</style>
