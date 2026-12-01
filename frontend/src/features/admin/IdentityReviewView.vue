<script setup lang="ts">
import ReviewAutomationBar from './ReviewAutomationBar.vue'
import { computed, reactive, watch } from 'vue'
import { admin } from '../../services/api/admin'
import type { IdentityAutomaticCheck } from '../../services/api/admin'
import { useAsync } from '../../composables/useAsync'
import { formatDateTime } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'

const status = reactive({ value: 'pending' })
const queue = useAsync(() => admin.identityReviews({ status: status.value, page_size: 100 }), {
  immediate: true,
})
watch(() => status.value, () => void queue.run())

const decisions = reactive<Record<string, { universityId: string; reason: string }>>({})
const busy = reactive<Record<string, boolean>>({})
const errors = reactive<Record<string, string>>({})
const reopenReasons = reactive<Record<string, string>>({})
const reopenNotice = reactive({ message: '' })
const loadedCount = computed(() => queue.data.value?.items.length ?? 0)
const automaticChecks = reactive<Record<string, IdentityAutomaticCheck>>({})
const scanState = reactive({ running: false, error: '', message: '', checkedAt: '' })
const scanBusy = reactive<Record<string, boolean>>({})
const outcomeText: Record<string, string> = {
  strong_match: 'Strong identifier match · approval required',
  potential_match: 'Suggested match · manual review needed',
  needs_evidence: 'More identity evidence required',
  conflict: 'Conflicting identity evidence',
  already_decided: 'Already reviewed',
  archived: 'Archived review',
}

async function scanVisible() {
  const ids = (queue.data.value?.items ?? []).filter(item => item.status === 'pending').slice(0, 25).map(item => item.id)
  if (!ids.length || scanState.running) return
  scanState.running = true
  scanState.error = ''
  scanState.message = ''
  try {
    const batch = await admin.identityAutoCheck(ids)
    for (const check of batch.results) automaticChecks[check.review_id] = check
    scanState.checkedAt = batch.checked_at
    scanState.message = `${batch.checked} identity records assessed. No approvals were made.`
  } catch (error) {
    scanState.error = error instanceof Error ? error.message : 'Unable to perform identity checks.'
  } finally {
    scanState.running = false
  }
}

async function scanOne(id: string) {
  if (scanBusy[id]) return
  scanBusy[id] = true
  scanState.error = ''
  try {
    const batch = await admin.identityAutoCheck([id])
    for (const check of batch.results) automaticChecks[check.review_id] = check
    scanState.checkedAt = batch.checked_at
  } catch (error) {
    errors[id] = error instanceof Error ? error.message : 'Unable to check this source record.'
  } finally {
    scanBusy[id] = false
  }
}

function decision(reviewId: string) {
  return (decisions[reviewId] ??= { universityId: '', reason: '' })
}

function useSuggestion(reviewId: string, universityId: string) {
  decision(reviewId).universityId = universityId
  errors[reviewId] = ''
}

async function act(reviewId: string, action: 'approve' | 'reject' | 'defer') {
  const form = decision(reviewId)
  if (!form.reason.trim() || (action === 'approve' && !form.universityId.trim())) return
  if (busy[reviewId]) return
  busy[reviewId] = true
  errors[reviewId] = ''
  try {
    if (action === 'approve') {
      await admin.approveIdentityReview(reviewId, form.universityId.trim(), form.reason.trim())
    } else if (action === 'reject') {
      await admin.rejectIdentityReview(reviewId, form.reason.trim())
    } else {
      await admin.deferIdentityReview(reviewId, form.reason.trim())
    }
    await queue.run()
  } catch (error) {
    errors[reviewId] = error instanceof Error ? error.message : 'Unable to save this decision.'
  } finally {
    busy[reviewId] = false
  }
}
async function reopenDeferredIdentity(reviewId: string) {
  const reason = (reopenReasons[reviewId] ?? '').trim()
  if (reason.length < 10 || busy[reviewId]) return
  if (!window.confirm('Reopen this deferred identity review? The original decision will remain in the audit history.')) return
  busy[reviewId] = true
  errors[reviewId] = ''
  reopenNotice.message = ''
  try {
    await admin.reopenIdentityReview(reviewId, reason)
    delete reopenReasons[reviewId]
    reopenNotice.message = 'Review reopened. It is back in Pending review; the original deferred decision remains in the history.'
    if (status.value === 'pending') {
      await queue.run()
    } else {
      status.value = 'pending' // existing watcher refreshes the pending queue
    }
  } catch (error) {
    errors[reviewId] = error instanceof Error ? error.message : 'Unable to reopen this review.'
  } finally {
    busy[reviewId] = false
  }
}
</script>

