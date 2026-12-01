<script setup lang="ts">
import '../styles/gradorbit-admin-pages.css'
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminIcon from '../components/AdminIcon.vue'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import '../styles/admin.css'
import '../styles/admin-visual-v2.css'

const auth = useAuthStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)
const compact = ref(false)
const signingOut = ref(false)
const quickOpen = ref(false)
const quickQuery = ref('')
const quickInput = ref<HTMLInputElement | null>(null)

interface NavItem { label: string; to: string; icon: string; adminOnly?: boolean }
interface NavGroup { label: string; items: NavItem[] }

const groups: NavGroup[] = [
  { label: 'Workspace', items: [
    { label: 'Dashboard', to: '/admin', icon: 'grid' },
    { label: 'Student accounts', to: '/admin/student-accounts', icon: 'identity', adminOnly: true },
    { label: 'Student shortlists', to: '/admin/student-shortlists', icon: 'programs', adminOnly: true },
  ] },
  { label: 'Review & moderation', items: [
    { label: 'Identity reviews', to: '/admin/identity-reviews', icon: 'identity' },
    { label: 'Institution reviews', to: '/admin/institution-reviews', icon: 'university' },
    { label: 'Programme publication', to: '/admin/program-publication', icon: 'programs' },
    { label: 'Fact review queue', to: '/admin/review', icon: 'review' },
  ] },
  { label: 'Data operations', items: [
    { label: 'Source registry', to: '/admin/sources', icon: 'sources' },
    { label: 'Ingestion jobs', to: '/admin/jobs', icon: 'jobs', adminOnly: true },
    { label: 'Audit trail', to: '/admin/audit', icon: 'audit', adminOnly: true },
  ] },
]
const visibleGroups = computed(() => groups.map((group) => ({
  ...group,
  items: group.items.filter((item) => !item.adminOnly || auth.isAdmin),
})))

const currentLabel = computed(() => {
  for (const group of visibleGroups.value) {
    const found = group.items.find((item) => isActive(item.to))
    if (found) return found.label
  }
  return 'Dashboard'
})
const searchItems = computed(() => visibleGroups.value.flatMap((group) => group.items))
const filteredSearchItems = computed(() => searchItems.value.filter((item) =>
  item.label.toLowerCase().includes(quickQuery.value.trim().toLowerCase()),
))
const section = computed(() => {
  const sections = [
    { prefix: '/admin/identity-reviews', label: 'Identity reviews', note: 'Connect authoritative institution identities with confidence.', icon: 'identity', kicker: 'IDENTITY & TRUST' },
    { prefix: '/admin/institution-reviews', label: 'Institution reviews', note: 'Validate university identity, official websites and Master’s programme evidence.', icon: 'university', kicker: 'UNIVERSITY VERIFICATION' },
    { prefix: '/admin/program-publication', label: 'Programme publication', note: 'Bring evidence-backed Master’s programmes closer to publication.', icon: 'programs', kicker: 'PROGRAMME QUALITY' },
    { prefix: '/admin/review', label: 'Fact review queue', note: 'Make traceable decisions with a clear view of supporting facts.', icon: 'review', kicker: 'EVIDENCE REVIEW' },
    { prefix: '/admin/sources', label: 'Source registry', note: 'Track source authority, permissions and provenance in one place.', icon: 'sources', kicker: 'SOURCE INTELLIGENCE' },
    { prefix: '/admin/jobs', label: 'Ingestion jobs', note: 'Follow the progress and health of each data ingestion run.', icon: 'jobs', kicker: 'PIPELINE OPERATIONS' },
    { prefix: '/admin/audit', label: 'Audit trail', note: 'Examine every recorded review and administrative action.', icon: 'audit', kicker: 'ACCOUNTABILITY' },
  ]
  return sections.find((item) => route.path.startsWith(item.prefix)) ?? null
})

