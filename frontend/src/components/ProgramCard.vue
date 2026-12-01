<script setup lang="ts">
import { computed } from 'vue'
import type { ProgramSummary } from '../types/api'
import { formatDate, humanize } from '../utils/format'
import { englishCountry, englishUniversityName, programmeDisplayTitle, universityInitials, withoutDemoSuffix } from '../utils/programmeDisplay'
import CompareToggle from './CompareToggle.vue'
import MoneyCell from './MoneyCell.vue'
import SaveToggle from './SaveToggle.vue'
import StatusBadge from './StatusBadge.vue'

/** Catalogue result card (UI doc section 7.4). No eligibility claims here:
 * eligibility requires evaluating the profile, which catalogue data alone lacks. */
const props = defineProps<{ program: ProgramSummary; preview?: boolean }>()
const isDemo = computed(() => Boolean(props.program.university.is_demo))
const displayTitle = computed(() => programmeDisplayTitle(
  isDemo.value ? withoutDemoSuffix(props.program.name) : props.program.name,
  props.program.field?.display_name, 'en', props.program.degree_level,
))
const detailLink = computed(() => `/programs/${props.program.id}${isDemo.value ? '?demo=1' : ''}`)
const amenities = computed(() => props.program.university.amenities ?? [])
</script>

<template>
  <article class="gradorbit-university-card">
    <div class="gradorbit-university-card-header">
      <div class="gradorbit-university-card-avatar" aria-hidden="true">{{ universityInitials(program.university.name) }}</div>
      <div class="gradorbit-university-card-institution">
        <strong>{{ englishUniversityName(program.university.name) }}</strong>
        <span v-if="englishUniversityName(program.university.name) !== program.university.name">{{ program.university.name }}</span>
        <span><template v-if="program.university.city">{{ program.university.city }} · </template>{{ englishCountry(program.country_code) }}</span>
      </div>
    </div>
    <div class="programme-card-body">
      <div class="programme-card-labels">
        <span v-if="isDemo" class="gradorbit-demo-label">Fictional demo · unverified</span>
        <StatusBadge v-else :status="program.data_quality.status" />
        <span v-if="preview" class="programme-preview-label">Unverified profile preview</span>
      </div>
      <h3 class="gradorbit-university-card-title">
        <RouterLink v-if="!preview" :to="detailLink">{{ displayTitle.title }}</RouterLink>
        <template v-else>{{ displayTitle.title }}</template>
      </h3>
      <p v-if="program.demo_department" class="gradorbit-department">{{ program.demo_department }}</p>
      <p v-if="isDemo" class="programme-demo-copy">Not a real university offer. Fees and facilities are illustrative.</p>
      <p v-if="displayTitle.kind !== 'official'" class="gradorbit-original-title">
        <strong>{{ isDemo ? 'Catalogue title' : 'Original programme title' }}:</strong> {{ program.name }}
      </p>
      <div class="programme-facts">
        <span>{{ program.degree_level === 'phd' ? 'PhD' : 'Master’s' }}</span>
        <span v-if="program.field && !program.demo_department">{{ program.field.display_name }}</span>
        <span v-if="program.duration_months">{{ program.duration_months }} months</span>
        <span v-if="program.language">{{ program.language }}</span>
      </div>
      <div class="programme-tuition">
        <span>{{ isDemo ? 'Sample tuition' : 'Tuition' }}</span>
        <MoneyCell :cell="program.tuition_summary" compact />
        <small v-if="program.tuition_summary.period">{{ humanize(program.tuition_summary.period) }}</small>
      </div>
      <p v-if="program.nearest_intake" class="programme-demo-copy">
        Next intake {{ program.nearest_intake.intake_term }} {{ program.nearest_intake.intake_year }}
        <template v-if="program.nearest_intake.application_deadline"> · deadline {{ formatDate(program.nearest_intake.application_deadline) }}</template>
        <template v-if="program.nearest_intake.is_open_for_applications"> · open now</template>
      </p>
      <details v-if="amenities.length" class="programme-amenities">
        <summary>Campus and amenities <span>{{ amenities.length }}</span></summary>
        <p v-if="program.university.campus_setting">{{ program.university.campus_setting }}</p>
        <ul><li v-for="amenity in amenities" :key="amenity">{{ amenity }}</li></ul>
      </details>
    </div>
    <div v-if="!preview" class="programme-card-actions">
      <SaveToggle :program-id="program.id" />
      <CompareToggle :program-id="program.id" :label="displayTitle.title" />
      <RouterLink class="programme-cost-link" :to="`/finance?program=${program.id}`">Estimate costs <span aria-hidden="true">→</span></RouterLink>
    </div>
  </article>
