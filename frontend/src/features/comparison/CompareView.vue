<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { library } from '../../services/api/account'
import { isApiError } from '../../services/api/client'
import { useAsync } from '../../composables/useAsync'
import { useCompareStore } from '../../stores/compare'
import { useUiStore } from '../../stores/ui'
import { humanize } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import MoneyCell from '../../components/MoneyCell.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import WorkspaceHero from '../../components/WorkspaceHero.vue'
import { withoutDemoSuffix } from '../../utils/programmeDisplay'
import { COMPARE_LIMIT } from '../../stores/compare'
import type { CompareItem } from '../../types/api'

const route = useRoute()
const router = useRouter()
const compare = useCompareStore()
const ui = useUiStore()

// allow ?ids=a,b,c deep links (shareable comparison sets)
watch(
  () => route.query.ids,
  (raw) => {
    if (typeof raw !== 'string' || !raw) return
    const ids = raw.split(',').map((s) => s.trim()).filter(Boolean)
    if (ids.length && ids.join(',') !== compare.ids.join(',')) {
      compare.setEntries(ids.map((id) => compare.entries.find((entry) => entry.id === id) ?? { id }))
    }
  },
  { immediate: true },
)

const selectedIds = computed(() => compare.ids)

const results = useAsync(
  () => (selectedIds.value.length >= 2 ? library.compare(selectedIds.value) : Promise.resolve(null)),
  { immediate: true },
)

watch(selectedIds, (ids) => {
  void router.replace({ query: ids.length ? { ids: ids.join(',') } : {} })
  void results.run()
})

const items = computed<CompareItem[]>(() => results.data.value?.items ?? [])
const tooFew = computed(() => selectedIds.value.length < 2)

// ---------------------------------------------------------------- saved comparisons

const savedComparisons = useAsync(() => library.comparisons(), { immediate: true })
const saving = ref(false)
const saveTitle = ref('')

async function saveComparison() {
  if (saving.value || selectedIds.value.length < 2) return
  saving.value = true
  try {
    await library.createComparison(selectedIds.value, saveTitle.value || 'My comparison')
    ui.push('Comparison saved to your account.', 'success')
    saveTitle.value = ''
    await savedComparisons.run()
  } catch (err) {
    if (isApiError(err) && err.status === 401) {
      void router.push({ path: '/login', query: { redirect: '/compare' } })
      return
    }
    ui.pushError(err)
  } finally {
    saving.value = false
  }
}

async function removeComparison(id: string) {
  try {
    await library.deleteComparison(id)
    ui.push('Saved comparison deleted.', 'success')
    await savedComparisons.run()
  } catch (err) {
    ui.pushError(err)
  }
}

// ---------------------------------------------------------------- attribute rows

interface Row {
  label: string
  render: (item: CompareItem) => string | { component: 'money'; cell: CompareItem['tuition'] } | { component: 'status'; status: string | null; fallback: string }
}

const rows: Row[] = [
  { label: 'Programme', render: (i) => i.name },
  { label: 'University', render: (i) => i.university },
  { label: 'Country', render: (i) => i.country_code },
  { label: 'Degree level', render: (i) => humanize(i.degree_level) },
  { label: 'Duration', render: (i) => (i.duration_months ? `${i.duration_months} months` : 'Not available') },
  { label: 'Language', render: (i) => humanize(i.language) },
  {
    label: 'Tuition',
    render: (i) => ({ component: 'money', cell: i.tuition }),
  },
  {
    label: 'Nearest deadline',
    render: (i) => (i.nearest_deadline ? new Date(i.nearest_deadline).toLocaleDateString() : 'Not published'),
  },
  {
    label: 'Requirements (published)',
    render: (i) => i.is_demo ? 'No verified requirements (fictional demo)' : `${i.requirements_total} total, ${i.requirements_unverified} unverified`,
  },
  { label: 'Recognition', render: (i) => humanize(i.recognition_status) },
  {
    label: 'Eligibility vs your profile',
    render: (i) => ({ component: 'status', status: i.eligibility_status, fallback: 'Not evaluated - run a shortlist first' }),
  },
  {
    label: 'Data confidence',
    render: (i) => ({ component: 'status', status: i.data_quality.status, fallback: 'Unknown' }),
  },
]
</script>

