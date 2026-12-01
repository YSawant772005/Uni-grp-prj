<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { adminStudents } from '../../services/api/adminStudents'
import { useAsync } from '../../composables/useAsync'
import { formatDateTime } from '../../utils/format'
import AsyncState from '../../components/AsyncState.vue'
import PaginationBar from '../../components/PaginationBar.vue'

const page = ref(1)
const draftSearch = ref('')
const search = ref('')
const data = useAsync(() => adminStudents.accounts({ page: page.value, page_size: 20, search: search.value }), { immediate: true })
const accounts = computed(() => data.data.value?.items ?? [])
const profiles = computed(() => accounts.value.filter((item) => item.profile_exists).length)
const active = computed(() => accounts.value.filter((item) => item.status === 'active').length)

watch([page, search], () => void data.run())
function applySearch() {
  page.value = 1
  search.value = draftSearch.value.trim()
  if (search.value === '' && page.value === 1) void data.run()
}
function clearSearch() {
  draftSearch.value = ''
  search.value = ''
  page.value = 1
  void data.run()
}
</script>

<template>
  <div class="student-admin-page stack">
    <section class="student-admin-hero">
      <div>
        <p class="student-admin-kicker">GRADORBIT · ADMIN MANAGEMENT</p>
        <h1>Student accounts</h1>
        <p>View student registrations, profile completion and shortlist activity. Read-only access; no passwords, test scores or private profile content are shown.</p>
      </div>
      <div class="hero-orbit" aria-hidden="true"><span>✦</span></div>
    </section>

    <div class="student-admin-stats">
      <article class="student-stat"><span>Accounts matching filters</span><strong>{{ data.data.value?.total_items ?? '—' }}</strong></article>
      <article class="student-stat"><span>Active on this page</span><strong>{{ active }}</strong></article>
      <article class="student-stat"><span>Profiles on this page</span><strong>{{ profiles }}</strong></article>
    </div>

    <section class="card student-admin-toolbar">
      <div><h2>Account directory</h2><p class="muted small">Search by email or display name.</p></div>
      <form class="student-search" @submit.prevent="applySearch">
        <label class="sr-only" for="student-account-search">Find student accounts</label>
        <input id="student-account-search" v-model="draftSearch" type="search" maxlength="120" placeholder="Search name or email" />
        <button class="btn btn-primary" type="submit">Search</button>
        <button class="btn" type="button" @click="clearSearch">Clear</button>
      </form>
    </section>

    <AsyncState :loading="data.loading.value" :error="data.error.value" :empty="!accounts.length"
      empty-title="No accounts found" empty-hint="Try clearing the search, or check whether accounts have been created."
      @retry="data.run">
      <div v-if="data.data.value" class="student-account-grid">
        <article v-for="account in accounts" :key="account.id" class="card student-account-card">
          <div class="account-head">
            <div class="account-avatar" aria-hidden="true">{{ (account.display_name || account.email).slice(0, 1).toUpperCase() }}</div>
            <div class="account-identity"><h3>{{ account.display_name || 'Unnamed account' }}</h3><p>{{ account.email }}</p></div>
            <span class="account-status" :class="{ 'is-active': account.status === 'active' }">{{ account.status.replaceAll('_', ' ') }}</span>
          </div>
          <div class="account-meta">
            <p><span>Role</span><strong>{{ account.roles.length ? account.roles.join(', ') : 'Unassigned' }}</strong></p>
            <p><span>Profile</span><strong>{{ account.profile_complete ? 'Completed' : account.profile_exists ? 'In progress' : 'Not started' }}</strong></p>
            <p><span>Saved programmes</span><strong>{{ account.saved_count }}</strong></p>
            <p><span>Recommendation runs</span><strong>{{ account.run_count }}</strong></p>
          </div>
          <div class="account-foot">
            <span class="small muted">Joined {{ formatDateTime(account.created_at) }}<br />Last login: {{ formatDateTime(account.last_login_at) }}</span>
            <RouterLink v-if="account.roles.includes('student')" class="btn btn-sm" :to="{ path: '/admin/student-shortlists', query: { user_id: account.id } }">View shortlists →</RouterLink>
          </div>
        </article>
      </div>
      <PaginationBar v-if="data.data.value" :page="data.data.value.page" :page-size="data.data.value.page_size"
        :total-items="data.data.value.total_items" :total-pages="data.data.value.total_pages"
        @update:page="(value) => (page = value)" />
    </AsyncState>
  </div>
