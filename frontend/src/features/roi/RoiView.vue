<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { catalog } from '../../services/api/catalog'
import { finance } from '../../services/api/finance'
import { isApiError } from '../../services/api/client'
import { useAsync } from '../../composables/useAsync'
import { useAuthStore } from '../../stores/auth'
import { useUiStore } from '../../stores/ui'
import { formatDateTime, formatMoney, humanize } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import PlanningHero from '../../components/PlanningHero.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import type { RoiScenario } from '../../types/api'

const auth = useAuthStore()
const ui = useUiStore()

// ------------------------------------------------- public: career evidence search

const outcomeQuery = reactive({ field: '', country: '' })
const outcomes = useAsync(
  () =>
    catalog.outcomesSearch({
      field: outcomeQuery.field.trim() || undefined,
      country: outcomeQuery.country.trim().toUpperCase() || undefined,
      page: 1,
    }),
  { immediate: true },
)
const countriesState = useAsync(() => catalog.countries(), { immediate: true })
const fieldsState = useAsync(() => catalog.fields(), { immediate: true })
watch(outcomeQuery, () => void outcomes.run())
const isDemoOutcome = (note: string | null) => /^synthetic demo fixture\b/i.test(note ?? '')

// ------------------------------------------------- authed: scenario builder

const form = reactive({
  name: '',
  program_id: '',
  currency: 'INR',
  education_cost: '',
  expected_annual_income: '',
  annual_expenses: '',
  employment_delay_months: '0',
})

const fieldErrors = ref<Record<string, string>>({})
const serverError = ref('')
const pending = ref(false)
const result = ref<RoiScenario | null>(null)

const saved = useAsync(() => (auth.isAuthenticated ? finance.rois() : Promise.resolve(null)), {
  immediate: true,
})

function validate(): boolean {
  const errors: Record<string, string> = {}
  const cost = Number(form.education_cost)
  const income = Number(form.expected_annual_income)
  const expenses = form.annual_expenses === '' ? null : Number(form.annual_expenses)
  const delay = Number(form.employment_delay_months)
  if (form.education_cost === '' || Number.isNaN(cost) || cost < 0)
    errors.education_cost = 'Enter the education cost (0 if already paid).'
  if (form.expected_annual_income === '' || Number.isNaN(income) || income < 0)
    errors.expected_annual_income = 'Enter your expected annual income after graduation.'
  if (expenses !== null && (Number.isNaN(expenses) || expenses < 0))
    errors.annual_expenses = 'Annual expenses must be zero or more.'
  if (Number.isNaN(delay) || delay < 0 || delay > 120)
    errors.employment_delay_months = 'Delay must be 0-120 months.'
  fieldErrors.value = errors
  return Object.keys(errors).length === 0
}

async function compute() {
  if (pending.value || !validate()) return
  pending.value = true
  serverError.value = ''
  try {
    const scenario = await finance.createRoi({
      name: form.name || 'My ROI scenario',
      program_id: form.program_id || null,
      currency: form.currency,
      education_cost: Number(form.education_cost),
      expected_annual_income: Number(form.expected_annual_income),
      annual_expenses: form.annual_expenses === '' ? null : Number(form.annual_expenses),
      employment_delay_months: Number(form.employment_delay_months),
    })
    result.value = scenario
    await saved.run()
  } catch (err) {
    if (isApiError(err)) {
      serverError.value = err.message
      const next: Record<string, string> = {}
      for (const detail of err.details) {
        if (detail.field) next[detail.field] = detail.message
      }
      fieldErrors.value = next
    } else {
      serverError.value = 'Could not compute the scenario. Check your connection and try again.'
    }
  } finally {
    pending.value = false
  }
}

function loadSaved(scenario: RoiScenario) {
  form.name = scenario.name
  form.program_id = scenario.program_id ?? ''
  form.currency = scenario.currency
  form.education_cost = scenario.inputs.education_cost !== null ? String(scenario.inputs.education_cost) : ''
  form.expected_annual_income =
    scenario.inputs.expected_annual_income !== null ? String(scenario.inputs.expected_annual_income) : ''
  form.annual_expenses = scenario.inputs.annual_expenses !== null ? String(scenario.inputs.annual_expenses) : ''
  form.employment_delay_months = String(scenario.inputs.employment_delay_months)
  result.value = scenario
}