</template>

<style scoped>
.gradorbit-university-card { display: flex; flex-direction: column; overflow: hidden; min-width: 0; border: 1px solid #d8e8df; border-radius: 16px; background: #fff; box-shadow: 0 5px 16px #173f300c; }
.gradorbit-university-card-header { display: flex; align-items: center; gap: 11px; min-height: 80px; padding: 13px 16px; border-bottom: 1px solid #dcebe2; background: linear-gradient(120deg, #eaf6ef, #f8fbf8); }
.gradorbit-university-card-avatar { display: grid; place-items: center; width: 43px; height: 43px; flex: none; border-radius: 10px; background: #17674f; color: #fff; font-size: .81rem; font-weight: 800; }
.gradorbit-university-card-institution { display: grid; gap: 3px; min-width: 0; }
.gradorbit-university-card-institution strong { color: #184936; font-size: .9rem; line-height: 1.35; overflow-wrap: anywhere; }
.gradorbit-university-card-institution span { color: #456c5b; font-size: .75rem; }
.programme-card-body { display: grid; gap: 8px; padding: 13px 16px; }
.programme-card-labels, .programme-facts, .programme-tuition, .programme-card-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.gradorbit-demo-label, .programme-preview-label { padding: 3px 7px; border-radius: 6px; background: #fff4df; color: #764f18; font-size: .72rem; font-weight: 730; }
.programme-preview-label { background: #eaf3ee; color: #325d4a; }
.programme-card-body .gradorbit-university-card-title { margin: 0; color: #133f31; font-size: 1.05rem; line-height: 1.35; overflow-wrap: anywhere; }
.gradorbit-university-card-title a { color: inherit; text-decoration: none; }
.gradorbit-university-card-title a:hover { text-decoration: underline; }
.gradorbit-department, .programme-demo-copy, .gradorbit-original-title { margin: 0; color: #4a6b5d; font-size: .76rem; line-height: 1.4; }
.gradorbit-department { color: #246551; font-weight: 660; }
.programme-facts span { padding: 3px 7px; border-radius: 6px; background: #f1f6f3; color: #385f4e; font-size: .73rem; }
.programme-tuition { padding: 8px 10px; border: 1px solid #e2eee6; border-radius: 9px; background: #f8fcf9; color: #275742; font-size: .8rem; }
.programme-tuition :deep(.money-cell) { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.programme-tuition small { color: #4a6b5d; font-size: .73rem; }
.programme-amenities { color: #2c604b; font-size: .77rem; }
.programme-amenities summary { cursor: pointer; padding: 4px 0; font-weight: 680; }
.programme-amenities summary span { margin-inline-start: 4px; border-radius: 5px; padding: 1px 5px; background: #eef5f0; }
.programme-amenities p { margin: 5px 0; }
.programme-amenities ul { display: flex; flex-wrap: wrap; gap: 5px; list-style: none; padding: 0; margin: 6px 0 0; }
.programme-amenities li { border: 1px solid #e2ece5; border-radius: 6px; padding: 3px 6px; background: #fafcfb; }
.programme-card-actions { margin-top: auto; padding: 10px 16px 13px; border-top: 1px solid #e6eee8; }
.programme-card-actions :deep(.btn[aria-pressed="true"]) { background: #eaf6ef; border-color: #bfdccc; color: #1b6047; }
.programme-cost-link { margin-inline-start: auto; padding: 5px 0; color: #18684e; font-size: .77rem; font-weight: 720; }
@media (prefers-reduced-motion: no-preference) { .gradorbit-university-card { transition: border-color .2s ease, box-shadow .2s ease; } }
.gradorbit-university-card:hover { border-color: #a8d4be; box-shadow: 0 10px 24px #173f3014; }
</style>
