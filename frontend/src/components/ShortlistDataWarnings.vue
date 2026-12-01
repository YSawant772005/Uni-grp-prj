<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ warnings: string[]; demo?: boolean }>()
const noticeTitle = computed(() => props.demo ? 'Fictional university data.' : 'About your shortlist.')
const noticeText = computed(() => props.demo
  ? 'These are not real university offers. Fees, facilities and fit scores are illustrative. A fit score isn’t an admission chance.'
  : 'Fit scores show how programmes compare with your preferences. They aren’t admission chances.')

type WarningDetail = { code: string; title: string; detail: string; category: 'Costs' | 'Outcomes' | 'Matching' | 'Other' }
const captions: Record<string, Omit<WarningDetail, 'code'>> = {
  affordability_unavailable: { title: 'Budget fit cannot be calculated', detail: 'A complete total in your chosen currency is not available yet.', category: 'Costs' },
  living_unknown: { title: 'Living expenses are missing', detail: 'No verified living-cost figures are available for some programmes. Unknown costs are never counted as zero.', category: 'Costs' },
  tuition_unknown: { title: 'Tuition fees are missing', detail: 'A usable tuition amount is unavailable for some programmes.', category: 'Costs' },
  no_cost_components: { title: 'Study cost breakdown is incomplete', detail: 'Some estimates have no usable tuition or living-cost components; missing amounts are not treated as zero.', category: 'Costs' },
  outcomes_unavailable: { title: 'Graduate outcomes are unavailable', detail: 'Reliable employment or graduate-salary data is not available for these programs.', category: 'Outcomes' },
  no_budget_currency: { title: 'Budget currency is missing', detail: 'Select a currency in your profile to compare estimated costs.', category: 'Costs' },
  no_exact_degree_and_specialization_match_in_current_catalogue: { title: 'No exact degree and specialization match', detail: 'The current program catalogue has no entry matching both of your selections.', category: 'Matching' },
  desired_degree_title_missing_recomplete_profile_for_exact_matching: { title: 'Desired degree needs confirmation', detail: 'Reopen Academic Profile to select and save the full Master’s award title.', category: 'Matching' },
  demo_shortlist_requires_study_field: { title: 'Choose a study field', detail: 'Add a specialization to your profile to find matching demo programmes.', category: 'Matching' },
  fictional_demo_programmes_unverified_not_real_university_offers: { title: 'Fictional demo catalogue', detail: 'These universities and programmes are synthetic examples, not real offers or verified admissions information.', category: 'Other' },
  fictional_demo_preview_only_client_data_pending_not_real_university_offers: { title: 'Fictional demo catalogue', detail: 'These universities and programmes are synthetic examples, not real offers or verified admissions information.', category: 'Other' },
}
function label(code: string): WarningDetail {
  if (captions[code]) return { code, ...captions[code] }
  if (code.startsWith('no_fx_rate_')) return {
    code: 'missing_exchange_rates', title: 'Currency conversion unavailable',
    detail: 'Some programme currencies have no reference exchange rate, so their totals cannot be compared with your budget.', category: 'Costs',
  }
  return {
    code,
    title: code.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()),
    detail: 'This information could not be verified for the current recommendation run.',
    category: 'Other',
  }
}
const details = computed(() => {
  const unique = new Map<string, WarningDetail>()
  const budgetReasons = new Set<string>()
  for (const code of props.warnings ?? []) {
    const warning = label(code)
    if (props.demo && warning.title === 'Fictional demo catalogue') continue
    if (['living_unknown', 'tuition_unknown', 'no_cost_components',
      'affordability_unavailable', 'missing_exchange_rates', 'no_budget_currency'].includes(warning.code)) {
      budgetReasons.add(warning.code)
      continue
    }
    unique.set(warning.code, warning)
  }
  const notes = [...unique.values()]
  if (budgetReasons.size) {
    const reasons = []
    if (budgetReasons.has('tuition_unknown')) reasons.push('tuition fees')
    if (budgetReasons.has('living_unknown')) reasons.push('living costs')
    if (budgetReasons.has('missing_exchange_rates')) reasons.push('exchange rates')
    const detail = [
      reasons.length ? `Missing for some programmes: ${reasons.join(', ')}.` : 'A complete cost estimate is not available for every programme.',
      budgetReasons.has('no_budget_currency') ? 'Set a budget currency in your profile to compare available estimates.' : '',
      'Missing costs are not counted as zero.',
    ].filter(Boolean).join(' ')
    notes.unshift({ code: 'budget_fit', title: 'Budget comparison is incomplete', detail, category: 'Costs' })
  }
  return notes
})
</script>

