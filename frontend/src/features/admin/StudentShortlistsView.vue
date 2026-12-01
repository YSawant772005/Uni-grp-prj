<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { adminStudents } from '../../services/api/adminStudents'
import { useAsync } from '../../composables/useAsync'
import { formatDateTime } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import PaginationBar from '../../components/PaginationBar.vue'

const route = useRoute()
const router = useRouter()
const page = ref(1)
const draftSearch = ref('')
const search = ref('')
const selectedUserId = computed(() => typeof route.query.user_id === 'string' ? route.query.user_id : '')
const data = useAsync(() => adminStudents.shortlists({
  page: page.value,
  page_size: 10,
  search: search.value,
  user_id: selectedUserId.value || undefined,
}), { immediate: true })
const shortlists = computed(() => data.data.value?.items ?? [])
const savedOnPage = computed(() => shortlists.value.reduce((sum, item) => sum + item.saved_count, 0))
const runsOnPage = computed(() => shortlists.value.reduce((sum, item) => sum + item.run_count, 0))
watch([page, search, selectedUserId], () => void data.run())
function applySearch() { page.value = 1; search.value = draftSearch.value.trim(); void data.run() }
function clearSearch() { draftSearch.value = ''; search.value = ''; page.value = 1; void data.run() }
function showAll() { page.value = 1; void router.replace({ path: '/admin/student-shortlists' }) }
</script>

<template>
  <div class="admin-shortlist-page stack">
    <section class="shortlist-hero">
      <div class="shortlist-hero-content">
        <p class="shortlist-kicker">GRADORBIT · STUDENT ACTIVITY</p>
        <h1>Student shortlists</h1>
        <p>See saved programmes separately from generated recommendation runs. Results are read-only and shown from your real database.</p>
      </div>
      <div class="shortlist-orbit" aria-hidden="true">✧</div>
    </section>

    <section class="shortlist-stats">
      <article><span>Student accounts</span><strong>{{ data.data.value?.total_items ?? '—' }}</strong><small>matching the current filters</small></article>
      <article><span>Saved programmes</span><strong>{{ savedOnPage }}</strong><small>for students on this page</small></article>
      <article><span>Recommendation runs</span><strong>{{ runsOnPage }}</strong><small>for students on this page</small></article>
    </section>

    <section class="card shortlist-filter-panel">
      <div>
        <h2>Browse student activity</h2>
        <p class="small muted">Search students or open a specific student's shortlists from Student Accounts.</p>
      </div>
      <div class="shortlist-actions">
        <form class="shortlist-search" @submit.prevent="applySearch">
          <label class="sr-only" for="shortlist-student-search">Search students</label>
          <input id="shortlist-student-search" v-model="draftSearch" type="search" maxlength="120" placeholder="Student name or email" />
          <button type="submit" class="btn btn-primary">Search</button>
          <button type="button" class="btn" @click="clearSearch">Clear</button>
        </form>
        <button v-if="selectedUserId" class="btn btn-quiet" type="button" @click="showAll">Show all students</button>
      </div>
    </section>

    <AsyncState :loading="data.loading.value" :error="data.error.value" :empty="!shortlists.length"
      empty-title="No student activity found" empty-hint="Try clearing the filters or checking whether student accounts exist."
      @retry="data.run">
      <div v-if="data.data.value" class="shortlist-student-grid">
        <article v-for="student in shortlists" :key="student.user_id" class="card shortlist-student-card">
          <header class="shortlist-card-header">
            <div class="shortlist-avatar" aria-hidden="true">{{ (student.display_name || student.email).slice(0, 1).toUpperCase() }}</div>
            <div class="shortlist-student-title"><h3>{{ student.display_name || 'Student' }}</h3><p>{{ student.email }}</p></div>
            <div class="shortlist-counts"><span>{{ student.saved_count }} saved</span><span>{{ student.run_count }} runs</span></div>
          </header>

          <div class="shortlist-card-sections">
            <section class="shortlist-content-block">
              <div class="shortlist-section-heading"><h4>Saved programmes</h4><span>{{ student.saved_count }}</span></div>
              <div v-if="student.saved_programs.length" class="shortlist-program-list">
                <article v-for="program in student.saved_programs" :key="program.program_id" class="shortlist-program">
                  <div><strong>{{ program.program_name }}</strong><small>{{ program.university_name }} · {{ program.country_code }}</small></div>
                  <time class="muted small">{{ formatDateTime(program.saved_at) }}</time>
                </article>
                <p v-if="student.saved_count > student.saved_programs.length" class="small muted">Showing the latest {{ student.saved_programs.length }} saved programmes.</p>
              </div>
              <p v-else class="shortlist-empty">This student has not saved any programmes.</p>
            </section>
            <section class="shortlist-content-block">
              <div class="shortlist-section-heading"><h4>Recommendation history</h4><span>{{ student.run_count }}</span></div>
              <div v-if="student.recent_runs.length" class="shortlist-run-list">
                <article v-for="run in student.recent_runs" :key="run.id" class="shortlist-run">
                  <div><strong>{{ run.status.replaceAll('_', ' ') }}</strong><small>{{ formatDateTime(run.created_at) }}</small></div>
                  <span>{{ run.result_count }} results</span>
                </article>
                <p v-if="student.run_count > student.recent_runs.length" class="small muted">Showing the latest {{ student.recent_runs.length }} recommendation runs.</p>
              </div>
              <p v-else class="shortlist-empty">No recommendation runs recorded yet.</p>
            </section>
          </div>
          <p v-if="student.run_count && !student.recent_runs.some((run) => run.result_count > 0)" class="shortlist-note">
            Previous recommendation runs can have zero remaining items after catalogue cleanup. This is a real database state, not missing UI data.
          </p>
        </article>
      </div>
      <PaginationBar v-if="data.data.value" :page="data.data.value.page" :page-size="data.data.value.page_size"
        :total-items="data.data.value.total_items" :total-pages="data.data.value.total_pages"
        @update:page="(value) => (page = value)" />
    </AsyncState>
  </div>
