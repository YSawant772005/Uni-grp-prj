<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { profile as profileApi, recommendations } from '../../services/api/account'
import { isApiError } from '../../services/api/client'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const router = useRouter()

const ANALYSIS_AREAS = [
  { title: 'Eligibility & requirements', subtitle: 'Checking published admission criteria', symbol: '01' },
  { title: 'University matching', subtitle: 'Evaluating academic and career fit', symbol: '02' },
  { title: 'Cost & affordability', subtitle: 'Considering your total study budget', symbol: '03' },
  { title: 'Scholarships & funding', subtitle: 'Reviewing available funding information', symbol: '04' },
  { title: 'Career outcomes & ROI', subtitle: 'Assessing available outcome evidence', symbol: '05' },
]

const state = ref<'checking' | 'running' | 'done' | 'error'>('checking')
const progress = ref(0)
const resultRunId = ref<string | null>(null)
const errorMessage = ref('')
const currentArea = computed(() => Math.min(Math.floor(progress.value / 20), ANALYSIS_AREAS.length - 1))
const activeStep = computed(() => ANALYSIS_AREAS[currentArea.value])
const runKey = computed(() => `uni.processing.run.${auth.user?.id ?? 'guest'}`)
const statusText = computed(() => state.value === 'checking' ? 'Checking profile'
  : state.value === 'running' ? 'Analyzing profile'
    : state.value === 'done' ? 'Your results are ready'
      : 'Action needed')

let alive = true
let started = false
function delay(ms: number) { return new Promise<void>((resolve) => window.setTimeout(resolve, ms)) }
function cachedRun(): string | null {
  try { return sessionStorage.getItem(runKey.value) } catch { return null }
}
function cacheRun(id: string) {
  try { sessionStorage.setItem(runKey.value, id) } catch { /* storage might be unavailable */ }
}
function clearCachedRun() {
  try { sessionStorage.removeItem(runKey.value) } catch { /* storage might be unavailable */ }
}

async function processProfile() {
  state.value = 'running'
  errorMessage.value = ''
  progress.value = 7
  // Recommendation generation returns one completed run. Percentage and
  // substeps below are animated indicators, not backend-reported checkpoints.
  const request = recommendations.createRun().then(
    (run) => ({ ok: true as const, run }),
    (error: unknown) => ({ ok: false as const, error }),
  )
  for (const percent of [20, 39, 58, 75, 91]) {
    await delay(400)
    if (!alive) return
    progress.value = percent
  }
  const response = await request
  if (!alive) return
  if (response.ok) {
    resultRunId.value = response.run.run_id
    cacheRun(response.run.run_id)
    progress.value = 100
    state.value = 'done'
  } else {
    errorMessage.value = isApiError(response.error)
      ? response.error.message
      : 'We saved your profile, but could not create a shortlist. Please try again.'
    state.value = 'error'
  }
}

async function initialize() {
  if (started) return
  started = true
  state.value = 'checking'
  errorMessage.value = ''
  try {
    const completeness = await profileApi.completeness()
    if (!alive) return
    if (!completeness.required_complete) {
      await router.replace('/onboarding')
      return
    }
    const stored = cachedRun()
    if (stored) {
      try {
        await recommendations.getRun(stored)
        if (!alive) return
        resultRunId.value = stored
        progress.value = 100
        state.value = 'done'
        return
      } catch { clearCachedRun() }
    }
    if (alive) await processProfile()
  } catch (error) {
    if (!alive) return
    errorMessage.value = isApiError(error) ? error.message
      : 'Could not verify your saved profile. Check your connection and try again.'
    state.value = 'error'
  }
}
async function retry() {
  if (state.value === 'running' || state.value === 'checking') return
  started = false
  await initialize()
}


onMounted(() => { void initialize() })
onBeforeUnmount(() => { alive = false })
/* UNI_AUTO_SHORTLIST_V1: open finished results immediately, including cached runs. */
watch([state, resultRunId], ([phase, runId]) => {
  if (phase === 'done' && runId) {
    void router.replace(`/shortlist/${encodeURIComponent(runId)}`)
  }
})
</script>

