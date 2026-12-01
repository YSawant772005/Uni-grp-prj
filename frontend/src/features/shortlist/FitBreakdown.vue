<script setup lang="ts">
import { computed } from 'vue'
import type { ScoreBreakdownEntry } from '../../types/api'

const props = defineProps<{ factors: ScoreBreakdownEntry[]; subject?: string | null; country: string; demo?: boolean }>()

const reasons = computed(() => {
  const notes = new Map(props.factors.map(factor => [factor.dimension, factor]))
  const subject = notes.get('career_fit')
  const destination = notes.get('destination')
  const budget = notes.get('affordability')
  const grade = notes.get('academic_fit')
  const recognition = notes.get('quality')
  const preferredCountry = destination?.note?.startsWith('Country is preference #')
  return [
    {
      title: 'Your study plans',
      preference: props.subject ? `You chose ${props.subject}.` : 'You’re looking for a programme in your chosen subject.',
      matches: subject?.score === 1,
      status: subject?.score === 1 ? 'Subject match' : subject?.score != null ? 'Different subject' : 'Not checked',
      result: subject?.score === 1 ? 'This programme matches your chosen subject.'
        : subject?.score != null ? 'This programme is in a different subject.'
          : 'We couldn’t compare the subject with your preferences.',
    },
    {
      title: 'Where you want to study',
      preference: 'You want to study in one of your preferred countries.',
      matches: preferredCountry,
      status: preferredCountry ? 'Location match' : destination?.score != null ? 'Outside preferences' : 'Not checked',
      result: preferredCountry ? `${props.country} is on your list of preferred countries.`
        : destination?.score != null ? `${props.country} isn’t on your preferred list.`
          : 'We don’t have a country preference to compare.',
    },
    {
      title: 'Your budget',
      preference: 'You want the cost of studying to fit your budget.',
      matches: budget?.score != null && budget.score >= 1,
      status: budget?.score == null ? 'Not available' : budget.score >= 1 ? 'Within budget' : 'Over budget',
      result: budget?.score == null ? 'We couldn’t compare the total cost with your budget.'
        : props.demo
          ? (budget.score >= 1 ? 'Your budget covers the sample costs.' : 'The sample costs are higher than your budget.')
          : (budget.score >= 1 ? 'Your budget covers the estimated costs.' : 'The estimated costs are higher than your budget.'),
    },
    {
      title: 'Your academic background',
      preference: 'You want to know whether your grades are a good fit.',
      matches: false,
      status: 'Check requirements',
      result: grade?.score == null ? 'We don’t have enough grade information to compare.'
        : props.demo ? 'We used your grades for this demo. There are no verified entry requirements to check.'
          : 'We considered your grades. Check the admission requirements below when available.',
    },
    {
      title: 'What to verify',
      preference: 'You want to know whether the institution is recognised and what graduates do next.',
      matches: false,
      status: 'Needs verification',
      result: props.demo ? 'There’s no real accreditation or graduate outcome data for this fictional institution.'
        : recognition?.note?.includes("'unknown'") ? 'Institution recognition has not been established. Check the sources before applying.'
          : 'Review the institution’s recognition and published graduate outcomes before applying.',
    },
  ]
})
</script>

<template>
  <div class="fit-breakdown">
    <div class="fit-headings" aria-hidden="true"><span>What you wanted</span><span>What we found</span></div>
    <ul class="fit-factors" role="list">
      <li v-for="reason in reasons" :key="reason.title" class="fit-factor">
        <div>
          <strong>{{ reason.title }}</strong>
          <p>{{ reason.preference }}</p>
        </div>
        <div class="fit-result">
          <span class="fit-status" :class="{ 'fit-status-match': reason.matches }">
            <span v-if="reason.matches" aria-hidden="true">✓</span> {{ reason.status }}
          </span>
          <p>{{ reason.result }}</p>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.fit-breakdown { overflow: hidden; border: 1px solid #dce9e2; border-radius: 13px; }
.fit-headings, .fit-factor { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 18px; padding: 12px 16px; }
.fit-headings { background: #f1f7f3; color: #325d4d; font-size: .75rem; font-weight: 750; }
.fit-factors { margin: 0; padding: 0; list-style: none; }
.fit-factor { border-top: 1px solid #e3ece6; }
.fit-factor:nth-child(even) { background: #fbfdfb; }
.fit-factor strong { display: block; margin-bottom: 3px; color: #204b3a; font-size: .87rem; }
.fit-factor p { margin: 0; color: #486558; font-size: .8rem; line-height: 1.5; overflow-wrap: anywhere; }
.fit-status { display: inline-flex; align-items: center; gap: 4px; margin-bottom: 4px; padding: 2px 8px; border-radius: 99px; background: #f2f3ef; color: #515e53; font-size: .68rem; font-weight: 750; }
.fit-status-match { background: #e3f5e9; color: #176246; }
@media (max-width: 520px) {
  .fit-headings { display: none; }
  .fit-factor { grid-template-columns: minmax(0, 1fr); gap: 7px; padding: 11px 12px; }
  .fit-factor:first-child { border-top: 0; }
  .fit-result { border-left: 2px solid #dce9e2; padding-left: 10px; }
}
</style>
