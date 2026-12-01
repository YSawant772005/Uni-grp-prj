<script setup lang="ts">
import { onMounted } from 'vue'
import { library } from '../../services/api/account'
import { useAsync } from '../../composables/useAsync'
import { useSavedStore } from '../../stores/saved'
import { useUiStore } from '../../stores/ui'
import { formatDate } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import CompareToggle from '../../components/CompareToggle.vue'
import MoneyCell from '../../components/MoneyCell.vue'
import StatusBadge from '../../components/StatusBadge.vue'
import WorkspaceHero from '../../components/WorkspaceHero.vue'
import { englishCountry, universityInitials, withoutDemoSuffix } from '../../utils/programmeDisplay'

const savedStore = useSavedStore()
const ui = useUiStore()

const listState = useAsync(() => library.saved(), { immediate: true })

onMounted(() => void savedStore.ensureLoaded())

async function remove(programId: string) {
  try {
    await library.unsave(programId)
    ui.push('Removed from saved programs.', 'success')
    savedStore.ids = savedStore.ids.filter((id) => id !== programId)
    await listState.run()
  } catch (err) {
    ui.pushError(err)
  }
}
</script>

<template>
  <div class="stack saved-page">
    <WorkspaceHero eyebrow="Your collection" title="Saved programmes" description="Keep the programmes you’re interested in together, then compare them when you’re ready.">
      <template v-if="listState.data.value" #meta>
        <span>{{ listState.data.value.items.length.toLocaleString() }} saved</span>
      </template>
      <template #actions><RouterLink to="/discover" class="btn">Explore programmes →</RouterLink></template>
    </WorkspaceHero>

    <AsyncState
      :loading="listState.loading.value"
      :error="listState.error.value"
      :empty="!listState.data.value?.items.length"
      empty-title="No saved programs yet"
      empty-hint="Browse discovery and use the Save button on any programme that looks interesting."
      @retry="listState.run"
    >
      <template #empty-action>
        <RouterLink to="/discover" class="btn btn-primary">Explore programs</RouterLink>
      </template>

      <div v-if="listState.data.value?.items.length" class="saved-grid">
        <article v-for="item in listState.data.value.items" :key="item.program_id" class="saved-card">
          <div class="saved-university">
            <span class="saved-mark" aria-hidden="true">{{ universityInitials(item.program.university.name) }}</span>
            <div><strong>{{ item.program.university.name }}</strong><small>{{ englishCountry(item.program.country_code) }}</small></div>
          </div>
          <div class="saved-labels">
            <span v-if="item.program.university.is_demo" class="saved-demo">Fictional demo</span>
            <StatusBadge :status="item.program.data_quality.status" />
          </div>
          <h2 class="saved-title">
            <RouterLink :to="`/programs/${item.program_id}${item.program.university.is_demo ? '?demo=1' : ''}`">
              {{ item.program.university.is_demo ? withoutDemoSuffix(item.program.name) : item.program.name }}
            </RouterLink>
          </h2>
          <div class="saved-tuition">
            <span>Tuition</span>
            <MoneyCell :cell="item.program.tuition_summary" compact />
            <small v-if="item.program.tuition_summary.period">{{ item.program.tuition_summary.period.replaceAll('_', ' ') }}</small>
          </div>
          <p v-if="item.note" class="saved-note">“{{ item.note }}”</p>
          <p v-if="item.saved_at" class="saved-date">Saved {{ formatDate(item.saved_at) }}</p>
          <div class="saved-actions">
            <RouterLink class="btn btn-primary btn-sm" :to="`/programs/${item.program_id}${item.program.university.is_demo ? '?demo=1' : ''}`">View programme →</RouterLink>
            <CompareToggle :program-id="item.program_id" :label="item.program.name" />
            <button class="btn btn-sm btn-quiet saved-remove" type="button" :aria-label="`Remove ${item.program.name} from saved programmes`" @click="remove(item.program_id)">Remove</button>
          </div>
        </article>
      </div>
    </AsyncState>
  </div>
</template>

<style scoped>
.saved-page { width: min(100%, 1360px); margin-inline: auto; gap: 20px; }
.saved-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 325px), 1fr)); gap: 16px; }
.saved-card { display: flex; flex-direction: column; gap: 12px; padding: clamp(15px, 2vw, 22px); border: 1px solid #d6e8df; border-radius: 17px; background: #fff; box-shadow: 0 8px 21px #173f300b; min-width: 0; }
.saved-university { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 10px; background: #edf7f1; color: #164e3b; }
.saved-university small { display: block; margin-top: 3px; color: #4c6d60; }
.saved-mark { display: grid; place-items: center; width: 40px; height: 40px; flex: none; border-radius: 9px; background: #17664e; color: #fff; font-size: .82rem; font-weight: 800; }
.saved-labels, .saved-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }
.saved-demo { border: 1px solid #e8dbba; border-radius: 6px; background: #fff7e8; padding: 3px 7px; color: #725421; font-size: .73rem; font-weight: 700; }
.saved-title { margin: 0; font-size: 1.1rem; line-height: 1.4; }
.saved-title a { color: #173f33; }
.saved-tuition { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 9px; padding: 8px 10px; border: 1px solid #e5eee8; border-radius: 8px; background: #fbfdfa; color: #325b4a; font-size: .83rem; }
.saved-tuition :deep(.money-cell) { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.saved-tuition small, .saved-date { color: #527267; font-size: .76rem; }
.saved-note, .saved-date { margin: 0; }
.saved-note { font-size: .83rem; overflow-wrap: anywhere; }
.saved-actions { margin-top: auto; padding-top: 11px; border-top: 1px solid #e5eee8; }
.saved-remove { margin-inline-start: auto; }
</style>