<template>
  <div class="processing-page" aria-labelledby="processing-heading">
    <div class="ambient-glow glow-one" aria-hidden="true"></div>
    <div class="ambient-glow glow-two" aria-hidden="true"></div>
    <div class="ambient-dust ambient-dust-a" aria-hidden="true"></div>
    <div class="ambient-dust ambient-dust-b" aria-hidden="true"></div>

    <main class="processing-layout">
      <nav class="processing-breadcrumbs" aria-label="Profile progress">
        <RouterLink to="/onboarding">Student profile</RouterLink>
        <span aria-hidden="true">/</span>
        <span class="breadcrumb-active">Personalized matching</span>
        <span class="step-count">FINAL ANALYSIS</span>
      </nav>

      <header class="hero-copy">
        <p class="eyebrow"><span class="eyebrow-spark" aria-hidden="true">✦</span> GRADORBIT · YOUR NEXT CHAPTER</p>
        <h1 id="processing-heading">
          <template v-if="state === 'done'">Your matches are <em>ready.</em></template>
          <template v-else-if="state === 'error'">Your profile is safe. <em>Let's try again.</em></template>
          <template v-else>Building your <em>best-fit future.</em></template>
        </h1>
        <p>
          Your profile is saved. We're bringing your goals, preferences and available evidence together
          to prepare your personalized university shortlist.
        </p>
      </header>

      <section class="processing-card" aria-labelledby="analysis-title">
        <div class="card-topline">
          <div class="card-label-group">
            <span class="panel-icon" aria-hidden="true">✧</span>
            <span class="panel-label">YOUR PERSONALIZED ANALYSIS</span>
          </div>
          <span class="status-pill" :class="state" role="status" aria-live="polite">
            <span class="status-dot" aria-hidden="true"></span>{{ statusText }}
          </span>
        </div>

        <div class="analysis-grid">
          <div class="scene-column">
            <div class="orbit-stage" role="img" aria-label="Animated university campus and graduation cap surrounded by orbiting academic symbols">
              <span class="orbit orbit-outer" aria-hidden="true"></span>
              <span class="orbit orbit-middle" aria-hidden="true"></span>
              <span class="orbit orbit-inner" aria-hidden="true"></span>
              <span class="orbit-path orbit-path-one" aria-hidden="true"></span>
              <span class="orbit-path orbit-path-two" aria-hidden="true"></span>
              <span class="orbital-star star-one" aria-hidden="true">✦</span>
              <span class="orbital-star star-two" aria-hidden="true">✧</span>
              <span class="orbital-star star-three" aria-hidden="true">✦</span>

              <div class="campus-object" aria-hidden="true">
                <svg viewBox="0 0 430 375" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="orbitGround" x1="76" y1="258" x2="347" y2="323" gradientUnits="userSpaceOnUse"><stop stop-color="#DFF9EB"/><stop offset="1" stop-color="#6BC9A0"/></linearGradient>
                    <linearGradient id="orbitFacade" x1="107" y1="154" x2="298" y2="295" gradientUnits="userSpaceOnUse"><stop stop-color="#FFFFFF"/><stop offset="1" stop-color="#CBE8D9"/></linearGradient>
                    <linearGradient id="orbitRoof" x1="120" y1="125" x2="313" y2="185" gradientUnits="userSpaceOnUse"><stop stop-color="#1AB482"/><stop offset="1" stop-color="#0B654E"/></linearGradient>
                    <filter id="orbitShadow" x="37" y="239" width="352" height="114"><feGaussianBlur stdDeviation="14"/></filter>
                  </defs>
                  <ellipse cx="215" cy="305" rx="155" ry="31" fill="#0A6A4B" fill-opacity="0.18" filter="url(#orbitShadow)"/>
                  <path d="M52 276C85 242 330 240 374 268L354 318C321 349 103 349 74 319L52 276Z" fill="url(#orbitGround)"/>
                  <path d="M74 319C103 349 321 349 354 318L374 268V291C338 338 100 357 64 308L52 276L74 319Z" fill="#37976D" fill-opacity="0.84"/>
                  <path d="M138 153H289V279H138V153Z" fill="url(#orbitFacade)" stroke="#B6DCCB" stroke-width="4"/>
                  <path d="M121 165L213 110L307 165V184H121V165Z" fill="url(#orbitRoof)"/>
                  <rect x="124" y="184" width="181" height="14" rx="4" fill="#E2F3E9"/>
                  <g fill="#F8FFFC" stroke="#C6E4D4" stroke-width="2">
                    <rect x="146" y="202" width="25" height="72" rx="11"/>
                    <rect x="181" y="202" width="25" height="72" rx="11"/>
                    <rect x="251" y="202" width="25" height="72" rx="11"/>
                    <rect x="286" y="202" width="15" height="72" rx="7"/>
                  </g>
                  <path d="M207 236C207 219 220 205 236 205C252 205 265 219 265 236V279H207V236Z" fill="#0A7455"/>
                  <path d="M216 239C216 225 225 216 236 216C247 216 256 225 256 239V279H216V239Z" fill="#0C4B3C"/>
                  <path d="M118 278H310L329 296H100L118 278Z" fill="#E9F6ED" stroke="#C5E5D4" stroke-width="3"/>
                  <path d="M133 295H297L313 309H117L133 295Z" fill="#D7EFDF" stroke="#BFE0D0" stroke-width="3"/>
                  <path d="M155 308H275L289 319H141L155 308Z" fill="#BFE3CF"/>
                  <g transform="translate(169 33)">
                    <path d="M48 12L7 31L48 51L90 31L48 12Z" fill="#0B805C" stroke="#075840" stroke-width="3" stroke-linejoin="round"/>
                    <path d="M22 42V59C22 72 35 77 48 77C62 77 75 72 75 59V42L48 56L22 42Z" fill="#09614A"/>
                    <path d="M89 31V60" stroke="#D1A449" stroke-width="4" stroke-linecap="round"/>
                    <circle cx="89" cy="66" r="5" fill="#EBC46D"/>
                  </g>
                  <circle cx="89" cy="254" r="13" fill="#7BD5A7"/><rect x="86" y="260" width="6" height="24" rx="3" fill="#9C7652"/>
                  <circle cx="337" cy="249" r="16" fill="#7BD5A7"/><rect x="333" y="257" width="7" height="27" rx="3" fill="#9C7652"/>
                </svg>
              </div>

              <div class="floating-chip chip-profile" aria-hidden="true"><span>✦</span> Profile saved</div>
              <div class="floating-chip chip-match" aria-hidden="true"><span>✓</span> Finding your fit</div>
              <div class="floating-chip chip-evidence" aria-hidden="true"><span>◎</span> Evidence-led</div>
            </div>

            <div class="scene-message">
              <span class="scene-message-icon" aria-hidden="true">✧</span>
              <div>
                <strong>Great things take thoughtful matching.</strong>
                <p>We are checking your preferences against available programme information.</p>
              </div>
            </div>
          </div>

          <div class="analysis-content">
            <div class="analysis-heading">
              <p class="section-kicker">THE MATCHING JOURNEY</p>
              <h2 id="analysis-title">
                {{ state === 'done' ? 'Your shortlist is prepared.' : state === 'error' ? 'Matching was interrupted.' : 'Finding your best-fit programmes.' }}
              </h2>
              <p>
                {{ state === 'done'
                  ? 'Opening your recommended shortlist with the supporting information we have available.'
                  : state === 'error'
                    ? 'Your profile remains saved. Retry the matching process when you’re ready.'
                    : 'We’re bringing your academics, study preferences, budget and goals into one clearer picture.' }}
              </p>
            </div>

            <div class="progress-panel">
              <div class="progress-meta">
                <span>{{ state === 'done' ? 'Analysis complete' : state === 'error' ? 'Generation paused' : 'Animated preparation status' }}</span>
                <strong>{{ progress }}%</strong>
              </div>
              <div class="progress-track" role="progressbar" :aria-valuenow="progress" aria-valuemin="0" aria-valuemax="100" aria-label="Illustrative university matching animation">
                <span class="progress-fill" :style="{ width: `${progress}%` }"></span>
              </div>
              <p class="estimate-note">This percentage illustrates preparation. It is not live backend progress.</p>
            </div>

            <div class="area-header">
              <h3>What we consider</h3>
              <span v-if="state === 'running'" class="current-area" aria-live="polite">{{ activeStep?.title }}</span>
            </div>
            <ol class="analysis-list">
              <li v-for="(area, index) in ANALYSIS_AREAS" :key="area.title" :class="{ complete: state === 'done', current: state === 'running' && index === currentArea }">
                <span class="area-number" aria-hidden="true">{{ state === 'done' ? '✓' : area.symbol }}</span>
                <span class="area-text"><strong>{{ area.title }}</strong><small>{{ area.subtitle }}</small></span>
                <span class="area-status" aria-hidden="true">{{ state === 'done' ? '✓' : index === currentArea && state === 'running' ? '●' : '·' }}</span>
              </li>
            </ol>

            <p v-if="state === 'error'" class="error-alert" role="alert">{{ errorMessage }}</p>

            <div class="panel-actions">
              <span v-if="state === 'done' && resultRunId" class="processing-hint" role="status">
                <span class="hint-spinner" aria-hidden="true"></span> Opening your shortlist automatically…
              </span>
              <button v-else-if="state === 'error'" type="button" class="action-primary" @click="retry">
                Try matching again <span aria-hidden="true">↻</span>
              </button>
              <span v-else class="processing-hint" role="status">
                <span class="hint-spinner" aria-hidden="true"></span> Preparing your recommendations…
              </span>
            </div>
          </div>
        </div>
      </section>

      <div class="bottom-note"><span class="note-spark" aria-hidden="true">✓</span> Your profile was saved securely. <RouterLink to="/onboarding">Review your answers</RouterLink> whenever you need to.</div>
    </main>
  </div>