<template>
  <div class="stack compare-workspace">
    <WorkspaceHero eyebrow="Decision tools" title="Compare programmes" description="See tuition, deadlines and requirements side by side. Costs stay in their original currency and period; missing values are never shown as zero.">
      <template #meta><span>{{ selectedIds.length }} of {{ COMPARE_LIMIT }} selected</span></template>
      <template #actions><RouterLink to="/saved" class="btn">Open saved programmes →</RouterLink></template>
    </WorkspaceHero>

    <!-- tray controls -->
    <section class="compare-selection-panel" aria-label="Selected programmes">
      <div class="row-between">
        <h2>Selected programmes</h2>
        <button v-if="selectedIds.length" class="btn btn-sm" type="button" @click="compare.clear()">
          Clear all
        </button>
      </div>
      <ul v-if="compare.entries.length" class="row compare-selection">
        <li v-for="entry in compare.entries" :key="entry.id" class="chip badge badge-neutral">
          {{ entry.label ?? `Program ${entry.id.slice(0, 8)}…` }}
          <button
            type="button"
            :aria-label="`Remove ${entry.label ?? 'program'} from comparison`"
            style="border: none; background: none; cursor: pointer"
            @click="compare.remove(entry.id)"
          >
            ×
          </button>
        </li>
      </ul>
      <div v-if="tooFew" class="compare-start">
        <div class="compare-start-icon" aria-hidden="true">⇄</div>
        <div>
          <h3>{{ selectedIds.length ? 'Add one more programme' : 'Start with two programmes' }}</h3>
          <p>Use the Compare button on a programme card. You can compare up to {{ COMPARE_LIMIT }} together.</p>
        </div>
        <RouterLink to="/discover" class="btn btn-primary">Explore programmes →</RouterLink>
      </div>
    </section>

    <AsyncState
      v-if="!tooFew"
      :loading="results.loading.value"
      :error="results.error.value"
      :empty="!items.length"
      :hide-empty="tooFew"
      empty-title="Nothing to compare yet"
      empty-hint="Add programmes using the Compare button on any card."
      @retry="results.run"
    >
      <div v-if="items.length" class="stack">
        <div class="table-wrap compare-table" tabindex="0" role="region" aria-label="Programme comparison">
          <table class="data">
            <thead>
              <tr>
                <th scope="col">Attribute</th>
                <th v-for="item in items" :key="item.program_id" scope="col">
                  <RouterLink :to="`/programs/${item.program_id}${item.is_demo ? '?demo=1' : ''}`">{{ item.is_demo ? withoutDemoSuffix(item.name) : item.name }}</RouterLink>
                  <small v-if="item.is_demo" class="small muted">Fictional demo · costs and eligibility are unverified</small>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in rows" :key="row.label">
                <th scope="row" style="background: var(--bg)">{{ row.label }}</th>
                <td v-for="item in items" :key="item.program_id + row.label">
                  <template v-if="typeof row.render(item) === 'string'">
                    {{ row.render(item) }}
                  </template>
                  <template v-else-if="'component' in (row.render(item) as object) && (row.render(item) as { component: string }).component === 'money'">
                    <MoneyCell :cell="(row.render(item) as { cell: CompareItem['tuition'] }).cell" compact />
                  </template>
                  <template v-else>
                    <StatusBadge
                      :status="(row.render(item) as { status: string | null }).status"
                      :label="!(row.render(item) as { status: string | null }).status ? (row.render(item) as { fallback: string }).fallback : undefined"
                    />
                  </template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- save -->
        <section class="card">
          <h2>Save this comparison</h2>
          <div class="row">
            <input
              v-model="saveTitle"
              type="text"
              placeholder="Comparison title (optional)"
              aria-label="Comparison title"
              style="max-width: 320px"
            />
            <button class="btn btn-primary" type="button" :disabled="saving" @click="saveComparison">
              {{ saving ? 'Saving…' : 'Save comparison' }}
            </button>
          </div>
          <p class="small muted" style="margin: 6px 0 0">
            Saved comparisons are private to your account and can be reopened later.
          </p>
        </section>
      </div>
    </AsyncState>

    <!-- saved comparisons list -->
    <section v-if="savedComparisons.data.value?.items.length" class="stack">
      <h2>Saved comparisons</h2>
      <div v-for="comparison in savedComparisons.data.value.items" :key="comparison.id" class="card row-between">
        <div>
          <strong>{{ comparison.title }}</strong>
          <div class="small muted">{{ comparison.program_ids.length }} programmes</div>
        </div>
        <div class="row">
          <button
            class="btn btn-sm"
            type="button"
            @click="compare.setEntries(comparison.program_ids.map((id) => ({ id }))); router.push('/compare')"
          >
            Open
          </button>
          <button class="btn btn-sm btn-quiet" type="button" @click="removeComparison(comparison.id)">
            Delete
          </button>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.compare-workspace { width: min(100%, 1480px); margin-inline: auto; gap: 19px; }
.compare-selection-panel, .compare-table { padding: clamp(15px, 2vw, 24px); border: 1px solid #d7e7df; border-radius: 16px; background: #fff; }
.compare-selection-panel { display: grid; gap: 12px; }
.compare-selection-panel h2 { margin: 0; font-size: 1rem; }
.compare-selection { list-style: none; padding: 0; margin: 10px 0 0; }
.compare-selection li { white-space: normal; overflow-wrap: anywhere; }
.compare-start { display: flex; align-items: center; flex-wrap: wrap; gap: 12px 16px; padding: 15px; border: 1px dashed #c8e3d4; border-radius: 11px; background: #f3faf6; }
.compare-start-icon { display: grid; place-items: center; flex: 0 0 42px; height: 42px; border-radius: 11px; background: #dff3e8; color: #14664c; font-size: 1.4rem; font-weight: 780; }
.compare-start > div:nth-child(2) { flex: 1 1 220px; }
.compare-start h3 { margin: 0 0 3px; font-size: .96rem; }
.compare-start p { margin: 0; color: #4f6e61; font-size: .81rem; }
.compare-table { padding: 0; overflow-x: auto; }
.compare-table th, .compare-table td { min-width: 145px; vertical-align: top; }
.compare-table thead th { min-width: 175px; background: #edf7f1; }
.compare-table thead small { display: block; margin-top: 5px; }
.compare-table tbody tr:nth-child(even) td { background: #f8fbf9; }
.compare-table th:first-child { position: sticky; inset-inline-start: 0; }
</style>