<template>
  <section class="data-health" aria-label="About the shortlist data">
    <details v-if="details.length" class="quality-details">
      <summary>
        <span class="quality-summary-main">
          <span class="quality-icon" aria-hidden="true">i</span>
          <span><strong>{{ noticeTitle }}</strong> {{ noticeText }}</span>
        </span>
        <span class="quality-toggle">Data notes <span class="quality-count">{{ details.length }}</span><span class="quality-chevron" aria-hidden="true">⌄</span></span>
      </summary>
      <div class="quality-list">
        <article v-for="warning in details" :key="warning.code" class="quality-row">
          <span class="quality-category">{{ warning.category }}</span>
          <div><strong>{{ warning.title }}</strong><p>{{ warning.detail }}</p></div>
        </article>
      </div>
    </details>
    <p v-else class="quality-summary-main quality-static" role="note">
      <span class="quality-icon" aria-hidden="true">i</span>
      <span><strong>{{ noticeTitle }}</strong> {{ noticeText }}</span>
    </p>
  </section>
</template>

<style scoped>
.data-health { margin-bottom: 18px; min-width: 0; border: 1px solid #d8e8df; border-radius: 13px; background: #fff; }
.quality-details summary { display: flex; align-items: center; justify-content: space-between; padding: 13px 16px; cursor: pointer; list-style: none; gap: 12px; }
.quality-details summary::-webkit-details-marker { display: none; }
.quality-details summary:focus-visible { outline: 2px solid #147454; outline-offset: -3px; border-radius: 12px; }
.quality-summary-main { display: flex; align-items: center; gap: 10px; color: #4c6b5e; font-size: .8rem; line-height: 1.5; }
.quality-summary-main strong { color: #244f3f; margin-inline-end: 3px; }
.quality-static { margin: 0; padding: 13px 16px; }
.quality-icon { flex: 0 0 26px; height: 26px; display: grid; place-items: center; border-radius: 8px; background: #e7f3ec; color: #22654d; font-size: .9rem; font-weight: 780; }
.quality-toggle { display: inline-flex; align-items: center; gap: 6px; padding: 5px 9px; border-radius: 7px; background: #edf6f0; color: #215e47; font-size: .76rem; font-weight: 720; white-space: nowrap; }
summary:hover .quality-toggle { background: #dff0e5; }
.quality-count { background: #dceee3; padding: 0 5px; border-radius: 99px; }
.quality-chevron { font-size: .9rem; transition: transform .18s; }
.quality-details[open] .quality-chevron { transform: rotate(180deg); }
.quality-list { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 8px; padding: 10px 16px 14px; border-top: 1px solid #e5eee8; }
.quality-row { display: grid; gap: 4px; padding: 9px 12px; background: #f6faf7; border-radius: 8px; min-width: 0; }
.quality-category { font-size: .68rem; text-transform: uppercase; letter-spacing: .055em; color: #567461; font-weight: 750; }
.quality-row strong { display: block; font-size: .84rem; color: #275441; }
.quality-row p { margin: 3px 0 0; font-size: .77rem; line-height: 1.55; color: #4c6b5e; }
@media (max-width: 650px) { .quality-details summary { align-items: flex-start; flex-direction: column; gap: 8px; } .quality-summary-main { align-items: flex-start; } .quality-toggle { margin-inline-start: 36px; } }
@media (prefers-reduced-motion: reduce) { .quality-chevron { transition: none; } }
</style>
