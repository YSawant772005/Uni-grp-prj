<script setup lang="ts">
import { computed, ref } from 'vue'
import { request } from '../../services/api/client'

type Category = 'identity' | 'institution' | 'programme' | 'fact'
const props = defineProps<{ category: Category }>()
interface BatchResult {
  checked: number
  eligible: number
  approved: number
  skipped: number
  reasons: Record<string, number>
  next_cursor: string | null
  has_more: boolean
  dry_run: boolean
  note?: string
}

const categoryLabels: Record<Category, string> = {
  identity: 'University identity reviews',
  institution: 'Institution reviews',
  programme: 'Programme publication',
  fact: 'Fact review queue',
}
const title = computed(() => categoryLabels[props.category])
const isRunning = ref(false)
const stopRequested = ref(false)
const preview = ref(true)
const checked = ref(0)
const eligible = ref(0)
const approved = ref(0)
const skipped = ref(0)
const batches = ref(0)
const finished = ref(false)
const error = ref('')
const details = ref<Record<string, number>>({})

function stopAfterBatch() { stopRequested.value = true }

async function runAll(dryRun: boolean) {
  if (isRunning.value) return
  if (!dryRun && !window.confirm(`Automatically approve only evidence-qualified records in ${title.value}? All other records stay in manual review. All decisions are audited.`)) return
  isRunning.value = true
  stopRequested.value = false
  preview.value = dryRun
  checked.value = 0
  eligible.value = 0
  approved.value = 0
  skipped.value = 0
  batches.value = 0
  finished.value = false
  error.value = ''
  details.value = {}
  let cursor: string | null = null
  const batchSize = props.category === 'fact' ? 100 : 25
  try {
    let hasMore = true
    while (hasMore) {
      const result: BatchResult = await request<BatchResult>(`/admin/review-automation/${props.category}/page`, {
        method: 'POST',
        body: { cursor, limit: batchSize, dry_run: dryRun },
      })
      checked.value += result.checked
      eligible.value += result.eligible
      approved.value += result.approved
      skipped.value += result.skipped
      batches.value += 1
      for (const [reason, count] of Object.entries(result.reasons ?? {})) {
        details.value[reason] = (details.value[reason] ?? 0) + count
      }
      cursor = result.has_more ? result.next_cursor : null
      hasMore = Boolean(cursor && result.checked > 0 && !stopRequested.value)
    }
    finished.value = !cursor
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'The automation request failed. Check API logs.'
  } finally {
    isRunning.value = false
  }
}
</script>

<template>
  <section class="review-auto-bar" aria-label="Automatic and manual reviews">
    <div class="review-auto-header">
      <div>
        <span class="review-auto-eyebrow">AUTOMATION · ENGLISH</span>
        <h2>Automatic + manual review</h2>
        <p>Scan the entire <strong>{{ title }}</strong> queue. Only records supported by the strict official-evidence policy qualify for automatic approval. Existing manual controls remain available.</p>
      </div>
      <div class="review-auto-actions">
        <button class="review-auto-preview" type="button" :disabled="isRunning" @click="runAll(true)">Preview all</button>
        <button class="review-auto-approve" type="button" :disabled="isRunning" @click="runAll(false)">Auto-approve eligible</button>
        <button v-if="isRunning" class="review-auto-stop" type="button" :disabled="stopRequested" @click="stopAfterBatch">{{ stopRequested ? 'Stopping…' : 'Stop after batch' }}</button>
      </div>
    </div>
    <p class="review-auto-notice"><strong>Manual review stays enabled.</strong> Missing, outdated or conflicting evidence is never silently approved. Official university and programme titles are preserved as source data; the interface uses English.</p>
    <div v-if="isRunning || batches > 0" class="review-auto-metrics" role="status" aria-live="polite">
      <span><strong>{{ checked.toLocaleString('en') }}</strong> checked</span>
      <span><strong>{{ eligible.toLocaleString('en') }}</strong> eligible</span>
      <span><strong>{{ approved.toLocaleString('en') }}</strong> approved</span>
      <span><strong>{{ skipped.toLocaleString('en') }}</strong> need manual review</span>
      <span class="review-auto-progress">{{ isRunning ? 'Processing batch…' : finished ? (preview ? 'Preview complete' : 'Approval run complete') : 'Stopped or interrupted' }}</span>
    </div>
    <p v-if="error" class="review-auto-error" role="alert">{{ error }} — Previous committed batches remain recorded. Refresh the review queue before retrying.</p>
    <details v-if="Object.keys(details).length" class="review-auto-details"><summary>Reasons records were skipped</summary><ul><li v-for="(count, reason) in details" :key="reason">{{ String(reason).replaceAll('_', ' ') }}: {{ count }}</li></ul></details>
  </section>
</template>

<style scoped>
.review-auto-bar{border:1px solid #bde2d3;border-radius:20px;padding:22px 24px;background:linear-gradient(120deg,#f3fbf7,#fff);box-shadow:0 12px 36px rgba(17,77,53,.05);margin-bottom:20px;color:#173d30}
.review-auto-header{display:flex;justify-content:space-between;align-items:center;gap:22px;flex-wrap:wrap}
.review-auto-header>div:first-child{flex:1 1 380px}.review-auto-eyebrow{font-size:10px;font-weight:800;color:#047d60;letter-spacing:.14em}.review-auto-header h2{font-size:22px;margin:6px 0 8px;color:#134537}.review-auto-header p{max-width:700px;font-size:13px;line-height:1.6;color:#55766b;margin:0}
.review-auto-actions{display:flex;gap:10px;flex-wrap:wrap}.review-auto-actions button{border-radius:11px;padding:12px 15px;font-weight:700;border:1px solid #aad7c5;cursor:pointer;font-size:12px;transition:transform .2s ease,box-shadow .2s ease}.review-auto-actions button:hover:not(:disabled){transform:translateY(-2px);box-shadow:0 8px 20px rgba(10,100,74,.13)}.review-auto-actions button:disabled{opacity:.55;cursor:not-allowed}.review-auto-preview{background:white;color:#11644f}.review-auto-approve{background:#087c5e;color:white}.review-auto-stop{background:#fff3d8;color:#835e12}.review-auto-notice{font-size:12px;color:#577565;margin:17px 0 0;padding:12px 14px;background:#e9f7ef;border-radius:10px;line-height:1.6}
.review-auto-metrics{display:flex;align-items:center;gap:18px;flex-wrap:wrap;margin-top:15px;padding-top:15px;border-top:1px solid #dceee5;font-size:12px}.review-auto-metrics strong{font-size:18px;color:#0c7758}.review-auto-progress{font-weight:700;color:#276b54}.review-auto-error{color:#a53c23;font-size:12px}.review-auto-details{margin-top:12px;color:#477164;font-size:12px}.review-auto-details li{padding:3px 0}
@media (max-width:640px){.review-auto-bar{padding:17px}.review-auto-actions{width:100%}.review-auto-actions button{flex:1 1 140px}}
@media (prefers-reduced-motion:reduce){.review-auto-actions button{transition:none}.review-auto-actions button:hover:not(:disabled){transform:none}}
</style>
