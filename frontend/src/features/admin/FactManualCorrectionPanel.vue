<script setup lang="ts">
import { ref } from 'vue'
import { errorMessage, request } from '../../services/api/client'

const props = defineProps<{
  factId: string
  currentVersionId: string | null
  valueJson: unknown
  startOpen?: boolean
}>()
const emit = defineEmits<{ saved: [versionId: string] }>()
const open = ref(Boolean(props.startOpen))
const valueText = ref(JSON.stringify(props.valueJson ?? {}, null, 2))
const reason = ref('')
const error = ref('')
const busy = ref(false)
const success = ref('')

function begin() {
  valueText.value = JSON.stringify(props.valueJson ?? {}, null, 2)
  reason.value = ''
  error.value = ''
  success.value = ''
  open.value = true
}

async function save() {
  if (!props.currentVersionId || busy.value) return
  error.value = ''
  let value: unknown
  try {
    value = JSON.parse(valueText.value)
  } catch {
    error.value = 'Enter valid JSON before saving.'
    return
  }
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    error.value = 'The corrected fact must be a JSON object.'
    return
  }
  if (reason.value.trim().length < 15) {
    error.value = 'Explain why you are correcting this fact (at least 15 characters).'
    return
  }
  busy.value = true
  try {
    const result = await request<{ proposed_version_id: string }>(`/admin/facts/${props.factId}/corrections`, {
      method: 'POST', body: {
        expected_version_id: props.currentVersionId,
        value,
        reason: reason.value.trim(),
      },
    })
    success.value = 'Correction saved as a new candidate version. The original verified value is unchanged until you approve the corrected version.'
    open.value = false
    emit('saved', result.proposed_version_id)
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div style="padding: 12px 0; border-bottom: 1px solid #d0eadc; margin-bottom: 12px">
    <button class="btn" type="button" :disabled="!currentVersionId || busy" @click="open ? (open = false) : begin()">
      {{ open ? 'Close editor' : 'Manual edit / propose correction' }}
    </button>
    <p class="small muted" style="margin: 7px 0 0">Administrator action. Creates a new version; never silently replaces verified evidence.</p>
    <p v-if="success" class="small" role="status" style="color: #067549">{{ success }}</p>
    <div v-if="open" class="stack-sm" style="margin-top: 12px">
      <label for="manual-fact-json">Corrected fact value (JSON)</label>
      <textarea id="manual-fact-json" v-model="valueText" rows="9" class="mono" spellcheck="false" />
      <label for="manual-fact-reason">Reason for correction</label>
      <textarea id="manual-fact-reason" v-model="reason" rows="3" placeholder="Describe the official evidence and why the existing value needs correction" />
      <p v-if="error" class="error-summary" role="alert">{{ error }}</p>
      <button type="button" class="btn btn-primary" :disabled="busy" @click="save">
        {{ busy ? 'Saving...' : 'Create corrected version' }}
      </button>
      <p class="small muted">You can then select the new candidate version in Review actions. Inspect its evidence before approving. The original remains in history.</p>
    </div>
  </div>
</template>