</template>

<style scoped>
.processing-page {
  --green: #0a8865;
  --deep: #143b30;
  --muted: #69877c;
  position: relative;
  isolation: isolate;
  min-height: calc(100dvh - 72px);
  width: 100%;
  padding: clamp(22px, 3vw, 52px) clamp(18px, 3.2vw, 70px) 58px;
  overflow: hidden;
  color: var(--deep);
  background: radial-gradient(ellipse at 75% 14%, #d8f4e5 0, transparent 45%), linear-gradient(125deg, #f8fcfa 0%, #edf8f1 100%);
}
.processing-layout { position: relative; z-index: 2; width: min(100%, 1180px); margin-inline: auto; }
.ambient-glow, .ambient-dust { position: absolute; z-index: -1; border-radius: 50%; pointer-events: none; }
.ambient-glow { border: 1px solid #b2e5ce; opacity: .34; }
.glow-one { height: 860px; width: 860px; top: -390px; right: -220px; animation: breathe 18s ease-in-out infinite alternate; }
.glow-two { height: 1080px; width: 1080px; top: -420px; right: -300px; opacity: .15; animation: breathe 23s ease-in-out infinite alternate-reverse; }
.ambient-dust { width: 400px; height: 400px; filter: blur(60px); background: rgba(67, 191, 125, .13); animation: drift 18s ease-in-out infinite alternate; }
.ambient-dust-a { top: 35%; left: -240px; }
.ambient-dust-b { top: -180px; right: 15%; }
.processing-breadcrumbs { display: flex; gap: 11px; align-items: center; color: #759386; font-size: .8rem; font-weight: 650; margin-bottom: 28px; }
.processing-breadcrumbs a { color: #0a8061; text-decoration: none; }
.processing-breadcrumbs a:hover { text-decoration: underline; }
.breadcrumb-active { color: #225c48; }
.step-count { margin-left: auto; letter-spacing: .14em; color: #0a8862; font-weight: 850; font-size: .68rem; }
.hero-copy { text-align: center; max-width: 860px; margin: 0 auto 32px; animation: riseIn .8s both; }
.eyebrow { display: inline-flex; align-items: center; gap: 10px; font-size: .72rem; font-weight: 850; letter-spacing: .155em; color: #087f5a; margin-bottom: 14px; }
.eyebrow-spark { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 9px; color: #098b63; background: #daf4e7; font-size: 1rem; box-shadow: 0 5px 15px rgba(15, 117, 80, .08); }
.hero-copy h1 { font-size: clamp(2.45rem, 4.6vw, 4.7rem); line-height: 1.1; font-weight: 850; letter-spacing: -.055em; margin: 0 0 13px; }
.hero-copy h1 em { font-style: normal; background: linear-gradient(110deg, #065b46, #11ac7b); background-clip: text; color: transparent; }
.hero-copy > p:last-child { line-height: 1.7; color: #5b7e70; max-width: 710px; font-size: .98rem; margin: 0 auto; }
.processing-card { position: relative; border: 1px solid #d5e9de; border-radius: 30px; background: rgba(255,255,255,.95); box-shadow: 0 32px 90px rgba(17, 85, 57, .11); backdrop-filter: blur(12px); padding: clamp(22px, 2.8vw, 40px); animation: riseIn .9s .12s both; }
.processing-card::before { content: ''; pointer-events: none; position: absolute; inset: 1px; border-radius: inherit; background: linear-gradient(150deg, rgba(232, 255, 241, .48), transparent 42%); }
.processing-card > * { position: relative; z-index: 1; }
.card-topline { display: flex; gap: 15px; align-items: center; justify-content: space-between; margin-bottom: 22px; }
.card-label-group { display: inline-flex; align-items: center; gap: 10px; }
.panel-icon { display: grid; place-items: center; width: 34px; height: 34px; flex: none; color: #0a956b; background: #e1f6ea; border-radius: 10px; font-size: 1.2rem; }
.panel-label { color: #0a7556; font-weight: 850; letter-spacing: .13em; font-size: .73rem; }
.status-pill { display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; font-weight: 760; font-size: .73rem; color: #097c59; background: #eaf8f0; padding: 9px 13px; border: 1px solid #d6ebdf; border-radius: 999px; }
.status-pill.error { color: #a33f35; background: #fff4f1; border-color: #f0dad2; }
.status-dot { width: 8px; height: 8px; border-radius: 100%; background: currentColor; animation: pulseDot 2.3s ease-in-out infinite; }
.analysis-grid { display: grid; grid-template-columns: minmax(0, .9fr) minmax(0, 1.1fr); gap: clamp(26px, 4vw, 58px); align-items: center; }
.scene-column { align-self: stretch; display: flex; flex-direction: column; justify-content: center; gap: 8px; min-width: 0; }
.orbit-stage { position: relative; height: 380px; isolation: isolate; display: grid; place-items: center; perspective: 900px; }
.orbit { position: absolute; z-index: 0; border-radius: 50%; left: 50%; top: 50%; transform: translate(-50%, -50%); pointer-events: none; }
.orbit-outer { width: min(96%, 385px); aspect-ratio: 1; border: 1px dashed rgba(22,161,111,.23); animation: spinOrbit 28s linear infinite; }
.orbit-middle { width: min(78%, 310px); aspect-ratio: 1; border: 1px solid rgba(22,161,111,.23); box-shadow: inset 0 0 45px rgba(25,191,125,.065); animation: breathe 7s ease-in-out infinite alternate; }
.orbit-inner { width: min(58%, 225px); aspect-ratio: 1; background: radial-gradient(circle, rgba(65,214,144,.20), transparent 72%); }
.orbit-path { position: absolute; z-index: 0; width: 75%; height: 128px; border: 1px dashed rgba(20,160,111,.21); border-radius: 50%; pointer-events: none; }
.orbit-path-one { transform: rotate(-30deg); animation: rockOne 14s ease-in-out infinite alternate; }
.orbit-path-two { transform: rotate(35deg); animation: rockTwo 16s ease-in-out infinite alternate; }
.campus-object { position: relative; z-index: 2; width: min(100%, 390px); animation: floatCampus 6s ease-in-out infinite; filter: drop-shadow(0 22px 28px rgba(12, 89, 65, .11)); }
.campus-object svg { width: 100%; display: block; }
.floating-chip { position: absolute; z-index: 3; display: inline-flex; align-items: center; gap: 7px; padding: 8px 11px; font-size: .73rem; font-weight: 760; color: #185543; background: rgba(255,255,255,.94); border: 1px solid #d9eadf; border-radius: 13px; box-shadow: 0 14px 30px rgba(18, 97, 65, .12); backdrop-filter: blur(9px); animation: floatChip 5s ease-in-out infinite; }
.floating-chip span { color: #089d71; font-size: 1rem; }
.chip-profile { top: 12%; left: 0%; animation-delay: -1.1s; }
.chip-match { top: 31%; right: 0%; animation-delay: -2.9s; }
.chip-evidence { bottom: 14%; left: 4%; animation-delay: -1.8s; }
.orbital-star { position: absolute; z-index: 1; color: #1bae77; text-shadow: 0 10px 18px rgba(13, 143, 101, .22); animation: twinkle 4s ease-in-out infinite; }
.star-one { font-size: 1.35rem; top: 16%; right: 22%; }
.star-two { font-size: 1.5rem; bottom: 13%; right: 19%; animation-delay: -2s; }
.star-three { font-size: 1rem; top: 31%; left: 14%; animation-delay: -1.1s; }
.scene-message { display: flex; align-items: flex-start; gap: 10px; padding: 16px 18px; border: 1px solid #daebe1; background: linear-gradient(140deg, #f0fbf5, #f8fdf9); border-radius: 18px; }
.scene-message-icon { color: #0b9b6b; font-size: 1.25rem; }
.scene-message strong { font-size: .82rem; color: #205c48; }
.scene-message p { color: #719084; margin: 5px 0 0; font-size: .74rem; line-height: 1.65; }
.analysis-content { min-width: 0; }
.section-kicker { margin: 0 0 8px; color: #0a8b62; letter-spacing: .13em; font-size: .7rem; font-weight: 850; }
.analysis-heading h2 { margin: 0; color: #153f34; font-size: clamp(1.6rem, 2.2vw, 2.15rem); font-weight: 830; letter-spacing: -.046em; line-height: 1.2; }
.analysis-heading > p:last-child { color: #68877b; margin: 10px 0 22px; max-width: 560px; font-size: .87rem; line-height: 1.7; }
.progress-panel { padding: 17px 19px 13px; margin-bottom: 21px; border: 1px solid #dfefe5; border-radius: 17px; background: #f7fcf9; }
.progress-meta { display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: .78rem; font-weight: 720; color: #668275; margin-bottom: 10px; }
.progress-meta strong { color: #058059; font-size: 1.04rem; }
.progress-track { height: 10px; width: 100%; overflow: hidden; background: #e5f1ea; border-radius: 999px; }
.progress-fill { display: block; height: 100%; position: relative; border-radius: inherit; background: linear-gradient(90deg, #39cd99, #0c8a64); transition: width .35s ease; }
.progress-fill::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, #ffffff70, transparent); animation: shimmer 1.75s linear infinite; }
.estimate-note { color: #82998d; font-size: .68rem; line-height: 1.5; margin: 9px 0 0; }
.area-header { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 6px 12px; margin-bottom: 11px; }
.area-header h3 { color: #0b805c; letter-spacing: .11em; font-size: .69rem; font-weight: 850; margin: 0; text-transform: uppercase; }
.current-area { color: #709487; font-size: .68rem; }
.analysis-list { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.analysis-list li { display: flex; gap: 11px; align-items: center; padding: 11px 12px; min-width: 0; border: 1px solid #e2efe6; background: #f9fcfa; border-radius: 14px; transition: transform .24s ease, background .24s ease, border-color .24s ease, box-shadow .24s ease; }
.analysis-list li.current { background: #ecfaf1; border-color: #9adbbe; box-shadow: 0 8px 23px rgba(20, 150, 96, .09); transform: translateX(3px); }
.analysis-list li.complete { background: #edf9f2; border-color: #cde9da; }
.area-number { display: grid; place-items: center; flex: 0 0 32px; height: 32px; border-radius: 10px; color: #0b8b62; background: #e2f5e9; font-size: .77rem; font-weight: 840; }
.area-text { min-width: 0; }
.area-text strong, .area-text small { display: block; }
.area-text strong { color: #255b48; font-size: .8rem; font-weight: 790; }
.area-text small { color: #849d90; font-size: .7rem; line-height: 1.45; margin-top: 2px; }
.area-status { margin-left: auto; color: #9ac7b4; font-size: 1.1rem; font-weight: 900; }
.analysis-list li.complete .area-status { color: #079064; }
.error-alert { color: #a63e39; padding: 12px 14px; background: #fff1ee; border: 1px solid #f3ccc3; border-radius: 12px; font-size: .82rem; line-height: 1.5; margin: 16px 0 0; }
.panel-actions { display: flex; justify-content: center; align-items: center; gap: 12px; min-height: 64px; margin-top: 14px; }
.processing-hint { display: inline-flex; align-items: center; gap: 9px; color: #5d8576; font-size: .81rem; font-weight: 730; text-align: center; }
.hint-spinner { width: 16px; height: 16px; display: inline-block; flex: 0 0 16px; border: 2px solid #c9e9d9; border-top-color: #0b875f; border-radius: 50%; animation: rotate 1.1s linear infinite; }
.action-primary { border: 1px solid #0b815c; border-radius: 12px; color: white; display: inline-flex; justify-content: center; align-items: center; gap: 14px; min-height: 48px; padding: 12px 20px; font: inherit; font-size: .84rem; font-weight: 800; cursor: pointer; background: linear-gradient(135deg, #0ea578, #087856); box-shadow: 0 12px 25px rgba(6, 103, 71, .2); transition: transform .22s ease, box-shadow .22s ease; }
.action-primary:hover { transform: translateY(-2px); box-shadow: 0 16px 30px rgba(6, 103, 71, .25); }
.bottom-note { margin: 23px auto 0; color: #6e8e80; display: flex; justify-content: center; align-items: center; gap: 7px; flex-wrap: wrap; text-align: center; font-size: .81rem; }
.bottom-note a { color: #087f5c; font-weight: 750; text-decoration: underline; }
.note-spark { display: grid; place-items: center; width: 22px; height: 22px; background: #e2f7e9; color: #0b805e; border-radius: 50%; }
@keyframes breathe { from { transform: scale(1); } to { transform: scale(1.05); } }
@keyframes drift { from { translate: 0 0; } to { translate: 36px -22px; } }
@keyframes riseIn { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: translateY(0); } }
@keyframes spinOrbit { from { transform: translate(-50%, -50%) rotate(0); } to { transform: translate(-50%, -50%) rotate(360deg); } }
@keyframes rockOne { from { transform: rotate(-30deg) scale(.94); } to { transform: rotate(-16deg) scale(1.04); } }
@keyframes rockTwo { from { transform: rotate(35deg) scale(.96); } to { transform: rotate(24deg) scale(1.05); } }
@keyframes floatCampus { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-12px); } }
@keyframes floatChip { 0%, 100% { translate: 0 0; } 50% { translate: 0 -8px; } }
@keyframes twinkle { 0%, 100% { opacity: .42; transform: scale(.9); } 50% { opacity: 1; transform: scale(1.1); } }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: .42; } }
@keyframes rotate { to { transform: rotate(360deg); } }
@keyframes shimmer { from { transform: translateX(-100%); } to { transform: translateX(100%); } }
@media (max-width: 980px) {
  .analysis-grid { gap: 22px; }
  .orbit-stage { height: 330px; }
  .floating-chip { font-size: .66rem; }
}
@media (max-width: 800px) {
  .analysis-grid { grid-template-columns: 1fr; }
  .scene-column { order: 0; }
  .analysis-content { order: 1; }
  .orbit-stage { height: 320px; max-width: 500px; width: 100%; margin-inline: auto; }
  .campus-object { max-width: 320px; }
  .scene-message { max-width: 520px; margin: 0 auto; }
}
@media (max-width: 560px) {
  .processing-page { padding: 22px 13px 40px; }
  .processing-breadcrumbs { margin-bottom: 26px; font-size: .73rem; }
  .step-count { font-size: .59rem; }
  .hero-copy h1 { font-size: clamp(2.3rem, 9.8vw, 3.1rem); }
  .hero-copy > p:last-child { font-size: .86rem; }
  .processing-card { padding: 20px 15px; border-radius: 22px; }
  .card-topline { flex-wrap: wrap; gap: 10px; }
  .panel-label { font-size: .64rem; }
  .status-pill { margin-left: auto; font-size: .65rem; padding: 8px 10px; }
  .orbit-stage { height: 270px; }
  .campus-object { max-width: 270px; }
  .floating-chip { padding: 6px 8px; font-size: .61rem; }
  .analysis-heading h2 { font-size: 1.58rem; }
  .area-text strong { font-size: .76rem; }
  .area-text small { font-size: .66rem; }
  .panel-actions { text-align: center; }
}
@media (prefers-reduced-motion: reduce) {
  .processing-page *, .processing-page *::before, .processing-page *::after { animation: none !important; transition: none !important; }
}
</style>
