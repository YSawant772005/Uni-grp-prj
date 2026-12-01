<script setup lang="ts">
import { ref } from 'vue'
import { request, errorMessage } from '../../services/api/client'

type Batch = {
  checked: number
  eligible: number
  approved: number
  skipped: number
  reasons: Record<string, number>
  next_cursor: string | null
  has_more: boolean
  dry_run: boolean
}
const busy = ref(false)
const cancelled = ref(false)
const mode = ref<'preview' | 'approve'>('preview')
const checked = ref(0)
const eligible = ref(0)
const approved = ref(0)
const skipped = ref(0)
const error = ref('')
const complete = ref(false)
const reasons = ref<Record<string, number>>({})

async function start(dryRun: boolean) {
  if (busy.value) return
  if (!dryRun && !window.confirm('Apply audited automatic approval to ALL ELIGIBLE descriptive facts in the review queue? Unsupported or conflicting facts will NOT be approved. This may take several minutes.')) return
  busy.value = true
  cancelled.value = false
  mode.value = dryRun ? 'preview' : 'approve'
  checked.value = 0
  eligible.value = 0
  approved.value = 0
  skipped.value = 0
  reasons.value = {}
  error.value = ''
  complete.value = false
  let cursor: string | null = null
  try {
    do {
      if (cancelled.value) break
      const response: Batch = await request<Batch>('/admin/facts/auto-approve-page', {
        method: 'POST', body: { cursor, limit: 100, dry_run: dryRun },
      })
      checked.value += response.checked
      eligible.value += response.eligible
      approved.value += response.approved
      skipped.value += response.skipped
      for (const [reason, count] of Object.entries(response.reasons)) {
        reasons.value[reason] = (reasons.value[reason] ?? 0) + count
      }
      cursor = response.next_cursor
      if (!response.has_more || !cursor || !response.checked) {
        complete.value = true
        break
      }
    } while (!cancelled.value)
  } catch (err) {
    error.value = `${errorMessage(err)}. Already committed batches are preserved; rerun to continue with remaining candidates.`
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="card" style="border: 1px solid #b7e9d2; background: linear-gradient(125deg, #f0fdf7, #fff)">
    <div class="row-between" style="gap: 12px; flex-wrap: wrap">
      <div>
        <h2 style="margin: 0 0 5px">Automatic approval — entire queue</h2>
        <p class="small muted" style="margin: 0; max-width: 740px">
          Processes <strong>all</strong> reviewable facts in safe batches. Only supported, low-risk descriptive facts with a directly matching official-source excerpt are approved automatically.
          Identity, tuition, admissions, programme pages, missing and conflicting evidence still need manual review. Programme publishing stays separate.
        </p>
      </div>
      <div class="row" style="gap: 8px; flex-wrap: wrap">
        <button type="button" class="btn" :disabled="busy" @click="start(true)">Preview all</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="start(false)">Auto-approve all eligible</button>
        <button v-if="busy" type="button" class="btn" @click="cancelled = true">Stop after current batch</button>
      </div>
    </div>
    <div v-if="busy || complete || error || cancelled" style="margin-top: 12px" aria-live="polite">
      <p class="small" style="margin: 0">
        {{ busy ? 'Processing' : complete ? 'Completed' : cancelled ? 'Stopped' : 'Interrupted' }}
        {{ mode === 'preview' ? 'preview' : 'automatic approvals' }}:
        <strong>{{ checked.toLocaleString() }}</strong> checked ·
        <strong>{{ eligible.toLocaleString() }}</strong> eligible ·
        <strong>{{ approved.toLocaleString() }}</strong> approved ·
        <strong>{{ skipped.toLocaleString() }}</strong> skipped
      </p>
      <p v-if="busy" class="small muted">Keep this page open until the scan completes, or stop after the current batch. Reload the list after completion.</p>
      <p v-if="error" role="alert" style="color: #b42318">{{ error }}</p>
      <details v-if="Object.keys(reasons).length" style="margin-top: 8px">
        <summary>Why records were skipped</summary>
        <ul class="small">
          <li v-for="(count, reason) in reasons" :key="reason">{{ reason.replaceAll('_', ' ') }}: {{ count }}</li>
        </ul>
      </details>
    </div>
    <p class="small muted" style="margin: 8px 0 0">After approval, select <strong>Verified</strong> in the queue and use <strong>Manual edit</strong> to propose a corrected version. Original approvals and evidence stay in history.</p>
  </section>
</template>