async function showQuickNav() {
  quickQuery.value = ''
  quickOpen.value = true
  await nextTick()
  quickInput.value?.focus()
}
function onGlobalKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    if (quickOpen.value) quickOpen.value = false
    else void showQuickNav()
  }
  if (event.key === 'Escape') {
    quickOpen.value = false
    mobileOpen.value = false
  }
}
onMounted(() => window.addEventListener('keydown', onGlobalKeydown))
onUnmounted(() => window.removeEventListener('keydown', onGlobalKeydown))
const userLabel = computed(() => auth.user?.display_name?.trim() || auth.user?.email || 'Reviewer')
const userInitial = computed(() => userLabel.value.charAt(0).toUpperCase())

function isActive(path: string) {
  return path === '/admin' ? route.path === '/admin' : route.path === path || route.path.startsWith(`${path}/`)
}

watch(() => route.fullPath, () => { mobileOpen.value = false; quickOpen.value = false })

async function signOut() {
  if (signingOut.value) return
  signingOut.value = true
  try {
    const signOut = auth.logout()
    await router.replace('/')
    const confirmed = await signOut
    if (!confirmed) ui.push('Signed out here, but the server could not confirm logout. Please try again.', 'error')
  } finally {
    signingOut.value = false
  }
}
</script>

<template>
  <div class="admin-workspace" :class="{ 'admin-compact': compact, 'admin-mobile-open': mobileOpen }" @keyup.esc="mobileOpen = false">
    <button v-if="mobileOpen" class="admin-overlay" type="button" aria-label="Close sidebar" @click="mobileOpen = false" />

    <div v-if="quickOpen" class="admin-command-backdrop" role="presentation" @click.self="quickOpen = false">
      <section class="admin-command-dialog" role="dialog" aria-modal="true" aria-label="Quick navigation">
        <div class="admin-command-heading"><span><AdminIcon name="spark" :size="18" /> Quick navigation</span><button type="button" aria-label="Close quick navigation" @click="quickOpen = false"><AdminIcon name="close" :size="18" /></button></div>
        <label class="admin-command-field"><AdminIcon name="sources" :size="20" /><input ref="quickInput" v-model="quickQuery" type="search" placeholder="Search admin pages…" aria-label="Search admin pages" /><kbd>ESC</kbd></label>
        <nav class="admin-command-list" aria-label="Search results">
          <RouterLink v-for="item in filteredSearchItems" :key="item.to" :to="item.to" @click="quickOpen = false"><AdminIcon :name="item.icon" :size="19" /><span>{{ item.label }}</span><AdminIcon name="arrow" :size="15" /></RouterLink>
          <p v-if="!filteredSearchItems.length" class="admin-command-empty">No matching admin pages.</p>
        </nav>
        <div class="admin-command-footer">Press <kbd>Ctrl</kbd> + <kbd>K</kbd> to open anytime</div>
      </section>
    </div>

    <aside id="admin-sidebar" class="admin-sidebar" :class="{ 'is-open': mobileOpen }" aria-label="Admin navigation">
      <div class="admin-sidebar-top">
        <RouterLink class="admin-brand" to="/admin" aria-label="GradOrbit admin dashboard">
          <img class="gradorbit-mark" src="/gradorbit-icon.svg" alt="" width="42" height="42" />
          <span class="admin-brand-copy"><strong>Grad<span class="gradorbit-accent">Orbit</span></strong><small>ADMIN WORKSPACE</small></span>
        </RouterLink>
        <button class="admin-close-mobile" type="button" aria-label="Close sidebar" @click="mobileOpen = false"><AdminIcon name="close" /></button>
      </div>

      <div class="admin-sidebar-label"><span class="admin-status-dot" /> CONTROL CENTER <span class="admin-role-chip">{{ auth.isAdmin ? 'Admin' : 'Reviewer' }}</span></div>
      <nav class="admin-sidebar-nav" aria-label="Admin sections">
        <div v-for="group in visibleGroups" :key="group.label" class="admin-nav-group">
          <div class="admin-nav-heading">{{ group.label }}</div>
          <RouterLink v-for="item in group.items" :key="item.to" :to="item.to" class="admin-nav-link"
            :class="{ 'is-active': isActive(item.to) }" :aria-current="isActive(item.to) ? 'page' : undefined" :title="compact ? item.label : undefined">
            <AdminIcon :name="item.icon" :size="19" />
            <span class="admin-nav-text">{{ item.label }}</span>
            <AdminIcon v-if="isActive(item.to)" class="admin-nav-chevron" name="chevron" :size="15" />
          </RouterLink>
        </div>
      </nav>

      <div class="admin-sidebar-bottom">
        <div class="admin-sidebar-note"><AdminIcon name="shield" :size="18" /><span>Evidence first.<br />Every decision is audited.</span></div>
        <RouterLink class="admin-visit-app" to="/dashboard"><AdminIcon name="external" :size="17" /><span>Back to student app</span><AdminIcon class="admin-visit-arrow" name="arrow" :size="16" /></RouterLink>
        <div class="admin-user-panel"><div class="admin-avatar">{{ userInitial }}</div><div class="admin-user-meta"><strong>{{ userLabel }}</strong><span>{{ auth.isAdmin ? 'Administrator' : 'Reviewer' }}</span></div><button type="button" class="admin-signout" :disabled="signingOut" title="Sign out" aria-label="Sign out" @click="signOut"><AdminIcon name="logout" :size="18" /></button></div>
      </div>
    </aside>

    <div class="admin-main-column">
      <header class="admin-topbar">
        <div class="admin-topbar-start">
          <button class="admin-mobile-trigger" type="button" aria-label="Open admin navigation" aria-controls="admin-sidebar" :aria-expanded="mobileOpen" @click="mobileOpen = true"><AdminIcon name="menu" :size="22" /></button>
          <button class="admin-desktop-trigger" type="button" :aria-label="compact ? 'Expand sidebar' : 'Collapse sidebar'" :title="compact ? 'Expand sidebar' : 'Collapse sidebar'" @click="compact = !compact"><AdminIcon name="menu" :size="19" /></button>
          <div class="admin-breadcrumb"><span>Workspace</span><AdminIcon name="chevron" :size="15" /><strong>{{ currentLabel }}</strong></div>
        </div>
        <div class="admin-topbar-end"><button class="admin-quick-trigger" type="button" title="Quick navigation (Ctrl+K)" @click="showQuickNav"><AdminIcon name="spark" :size="16" /><span>Quick navigate</span><kbd>⌘K</kbd></button><span class="admin-topbar-secure"><AdminIcon name="shield" :size="15" /> Secure review area</span><span class="admin-topbar-divider" /><span class="admin-topbar-avatar">{{ userInitial }}</span></div>
      </header>
      <main id="main" class="admin-main-content">
        <section v-if="section" class="admin-section-banner" :aria-label="`${section.label} overview`">
          <div class="admin-section-copy">
            <div class="admin-section-kicker"><span class="admin-section-kicker-dot" /> {{ section.kicker }}</div>
            <h2>{{ section.label }}<span class="admin-banner-dot">.</span></h2>
            <p>{{ section.note }}</p>
            <RouterLink to="/admin" class="admin-banner-home"><AdminIcon name="grid" :size="16" /> Dashboard <AdminIcon name="arrow" :size="14" /></RouterLink>
          </div>
          <div class="admin-banner-art" aria-hidden="true">
            <div class="admin-art-orbit admin-art-orbit-one" /><div class="admin-art-orbit admin-art-orbit-two" />
            <div class="admin-art-cube"><AdminIcon :name="section.icon" :size="51" /></div>
            <div class="admin-art-mini admin-art-mini-one"><AdminIcon name="circle" :size="19" /></div>
            <div class="admin-art-mini admin-art-mini-two"><AdminIcon name="spark" :size="18" /></div>
          </div>
        </section>
        <RouterView v-slot="{ Component }"><Transition name="admin-route" mode="out-in"><component :is="Component" :key="route.path" /></Transition></RouterView>
      </main>
    </div>
  </div>
</template>
