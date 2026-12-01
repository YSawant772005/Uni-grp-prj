<script setup lang="ts">
import ReviewAutomationBar from './ReviewAutomationBar.vue'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { admin } from '../../services/api/admin'
import type { ProgramPublicationItem } from '../../services/api/admin'
import { useAsync } from '../../composables/useAsync'
import { formatDateTime, humanize } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import { isSubstantivePublicationReason } from '../../utils/publicationReason'
import { englishCountry, englishUniversityName, programmeDisplayTitle, universityInitials } from '../../utils/programmeDisplay'
import type { ProgrammeDisplayLanguage } from '../../utils/programmeDisplay'

const PAGE_SIZE = 12
// English is intentionally the default for every new visit; official names stay in evidence.
const displayLanguage = ref<ProgrammeDisplayLanguage>('en')
const status = ref('candidate')
const page = ref(1)
const pageJump = ref(1)
const queue = useAsync(
  () => admin.programPublicationReviews({ status: status.value, page: page.value, page_size: PAGE_SIZE }),
  { immediate: true },
)

const reasons = ref<Record<string, string>>({})
const busy = ref<Record<string, boolean>>({})
const errors = ref<Record<string, string>>({})
const selectedId = ref<string | null>(null)
const scanning = ref(false)
const scanMessage = ref('')
const scanError = ref('')
const refreshingSource = ref<string | null>(null)
const refreshMessage = ref('')
const reviewDialog = ref<HTMLElement | null>(null)
let opener: HTMLElement | null = null
const previousBodyOverflow = ref('')

const items = computed(() => queue.data.value?.items ?? [])
const selected = computed<ProgramPublicationItem | null>(() => items.value.find((item) => item.id === selectedId.value) ?? null)
const total = computed(() => queue.data.value?.total_items ?? 0)
const pages = computed(() => queue.data.value?.total_pages ?? 1)
const onPage = computed(() => items.value.length)
const verifiedOnPage = computed(() => items.value.filter((item) => item.program_page_evidence.status === 'verified').length)
const blockedOnPage = computed(() => items.value.filter((item) => item.publication_status !== 'published' && !item.can_publish).length)
const reviewFilter = ref<'all' | 'unchecked' | 'identity' | 'page' | 'ready'>('all')
const visibleItems = computed(() => items.value.filter((item) => {
  const check = item.automatic_check
  if (reviewFilter.value === 'unchecked') return !check
  if (reviewFilter.value === 'identity') return check?.status === 'needs_identity_review'
  if (reviewFilter.value === 'page') return check?.status === 'needs_official_page_evidence'
  if (reviewFilter.value === 'ready') return Boolean(check?.status === 'ready_for_manual_review' || item.can_publish)
  return true
}))
const reviewedOnPage = computed(() => items.value.filter((item) => Boolean(item.automatic_check)).length)

watch([status, page], () => void queue.run())
watch(page, (nextPage) => { pageJump.value = nextPage })

watch(selectedId, async (id) => {
  if (id) {
    previousBodyOverflow.value = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    await nextTick()
    reviewDialog.value?.focus()
  } else {
    document.body.style.overflow = previousBodyOverflow.value
  }
})

onBeforeUnmount(() => { document.body.style.overflow = previousBodyOverflow.value })

function chooseStatus(nextStatus: string) {
  reviewFilter.value = 'all'
  status.value = nextStatus
  page.value = 1
  closeReview()
}

