<script setup lang="ts">
import { computed } from 'vue'
import { admin } from '../../services/api/admin'
import { useAsync } from '../../composables/useAsync'
import { useAuthStore } from '../../stores/auth'
import { formatDateTime, formatNumber, humanize } from '../../utils/format'
import AdminIcon from '../../components/AdminIcon.vue'
import AsyncState from '../../components/AsyncState.vue'
import StatusBadge from '../../components/StatusBadge.vue'

const auth = useAuthStore()

// Independent live requests: a failed endpoint does not hide the rest of the dashboard.
const identity = useAsync(() => admin.identityReviews({ status: 'pending', page_size: 1 }), { immediate: true })
const institutions = useAsync(() => admin.institutionReviews({ page_size: 6 }), { immediate: true })
const programmes = useAsync(() => admin.programPublicationReviews({ status: 'candidate', page_size: 1 }), { immediate: true })
const demoCatalogue = useAsync(() => admin.demoCatalogue(), { immediate: true })
const queue = useAsync(() => admin.reviewQueue({ page_size: 5 }), { immediate: true })
const sources = useAsync(() => admin.sources({ page_size: 1 }), { immediate: true })
const jobs = useAsync(() => auth.isAdmin ? admin.jobs({ page_size: 5 }) : Promise.resolve(null), { immediate: true })

const refreshing = computed(() => [identity, institutions, programmes, demoCatalogue, queue, sources, jobs].some((request) => request.loading.value))
const metrics = computed(() => [
  { label: 'Pending identity checks', icon: 'identity', value: identity.data.value?.total_items, loading: identity.loading.value, error: identity.error.value, to: '/admin/identity-reviews', tone: 'purple' },
  { label: 'Institution packages', icon: 'university', value: institutions.data.value?.total_items, loading: institutions.loading.value, error: institutions.error.value, to: '/admin/institution-reviews', tone: 'blue' },
  { label: 'Candidate programmes', icon: 'programs', value: programmes.data.value?.total_items, loading: programmes.loading.value, error: programmes.error.value, to: '/admin/program-publication', tone: 'green' },
  { label: 'Facts for review', icon: 'review', value: queue.data.value?.total_items, loading: queue.loading.value, error: queue.error.value, to: '/admin/review', tone: 'amber' },
])
const recentJobs = computed(() => jobs.data.value?.items ?? [])
const hasErrors = computed(() => [identity, institutions, programmes, demoCatalogue, queue, sources, jobs].some((request) => request.error.value != null))

function refresh() {
  void identity.run()
  void institutions.run()
  void programmes.run()
  void demoCatalogue.run()
  void queue.run()
  void sources.run()
  if (auth.isAdmin) void jobs.run()
}
</script>