<template>
  <div class="identity-workspace admin-module">
    <ReviewAutomationBar category="identity" />
    <section class="identity-hero">
      <div class="identity-hero-decoration" aria-hidden="true"><span></span><span></span><span></span></div>
      <div class="identity-hero-content">
        <p class="identity-eyebrow"><span class="identity-live-dot"></span> DATA TRUST CENTER <span class="identity-eyebrow-sep">/</span> INSTITUTION MATCHING</p>
        <h1>Institution identity <span>review</span></h1>
        <p>Compare official identifiers, source evidence, and suggested matches before linking an institution. Every decision stays auditable.</p>
        <div class="identity-hero-labels">
          <span><span aria-hidden="true">◇</span> Source-backed decisions</span>
          <span><span aria-hidden="true">✓</span> Automated identity check · manual approval stays required</span>
          <span><span aria-hidden="true">◎</span> Review history retained</span>
        </div>
      </div>
      <div class="identity-hero-aside" aria-label="Loaded reviews">
        <div class="identity-orb" aria-hidden="true"><span>✦</span></div>
        <span class="identity-count-label">Loaded reviews</span>
        <strong>{{ loadedCount }}</strong>
        <small>{{ status.value === 'pending' ? 'Awaiting your decision' : `Showing ${status.value} items` }}</small>
      </div>
    </section>

    <section class="identity-toolbar" aria-label="Identity review filters">
      <div class="identity-toolbar-label">
        <span class="identity-toolbar-icon" aria-hidden="true">☷</span>
        <div><strong>Review queue</strong><small>Focus on the decisions that matter now.</small></div>
      </div>
      <div class="identity-toolbar-actions">
        <div class="identity-field identity-state-field">
          <label for="identity-review-status">Review state</label>
          <select id="identity-review-status" v-model="status.value">
            <option value="pending">Pending review</option>
            <option value="approved">Approved links</option>
            <option value="rejected">Rejected</option>
            <option value="deferred">Deferred</option>
          </select>
        </div>
        <button class="identity-refresh identity-scan-all" type="button"
          :disabled="scanState.running || queue.loading.value || !queue.data.value?.items?.length"
          @click="scanVisible">
          {{ scanState.running ? 'Checking identities…' : `Check ${Math.min(loadedCount, 25)} visible automatically` }}
        </button>
        <button class="identity-refresh" type="button" :disabled="queue.loading.value" @click="queue.run()">
          <span :class="{ 'identity-spinning': queue.loading.value }" aria-hidden="true">↻</span>
          Refresh
        </button>
      </div>
    </section>

    <div class="identity-scan-banner" role="status">
      <strong>Automatic checks + human decisions</strong>
      <span>Checks use existing accepted identifiers, source metadata and recorded institution matches. They do not fetch new websites or approve links.</span>
      <small v-if="scanState.message">{{ scanState.message }} · {{ formatDateTime(scanState.checkedAt) }}</small>
      <small v-if="scanState.error" class="identity-scan-error" role="alert">{{ scanState.error }}</small>
    </div>

    <p v-if="reopenNotice.message" class="identity-reopen-notice" role="status">{{ reopenNotice.message }}</p>

    <div class="identity-results-caption">
      <div><span class="identity-results-pulse"></span><strong>{{ loadedCount }} {{ loadedCount === 1 ? 'review' : 'reviews' }} loaded</strong><span>· {{ status.value }} queue</span></div>
      <small>Official evidence first · Confirm weak matches manually</small>
    </div>

    <AsyncState
      :loading="queue.loading.value"
      :error="queue.error.value"
      :empty="!queue.data.value?.items.length"
      empty-title="No identity reviews in this state"
      empty-hint="Candidates with weak or conflicting matches will appear here after ingestion. Choose another review state or refresh the queue."
      @retry="queue.run"
    >
      <div class="identity-review-list">
        <article v-for="(item, index) in queue.data.value?.items" :key="item.id" class="identity-review-card" :style="{ '--identity-card-delay': `${Math.min(index, 6) * 55}ms` }">
          <header class="identity-card-header">
            <div class="identity-heading-cluster">
              <div class="identity-card-emblem" aria-hidden="true">⌂</div>
              <div class="identity-heading-text">
                <div class="identity-mini-label">INSTITUTION SOURCE RECORD <span>· {{ item.candidate.country_code ?? 'GLOBAL' }}</span></div>
                <h2>{{ item.candidate.name ?? 'Unnamed source record' }}</h2>
                <p>{{ item.source?.name ?? 'Unknown source' }} <span aria-hidden="true">·</span> Retrieved {{ item.source_document ? formatDateTime(item.source_document.retrieved_at) : 'date unavailable' }}</p>
              </div>
            </div>
            <div class="identity-header-actions">
              <span class="identity-status-badge" :class="`identity-status-${item.status}`">
                <span class="identity-status-dot" aria-hidden="true"></span>{{ item.status }}
              </span>
              <a v-if="item.source_document" class="identity-source-action" :href="item.source_document.url" target="_blank" rel="noopener noreferrer">
                Open original source <span aria-hidden="true">↗</span>
              </a>
            </div>
          </header>

          <div class="identity-card-body">
            <div class="identity-evidence-column">
              <div class="identity-overview-grid">
                <section class="identity-fact-box">
                  <span class="identity-fact-label">Source key</span>
                  <strong class="identity-mono">{{ item.external_key }}</strong>
                </section>
                <section class="identity-fact-box">
                  <span class="identity-fact-label">Official identifiers</span>
                  <strong class="identity-mono">{{ JSON.stringify(item.candidate.identifiers ?? {}) }}</strong>
                </section>
                <section class="identity-fact-box">
                  <span class="identity-fact-label">Website</span>
                  <a v-if="item.candidate.website" :href="item.candidate.website" target="_blank" rel="noopener noreferrer" class="identity-fact-link">{{ item.candidate.website }} ↗</a>
                  <span v-else class="identity-fact-missing">Not provided by source</span>
                </section>
                <section class="identity-fact-box">
                  <span class="identity-fact-label">Known aliases</span>
                  <strong>{{ (item.candidate.aliases ?? []).join(', ') || 'No aliases provided' }}</strong>
                </section>
              </div>

              <section class="identity-auto-check-panel" :class="`identity-auto-${automaticChecks[item.id]?.outcome ?? 'unchecked'}`">
                <div class="identity-auto-check-head">
                  <div>
                    <small>AUTOMATIC IDENTITY ASSESSMENT</small>
                    <h3>{{ automaticChecks[item.id] ? outcomeText[automaticChecks[item.id].outcome] : 'Not yet checked' }}</h3>
                  </div>
                  <button type="button" :disabled="!!scanBusy[item.id] || scanState.running" @click="scanOne(item.id)">
                    {{ scanBusy[item.id] ? 'Checking…' : 'Check source' }}
                  </button>
                </div>
                <template v-if="automaticChecks[item.id]">
                  <p v-if="automaticChecks[item.id].recommended_name" class="identity-auto-suggestion">
                    Suggested target: <strong>{{ automaticChecks[item.id].recommended_name }}</strong>
                    <button v-if="item.status === 'pending' && automaticChecks[item.id].recommended_university_id"
                      type="button" @click="useSuggestion(item.id, automaticChecks[item.id].recommended_university_id!)">Use for manual review</button>
                  </p>
                  <ul class="identity-auto-evidence-list">
                    <li v-for="(proof, proofIndex) in automaticChecks[item.id].evidence" :key="proofIndex" :class="`identity-evidence-${proof.level}`">{{ proof.message }}</li>
                  </ul>
                  <p class="identity-auto-human-note">No automatic approval. Verify the source and enter a reviewer reason below.</p>
                </template>
                <p v-else class="identity-auto-human-note">Run a check to compare the source with existing official identifier claims. You can still review manually.</p>
              </section>

              <section class="identity-match-panel" :class="{ 'identity-match-unknown': !item.suggested_university }">
                <div class="identity-panel-title-row">
                  <div class="identity-panel-title"><span class="identity-match-icon" aria-hidden="true">⇄</span><strong>Suggested institution match</strong></div>
                  <span class="identity-match-tag">{{ item.suggested_university ? 'Needs confirmation' : 'No suggested match' }}</span>
                </div>
                <template v-if="item.suggested_university">
                  <h3>{{ item.suggested_university.name }}</h3>
                  <p class="identity-match-subtitle">{{ item.suggested_university.country_code }} · Suggested canonical institution</p>
                  <code class="identity-uuid">{{ item.suggested_university.id }}</code>
                  <div class="identity-match-bottom">
                    <span>Review the identifiers and source website before approving.</span>
                    <button v-if="item.status === 'pending'" type="button" class="identity-use-match" @click="useSuggestion(item.id, item.suggested_university.id)">
                      Use this institution <span aria-hidden="true">↗</span>
                    </button>
                  </div>
                </template>
                <p v-else class="identity-match-subtitle">No canonical record has been suggested. Confirm a destination institution manually before linking.</p>
              </section>

              <section v-if="item.identity_review.length" class="identity-warning-panel" aria-label="Identity matching warnings">
                <div class="identity-warning-icon" aria-hidden="true">!</div>
                <div>
                  <strong>Identity checks need attention</strong>
                  <ul>
                    <li v-for="issue in item.identity_review" :key="`${issue.code}-${issue.message}`"><b>{{ issue.code }}</b> — {{ issue.message }}</li>
                  </ul>
                </div>
              </section>

              <div class="identity-accordion-stack">
                <details v-if="item.candidate.program_candidates?.length" class="identity-details" open>
                  <summary>
                    <span class="identity-details-icon">▤</span>
                    <strong>Source programme candidates</strong>
                    <span class="identity-detail-count">{{ item.candidate.program_candidate_count ?? item.candidate.program_candidates.length }}</span>
                    <span class="identity-details-chevron" aria-hidden="true">⌄</span>
                  </summary>
                  <div class="identity-details-body">
                    <ul class="identity-program-list">
                      <li v-for="program in item.candidate.program_candidates" :key="program.external_key">
                        <span class="identity-program-indicator" aria-hidden="true">●</span>
                        <div><strong>{{ program.title }}</strong><small>{{ program.discipline ?? 'Discipline unavailable' }}</small></div>
                      </li>
                    </ul>
                  </div>
                </details>

                <details v-if="item.source_document?.content_excerpt" class="identity-details">
                  <summary>
                    <span class="identity-details-icon">▧</span>
                    <strong>Retrieved source excerpt</strong>
                    <span class="identity-details-chevron" aria-hidden="true">⌄</span>
                  </summary>
                  <div class="identity-details-body">
                    <p class="identity-source-excerpt">{{ item.source_document.content_excerpt }}</p>
                    <p class="identity-evidence-footnote">HTTP {{ item.source_document.http_status ?? 'unknown' }} · {{ item.source_document.fetch_status ?? 'Fetch state unknown' }}</p>
                  </div>
                </details>

                <details v-if="item.suggested_university" class="identity-details">
                  <summary>
                    <span class="identity-details-icon">◇</span>
                    <strong>Canonical identity evidence</strong>
                    <span class="identity-detail-count">{{ item.suggested_university.accepted_identifiers?.length ?? 0 }}</span>
                    <span class="identity-details-chevron" aria-hidden="true">⌄</span>
                  </summary>
                  <div class="identity-details-body">
                    <p class="identity-plain-meta">Official website:
                      <a v-if="item.suggested_university.official_website_url" :href="item.suggested_university.official_website_url" target="_blank" rel="noopener noreferrer">{{ item.suggested_university.official_website_url }} ↗</a>
                      <span v-else>Not available</span>
                    </p>
                    <ul v-if="item.suggested_university.accepted_identifiers?.length" class="identity-identifier-list">
                      <li v-for="identifier in item.suggested_university.accepted_identifiers" :key="`${identifier.namespace}:${identifier.value}:${identifier.source_key}`">
                        <b>{{ identifier.namespace }}</b><code>{{ identifier.value }}</code><small>{{ identifier.scope }} · {{ identifier.source_key }}</small>
                      </li>
                    </ul>
                  </div>
                </details>

                <details v-if="item.events?.length || item.review_reason" class="identity-details">
                  <summary>
                    <span class="identity-details-icon">◷</span>
                    <strong>Review history</strong>
                    <span class="identity-details-chevron" aria-hidden="true">⌄</span>
                  </summary>
                  <div class="identity-details-body">
                    <p v-if="item.review_reason" class="identity-plain-meta">Decision reason: {{ item.review_reason }}</p>
                    <ul v-if="item.events?.length" class="identity-history-list">
                      <li v-for="event in item.events" :key="event.id"><strong>{{ event.action }}</strong> · {{ formatDateTime(event.created_at) }} · {{ event.reason }} · reviewer {{ event.actor_user_id }}</li>
                    </ul>
                  </div>
                </details>
              </div>
            </div>

            <aside class="identity-action-column">
              <div class="identity-decision-panel">
                <div class="identity-decision-panel-head">
                  <span class="identity-decision-icon" aria-hidden="true">✓</span>
                  <div><small>REVIEW WORKFLOW</small><h3>{{ item.status === 'pending' ? 'Make a decision' : 'Decision recorded' }}</h3></div>
                </div>

                <template v-if="item.status === 'pending'">
                  <p class="identity-decision-hint">Confirm the institution identity, then record why you approve, reject, or defer this match.</p>
                  <div class="identity-field">
                    <label :for="`target-${item.id}`">University UUID to link <span>(approval only)</span></label>
                    <input :id="`target-${item.id}`" v-model.trim="decision(item.id).universityId" class="identity-uuid-input" type="text" autocomplete="off" spellcheck="false" placeholder="Paste a university UUID" />
                    <small v-if="item.suggested_university">Use the suggested institution above to fill this field.</small>
                  </div>
                  <div class="identity-field">
                    <label :for="`reason-${item.id}`">Decision reason <span>(required)</span></label>
                    <textarea :id="`reason-${item.id}`" v-model="decision(item.id).reason" rows="4" placeholder="Explain the identity evidence behind this decision..." maxlength="2000"></textarea>
                    <small>This explanation will be saved to the audit history.</small>
                  </div>
                  <p v-if="errors[item.id]" class="identity-inline-error" role="alert">{{ errors[item.id] }}</p>
                  <div class="identity-decision-actions">
                    <button type="button" class="identity-action-approve" :disabled="busy[item.id] || !decision(item.id).reason.trim() || !decision(item.id).universityId.trim()" @click="act(item.id, 'approve')">
                      {{ busy[item.id] ? 'Saving…' : 'Approve link' }} <span aria-hidden="true">↗</span>
                    </button>
                    <button type="button" class="identity-action-secondary identity-action-defer" :disabled="busy[item.id] || !decision(item.id).reason.trim()" @click="act(item.id, 'defer')">Defer review</button>
                    <button type="button" class="identity-action-secondary identity-action-reject" :disabled="busy[item.id] || !decision(item.id).reason.trim()" @click="act(item.id, 'reject')">Reject match</button>
                  </div>
                  <p class="identity-action-note"><span aria-hidden="true">◇</span> Approval only attaches this source identity to the specified institution. It does not merge or delete records.</p>
                </template>
                <template v-else>
                  <span class="identity-decision-status" :class="`identity-status-${item.status}`">{{ item.status }}</span>
                  <p v-if="item.reviewed_at" class="identity-decision-hint">Reviewed {{ formatDateTime(item.reviewed_at) }}</p>
                  <p v-if="item.review_reason" class="identity-recorded-reason">{{ item.review_reason }}</p>
                  <p v-if="item.resolved_university_id" class="identity-plain-meta">Linked university: <code>{{ item.resolved_university_id }}</code></p>
                  <div v-if="item.status === 'deferred'" class="identity-reopen-panel">
                    <strong>Deferred by mistake?</strong>
                    <p>Return this source to Pending review. Previous decisions stay in the audit history, and no institution is approved automatically.</p>
                    <label :for="`reopen-reason-${item.id}`">Reason for reopening <span>(required)</span></label>
                    <textarea :id="`reopen-reason-${item.id}`" v-model="reopenReasons[item.id]"
                      rows="3" maxlength="2000" placeholder="For example: Deferred accidentally; identity evidence needs another review."></textarea>
                    <p v-if="errors[item.id]" class="identity-inline-error" role="alert">{{ errors[item.id] }}</p>
                    <button type="button" class="identity-action-reopen"
                      :disabled="busy[item.id] || (reopenReasons[item.id] ?? '').trim().length < 10"
                      @click="reopenDeferredIdentity(item.id)">
                      {{ busy[item.id] ? 'Reopening…' : '↺ Reopen review' }}
                    </button>
                  </div>
                </template>
              </div>

              <div v-if="item.source" class="identity-provenance-card">
                <div class="identity-provenance-heading"><span aria-hidden="true">▣</span><strong>Source provenance</strong></div>
                <dl>
                  <div><dt>Publisher</dt><dd>{{ item.source.owner_or_publisher ?? 'Publisher unknown' }}</dd></div>
                  <div><dt>Usage policy</dt><dd>{{ item.source.allowed_use_policy ?? 'Not specified' }}</dd></div>
                </dl>
                <p v-if="item.source.license_notes">{{ item.source.license_notes }}</p>
                <a v-if="item.source.terms_url" :href="item.source.terms_url" target="_blank" rel="noopener noreferrer">Read source terms <span aria-hidden="true">↗</span></a>
              </div>
            </aside>
          </div>
        </article>
      </div>
    </AsyncState>
  </div>