function setPage(nextPage: number) {
  if (nextPage < 1 || nextPage > pages.value) return
  page.value = nextPage
  closeReview()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function openReview(item: ProgramPublicationItem, event: Event) {
  opener = event.currentTarget instanceof HTMLElement ? event.currentTarget : null
  selectedId.value = item.id
}

function closeReview() {
  selectedId.value = null
  void nextTick(() => opener?.focus())
}

function onDialogKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    event.preventDefault()
    closeReview()
  }
  if (event.key !== 'Tab') return
  const dialog = reviewDialog.value
  if (!dialog) return
  const controls = Array.from(dialog.querySelectorAll<HTMLElement>(
    'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), summary, [tabindex]:not([tabindex="-1"])',
  )).filter((element) => element.getClientRects().length > 0)
  if (!controls.length) return
  const first = controls[0]
  const last = controls[controls.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

function sourceCount(item: ProgramPublicationItem) {
  return item.source_identities.length
}

async function scanVisible() {
  if (scanning.value || !visibleItems.value.length) return
  scanning.value = true
  scanError.value = ''
  scanMessage.value = ''
  try {
    const outcome = await admin.checkProgramEvidenceBatch(visibleItems.value.map((item) => item.id))
    scanMessage.value = `${outcome.scanned} programme(s) checked against existing source evidence. None were automatically published.`
    await queue.run()
  } catch (error) {
    scanError.value = error instanceof Error ? error.message : 'Unable to check programme evidence.'
  } finally {
    scanning.value = false
  }
}

async function scanOne(programId: string) {
  if (scanning.value) return
  scanning.value = true
  scanError.value = ''
  scanMessage.value = ''
  try {
    await admin.checkProgramEvidence(programId)
    scanMessage.value = 'Automated evidence check saved. Manual review is still required.'
    await queue.run()
  } catch (error) {
    scanError.value = error instanceof Error ? error.message : 'Unable to check programme evidence.'
  } finally {
    scanning.value = false
  }
}

async function queueSourceRefresh(sourceId: string, sourceName: string) {
  if (refreshingSource.value) return
  if (!window.confirm(`Queue a refresh for the entire registered source “${sourceName}”? This may import more records and needs a running ingestion worker.`)) return
  refreshingSource.value = sourceId
  refreshMessage.value = ''
  try {
    const job = await admin.refreshSource(sourceId)
    refreshMessage.value = `Source refresh ${job.status}. Open Ingestion jobs for progress; re-run the evidence check after it finishes.`
  } catch (error) {
    refreshMessage.value = error instanceof Error ? error.message : 'This source cannot be refreshed here. Use its bounded ingestion CLI if supported.'
  } finally {
    refreshingSource.value = null
  }
}

async function decide(programId: string, action: 'publish' | 'unpublish') {
  const reason = (reasons.value[programId] ?? '').trim()
  if (!isSubstantivePublicationReason(reason)) {
    errors.value[programId] = 'Explain the evidence reviewed and why it supports this publication decision.'
    return
  }
  busy.value[programId] = true
  errors.value[programId] = ''
  try {
    if (action === 'publish') await admin.publishProgram(programId, reason)
    else await admin.unpublishProgram(programId, reason)
    closeReview()
    delete reasons.value[programId]
    await queue.run()
  } catch (error) {
    errors.value[programId] = error instanceof Error ? error.message : 'Unable to save the publication decision.'
  } finally {
    busy.value[programId] = false
  }
}
</script>

<template>
  <div class="publication-grid-page stack">
    <ReviewAutomationBar category="programme" />
    <header class="publication-intro">
      <div>
        <p class="publication-eyebrow"><span class="publication-eyebrow-dot" /> PROGRAMME QUALITY · GRADORBIT</p>
        <h1>Explore the review grid</h1>
        <p>Review real Master's programmes in a clearer grid. Inspect source evidence before publishing; missing facts remain unknown.</p>
      </div>
      <span class="publication-intro-art" aria-hidden="true">✧</span>
    </header>

    <section class="publication-overview" aria-label="Publication overview for the selected filter">
      <article class="publication-kpi publication-kpi-emphasis">
        <div class="publication-kpi-icon" aria-hidden="true">▦</div>
        <span>Total in selected status</span>
        <strong>{{ total.toLocaleString() }}</strong>
        <small>From the database</small>
      </article>
      <article class="publication-kpi">
        <div class="publication-kpi-icon" aria-hidden="true">▤</div>
        <span>Shown on this page</span>
        <strong>{{ onPage }}</strong>
        <small>Up to {{ PAGE_SIZE }} per page</small>
      </article>
      <article class="publication-kpi">
        <div class="publication-kpi-icon" aria-hidden="true">✓</div>
        <span>Verified programme pages</span>
        <strong>{{ verifiedOnPage }}</strong>
        <small>On this page only</small>
      </article>
      <article class="publication-kpi">
        <div class="publication-kpi-icon" aria-hidden="true">!</div>
        <span>Blocked from publication</span>
        <strong>{{ blockedOnPage }}</strong>
        <small>On this page only</small>
      </article>
    </section>

    <section class="publication-toolbar" aria-label="Programme publication filters">
      <div class="publication-toolbar-copy">
        <h2>Review programmes</h2>
        <p>Switch status to find records at each stage. Full evidence opens without leaving this page.</p>
      </div>
      <div class="publication-automation-actions">
        <button class="publication-scan-button" type="button" :disabled="scanning || queue.loading.value || !visibleItems.length" @click="scanVisible">
          {{ scanning ? 'Checking…' : `Check ${visibleItems.length} shown` }}
        </button>
        <small>Automated pre-review only. Human publication decisions remain separate.</small>
      </div>
      <div class="publication-language" role="group" aria-label="Programme title display language">
        <span>Titles</span>
        <button type="button" :aria-pressed="displayLanguage === 'en'" :class="{ active: displayLanguage === 'en' }" @click="displayLanguage = 'en'">English (default)</button>
        <button type="button" :aria-pressed="displayLanguage === 'original'" :class="{ active: displayLanguage === 'original' }" @click="displayLanguage = 'original'">Original</button>
      </div>
      <div class="publication-tab-list" role="group" aria-label="Publication status">
        <button type="button" :aria-pressed="status === 'candidate'" :class="{ active: status === 'candidate' }" @click="chooseStatus('candidate')">Candidates</button>
        <button type="button" :aria-pressed="status === 'published'" :class="{ active: status === 'published' }" @click="chooseStatus('published')">Published</button>
        <button type="button" :aria-pressed="status === 'hidden'" :class="{ active: status === 'hidden' }" @click="chooseStatus('hidden')">Hidden</button>
      </div>
    </section>

    <section class="publication-workflow" aria-label="Verification workflow">
      <div class="publication-workflow-top">
        <div>
          <h2>Evidence verification workflow</h2>
          <p>Automatic checks identify gaps in recorded evidence. They do not browse new pages or grant approval. Follow the action links to resolve blockers with a reviewer.</p>
        </div>
        <span>{{ reviewedOnPage }} of {{ onPage }} checked on this page</span>
      </div>
      <div class="publication-workflow-steps">
        <a href="/admin/identity-reviews"><span>01</span><strong>Identity matches</strong><small>Resolve uncertain source links</small></a>
        <a href="/admin/institution-reviews"><span>02</span><strong>University approval</strong><small>Verify canonical university</small></a>
        <a href="/admin/sources"><span>03</span><strong>Collect evidence</strong><small>Use approved source connectors</small></a>
        <a href="/admin/review"><span>04</span><strong>Review fact evidence</strong><small>Check individual source records</small></a>
        <span><span>05</span><strong>Human publication</strong><small>Publish only when eligible</small></span>
      </div>
      <div class="publication-review-filters" role="group" aria-label="Filter this page by evidence-check status">
        <label for="publication-review-filter">On-page verification filter</label>
        <select id="publication-review-filter" v-model="reviewFilter">
          <option value="all">All on this page</option>
          <option value="unchecked">Not checked</option>
          <option value="identity">Identity needs review</option>
          <option value="page">Programme-page evidence needed</option>
          <option value="ready">Ready for human review</option>
        </select>
        <small>Filtering applies to the {{ onPage }} loaded cards, not the full catalogue.</small>
      </div>
    </section>

    <p v-if="scanMessage" class="publication-scan-feedback" role="status">{{ scanMessage }}</p>
    <p v-if="scanError" class="publication-scan-error" role="alert">{{ scanError }}</p>

    <AsyncState
      :loading="queue.loading.value"
      :error="queue.error.value"
      :empty="!items.length"
      empty-title="No programmes in this state"
      empty-hint="Programme visibility depends on reviewed identity and supporting source evidence."
      @retry="queue.run"
    >
      <div class="publication-grid">
        <article v-for="item in visibleItems" :key="item.id" class="publication-card">
          <div class="publication-university-header">
            <div class="publication-institution-avatar" aria-hidden="true">{{ universityInitials(item.university?.name) }}</div>
            <div class="publication-institution-info">
              <span class="publication-institution-kicker">UNIVERSITY</span>
              <strong>{{ displayLanguage === 'en' ? englishUniversityName(item.university?.name) : (item.university?.name ?? 'University not identified') }}</strong>
              <small>{{ englishCountry(item.country_code) }} · {{ humanize(item.degree_level) }} degree</small>
            </div>
            <span class="publication-status" :class="`publication-status-${item.publication_status}`">{{ humanize(item.publication_status) }}</span>
          </div>
          <div class="publication-programme-identity">
            <span class="publication-programme-label">MASTER'S PROGRAMME <span v-if="item.academic_field">· {{ item.academic_field.display_name }}</span></span>
            <h3 :title="programmeDisplayTitle(item.name, item.academic_field?.display_name, displayLanguage).title">{{ programmeDisplayTitle(item.name, item.academic_field?.display_name, displayLanguage).title }}</h3>
            <p v-if="displayLanguage === 'en' && programmeDisplayTitle(item.name, item.academic_field?.display_name).kind !== 'official'" class="publication-original-title">
              <span>{{ programmeDisplayTitle(item.name, item.academic_field?.display_name).kind === 'translated' ? 'Official title' : 'Official title · English category shown above' }}</span>
              {{ item.name }}
            </p>
            <p v-else-if="displayLanguage === 'original' && programmeDisplayTitle(item.name, item.academic_field?.display_name).kind === 'translated'" class="publication-original-title"><span>English display title</span>{{ programmeDisplayTitle(item.name, item.academic_field?.display_name).title }}</p>
          </div>
          <div class="publication-card-divider"></div>

          <div class="publication-evidence-pills">
            <span :class="{ good: item.program_page_evidence.status === 'verified' }">
              <span class="publication-evidence-dot" />
              {{ item.program_page_evidence.status === 'verified' ? 'Official page verified' : 'Page needs verification' }}
            </span>
            <span :class="{ good: item.university?.website_evidence_status === 'verified' }">
              <span class="publication-evidence-dot" />
              {{ item.university?.website_evidence_status === 'verified' ? 'University website verified' : 'Website pending review' }}
            </span>
          </div>

          <div class="publication-auto-check" :class="{ ready: item.automatic_check?.status === 'ready_for_manual_review' }">
            <strong>Automatic evidence check</strong>
            <span v-if="item.automatic_check">{{ humanize(item.automatic_check.status) }} · {{ formatDateTime(item.automatic_check.checked_at) }}</span>
            <span v-else>Not checked yet</span>
          </div>

          <div v-if="item.automatic_check?.next_actions?.length" class="publication-next-action">
            <strong>Next step</strong>
            <span>{{ item.automatic_check.next_actions[0].title }}</span>
            <a :href="item.automatic_check.next_actions[0].path">Open review area ↗</a>
          </div>
          <div class="publication-card-metrics">
            <div><strong>{{ item.fact_count }}</strong><small>fact records</small></div>
            <div><strong>{{ sourceCount(item) }}</strong><small>source identities</small></div>
            <div><strong>{{ item.missing_information.length }}</strong><small>missing details</small></div>
          </div>

          <div v-if="item.publication_status !== 'published' && !item.can_publish" class="publication-blocker">
            <span aria-hidden="true">!</span>
            <p>{{ item.publication_blocker || 'Additional verification is required before publication.' }}</p>
          </div>
          <div v-else class="publication-ready">
            <span aria-hidden="true">✓</span>
            <p>{{ item.publication_status === 'published' ? 'Currently visible to students.' : 'Eligible for review and publication.' }}</p>
          </div>

          <button class="publication-review-button" type="button" @click="openReview(item, $event)">
            Review details <span aria-hidden="true">↗</span>
          </button>
        </article>
      </div>

      <p v-if="items.length && !visibleItems.length" class="publication-filter-empty">No records match this page's verification filter. Try another filter or turn the page.</p>
      <div v-if="queue.data.value && total > PAGE_SIZE" class="publication-pagination">
        <p>Page {{ page }} of {{ pages }} · {{ total.toLocaleString() }} programmes</p>
        <div>
          <button type="button" :disabled="page <= 1 || queue.loading.value" @click="setPage(page - 1)">← Previous</button>
          <label class="publication-jump">Page <input v-model.number="pageJump" type="number" min="1" :max="pages" aria-label="Jump to page" @keyup.enter="setPage(Math.trunc(pageJump))" /></label>
          <button type="button" :disabled="pageJump < 1 || pageJump > pages || queue.loading.value" @click="setPage(Math.trunc(pageJump))">Go</button>
          <button type="button" :disabled="page >= pages || queue.loading.value" @click="setPage(page + 1)">Next →</button>
        </div>
      </div>
    </AsyncState>

    <div v-if="selected" class="publication-dialog-backdrop" @click.self="closeReview">
      <section
        ref="reviewDialog"
        class="publication-dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="`Review programme: ${selected.name}`"
        tabindex="-1"
        @keydown="onDialogKeydown"
      >
        <header class="publication-dialog-header">
          <div>
            <p class="publication-eyebrow">PROGRAMME EVIDENCE & DECISION</p>
            <h2>{{ programmeDisplayTitle(selected.name, selected.academic_field?.display_name, displayLanguage).title }}</h2>
            <p>{{ englishUniversityName(selected.university?.name) }} · {{ englishCountry(selected.country_code) }} · {{ humanize(selected.degree_level) }}</p>
            <p v-if="displayLanguage === 'en' && programmeDisplayTitle(selected.name, selected.academic_field?.display_name).kind !== 'official'" class="publication-dialog-official">Official title: {{ selected.name }}</p>
          </div>
          <button class="publication-close" type="button" aria-label="Close review details" @click="closeReview">✕</button>
        </header>

        <div class="publication-dialog-content">
          <div class="publication-dialog-main">
            <section class="publication-detail-panel publication-auto-panel">
              <h3>Automatic evidence pre-review</h3>
              <p v-if="selected.automatic_check">
                <strong>{{ humanize(selected.automatic_check.status) }}</strong>
                · checked {{ formatDateTime(selected.automatic_check.checked_at) }}
              </p>
              <p v-else>Not checked yet. The scan reviews stored source evidence against existing publication rules.</p>
              <div v-if="selected.automatic_check?.next_actions?.length" class="publication-action-plan">
                <h4>Suggested next actions</h4>
                <ol>
                  <li v-for="action in selected.automatic_check.next_actions" :key="action.code">
                    <div><strong>{{ action.title }}</strong><p>{{ action.detail }}</p></div>
                    <a :href="action.path">Go to review area ↗</a>
                  </li>
                </ol>
              </div>
              <ul v-if="selected.automatic_check?.blockers.length" class="publication-missing-list">
                <li v-for="(reason, index) in selected.automatic_check.blockers" :key="index">{{ reason }}</li>
              </ul>
              <p v-if="selected.automatic_check && !selected.automatic_check.next_actions?.length" class="small muted">This check predates the detailed action plan. Run it again to generate the remediation checklist.</p>
              <button type="button" class="publication-scan-button" :disabled="scanning" @click="scanOne(selected.id)">
                {{ scanning ? 'Checking…' : 'Check stored evidence' }}
              </button>
              <p class="small muted">The scan does not collect new pages, change fact verification or publish anything. Source refreshes use permitted registered connectors.</p>
              <p v-if="scanMessage" class="small" role="status">{{ scanMessage }}</p>
              <p v-if="scanError" class="small publication-scan-error" role="alert">{{ scanError }}</p>
            </section>
            <section class="publication-detail-panel">
              <h3>Official programme information</h3>
              <div class="publication-detail-pair"><strong>University website</strong>
                <p v-if="selected.university?.official_website_url"><a :href="selected.university.official_website_url" target="_blank" rel="noopener noreferrer">Visit official university website ↗</a> · evidence {{ selected.university.website_evidence_status }}</p>
                <p v-else class="publication-detail-warning">No official university website recorded.</p>
              </div>
              <div class="publication-detail-pair"><strong>Programme page</strong>
                <p v-if="selected.program_page_evidence.status === 'verified' && selected.program_page_evidence.url"><a :href="selected.program_page_evidence.url" target="_blank" rel="noopener noreferrer">Verified official programme page ↗</a></p>
                <p v-else class="publication-detail-warning">Not verified: {{ selected.program_page_evidence.reason || humanize(selected.official_program_url_classification) }}</p>
                <p v-if="selected.official_program_url"><a :href="selected.official_program_url" target="_blank" rel="noopener noreferrer">Open recorded source reference ↗</a></p>
              </div>
              <div v-if="selected.registry_page_evidence?.url" class="publication-detail-pair"><strong>Government registry</strong>
                <p><a :href="selected.registry_page_evidence.url" target="_blank" rel="noopener noreferrer">Open registry record ↗</a> · {{ selected.registry_page_evidence.reason }}</p>
              </div>
              <p v-if="selected.university?.is_demo" class="publication-detail-warning">Synthetic demo institutions cannot be published.</p>
              <p v-if="!selected.academic_field" class="publication-detail-warning">Academic field has not been mapped.</p>
            </section>

            <details class="publication-expandable">
              <summary>Institution identity and website evidence <span>{{ (selected.university?.identifier_claims.length ?? 0) + (selected.university?.website_evidence.length ?? 0) }}</span></summary>
              <div class="publication-detail-list">
                <p v-for="claim in selected.university?.identifier_claims ?? []" :key="`${claim.namespace}-${claim.value}-${claim.scope}`">{{ claim.namespace }}: {{ claim.value }} · {{ claim.scope }} · {{ claim.claim_status }} · {{ claim.source_key }}</p>
                <p v-for="(proof, index) in selected.university?.website_evidence ?? []" :key="`website-${index}`"><a :href="proof.url" target="_blank" rel="noopener noreferrer">{{ proof.title ?? 'Website evidence source' }}</a> · {{ formatDateTime(proof.retrieved_at) }} · {{ proof.status }}<template v-if="proof.locator"> · {{ proof.locator }}</template><template v-if="proof.excerpt"> · “{{ proof.excerpt }}”</template></p>
                <p v-if="!((selected.university?.identifier_claims.length ?? 0) + (selected.university?.website_evidence.length ?? 0))">No identity or website evidence attached.</p>
              </div>
            </details>

            <details class="publication-expandable" open>
              <summary>Source identities and evidence <span>{{ selected.source_identities.length }}</span></summary>
              <div class="publication-detail-list">
                <p v-for="identity in selected.source_identities" :key="`${identity.source_key}:${identity.external_key}`"><strong>{{ identity.source?.name ?? identity.source_key }}</strong> · {{ identity.external_key }} · {{ identity.claim_status }}<template v-if="identity.document"> · <a :href="identity.document.url" target="_blank" rel="noopener noreferrer">{{ identity.document.title ?? 'Source document' }}</a> · retrieved {{ formatDateTime(identity.document.retrieved_at) }} · HTTP {{ identity.document.http_status ?? 'unknown' }}</template><template v-if="identity.source"> · use: {{ identity.source.allowed_use_policy }}</template></p>
                <p v-if="!selected.source_identities.length">No source identity evidence attached.</p>
              </div>
              <div v-if="selected.source_identities.length" class="publication-source-refresh">
                <p>Collect updated evidence using a permitted registered source. This queues a source-wide refresh and may require an ingestion worker.</p>
                <div v-for="identity in selected.source_identities" :key="`${identity.source_key}-${identity.external_key}`">
                  <button v-if="identity.source && ['permitted_fetch', 'licensed_api', 'public_dataset'].includes(identity.source.allowed_use_policy)" type="button"
                    class="publication-scan-button" :disabled="!!refreshingSource" @click="queueSourceRefresh(identity.source.id, identity.source.name)">
                    {{ refreshingSource === identity.source.id ? 'Queueing…' : `Collect: ${identity.source.name}` }}
                  </button>
                </div>
                <p v-if="refreshMessage" role="status">{{ refreshMessage }}</p>
              </div>
            </details>

            <details class="publication-expandable">
              <summary>Programme facts and evidence <span>{{ selected.program_facts.length }}</span></summary>
              <div class="publication-detail-list">
                <article v-for="(fact, index) in selected.program_facts" :key="`${fact.fact_key}-${fact.applicability_key}-${index}`" class="publication-fact">
                  <div><strong>{{ humanize(fact.fact_key) }}</strong><span class="publication-mini-badge">{{ humanize(fact.status) }}</span></div>
                  <p>{{ fact.display_value.summary }}</p>
                  <p v-if="fact.applicability_key || fact.applicable_intake_year || fact.effective_from">Applies: {{ fact.applicability_key || 'general' }}<template v-if="fact.applicable_intake_term || fact.applicable_intake_year"> · intake {{ fact.applicable_intake_term ?? '' }} {{ fact.applicable_intake_year ?? '' }}</template><template v-if="fact.effective_from"> · effective {{ fact.effective_from }} to {{ fact.effective_to ?? 'open-ended' }}</template></p>
                  <p v-if="!fact.evidence.length" class="publication-detail-warning">No source evidence attached.</p>
                  <p v-for="(proof, proofIndex) in fact.evidence" :key="`${proof.source_document_id}-${proofIndex}`"><a :href="proof.source_url" target="_blank" rel="noopener noreferrer">{{ proof.source_name }}</a> · {{ formatDateTime(proof.retrieved_at) }}<template v-if="proof.locator"> · {{ proof.locator }}</template><template v-if="proof.excerpt"> · “{{ proof.excerpt }}”</template></p>
                </article>
                <p v-if="!selected.program_facts.length">No programme fact records attached.</p>
              </div>
            </details>

            <details v-if="selected.missing_information.length" class="publication-expandable" open>
              <summary>Missing information <span>{{ selected.missing_information.length }}</span></summary>
              <ul class="publication-missing-list"><li v-for="warning in selected.missing_information" :key="warning">{{ warning }}</li></ul>
            </details>

            <details v-if="selected.publication_events.length" class="publication-expandable">
              <summary>Publication audit history <span>{{ selected.publication_events.length }}</span></summary>
              <div class="publication-detail-list">
                <p v-for="(event, index) in selected.publication_events" :key="`${event.action}-${event.created_at}-${index}`">{{ humanize(event.action) }} · {{ formatDateTime(event.created_at) }} · {{ event.reason ?? 'No reason' }} · reviewer {{ event.actor_user_id ?? 'unavailable' }}</p>
              </div>
            </details>
          </div>

          <aside class="publication-decision-panel">
            <div class="publication-decision-heading">
              <span>REVIEW DECISION</span>
              <h3>{{ selected.publication_status === 'published' ? 'Manage visibility' : 'Ready to publish?' }}</h3>
              <p>Publication makes this programme discoverable; it does not verify tuition, admission, deadlines, or other facts.</p>
            </div>
            <p v-if="selected.publication_status !== 'published' && !selected.can_publish" class="publication-decision-warning">{{ selected.publication_blocker || 'Source or identity evidence is not yet sufficient for publication.' }}</p>
            <div class="field">
              <label :for="`program-reason-${selected.id}`">Reviewer reason</label>
              <textarea :id="`program-reason-${selected.id}`" v-model="reasons[selected.id]" rows="6" maxlength="2000" placeholder="Record the source and verification steps you reviewed…" />
              <p class="small muted">A substantive reason is required and saved with the review action.</p>
            </div>
            <p v-if="errors[selected.id]" class="publication-decision-warning" role="alert">{{ errors[selected.id] }}</p>
            <button
              v-if="selected.publication_status !== 'published'"
              class="publication-decision-submit"
              type="button"
              :disabled="busy[selected.id] || !selected.can_publish || !isSubstantivePublicationReason(reasons[selected.id])"
              @click="decide(selected.id, 'publish')"
            >{{ busy[selected.id] ? 'Publishing…' : 'Publish programme' }}</button>
            <button
              v-else
              class="publication-decision-submit publication-unpublish"
              type="button"
              :disabled="busy[selected.id] || !isSubstantivePublicationReason(reasons[selected.id])"
              @click="decide(selected.id, 'unpublish')"
            >{{ busy[selected.id] ? 'Saving…' : 'Unpublish programme' }}</button>
            <p class="publication-decision-footnote">This action uses the existing admin API and permission checks.</p>
          </aside>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.publication-grid-page { display: grid; gap: 22px; min-width: 0; color: #173b30; }
.publication-intro { position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between; min-height: 126px; padding: 24px 30px; border-radius: 23px; background: linear-gradient(118deg, #ffffff 0%, #f0fbf5 65%, #e6f8ed 100%); border: 1px solid #dcece3; box-shadow: 0 10px 26px rgba(7, 89, 63, .07); color: #164331; }
.publication-intro > div { position: relative; z-index: 1; max-width: 700px; }
.publication-eyebrow { display: flex; align-items: center; gap: 8px; margin: 0 0 12px; font-size: .69rem; font-weight: 800; letter-spacing: .14em; color: #16845b; }
.publication-eyebrow-dot { width: 8px; height: 8px; border-radius: 50%; background: #52e8aa; box-shadow: 0 0 0 5px rgba(82, 232, 170, .12); }
.publication-intro h1 { color: #173f2e; font-size: clamp(1.45rem, 2vw, 1.95rem); line-height: 1.2; letter-spacing: -.045em; margin: 0 0 10px; }
.publication-intro p:not(.publication-eyebrow) { max-width: 650px; line-height: 1.65; margin: 0; font-size: .91rem; color: #618373; }
.publication-intro-art { position: absolute; right: -22px; top: -74px; display: grid; place-items: center; width: 240px; height: 240px; border: 1px solid rgba(13, 130, 95, .15); border-radius: 50%; box-shadow: 0 0 0 36px rgba(13, 130, 95, .05), 0 0 0 78px rgba(13, 130, 95, .03); font-size: 7.5rem; color: rgba(13, 142, 104, .13); pointer-events: none; animation: publication-float 9s ease-in-out infinite; }
.publication-overview { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.publication-kpi { display: flex; flex-direction: column; gap: 7px; min-width: 0; padding: 19px; background: white; border: 1px solid #deede5; border-radius: 19px; box-shadow: 0 10px 25px rgba(14, 82, 57, .055); transition: transform .28s ease, box-shadow .28s ease; }
.publication-kpi:hover { transform: translateY(-4px); box-shadow: 0 20px 32px rgba(14, 82, 57, .11); }
.publication-kpi-emphasis { background: linear-gradient(140deg, #edf9f2, white); }
.publication-kpi-icon { display: grid; place-items: center; width: 35px; height: 35px; border-radius: 11px; background: #e6f8ee; color: #0c8860; font-weight: 800; font-size: 1.1rem; }
.publication-kpi span { color: #526d60; font-weight: 750; font-size: .75rem; }
.publication-kpi strong { font-size: clamp(1.45rem, 2vw, 2.1rem); line-height: 1; letter-spacing: -.05em; color: #133e2e; }
.publication-kpi small { color: #7a8c81; font-size: .71rem; }
.publication-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 18px; padding: 18px 20px; border: 1px solid #deede5; border-radius: 18px; background: rgba(255,255,255,.92); }
.publication-toolbar h2 { margin: 0 0 5px; font-size: 1.13rem; letter-spacing: -.025em; }
.publication-toolbar p { margin: 0; font-size: .78rem; color: #6c8174; }
.publication-tab-list { display: flex; gap: 5px; padding: 5px; border: 1px solid #dcece3; border-radius: 13px; background: #f2f8f4; flex-shrink: 0; }
.publication-tab-list button { padding: 9px 15px; border: 0; border-radius: 9px; background: transparent; color: #557467; font-size: .8rem; font-weight: 800; cursor: pointer; transition: background .2s ease, transform .2s ease, color .2s ease; }
.publication-tab-list button:hover { background: #e5f4eb; }
.publication-tab-list button.active { color: #fff; background: #0a8260; box-shadow: 0 6px 13px rgba(8, 116, 81, .17); }
.publication-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 17px; align-items: stretch; }
.publication-card { display: flex; flex-direction: column; gap: 12px; min-width: 0; padding: 20px; border: 1px solid #dcece2; border-radius: 20px; background: linear-gradient(155deg, white, #fbfefc); box-shadow: 0 9px 28px rgba(21, 76, 52, .06); transition: transform .3s cubic-bezier(.22,.8,.32,1), box-shadow .3s ease, border-color .3s ease; }
.publication-card:hover { transform: translateY(-6px); border-color: #b3dec8; box-shadow: 0 22px 44px rgba(10, 84, 55, .13); }
.publication-card-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.publication-degree-tag { color: #07835d; background: #e8f8ef; border-radius: 999px; padding: 7px 10px; font-size: .68rem; font-weight: 800; white-space: nowrap; }
.publication-status { color: #91610e; background: #fff3d6; border-radius: 999px; padding: 7px 10px; font-size: .66rem; text-transform: capitalize; font-weight: 800; white-space: nowrap; }
.publication-status-published { color: #087751; background: #ddf6e9; }
.publication-status-hidden { color: #636a73; background: #eef0f3; }
.publication-card h3 { min-height: 3.2em; margin: 0; font-size: 1.01rem; line-height: 1.55; letter-spacing: -.025em; color: #15372b; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.publication-university { min-height: 2.4em; margin: 0; font-size: .82rem; line-height: 1.5; color: #577163; font-weight: 600; }
.publication-field { margin: -6px 0 0; font-size: .72rem; color: #7e8d84; }
.publication-card-divider { height: 1px; background: #e4efe7; margin: 2px 0; }
.publication-evidence-pills { display: grid; gap: 7px; }
.publication-evidence-pills > span { display: inline-flex; align-items: center; gap: 7px; width: fit-content; color: #987014; background: #fff9e7; border-radius: 8px; padding: 5px 8px; font-size: .7rem; font-weight: 750; }
.publication-evidence-pills > span.good { color: #067b50; background: #e7f7ed; }
.publication-evidence-dot { display: block; flex: none; width: 7px; height: 7px; background: currentColor; border-radius: 50%; }
.publication-card-metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 7px; }
.publication-card-metrics > div { min-width: 0; display: grid; gap: 4px; padding: 10px 7px; text-align: center; border: 1px solid #e8f0ea; border-radius: 11px; background: #f7fbf8; }
.publication-card-metrics strong { font-size: 1.13rem; color: #17543e; }
.publication-card-metrics small { font-size: .62rem; color: #768b7c; }
.publication-blocker, .publication-ready { display: flex; align-items: flex-start; gap: 10px; min-height: 76px; padding: 12px; border: 1px solid #f1dbab; border-radius: 12px; background: #fffaf0; color: #885e21; }
.publication-ready { border-color: #d0e9d8; background: #f1fbf4; color: #246b4d; }
.publication-blocker > span, .publication-ready > span { display: grid; place-items: center; flex: none; width: 21px; height: 21px; border-radius: 6px; background: rgba(255,255,255,.65); font-weight: 900; }
.publication-blocker p, .publication-ready p { margin: 0; font-size: .72rem; line-height: 1.55; max-height: 3.1em; overflow: hidden; }
.publication-review-button { display: flex; align-items: center; justify-content: space-between; width: 100%; min-height: 43px; margin-top: auto; padding: 11px 14px; border: 1px solid #0d8964; border-radius: 11px; color: #fff; background: linear-gradient(130deg, #0e956d, #0a6c53); font-size: .81rem; font-weight: 800; cursor: pointer; transition: background .25s ease, transform .25s ease; }
.publication-review-button:hover { background: #085b45; transform: translateY(-2px); }
.publication-pagination { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 14px; padding: 17px 20px; border: 1px solid #dfede3; border-radius: 15px; background: white; }
.publication-pagination p { margin: 0; color: #698071; font-size: .78rem; }
.publication-pagination > div { display: flex; flex-wrap: wrap; align-items: center; gap: 9px; }
.publication-jump { display: flex; align-items: center; gap: 7px; color: #597465; font-size: .77rem; font-weight: 700; }
.publication-jump input { width: 66px; min-height: 36px; border-radius: 9px; padding: 5px 8px; border: 1px solid #cfe6d7; background: white; color: #134e38; font-size: .79rem; }
.publication-pagination button { padding: 9px 16px; border: 1px solid #cfe6d7; border-radius: 10px; background: white; color: #135b43; font-weight: 800; cursor: pointer; }
.publication-pagination button:disabled { opacity: .4; cursor: not-allowed; }
.publication-pagination button:not(:disabled):hover { background: #edf8f1; }
.publication-dialog-backdrop { position: fixed; inset: 0; z-index: 3000; display: grid; place-items: center; padding: 24px; background: rgba(6, 32, 24, .62); backdrop-filter: blur(8px); }
.publication-dialog { width: min(1110px, 100%); max-height: min(90vh, 960px); display: flex; flex-direction: column; overflow: hidden; border: 1px solid #dbebe1; border-radius: 22px; background: #fff; box-shadow: 0 35px 110px rgba(0,0,0,.22); outline: none; }
.publication-dialog-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; padding: 24px 28px; color: #fff; background: linear-gradient(115deg, #0e4b3b, #0a8963); }
.publication-dialog-header .publication-eyebrow { font-size: .65rem; margin-bottom: 8px; }
.publication-dialog-header h2 { margin: 0 0 7px; color: white; font-size: clamp(1.3rem, 2.3vw, 1.85rem); letter-spacing: -.03em; }
.publication-dialog-header p:not(.publication-eyebrow) { margin: 0; color: #dbf7e8; font-size: .82rem; line-height: 1.6; }
.publication-close { flex: none; width: 37px; height: 37px; border: 1px solid rgba(255,255,255,.38); border-radius: 10px; background: rgba(255,255,255,.14); color: #fff; font-weight: 800; cursor: pointer; }
.publication-close:hover { background: rgba(255,255,255,.25); }
.publication-dialog-content { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(270px, .9fr); gap: 19px; padding: 21px; min-height: 0; overflow: auto; align-items: start; }
.publication-dialog-main { display: grid; gap: 13px; min-width: 0; }
.publication-detail-panel, .publication-expandable, .publication-decision-panel { min-width: 0; border: 1px solid #ddece3; border-radius: 15px; background: #fff; box-shadow: 0 8px 22px rgba(19, 75, 48, .04); }
.publication-detail-panel { padding: 19px; }
.publication-detail-panel h3 { margin: 0 0 15px; font-size: .98rem; color: #173c2e; }
.publication-detail-pair { margin-top: 13px; padding: 0 0 13px; border-bottom: 1px solid #edf3ef; }
.publication-detail-pair:last-child { border-bottom: 0; padding-bottom: 0; }
.publication-detail-pair strong { font-size: .76rem; color: #547260; }
.publication-detail-pair p { margin: 5px 0 0; font-size: .78rem; line-height: 1.65; overflow-wrap: anywhere; }
.publication-detail-warning { color: #a56a24 !important; font-size: .78rem; }
.publication-expandable { overflow: hidden; }
.publication-expandable summary { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 16px 18px; font-size: .86rem; font-weight: 800; color: #19523e; cursor: pointer; }
.publication-expandable[open] summary { border-bottom: 1px solid #e2efe6; background: #f7fbf8; }
.publication-expandable summary span { display: grid; place-items: center; min-width: 24px; height: 24px; padding: 0 6px; border-radius: 8px; background: #e1f4e9; color: #137b55; font-size: .72rem; }
.publication-detail-list { display: grid; gap: 12px; padding: 15px 18px; }
.publication-detail-list p { margin: 0; color: #557061; font-size: .76rem; line-height: 1.75; overflow-wrap: anywhere; }
.publication-detail-list strong { color: #234a35; }
.publication-fact { padding: 12px; border: 1px solid #e5eee7; border-radius: 10px; background: #fbfdfb; }
.publication-fact > div { display: flex; justify-content: space-between; gap: 10px; align-items: center; }
.publication-fact p { margin: 8px 0 0; }
.publication-mini-badge { font-size: .66rem; color: #946714; background: #fff3d6; padding: 4px 8px; border-radius: 8px; text-transform: capitalize; }
.publication-missing-list { margin: 0; padding: 16px 20px 16px 37px; color: #6d705d; font-size: .76rem; line-height: 1.75; }
.publication-decision-panel { position: sticky; top: 0; padding: 19px; background: linear-gradient(155deg, #f7fcf9, #fff); }
.publication-decision-heading > span { font-size: .66rem; letter-spacing: .12em; color: #0b895f; font-weight: 900; }
.publication-decision-heading h3 { margin: 9px 0; font-size: 1.15rem; letter-spacing: -.025em; color: #153b2e; }
.publication-decision-heading p, .publication-decision-footnote { font-size: .77rem; color: #688372; line-height: 1.7; }
.publication-decision-warning { margin: 13px 0; padding: 12px; border-radius: 10px; border: 1px solid #eed7a9; background: #fff8e9; font-size: .76rem; color: #976520; line-height: 1.6; }
.publication-decision-panel .field { margin-top: 17px; }
.publication-decision-panel label { font-weight: 800; font-size: .78rem; }
.publication-decision-panel textarea { width: 100%; margin-top: 7px; border: 1px solid #cfdfd4; border-radius: 9px; resize: vertical; font-size: .79rem; }
.publication-decision-submit { width: 100%; min-height: 44px; margin-top: 10px; padding: 10px 12px; border: 0; border-radius: 10px; font-size: .82rem; font-weight: 850; color: #fff; background: #0b8661; cursor: pointer; }
.publication-decision-submit:disabled { opacity: .48; cursor: not-allowed; }
.publication-unpublish { background: #435f52; }
.publication-decision-footnote { margin-bottom: 0; }
@keyframes publication-float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-10px); } }
@media (max-width: 1250px) { .publication-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 880px) { .publication-overview { grid-template-columns: repeat(2, minmax(0, 1fr)); } .publication-toolbar { align-items: flex-start; flex-direction: column; } .publication-dialog-content { grid-template-columns: 1fr; } .publication-decision-panel { position: static; } }
@media (max-width: 640px) { .publication-grid, .publication-overview { grid-template-columns: 1fr; } .publication-intro { min-height: 0; padding: 24px; } .publication-toolbar { padding: 16px; } .publication-tab-list { width: 100%; } .publication-tab-list button { flex: 1; padding: 9px 6px; } .publication-card-top { flex-wrap: wrap; } .publication-dialog-backdrop { padding: 0; } .publication-dialog { max-height: 100vh; height: 100vh; border-radius: 0; } .publication-dialog-header { padding: 20px; } .publication-dialog-content { padding: 14px; } .publication-pagination { align-items: stretch; } }
@media (prefers-reduced-motion: reduce) { .publication-grid-page *, .publication-grid-page *::before, .publication-grid-page *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; } }

.publication-automation-actions { display: grid; gap: 5px; justify-items: start; }
.publication-automation-actions small { max-width: 235px; color: #698175; font-size: .68rem; line-height: 1.4; }
.publication-scan-button { display: inline-flex; justify-content: center; align-items: center; border: 1px solid #b5dbca; background: #e6f7ee; color: #095c43; border-radius: 10px; padding: 10px 14px; font-weight: 800; font-size: .76rem; cursor: pointer; }
.publication-scan-button:hover:not(:disabled) { background: #d0f0df; }
.publication-scan-button:disabled { opacity: .55; cursor: wait; }
.publication-scan-feedback, .publication-scan-error { margin: 0; border-radius: 11px; padding: 12px 16px; background: #eaf8ee; color: #136446; border: 1px solid #c7ead5; font-size: .82rem; }
.publication-scan-error { background: #fff2ec; color: #994728; border-color: #f2cbb6; }
.publication-auto-check { display: grid; gap: 4px; border: 1px solid #f0dbb7; border-radius: 10px; padding: 9px 10px; background: #fffaf0; color: #92611e; font-size: .72rem; }
.publication-auto-check.ready { background: #effaf2; border-color: #c9e7d3; color: #236549; }
.publication-auto-check strong { font-weight: 800; }
.publication-auto-check span { font-size: .68rem; }
.publication-auto-panel { border: 1px solid #cce8d7; background: linear-gradient(135deg, #f7fef9, #fff); }
.publication-source-refresh { display: grid; gap: 8px; padding: 12px; border-top: 1px solid #daeadf; }
.publication-source-refresh p { margin: 0; font-size: .78rem; color: #648073; }
.publication-source-refresh > div { display: flex; flex-wrap: wrap; }
@media (max-width: 1260px) { .publication-automation-actions small { max-width: none; } }
@media (prefers-reduced-motion: reduce) { .publication-automation-actions *, .publication-auto-check { transition: none !important; animation: none !important; } }
.publication-workflow { display:grid; gap:16px; padding:22px; border:1px solid #d6eade; border-radius:19px; background:linear-gradient(135deg,#f5fcf7,#fff); }
.publication-workflow-top { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px; }
.publication-workflow h2 { margin:0 0 6px; font-size:1.05rem; color:#153f30; }
.publication-workflow p { max-width:830px; margin:0; font-size:.78rem; line-height:1.6; color:#678173; }
.publication-workflow-top > span { color:#0b805a; font-size:.75rem; font-weight:800; }
.publication-workflow-steps { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:9px; }
.publication-workflow-steps > * { min-width:0; display:flex; flex-direction:column; gap:6px; padding:12px; border:1px solid #dcece1; border-radius:12px; background:#fff; color:#194f3a; text-decoration:none; transition:transform .2s ease, border-color .2s ease; }
.publication-workflow-steps > a:hover { transform:translateY(-3px); border-color:#69c79b; }
.publication-workflow-steps > * > span { width:26px; height:26px; display:grid; place-items:center; border-radius:8px; background:#e8f6ed; color:#087852; font-weight:850; font-size:.7rem; }
.publication-workflow-steps strong { font-size:.78rem; }
.publication-workflow-steps small { font-size:.68rem; color:#6f877a; line-height:1.5; }
.publication-review-filters { display:flex; flex-wrap:wrap; align-items:center; gap:10px; font-size:.76rem; color:#4e6b5c; }
.publication-review-filters label { font-weight:800; }
.publication-review-filters select { border:1px solid #c8e0d1; background:#fff; border-radius:9px; padding:9px 12px; color:#195c42; }
.publication-review-filters small { color:#718779; }
.publication-next-action { display:flex; flex-direction:column; gap:4px; border:1px solid #cde6d4; border-radius:10px; padding:10px; background:#f1fbf4; color:#18553f; font-size:.71rem; }
.publication-next-action strong { font-size:.66rem; color:#64826e; text-transform:uppercase; letter-spacing:.08em; }
.publication-next-action a { color:#067b53; font-weight:800; }
.publication-action-plan { padding:14px 0; }
.publication-action-plan h4 { margin:0 0 10px; color:#174934; }
.publication-action-plan ol { display:grid; gap:9px; padding:0; list-style:none; counter-reset:plan; }
.publication-action-plan li { counter-increment:plan; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; padding:12px; background:#f4fbf7; border:1px solid #d7eade; border-radius:10px; }
.publication-action-plan li > div { flex:1 1 240px; }
.publication-action-plan li strong::before { content:counter(plan) '. '; color:#09825c; }
.publication-action-plan li p { margin:5px 0 0; font-size:.73rem; color:#668173; line-height:1.6; }
.publication-action-plan li a { font-size:.75rem; font-weight:800; color:#0b8059; }
.publication-filter-empty { border:1px dashed #c8dfd0; border-radius:12px; padding:20px; background:#fff; color:#597e68; text-align:center; }
@media(max-width:1100px) { .publication-workflow-steps { grid-template-columns:repeat(3,minmax(0,1fr)); } }
@media(max-width:650px) { .publication-workflow-steps { grid-template-columns:repeat(2,minmax(0,1fr)); } .publication-workflow { padding:15px; } }
@media(prefers-reduced-motion:reduce) { .publication-workflow-steps > * { transition:none; } }

/* University-first programme cards, English display by default. */
.publication-toolbar { flex-wrap: wrap; }
.publication-language { display:flex; align-items:center; gap:5px; padding:4px; border:1px solid #d6e9dd; border-radius:12px; background:#f2f8f5; flex-shrink:0; }
.publication-language span { padding:0 8px; color:#507365; font-size:.7rem; font-weight:800; }
.publication-language button { border:0; border-radius:9px; padding:8px 10px; background:transparent; color:#4c6d60; font-size:.72rem; font-weight:750; cursor:pointer; }
.publication-language button.active { background:#0b7858; color:#fff; box-shadow:0 4px 10px #0b785827; }
.publication-language button:focus-visible { outline:2px solid #08784e; outline-offset:2px; }
.publication-card { overflow:hidden; padding:0; }
.publication-card > :not(.publication-university-header) { margin-left:19px; margin-right:19px; }
.publication-card > .publication-review-button { width:calc(100% - 38px); margin-bottom:19px; }
.publication-university-header { position:relative; display:flex; align-items:flex-start; gap:12px; min-height:119px; padding:20px 19px 17px; background:linear-gradient(120deg,#07543f,#0e8462); color:#fff; }
.publication-university-header::after { content:''; position:absolute; right:-28px; top:-28px; width:112px; height:112px; border:1px solid #ffffff24; border-radius:50%; box-shadow:0 0 0 22px #ffffff08; pointer-events:none; }
.publication-institution-avatar { position:relative; z-index:1; display:grid; place-items:center; width:46px; height:46px; flex:0 0 46px; border:1px solid #ffffff68; border-radius:14px; background:#ffffff24; color:#fff; font-size:1.05rem; font-weight:900; letter-spacing:.04em; }
.publication-institution-info { position:relative; z-index:1; display:grid; gap:5px; min-width:0; flex:1; }
.publication-institution-kicker { font-size:.58rem; letter-spacing:.14em; font-weight:900; color:#bff3d4; }
.publication-institution-info strong { color:#fff; font-size:.91rem; line-height:1.35; }
.publication-institution-info small { color:#e0f6eb; font-size:.69rem; font-weight:650; }
.publication-university-header .publication-status { z-index:1; flex:none; max-width:100px; font-size:.62rem; }
.publication-programme-identity { display:grid; align-content:start; gap:8px; min-height:138px; padding-top:6px; }
.publication-programme-label { font-size:.64rem; font-weight:850; letter-spacing:.08em; color:#2c8c6a; }
.publication-programme-identity h3 { min-height:0; max-height:none; display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; margin:0; font-size:1.01rem; line-height:1.43; }
.publication-original-title { display:grid; gap:3px; max-height:4.5em; overflow:hidden; margin:0; font-size:.72rem; line-height:1.47; color:#63786e; }
.publication-original-title span { font-size:.61rem; text-transform:uppercase; letter-spacing:.04em; font-weight:850; color:#859389; }
.publication-dialog-header .publication-dialog-official { margin-top:8px !important; opacity:.9; font-size:.73rem !important; }
@media (max-width:640px) { .publication-university-header { flex-wrap:wrap; } .publication-university-header .publication-status { margin-left:auto; } .publication-language { width:100%; } .publication-language button { flex:1; } }
</style>