</template>

<style scoped>
.student-admin-page{gap:20px;--ink:#15392d;--muted:#658375}
.student-admin-hero{position:relative;overflow:hidden;display:flex;justify-content:space-between;align-items:center;min-height:180px;padding:30px 34px;border:1px solid #d6e9df;border-radius:24px;background:radial-gradient(circle at 85% 10%,#b1f1d2a8,transparent 34%),linear-gradient(125deg,#f9fdfb,#e9f8f0)}
.student-admin-hero>div:first-child{position:relative;z-index:1;max-width:690px}
.student-admin-kicker{margin:0 0 6px;color:#087b57;font-size:.72rem;letter-spacing:.17em;font-weight:850}
.student-admin-hero h1{margin:0;color:var(--ink);font-size:clamp(1.8rem,3vw,2.6rem)}
.student-admin-hero p:not(.student-admin-kicker){margin:8px 0 0;color:#527367;line-height:1.7}
.hero-orbit{position:absolute;right:7%;top:18px;width:150px;height:150px;display:grid;place-items:center;border-radius:50%;border:1px dashed #65b895a8;box-shadow:0 0 0 27px #20a7730b,0 0 0 55px #20a7730a;animation:orbit 18s linear infinite}
.hero-orbit span{font-size:52px;color:#5fcea0;animation:twinkle 3s ease-in-out infinite}
.student-admin-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.student-stat{padding:22px;border:1px solid #e0ede5;background:#fff;border-radius:19px;box-shadow:0 12px 24px #174a3110;transition:transform .25s ease,box-shadow .25s ease}
.student-stat:hover,.student-account-card:hover{transform:translateY(-4px);box-shadow:0 19px 38px #164b3118}
.student-stat span{display:block;color:var(--muted);font-size:.76rem;font-weight:700}.student-stat strong{display:block;color:#126345;font-size:2rem;margin-top:8px}
.student-admin-toolbar{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:19px 23px}
.student-admin-toolbar h2{margin:0;font-size:1.15rem;color:var(--ink)}.student-admin-toolbar p{margin:6px 0 0}.student-search{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.student-search input{min-width:210px;min-height:42px}.student-account-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.student-account-card{padding:20px;min-width:0;transition:transform .26s ease,box-shadow .26s ease}
.account-head{display:flex;align-items:center;gap:12px;min-width:0}.account-avatar{display:grid;place-items:center;flex:none;width:46px;height:46px;background:#d9f5e6;color:#087b57;font-size:1.2rem;font-weight:850;border-radius:15px}
.account-identity{flex:1;min-width:0}.account-identity h3{color:var(--ink);font-size:1rem;margin:0 0 2px;overflow-wrap:anywhere}.account-identity p{margin:0;color:var(--muted);font-size:.76rem;overflow-wrap:anywhere}
.account-status{font-size:.69rem;font-weight:800;background:#f4e8dc;color:#97663d;border-radius:99px;padding:7px 10px;white-space:nowrap}.account-status.is-active{color:#087a51;background:#e3f7eb}
.account-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:18px 0}
.account-meta p{display:grid;gap:6px;margin:0;padding:13px;background:#f4faf6;border:1px solid #e5efe8;border-radius:13px}.account-meta span{font-size:.7rem;color:var(--muted)}.account-meta strong{font-size:.86rem;color:var(--ink);overflow-wrap:anywhere}
.account-foot{border-top:1px solid #e8eee9;padding-top:14px;display:flex;align-items:center;justify-content:space-between;gap:12px}.account-foot .small{line-height:1.6}
@keyframes orbit{to{transform:rotate(360deg)}}@keyframes twinkle{50%{opacity:.5;transform:scale(.8)}}
@media(max-width:1000px){.student-account-grid{grid-template-columns:1fr}}@media(max-width:760px){.student-admin-stats{grid-template-columns:1fr}.student-admin-toolbar{align-items:stretch;flex-direction:column}.student-search input{flex:1;min-width:0}.hero-orbit{opacity:.35}.account-foot{align-items:flex-start;flex-direction:column}}@media(prefers-reduced-motion:reduce){.student-admin-page *{animation:none!important;transition:none!important}}
</style>