</template>

<style scoped>
.admin-shortlist-page{gap:20px;--ink:#143b2d;--muted:#688073}
.shortlist-hero{position:relative;overflow:hidden;display:flex;align-items:center;min-height:170px;padding:28px 34px;border-radius:24px;border:1px solid #d9e9e0;background:radial-gradient(circle at 80% 20%,#a5e9c5a5,transparent 35%),linear-gradient(120deg,#f8fcfa,#e7f7ef)}
.shortlist-hero-content{z-index:1;max-width:710px}.shortlist-kicker{margin:0 0 7px;font-size:.72rem;font-weight:850;letter-spacing:.17em;color:#0b8b64}
.shortlist-hero h1{margin:0;color:var(--ink);font-size:clamp(1.8rem,3vw,2.65rem)}.shortlist-hero-content>p:last-child{margin:9px 0 0;line-height:1.65;color:#527365}
.shortlist-orbit{position:absolute;top:0;right:9%;font-size:150px;color:#51c5924d;animation:shortlist-float 7s ease-in-out infinite}
.shortlist-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px}.shortlist-stats article{display:grid;gap:7px;padding:21px;border:1px solid #dfede4;border-radius:19px;background:white;box-shadow:0 12px 28px #164b3010;transition:transform .3s ease,box-shadow .3s ease}.shortlist-stats article:hover,.shortlist-student-card:hover{transform:translateY(-4px);box-shadow:0 20px 36px #144b3115}
.shortlist-stats span{font-size:.78rem;color:var(--muted);font-weight:760}.shortlist-stats strong{font-size:2rem;color:#11694d}.shortlist-stats small{color:#748b7e}
.shortlist-filter-panel{padding:20px 23px;display:flex;align-items:center;justify-content:space-between;gap:15px}.shortlist-filter-panel h2{margin:0;font-size:1.15rem;color:var(--ink)}.shortlist-filter-panel p{margin:5px 0 0}
.shortlist-actions,.shortlist-search{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.shortlist-search input{min-width:200px;min-height:42px}.shortlist-student-grid{display:grid;gap:18px}
.shortlist-student-card{padding:23px;min-width:0;background:linear-gradient(150deg,#fff,#f9fdfb);border:1px solid #dfece4;transition:transform .3s ease,box-shadow .3s ease}
.shortlist-card-header{display:flex;align-items:center;gap:12px;border-bottom:1px solid #e5eee8;padding-bottom:16px}.shortlist-avatar{display:grid;place-items:center;width:46px;height:46px;flex:none;border-radius:15px;color:#076e50;background:#dcf5e6;font-size:1.2rem;font-weight:800}
.shortlist-student-title{min-width:0;flex:1}.shortlist-student-title h3{margin:0;color:var(--ink);font-size:1.08rem}.shortlist-student-title p{margin:4px 0 0;font-size:.76rem;color:#72877a;overflow-wrap:anywhere}.shortlist-counts{display:flex;gap:7px;flex-wrap:wrap}.shortlist-counts span,.shortlist-section-heading span{border-radius:99px;padding:7px 10px;background:#e2f7ea;color:#087a58;font-weight:750;font-size:.71rem;white-space:nowrap}
.shortlist-card-sections{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:19px}.shortlist-content-block{min-width:0;padding:17px;border-radius:19px;border:1px solid #e2ece5;background:#f6fbf8}.shortlist-section-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}.shortlist-section-heading h4{margin:0;color:var(--ink);font-size:.93rem}
.shortlist-program-list,.shortlist-run-list{display:grid;gap:9px}.shortlist-program,.shortlist-run{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:13px;background:white;border:1px solid #e7eee9;border-radius:13px;min-width:0}.shortlist-program strong,.shortlist-run strong{display:block;color:#193c2e;font-size:.85rem;overflow-wrap:anywhere}.shortlist-program small,.shortlist-run small{display:block;margin-top:5px;color:#7b8c82;line-height:1.5}.shortlist-program time{flex:none;text-align:right}.shortlist-run>span{white-space:nowrap;padding:6px 9px;border-radius:9px;color:#12734d;background:#e6f7eb;font-size:.71rem;font-weight:760}.shortlist-empty{padding:16px;border:1px dashed #cfddd3;border-radius:13px;background:#fff;margin:0;color:#7b8b81;font-size:.84rem}.shortlist-note{margin:16px 0 0;padding:12px 15px;border:1px solid #f2e4c4;border-radius:12px;background:#fff9e9;color:#866231;font-size:.76rem}
@keyframes shortlist-float{50%{transform:translateY(-12px) rotate(9deg)}}
@media(max-width:1100px){.shortlist-card-sections{grid-template-columns:1fr}.shortlist-filter-panel{align-items:stretch;flex-direction:column}}@media(max-width:740px){.shortlist-stats{grid-template-columns:1fr}.shortlist-card-header{flex-wrap:wrap}.shortlist-search{flex-wrap:wrap}.shortlist-search input{flex:1;min-width:0}.shortlist-program{flex-direction:column}.shortlist-program time{text-align:left}.shortlist-orbit{opacity:.35}}@media(prefers-reduced-motion:reduce){.admin-shortlist-page *{animation:none!important;transition:none!important}}
</style>