async function removeSaved(id: string) {
  try {
    await finance.deleteRoi(id)
    ui.push('Scenario deleted.', 'success')
    if (result.value?.id === id) result.value = null
    await saved.run()
  } catch (err) {
    ui.pushError(err)
  }
}

const paybackText = computed(() => {
  const r = result.value?.results
  if (!r) return ''
  if (r.payback_months === null) {
    return r.payback_status === 'no_positive_surplus'
      ? 'No positive surplus - with these assumptions the degree never pays back within the model.'
      : 'Unknown - required inputs are missing, so no payback is computed (never a fabricated number).'
  }
  const years = Math.floor(r.payback_months / 12)
  const months = r.payback_months % 12
  return `${r.payback_months} months (${years ? `${years} yr ` : ''}${months} mo) after graduation`
})

const paybackTone = computed(() => {
  const r = result.value?.results
  if (!r) return 'neutral'
  if (r.payback_months === null) return r.payback_status === 'no_positive_surplus' ? 'danger' : 'warn'
  return r.payback_months <= 120 ? 'ok' : 'warn'
})
</script>

<template>
  <div class="planning-workspace">
    <PlanningHero
      variant="career"
      title="Career evidence and ROI"
      description="Explore career outcomes and model how long it might take to recover your education costs. Your payback scenario uses your own assumptions, not a salary prediction."
      :tags="['Career outcomes', 'Payback scenarios', 'Sample and scope']"
    />

    <div class="planning-note">
      <p><strong>Illustration, not financial advice.</strong> Payback depends on your cost, income, and expense assumptions. Career outcomes describe groups, not what an individual will earn.</p>
    </div>

    <!-- scenario builder -->
    <div v-if="auth.isAuthenticated" class="roi-scenario-layout planning-enter">
    <section class="card planning-panel">
      <span class="planning-kicker">Scenario builder</span>
      <h2>Model a scenario</h2>
      <p class="planning-help">Enter your own costs and income assumptions to see what this degree might take to pay back.</p>
      <div v-if="serverError" class="error-summary" role="alert">{{ serverError }}</div>
      <div class="planning-fields roi-scenario-fields">
        <div class="field">
          <label for="roi-name">Scenario name <span class="muted">(optional)</span></label>
          <input id="roi-name" v-model="form.name" type="text" placeholder="MSc Data Science, 2 years" />
        </div>
        <div class="field">
          <label for="roi-currency">Currency</label>
          <select id="roi-currency" v-model="form.currency">
            <option v-for="code in ['INR', 'USD', 'EUR', 'GBP', 'AUD', 'CAD']" :key="code" :value="code">{{ code }}</option>
          </select>
        </div>
        <div class="field">
          <label for="roi-cost">Education cost <span class="muted">(required)</span></label>
          <input id="roi-cost" v-model="form.education_cost" type="number" min="0" step="any" :aria-invalid="Boolean(fieldErrors.education_cost)" />
          <span v-if="fieldErrors.education_cost" class="field-error">{{ fieldErrors.education_cost }}</span>
        </div>
        <div class="field">
          <label for="roi-income">Expected annual income <span class="muted">(required)</span></label>
          <input id="roi-income" v-model="form.expected_annual_income" type="number" min="0" step="any" :aria-invalid="Boolean(fieldErrors.expected_annual_income)" />
          <span v-if="fieldErrors.expected_annual_income" class="field-error">{{ fieldErrors.expected_annual_income }}</span>
        </div>
        <div class="field">
          <label for="roi-expenses">Annual expenses <span class="muted">(optional)</span></label>
          <input id="roi-expenses" v-model="form.annual_expenses" type="number" min="0" step="any" :aria-invalid="Boolean(fieldErrors.annual_expenses)" />
          <span v-if="fieldErrors.annual_expenses" class="field-error">{{ fieldErrors.annual_expenses }}</span>
        </div>
        <div class="field">
          <label for="roi-delay">Employment delay (months)</label>
          <input id="roi-delay" v-model="form.employment_delay_months" type="number" min="0" max="120" :aria-invalid="Boolean(fieldErrors.employment_delay_months)" />
          <span v-if="fieldErrors.employment_delay_months" class="field-error">{{ fieldErrors.employment_delay_months }}</span>
        </div>
        <div class="field planning-field-wide">
          <label for="roi-program">Programme link <span class="muted">(optional)</span></label>
          <input id="roi-program" v-model="form.program_id" type="text" placeholder="Paste a programme ID from its detail page" />
          <span class="help">Linking a programme ties the scenario to that catalogue entry’s evidence.</span>
        </div>
      </div>
      <div class="planning-actions">
        <button class="btn btn-primary" type="button" :disabled="pending" @click="compute">
          {{ pending ? 'Computing…' : 'Compute payback' }}
        </button>
        <p class="small muted">Saves the scenario to your account.</p>
      </div>
    </section>

    <!-- result -->
    <section v-if="result" class="card planning-panel planning-panel--metric planning-enter">
      <span class="planning-kicker">Payback snapshot</span>
      <div class="row-between">
        <h2 style="margin: 0">{{ result.name }}</h2>
        <div class="row">
          <StatusBadge :status="result.results.payback_status" :label="humanize(result.results.payback_status)" />
          <span class="badge badge-neutral">{{ result.scope }}</span>
        </div>
      </div>
      <p :class="['banner', paybackTone === 'danger' ? 'banner-danger' : paybackTone === 'warn' ? 'banner-warn' : 'banner-info']" style="margin: 10px 0">
        <strong>Payback:</strong> {{ paybackText }}
      </p>
      <dl class="kv">
        <dt>Monthly surplus</dt>
        <dd>
          <template v-if="result.results.monthly_surplus !== null && result.results.monthly_surplus !== undefined">
            {{ formatMoney(result.results.monthly_surplus, result.currency) }}
          </template>
          <span v-else class="muted">Not available</span>
        </dd>
        <dt>Input provenance</dt>
        <dd>{{ humanize(result.input_provenance) }} (your assumptions, not sourced outcome data)</dd>
        <dt>Calculation version</dt>
        <dd class="mono">{{ result.calculation_version ?? 'unknown' }}</dd>
      </dl>
      <div v-if="result.results.warnings?.length" class="banner banner-warn" style="margin-top: 10px">
        <ul style="margin: 0; padding-left: 18px">
          <li v-for="warning in result.results.warnings" :key="warning" class="small mono">{{ warning }}</li>
        </ul>
      </div>
      <p class="small muted" style="margin-top: 10px">{{ result.disclaimer }}</p>
    </section>
    <details v-else class="roi-guide">
      <summary>How payback is estimated</summary>
      <ol class="planning-steps">
        <li><strong>Start with the cost of your degree</strong><span>Use your own estimate of what you’ll spend on your education.</span></li>
        <li><strong>Work out what’s left each month</strong><span>The model subtracts your expenses from your income and divides the difference by 12.</span></li>
        <li><strong>Allow for time before employment</strong><span>The estimate includes the delay you enter. If expenses meet or exceed income, no payback period is shown.</span></li>
      </ol>
    </details>
    </div>

    <aside v-else class="card planning-panel planning-panel--tint planning-enter">
      <div class="row-between">
        <div>
          <span class="planning-kicker">Personal planning</span>
          <h2>Try a payback scenario</h2>
          <p class="planning-help">Log in to model a degree using your own budget and income. Career outcome evidence is available to everyone.</p>
        </div>
        <RouterLink class="btn" :to="{ path: '/login', query: { redirect: '/roi' } }">Log in to model payback</RouterLink>
      </div>
    </aside>

    <!-- saved scenarios -->
    <section v-if="auth.isAuthenticated" class="card planning-panel stack">
      <h2>Saved scenarios</h2>
      <AsyncState
        :loading="saved.loading.value"
        :error="saved.error.value"
        :empty="!saved.data.value?.items.length"
        empty-title="No saved scenarios yet"
        empty-hint="Compute one above - it will be stored with your assumptions for later comparison."
        @retry="saved.run"
      >
        <div v-if="saved.data.value?.items.length" class="stack-sm">
          <div v-for="scenario in saved.data.value.items" :key="scenario.id" class="card row-between planning-lift">
            <div>
              <strong>{{ scenario.name }}</strong>
              <div class="small muted">
                cost {{ scenario.inputs.education_cost ?? 'unknown' }} · income
                {{ scenario.inputs.expected_annual_income ?? 'unknown' }} {{ scenario.currency }}
                <template v-if="scenario.results.payback_months !== null">
                  · payback {{ scenario.results.payback_months }} months</template
                ><template v-else> · payback {{ humanize(scenario.results.payback_status) }}</template>
                <template v-if="scenario.created_at"> · {{ formatDateTime(scenario.created_at) }}</template>
              </div>
            </div>
            <div class="row">
              <button class="btn btn-sm" type="button" @click="loadSaved(scenario)">Open</button>
              <button class="btn btn-sm btn-quiet" type="button" @click="removeSaved(scenario.id)">Delete</button>
            </div>
          </div>
        </div>
      </AsyncState>
    </section>

    <!-- public evidence search -->
    <section class="card planning-panel planning-table planning-enter" aria-labelledby="career-evidence-heading">
      <span class="planning-kicker">Explore the evidence</span>
      <h2 id="career-evidence-heading">Career outcome evidence</h2>
      <p class="planning-help">Filter by field or country. Check who was measured, when, and how large the sample was before comparing results.</p>
      <div class="stack">
        <div class="planning-fields">
          <div class="field" style="margin-bottom: 0">
            <label for="outcome-field">Field</label>
            <select id="outcome-field" v-model="outcomeQuery.field">
              <option value="">Any field</option>
              <option v-for="field in fieldsState.data.value?.items ?? []" :key="field.key" :value="field.key">{{ field.display_name }}</option>
            </select>
          </div>
          <div class="field" style="margin-bottom: 0">
            <label for="outcome-country">Country</label>
            <select id="outcome-country" v-model="outcomeQuery.country">
              <option value="">Any country</option>
              <option v-for="country in countriesState.data.value?.items ?? []" :key="country.code" :value="country.code">
                {{ country.name }}
              </option>
            </select>
          </div>
        </div>
      <AsyncState
        :loading="outcomes.loading.value"
        :error="outcomes.error.value"
        :empty="!outcomes.data.value?.items.length"
        empty-title="No outcome evidence matches"
        empty-hint="Try a broader field or clear the country filter."
        @retry="outcomes.run"
      >
        <div v-if="outcomes.data.value" class="stack">
          <p class="planning-note">Only programme-level evidence describes a specific programme. Country, field, and institution figures aren’t programme outcomes.</p>
          <div class="table-wrap">
            <table class="data">
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>Value</th>
                  <th>Cohort</th>
                  <th>Sample</th>
                  <th>Scope</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="metric in outcomes.data.value.items" :key="metric.id">
                  <td>{{ humanize(metric.metric_key) }}</td>
                  <td>
                    <strong>{{ metric.metric_value }}{{ metric.metric_unit === '%' ? '%' : ` ${metric.metric_unit}` }}</strong>
                    <span v-if="metric.currency" class="small muted"> {{ metric.currency }}</span>
                  </td>
                  <td class="small">{{ metric.cohort_label ?? '—' }}{{ metric.cohort_year ? ` (${metric.cohort_year})` : '' }}</td>
                  <td class="small">{{ metric.sample_size ?? 'unknown' }}</td>
                  <td class="small">{{ metric.population_scope }}<span v-if="metric.methodology_note"> - {{ metric.methodology_note }}</span></td>
                  <td>
                    <span v-if="isDemoOutcome(metric.methodology_note)" class="badge badge-neutral">Fictional demo</span>
                    <StatusBadge v-else :status="metric.status" />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </AsyncState>
      </div>
    </section>
  </div>
</template>

<style scoped>
.roi-scenario-layout { display: grid; gap: 12px; min-width: 0; }
.roi-scenario-fields { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.roi-guide { min-width: 0; border: 1px solid var(--plan-line); border-radius: 14px; background: #edf8f3; color: var(--plan-ink); }
.roi-guide summary { padding: 13px 17px; cursor: pointer; font-size: .88rem; font-weight: 750; border-radius: inherit; }
.roi-guide .planning-steps { padding: 4px 17px 16px; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
@media (max-width: 840px) {
  .roi-scenario-fields { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .roi-guide .planning-steps { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 580px) {
  .roi-scenario-fields { grid-template-columns: minmax(0, 1fr); }
}
</style>