</template>

<style scoped>
.identity-workspace{--identity-ink:#153b30;--identity-muted:#668175;--identity-green:#07845e;color:var(--identity-ink);display:grid;gap:20px;padding-bottom:34px;min-width:0}
.identity-hero{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:space-between;gap:40px;min-height:260px;padding:38px clamp(24px,3vw,44px);border:1px solid #cfe8db;border-radius:25px;background:radial-gradient(circle at 74% 10%,rgba(60,218,145,.17),transparent 31%),linear-gradient(120deg,#f8fffb,#eafaf1 66%,#e3f5ec);box-shadow:0 16px 42px rgba(16,85,56,.07);isolation:isolate}
.identity-hero-decoration{position:absolute;right:-80px;top:-210px;width:590px;height:590px;border-radius:50%;border:1px solid rgba(11,143,96,.12);box-shadow:0 0 0 62px rgba(25,190,117,.03),0 0 0 125px rgba(25,190,117,.02);pointer-events:none;animation:identity-halo 13s ease-in-out infinite alternate}
.identity-hero-decoration span{position:absolute;width:8px;height:8px;border-radius:50%;background:#45d4a0;box-shadow:0 0 16px #45d4a0;animation:identity-blink 4s ease-in-out infinite}
.identity-hero-decoration span:nth-child(1){left:110px;bottom:120px}.identity-hero-decoration span:nth-child(2){right:72px;bottom:200px;animation-delay:-1.4s}.identity-hero-decoration span:nth-child(3){right:170px;top:110px;animation-delay:-2.6s}
.identity-hero-content{position:relative;z-index:1;max-width:810px}.identity-eyebrow{display:flex;align-items:center;flex-wrap:wrap;gap:10px;font-size:.69rem;letter-spacing:.15em;color:#06845e;font-weight:850;margin:0 0 14px}.identity-live-dot,.identity-results-pulse,.identity-status-dot{width:9px;height:9px;display:inline-block;flex:none;border-radius:50%;background:#18b881;box-shadow:0 0 0 5px rgba(24,184,129,.12)}.identity-eyebrow-sep{color:#9ccdb7}
.identity-hero h1{font-size:clamp(2rem,3vw,3.1rem);line-height:1.08;letter-spacing:-.05em;font-weight:850;margin:0 0 14px;color:#143b30}.identity-hero h1 span{background:linear-gradient(95deg,#086248,#10b87f);background-clip:text;-webkit-background-clip:text;color:transparent}.identity-hero-content>p:not(.identity-eyebrow){max-width:650px;color:#587b6b;font-size:.95rem;line-height:1.7;margin:0}.identity-hero-labels{display:flex;gap:10px;flex-wrap:wrap;margin-top:23px}.identity-hero-labels span{display:inline-flex;align-items:center;gap:7px;border:1px solid #ccebd9;background:rgba(255,255,255,.73);border-radius:999px;padding:8px 12px;font-size:.7rem;color:#286b52;font-weight:730}.identity-hero-labels span span{font-weight:900;font-size:.9rem;color:#169f74}
.identity-hero-aside{position:relative;z-index:1;display:grid;place-items:center;text-align:center;min-width:168px;padding:20px 19px;background:rgba(255,255,255,.78);border:1px solid rgba(191,229,206,.96);border-radius:23px;box-shadow:0 18px 45px rgba(19,102,65,.12);backdrop-filter:blur(14px);animation:identity-float 6s ease-in-out infinite}
.identity-orb{width:44px;height:44px;display:grid;place-items:center;border-radius:50%;background:linear-gradient(140deg,#dff9eb,#98e9bc);color:#0a9368;box-shadow:inset 0 0 0 1px #c0edd3;margin-bottom:10px}.identity-orb span{font-size:1.25rem;animation:identity-orb-spin 13s linear infinite}.identity-count-label{font-size:.73rem;color:#608677;font-weight:730}.identity-hero-aside strong{display:block;font-size:2.8rem;letter-spacing:-.06em;color:#0b7756;line-height:1.2}.identity-hero-aside small{font-size:.69rem;line-height:1.5;color:#638275}
.identity-toolbar{display:flex;align-items:center;justify-content:space-between;gap:20px;background:#fff;border:1px solid #e0eee5;border-radius:20px;padding:16px 20px;box-shadow:0 8px 30px rgba(28,93,60,.05)}.identity-toolbar-label{display:flex;align-items:center;gap:13px}.identity-toolbar-label strong,.identity-toolbar-label small{display:block}.identity-toolbar-label strong{font-size:.93rem;font-weight:800}.identity-toolbar-label small{color:#718678;font-size:.75rem}.identity-toolbar-icon{display:grid;place-items:center;width:42px;height:42px;flex:none;background:#e5f7ed;border-radius:13px;color:#087b57;font-size:1.3rem}.identity-toolbar-actions{display:flex;align-items:end;gap:11px}.identity-field{display:grid;gap:7px;min-width:0}.identity-field label{font-size:.76rem;font-weight:790;color:#24493b}.identity-field label span{font-size:.69rem;font-weight:600;color:#82978b}.identity-field input,.identity-field textarea,.identity-field select{width:100%;border:1px solid #ccdfd3;border-radius:11px;background:#fff;padding:12px 13px;color:#183d2f;font:inherit;font-size:.85rem;transition:border-color .2s,box-shadow .2s;box-sizing:border-box}.identity-field input:focus,.identity-field textarea:focus,.identity-field select:focus{outline:2px solid rgba(13,169,117,.18);outline-offset:1px;border-color:#40b88b}.identity-field textarea{resize:vertical;min-height:116px;line-height:1.55}.identity-field small{font-size:.7rem;line-height:1.5;color:#7e9488}.identity-state-field select{min-width:180px;padding:11px 14px;cursor:pointer}
.identity-refresh{display:inline-flex;align-items:center;justify-content:center;gap:9px;min-height:43px;border:1px solid #c9e7d5;background:#f2fbf6;color:#087456;border-radius:11px;padding:10px 15px;cursor:pointer;font-weight:800;font-size:.78rem;transition:transform .24s,background .24s,box-shadow .24s}.identity-refresh:hover:not(:disabled){background:#e4f8eb;transform:translateY(-2px);box-shadow:0 12px 24px rgba(16,124,78,.1)}.identity-refresh span{font-size:1.2rem;line-height:1}.identity-spinning{animation:identity-orb-spin 1.1s linear infinite}.identity-refresh:disabled{cursor:wait;opacity:.62}
.identity-results-caption{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 4px;color:#617d6d;font-size:.76rem}.identity-results-caption>div{display:flex;gap:10px;align-items:center}.identity-results-caption strong{color:#315a47}.identity-results-caption small{color:#84998d}.identity-results-pulse{width:7px;height:7px;box-shadow:0 0 0 4px rgba(24,184,129,.1)}
.identity-review-list{display:grid;gap:24px}.identity-review-card{border:1px solid #dcece2;border-radius:24px;background:#fff;overflow:hidden;box-shadow:0 18px 52px rgba(12,70,48,.08);animation:identity-card-enter .65s both;animation-delay:var(--identity-card-delay,0ms)}
.identity-card-header{padding:23px 26px;display:flex;align-items:center;justify-content:space-between;gap:18px;border-bottom:1px solid #e8f1eb;background:linear-gradient(105deg,#fbfffc,#f6fcf8)}.identity-heading-cluster{display:flex;align-items:center;gap:16px;min-width:0}.identity-card-emblem{flex:none;display:grid;place-items:center;width:56px;height:56px;border-radius:17px;background:linear-gradient(145deg,#d9f6e5,#abdfc5);color:#087e5a;font-size:2rem;box-shadow:inset 0 0 0 1px rgba(15,128,76,.08)}.identity-heading-text{min-width:0}.identity-mini-label{font-size:.65rem;letter-spacing:.12em;font-weight:850;color:#15956c}.identity-mini-label span{color:#789d89}.identity-card-header h2{font-size:clamp(1.28rem,1.7vw,1.75rem);line-height:1.25;letter-spacing:-.035em;font-weight:850;color:#163e2f;margin:5px 0 5px}.identity-card-header p{margin:0;color:#718579;font-size:.77rem;line-height:1.55}.identity-header-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:flex-end}.identity-status-badge,.identity-decision-status{display:inline-flex;align-items:center;gap:8px;border-radius:999px;padding:8px 12px;font-size:.73rem;font-weight:800;text-transform:capitalize;background:#fff9e6;border:1px solid #f4e2a8;color:#906712}.identity-status-badge .identity-status-dot{background:#dfa332;width:7px;height:7px;box-shadow:0 0 0 4px rgba(223,163,50,.1)}.identity-status-approved{background:#e5f8ed!important;border-color:#b7e7ce!important;color:#138257!important}.identity-status-rejected{background:#fef0ee!important;border-color:#f4d0c8!important;color:#af4735!important}.identity-status-deferred{background:#eef3fc!important;border-color:#d2e1f4!important;color:#4e6f9a!important}.identity-source-action{display:inline-flex;align-items:center;gap:10px;padding:10px 13px;color:#086f51;background:#fff;border:1px solid #cde5d6;border-radius:11px;font-weight:790;font-size:.76rem;text-decoration:none;transition:transform .2s,box-shadow .2s}.identity-source-action:hover{color:#064b37;text-decoration:none;transform:translateY(-2px);box-shadow:0 10px 22px rgba(23,110,74,.08)}
.identity-card-body{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(300px,.78fr);gap:23px;padding:24px}.identity-evidence-column,.identity-action-column{min-width:0}.identity-evidence-column{display:grid;gap:16px;align-content:start}.identity-overview-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}.identity-fact-box{min-width:0;padding:16px 17px;border:1px solid #e2eee6;border-radius:15px;background:#fbfdfb;display:grid;align-content:start;gap:6px}.identity-fact-label{font-size:.69rem;font-weight:800;color:#769183;text-transform:uppercase;letter-spacing:.075em}.identity-fact-box strong,.identity-fact-box .identity-fact-link,.identity-fact-missing{font-size:.81rem;font-weight:700;line-height:1.55;overflow-wrap:anywhere}.identity-fact-box .identity-fact-link{color:#0b8660;text-decoration:underline;text-underline-offset:3px}.identity-fact-missing{color:#94a39a;font-weight:600}.identity-mono{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.74rem!important;font-weight:600!important}
.identity-match-panel{padding:19px 20px;background:linear-gradient(135deg,#ecf9f2,#f8fdf9);border:1px solid #cde8d9;border-radius:18px}.identity-panel-title-row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.identity-panel-title{display:flex;align-items:center;gap:10px;color:#135d44;font-size:.86rem}.identity-match-icon{display:grid;place-items:center;width:32px;height:32px;border-radius:10px;background:#d5f3e3;font-size:1.1rem;color:#0a9668}.identity-match-tag{font-size:.66rem;letter-spacing:.02em;font-weight:810;color:#ab7c20;background:#fff3d5;border:1px solid #f3e4ba;border-radius:999px;padding:6px 10px}.identity-match-panel h3{font-size:1.26rem;letter-spacing:-.035em;margin:14px 0 3px;color:#143d2e}.identity-match-subtitle{font-size:.77rem;color:#69877b;margin:0 0 10px;line-height:1.6}.identity-uuid{display:block;width:fit-content;max-width:100%;font-size:.72rem;overflow-wrap:anywhere;background:#fff;border:1px solid #dcece4;border-radius:8px;padding:8px 11px;color:#385e4d}.identity-match-bottom{display:flex;justify-content:space-between;align-items:center;gap:15px;flex-wrap:wrap;margin-top:13px}.identity-match-bottom>span{font-size:.72rem;color:#709082;line-height:1.5;flex:1}.identity-use-match{display:inline-flex;align-items:center;gap:7px;padding:9px 12px;border-radius:10px;border:1px solid #9bd8b8;background:#fff;font-size:.72rem;font-weight:830;color:#0d7553;cursor:pointer;transition:transform .2s,box-shadow .2s}.identity-use-match:hover{transform:translateY(-2px);box-shadow:0 9px 20px rgba(12,109,76,.12)}.identity-match-unknown{background:#fafcfb}
.identity-warning-panel{display:flex;gap:13px;align-items:flex-start;padding:16px 17px;border:1px solid #f5dfbd;background:#fff9ee;border-radius:15px}.identity-warning-icon{width:30px;height:30px;display:grid;place-items:center;flex:none;border-radius:10px;background:#fff0ce;color:#ab761f;font-weight:900}.identity-warning-panel strong{font-size:.82rem;color:#8e5e13}.identity-warning-panel ul{list-style:none;padding:0;margin:6px 0 0;display:grid;gap:5px}.identity-warning-panel li{font-size:.77rem;line-height:1.7;color:#8e724b}.identity-warning-panel li b{font-family:ui-monospace,Consolas,monospace;font-size:.71rem;color:#845b1c}
.identity-accordion-stack{display:grid;gap:10px}.identity-details{border:1px solid #e0ede3;border-radius:14px;background:#fff;overflow:hidden}.identity-details[open]{background:#fbfffc;box-shadow:0 6px 22px rgba(21,94,57,.045)}.identity-details summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:13px 16px;color:#235640;font-size:.8rem}.identity-details summary::-webkit-details-marker{display:none}.identity-details summary:hover{background:#f1faf5}.identity-details summary strong{flex:1}.identity-details-icon{display:grid;place-items:center;flex:none;width:31px;height:31px;border-radius:9px;background:#e9f7ee;color:#0f8961;font-size:.95rem}.identity-detail-count{display:grid;place-items:center;min-width:24px;height:23px;border-radius:7px;padding:0 6px;color:#0d805b;background:#e0f3e7;font-size:.69rem;font-weight:800}.identity-details-chevron{font-size:1.2rem;transition:transform .2s}.identity-details[open] .identity-details-chevron{transform:rotate(180deg)}.identity-details-body{border-top:1px solid #e9f1eb;padding:14px 16px}.identity-program-list,.identity-history-list,.identity-identifier-list{list-style:none;margin:0;padding:0;display:grid;gap:9px}.identity-program-list li{display:flex;align-items:flex-start;gap:11px;padding:11px 12px;background:#fff;border:1px solid #e9f0ea;border-radius:11px}.identity-program-indicator{color:#13ad79;font-size:.49rem;margin-top:6px}.identity-program-list strong,.identity-program-list small{display:block}.identity-program-list strong{font-size:.79rem;color:#355646;line-height:1.5}.identity-program-list small{font-size:.71rem;color:#879789;margin-top:2px}.identity-source-excerpt{font-size:.75rem;line-height:1.75;white-space:pre-wrap;overflow-wrap:anywhere;max-height:230px;overflow:auto;margin:0;color:#436656}.identity-evidence-footnote,.identity-plain-meta{font-size:.73rem;line-height:1.7;color:#698376;margin:10px 0 0;overflow-wrap:anywhere}.identity-identifier-list li{display:flex;flex-wrap:wrap;gap:9px;align-items:center;font-size:.73rem}.identity-identifier-list li code,.identity-plain-meta code{overflow-wrap:anywhere;color:#2a7452}.identity-identifier-list li small{color:#819588}.identity-history-list li{font-size:.75rem;color:#6a8174;line-height:1.7}
.identity-action-column{display:grid;align-content:start;gap:14px}.identity-decision-panel{border:1px solid #cee7d9;border-radius:19px;background:linear-gradient(165deg,#ffffff,#f8fdf9);padding:20px;box-shadow:0 14px 32px rgba(19,96,61,.075)}.identity-decision-panel-head{display:flex;align-items:center;gap:12px;margin-bottom:14px}.identity-decision-icon{display:grid;place-items:center;flex:none;width:43px;height:43px;border-radius:13px;background:linear-gradient(140deg,#d8f7e6,#b5ead0);color:#0c7d56;font-size:1.2rem;font-weight:900}.identity-decision-panel-head small{display:block;color:#179069;font-size:.63rem;letter-spacing:.13em;font-weight:850}.identity-decision-panel-head h3{font-size:1.22rem;letter-spacing:-.035em;color:#1c4836;margin:2px 0 0}.identity-decision-hint{font-size:.77rem;line-height:1.75;color:#70897c;margin:0 0 17px}.identity-decision-panel .identity-field{margin-bottom:14px}.identity-decision-panel .identity-field input,.identity-decision-panel .identity-field textarea{background:white}.identity-uuid-input{font-family:ui-monospace,SFMono-Regular,Consolas,monospace!important;font-size:.73rem!important}.identity-decision-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin-top:18px}.identity-decision-actions button{min-height:42px;border-radius:11px;padding:10px 12px;cursor:pointer;font-size:.77rem;font-weight:820;transition:transform .2s,box-shadow .2s,border-color .2s}.identity-decision-actions button:hover:not(:disabled){transform:translateY(-2px)}.identity-decision-actions button:disabled{opacity:.55;cursor:not-allowed}.identity-action-approve{display:flex;align-items:center;justify-content:center;gap:8px;grid-column:1/-1;background:linear-gradient(135deg,#10a977,#087854);border:1px solid #0a8d61;color:white;box-shadow:0 12px 20px rgba(13,139,93,.17)}.identity-action-approve:hover:not(:disabled){box-shadow:0 16px 25px rgba(13,139,93,.25)}.identity-action-secondary{background:white;border:1px solid #d5e6dc;color:#476955}.identity-action-defer:hover:not(:disabled){border-color:#bddacf}.identity-action-reject{color:#a95344;background:#fff9f8;border-color:#f1d8d1}.identity-action-reject:hover:not(:disabled){border-color:#dfa69c}.identity-action-note{display:flex;gap:8px;margin:16px 0 0;font-size:.69rem;line-height:1.75;color:#829789}.identity-action-note span{font-size:1rem;color:#43b98a}.identity-inline-error{background:#fef0ee;border:1px solid #f4cbc4;color:#ab3c2c;font-size:.75rem;border-radius:10px;padding:10px 12px;margin:0}.identity-recorded-reason{color:#577366;font-size:.81rem;line-height:1.7;padding:13px;background:#fff;border:1px solid #e1ede5;border-radius:11px}
.identity-provenance-card{padding:18px;border-radius:17px;border:1px solid #e0ece4;background:#fcfdfc}.identity-provenance-heading{display:flex;align-items:center;gap:9px;color:#315c49;font-size:.83rem;margin-bottom:13px}.identity-provenance-heading span{display:grid;place-items:center;width:29px;height:29px;border-radius:9px;background:#eaf7ef;color:#0e9163}.identity-provenance-card dl{display:grid;gap:10px;margin:0}.identity-provenance-card dl div{display:grid;gap:3px}.identity-provenance-card dt{font-size:.68rem;letter-spacing:.07em;text-transform:uppercase;font-weight:800;color:#8a9f92}.identity-provenance-card dd{margin:0;color:#436753;font-size:.75rem;line-height:1.7;overflow-wrap:anywhere}.identity-provenance-card p{font-size:.7rem;line-height:1.8;color:#7b8e81;margin:12px 0 0}.identity-provenance-card a{display:inline-flex;align-items:center;gap:8px;color:#0a8260;font-size:.76rem;font-weight:780;margin-top:14px;text-decoration:none}.identity-provenance-card a:hover{text-decoration:underline}
@keyframes identity-halo{from{transform:translate(0,0) scale(1)}to{transform:translate(-24px,21px) scale(1.09)}}@keyframes identity-float{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}@keyframes identity-orb-spin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}@keyframes identity-blink{0%,100%{opacity:.4;transform:scale(.8)}50%{opacity:1;transform:scale(1.22)}}@keyframes identity-card-enter{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}
@media(max-width:1200px){.identity-card-body{grid-template-columns:minmax(0,1.1fr) minmax(280px,.9fr)}.identity-fact-box{padding:14px}.identity-hero-labels{max-width:560px}}
@media(max-width:960px){.identity-card-body{grid-template-columns:1fr}.identity-action-column{grid-template-columns:1fr 1fr;align-items:start}.identity-hero{padding:30px}.identity-hero-aside{min-width:145px}}
@media(max-width:740px){.identity-hero{align-items:flex-start;flex-direction:column;gap:24px}.identity-hero-aside{width:100%;display:flex;justify-content:flex-start;text-align:left;gap:12px;padding:14px}.identity-orb{margin-bottom:0}.identity-hero-aside strong{font-size:1.7rem}.identity-hero-aside small{margin-left:auto}.identity-toolbar{align-items:flex-start;flex-direction:column}.identity-toolbar-actions{width:100%;justify-content:space-between}.identity-state-field{flex:1}.identity-state-field select{width:100%}.identity-results-caption{align-items:flex-start;flex-direction:column}.identity-card-header{align-items:flex-start;flex-direction:column}.identity-header-actions{justify-content:flex-start}.identity-action-column{grid-template-columns:1fr}.identity-card-body{padding:16px}.identity-card-header{padding:18px}.identity-overview-grid{grid-template-columns:1fr 1fr}}
@media(max-width:480px){.identity-hero{padding:24px 20px}.identity-hero h1{font-size:2rem}.identity-hero-labels{gap:7px}.identity-hero-labels span{padding:7px 9px;font-size:.65rem}.identity-overview-grid{grid-template-columns:1fr}.identity-card-header h2{font-size:1.33rem}.identity-card-emblem{width:46px;height:46px}.identity-heading-cluster{gap:11px}.identity-source-action{width:100%;justify-content:center}.identity-refresh{min-width:110px}.identity-match-panel{padding:16px}.identity-card-body{gap:14px}}
@media(prefers-reduced-motion:reduce){.identity-workspace *, .identity-workspace *::before,.identity-workspace *::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}

/* Automatic identity prechecks: compact, accessible, manual decisions unchanged. */
.identity-scan-banner{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;background:#f0faf6;border:1px solid #cce9da;padding:13px 18px;border-radius:15px;margin:10px 0 16px;color:#164e3a}
.identity-scan-banner strong{font-size:13px}
.identity-scan-banner span{font-size:12px;max-width:700px}
.identity-scan-banner small{flex-basis:100%;font-size:11px}
.identity-scan-error{color:#ab3636!important}
.identity-scan-all{background:#e3f9ed!important;color:#08684b!important;border-color:#c0e3d0!important;font-weight:800!important}
.identity-auto-check-panel{background:#f4faf7;border:1px solid #cfe7db;border-radius:14px;padding:16px;margin:16px 0;}
.identity-auto-check-head{display:flex;gap:12px;justify-content:space-between;align-items:center}
.identity-auto-check-head small{font-size:10px;letter-spacing:.12em;font-weight:850;color:#2d856b}
.identity-auto-check-head h3{margin:5px 0 0;color:#154c3d;font-size:15px;line-height:1.4}
.identity-auto-check-head button,.identity-auto-suggestion button{border:1px solid #9cddc0;background:white;border-radius:10px;padding:10px 12px;color:#067659;font-size:12px;font-weight:800;cursor:pointer}
.identity-auto-check-head button:hover:not(:disabled),.identity-auto-suggestion button:hover{background:#ddf6e8}
.identity-auto-check-head button:disabled{opacity:.55;cursor:wait}
.identity-auto-suggestion{font-size:12px;margin:12px 0;color:#1b5543;display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.identity-auto-evidence-list{padding:0;margin:13px 0;list-style:none;display:grid;gap:7px}
.identity-auto-evidence-list li{font-size:12px;line-height:1.5;padding:8px 10px;border-radius:8px;background:white;border-left:3px solid #adcfc2;color:#405b50}
.identity-auto-evidence-list .identity-evidence-positive{border-left-color:#00a36c}
.identity-auto-evidence-list .identity-evidence-warning{border-left-color:#d7a13c}
.identity-auto-evidence-list .identity-evidence-danger{border-left-color:#bf5151}
.identity-auto-human-note{font-size:11px;line-height:1.5;color:#55746a;margin:10px 0 0}
.identity-auto-conflict{border-color:#eeacac;background:#fff7f4}
.identity-auto-strong_match{border-color:#9bddbd;background:#effbf3}
@media(max-width:760px){.identity-auto-check-head{align-items:flex-start;flex-direction:column}.identity-toolbar-actions{flex-wrap:wrap}}
@media(prefers-reduced-motion:reduce){.identity-auto-check-panel,.identity-scan-banner{animation:none!important;transition:none!important}}

/* Reopen is an explicit correction, not an approval or data reset. */
.identity-reopen-panel{margin-top:17px;padding:16px;border:1px solid #bbe1cf;border-radius:13px;background:#f0faf5;display:grid;gap:10px}
.identity-reopen-panel>strong{color:#114c39;font-size:14px}
.identity-reopen-panel p{margin:0;color:#527468;font-size:12px;line-height:1.55}
.identity-reopen-panel label{font-size:12px;font-weight:750;color:#245944}
.identity-reopen-panel label span{font-weight:450}
.identity-reopen-panel textarea{resize:vertical;min-height:78px;width:100%;border-radius:9px;border:1px solid #c7dfd3;background:white;padding:10px;color:#164b37;font:inherit;font-size:12px;box-sizing:border-box}
.identity-reopen-panel textarea:focus-visible{outline:2px solid #09976b;outline-offset:2px}
.identity-action-reopen{border:0;border-radius:10px;padding:12px 16px;background:linear-gradient(120deg,#087e5a,#095e46);color:#fff;font-weight:800;cursor:pointer;text-align:center}
.identity-action-reopen:disabled{opacity:.48;cursor:not-allowed}
.identity-action-reopen:focus-visible{outline:3px solid #69c9ac;outline-offset:2px}
.identity-reopen-notice{border:1px solid #b5dfc9;border-radius:12px;padding:12px 16px;color:#16543e;background:#eaf8ef;font-size:13px;line-height:1.5}
@media(prefers-reduced-motion:reduce){.identity-reopen-panel,.identity-action-reopen{animation:none!important;transition:none!important}}
</style>