<template>
  <div class="admin-dashboard grad-admin-upgraded grad-admin-home">
    <div class="admin-dash-intro">
      <div><div class="admin-eyebrow"><span class="admin-eyebrow-line" /> OVERVIEW / OPERATIONS</div><h1>Admin dashboard<span class="admin-title-dot">.</span></h1><p>One place to manage institution evidence, programme publication and data quality.</p></div>
      <div class="admin-dash-actions"><button class="admin-btn-secondary" type="button" :disabled="refreshing" @click="refresh"><AdminIcon name="refresh" :size="17" /> {{ refreshing ? 'Refreshing…' : 'Refresh data' }}</button><RouterLink class="admin-btn-primary" to="/admin/review"><AdminIcon name="review" :size="17" /> Open review queue <AdminIcon name="arrow" :size="16" /></RouterLink></div>
    </div>

    <div class="admin-welcome-banner"><div class="admin-welcome-content"><span class="admin-welcome-kicker"><AdminIcon name="spark" :size="16" /> YOUR REVIEW WORKSPACE</span><h2>Keep every recommendation<br /><em>backed by evidence.</em></h2><p>Review imported data, resolve identity matches, and publish programmes only when the source evidence is ready.</p><RouterLink to="/admin/program-publication" class="admin-welcome-link">Review candidate programmes <AdminIcon name="arrow" :size="17" /></RouterLink></div><div class="admin-welcome-visual" aria-hidden="true"><div class="admin-visual-orbit orbit-one"></div><div class="admin-visual-orbit orbit-two"></div><div class="admin-visual-center"><AdminIcon name="university" :size="46" /></div><div class="admin-visual-ping ping-one"></div><div class="admin-visual-ping ping-two"></div></div></div>

    <div class="admin-section-title"><div><h2>At a glance</h2><p>Live review workflow totals. Synthetic catalogue records are shown separately below.</p></div><span class="admin-live-label"><span class="admin-status-dot" /> LIVE DATA</span></div>
    <div class="admin-metric-grid">
      <RouterLink v-for="metric in metrics" :key="metric.label" :to="metric.to" class="admin-metric-card" :class="`admin-tone-${metric.tone}`">
        <div class="admin-metric-top"><div class="admin-metric-icon"><AdminIcon :name="metric.icon" :size="22" /></div><AdminIcon name="arrow" :size="18" class="admin-metric-arrow" /></div>
        <div v-if="metric.loading && metric.value === undefined" class="admin-metric-value admin-metric-loading" aria-label="Loading">···</div>
        <div v-else class="admin-metric-value">{{ metric.value === undefined ? '—' : formatNumber(metric.value, 0) }}</div>
        <div class="admin-metric-name">{{ metric.label }}</div>
        <div class="admin-metric-bottom">{{ metric.error ? 'Unable to load · refresh to retry' : metric.value === undefined ? 'Loading live count' : 'View and manage records' }}</div>
      </RouterLink>
    </div>
    <p v-if="hasErrors" class="admin-data-warning" role="alert"><AdminIcon name="info" :size="17" /> Some metrics could not be loaded. Your other dashboard sections remain available. <button type="button" @click="refresh">Retry</button></p>

    <div class="admin-section-title admin-secondary-heading"><div><h2>Synthetic demo catalogue</h2><p>Fictional universities and programmes available in Explore, not pending approvals or verified records.</p></div><RouterLink to="/discover" class="admin-text-link">Explore programmes <AdminIcon name="arrow" :size="16" /></RouterLink></div>
    <section class="admin-panel admin-demo-catalogue">
      <AsyncState :loading="demoCatalogue.loading.value" :error="demoCatalogue.error.value" :empty="!demoCatalogue.data.value?.synthetic_universities" empty-title="No demo catalogue loaded" empty-hint="Synthetic university records will appear here when demo data is seeded." @retry="demoCatalogue.run">
        <div class="admin-demo-summary">
          <div><strong>{{ formatNumber(demoCatalogue.data.value?.synthetic_universities ?? 0, 0) }}</strong><span>Fictional universities</span></div>
          <div><strong>~{{ formatNumber(demoCatalogue.data.value?.programmes_approx ?? 0, 0) }}</strong><span>Programmes (database estimate)</span></div>
        </div>
        <p class="admin-demo-notice">{{ demoCatalogue.data.value?.notice }}</p>
        <div class="admin-demo-list">
          <div v-for="item in demoCatalogue.data.value?.items" :key="item.id" class="admin-list-row">
            <div class="admin-list-icon"><AdminIcon name="university" :size="18" /></div>
            <div class="admin-list-copy"><strong>{{ item.name }}</strong><span>{{ item.country_code }} · {{ item.amenities.slice(0, 2).join(' · ') || 'Amenities not available' }}</span></div>
            <StatusBadge status="unverified" label="Fictional demo" />
          </div>
        </div>
      </AsyncState>
    </section>

    <div class="admin-section-title admin-secondary-heading"><div><h2>Review workspace</h2><p>Jump into the areas that need your attention.</p></div><RouterLink to="/admin/institution-reviews" class="admin-text-link">All institutions <AdminIcon name="arrow" :size="16" /></RouterLink></div>
    <div class="admin-dashboard-columns">
      <section class="admin-panel admin-attention-panel"><div class="admin-panel-head"><div class="admin-panel-icon"><AdminIcon name="university" :size="19" /></div><div><h3>Institution review pipeline</h3><p>Recent university evidence packages</p></div><RouterLink to="/admin/institution-reviews" class="admin-panel-head-link" aria-label="Open institution reviews"><AdminIcon name="arrow" :size="19" /></RouterLink></div>
        <div v-if="institutions.data.value" class="admin-stage-strip"><span><i class="admin-stage-dot stage-ready" /> {{ formatNumber(institutions.data.value.stage_counts.ready_for_review ?? 0, 0) }} ready</span><span><i class="admin-stage-dot stage-collect" /> {{ formatNumber(institutions.data.value.stage_counts.evidence_collection ?? 0, 0) }} collecting</span><span><i class="admin-stage-dot stage-discover" /> {{ formatNumber(institutions.data.value.stage_counts.discovery ?? 0, 0) }} discovery</span></div>
        <AsyncState :loading="institutions.loading.value" :error="institutions.error.value" :empty="!institutions.data.value?.items.length" empty-title="No institution packages" empty-hint="Packages appear here when a source has supplied an institution to review." @retry="institutions.run"><div class="admin-list"><RouterLink v-for="item in institutions.data.value?.items" :key="item.university_id" :to="`/admin/institution-reviews/${item.university_id}`" class="admin-list-row"><div class="admin-list-icon"><AdminIcon name="university" :size="18" /></div><div class="admin-list-copy"><strong>{{ item.name }}</strong><span>{{ item.country_code || 'Country unknown' }} · {{ formatNumber(item.program_count, 0) }} programmes</span></div><StatusBadge :status="item.workflow_stage" /><AdminIcon name="chevron" class="admin-list-chevron" :size="17" /></RouterLink></div></AsyncState>
        <RouterLink class="admin-panel-footer" to="/admin/institution-reviews">View all institution packages <AdminIcon name="arrow" :size="16" /></RouterLink>
      </section>

      <section class="admin-panel"><div class="admin-panel-head"><div class="admin-panel-icon amber"><AdminIcon name="review" :size="19" /></div><div><h3>Facts needing review</h3><p>Latest evidence awaiting a decision</p></div><RouterLink to="/admin/review" class="admin-panel-head-link" aria-label="Open fact review"><AdminIcon name="arrow" :size="19" /></RouterLink></div>
        <AsyncState :loading="queue.loading.value" :error="queue.error.value" :empty="!queue.data.value?.items.length" empty-title="Your review queue is clear" empty-hint="New source evidence will appear here when review is needed." @retry="queue.run"><div class="admin-list"><RouterLink v-for="item in queue.data.value?.items" :key="item.fact_id" :to="`/admin/review/${item.fact_id}`" class="admin-list-row"><div class="admin-list-icon amber"><AdminIcon name="review" :size="18" /></div><div class="admin-list-copy"><strong>{{ item.entity_label ?? humanize(item.entity_type) }} · {{ humanize(item.fact_key) }}</strong><span>{{ item.evidence_count }} evidence source{{ item.evidence_count === 1 ? '' : 's' }} <template v-if="item.last_review"> · {{ formatDateTime(item.last_review.created_at) }}</template></span></div><StatusBadge :status="item.current_status" /><AdminIcon name="chevron" class="admin-list-chevron" :size="17" /></RouterLink></div></AsyncState>
        <RouterLink class="admin-panel-footer" to="/admin/review">Open complete review queue <AdminIcon name="arrow" :size="16" /></RouterLink>
      </section>
    </div>

    <div class="admin-bottom-columns">
      <section class="admin-panel"><div class="admin-panel-head"><div class="admin-panel-icon blue"><AdminIcon name="sources" :size="19" /></div><div><h3>Data operations</h3><p>Source coverage and ingestion health</p></div></div><div class="admin-operations-grid"><RouterLink to="/admin/sources" class="admin-operation-tile"><AdminIcon name="sources" :size="22" /><strong>{{ sources.loading.value ? '···' : sources.data.value ? formatNumber(sources.data.value.total_items, 0) : '—' }}</strong><span>Registered sources</span></RouterLink><RouterLink v-if="auth.isAdmin" to="/admin/jobs" class="admin-operation-tile"><AdminIcon name="jobs" :size="22" /><strong>{{ jobs.loading.value ? '···' : jobs.data.value ? formatNumber(jobs.data.value.total_items, 0) : '—' }}</strong><span>Ingestion jobs</span></RouterLink><RouterLink to="/admin/program-publication" class="admin-operation-tile"><AdminIcon name="programs" :size="22" /><strong>{{ programmes.loading.value ? '···' : programmes.data.value ? formatNumber(programmes.data.value.total_items, 0) : '—' }}</strong><span>Awaiting publication</span></RouterLink></div></section>
      <section v-if="auth.isAdmin" class="admin-panel"><div class="admin-panel-head"><div class="admin-panel-icon purple"><AdminIcon name="clock" :size="19" /></div><div><h3>Recent ingestion activity</h3><p>Latest jobs from your connected sources</p></div><RouterLink to="/admin/jobs" class="admin-panel-head-link" aria-label="Open ingestion jobs"><AdminIcon name="arrow" :size="19" /></RouterLink></div><AsyncState :loading="jobs.loading.value" :error="jobs.error.value" :empty="!recentJobs.length" empty-title="No ingestion jobs yet" empty-hint="Runs will appear after a source import or refresh is recorded." @retry="jobs.run"><div class="admin-list"><div v-for="job in recentJobs" :key="job.id" class="admin-list-row"><div class="admin-list-icon"><AdminIcon name="jobs" :size="18" /></div><div class="admin-list-copy"><strong>{{ humanize(job.job_type) }}</strong><span>{{ formatDateTime(job.started_at ?? job.created_at) || 'Not started' }} · {{ formatNumber(job.records_seen, 0) }} records</span></div><StatusBadge :status="job.status" /></div></div></AsyncState><RouterLink to="/admin/jobs" class="admin-panel-footer">View ingestion history <AdminIcon name="arrow" :size="16" /></RouterLink></section>
      <section v-else class="admin-panel admin-reviewer-note"><AdminIcon name="shield" :size="22" /><h3>Your review access</h3><p>You can review evidence and programmes. Ingestion jobs and the audit trail are restricted to administrators.</p></section>
    </div>
    <footer class="admin-dashboard-footnote"><AdminIcon name="shield" :size="16" /> All review decisions are recorded by the backend. The dashboard only displays data you are authorized to access.</footer>
  </div>
</template>
