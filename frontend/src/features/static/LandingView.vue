<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const startPath = computed(() => (auth.isAuthenticated ? '/onboarding' : '/signup'))
const startLabel = computed(() => (auth.isAuthenticated ? 'Continue your profile' : 'Start your shortlist'))

const steps = [
  {
    number: '01',
    title: 'Build your student profile',
    description: 'Add your academics, target countries, budget, field of study and intake so GradOrbit understands what matters to you.',
    tag: 'Profile first',
  },
  {
    number: '02',
    title: 'Discover your best-fit options',
    description: 'Explore programmes with eligibility context, short explanations and the evidence behind each match.',
    tag: 'Explore clearly',
  },
  {
    number: '03',
    title: 'Compare, shortlist and decide',
    description: 'Save your favourites, compare options side by side and move forward with more confidence.',
    tag: 'Decide better',
  },
]

const features = [
  {
    icon: '◎',
    tone: 'mint',
    title: 'Meaningful programme matches',
    description: 'See why a programme fits your goals instead of scrolling through a generic list.',
    to: '/discover',
    link: 'Explore matches',
  },
  {
    icon: '✓',
    tone: 'blue',
    title: 'Eligibility, made clearer',
    description: 'Understand requirements, conditions and what still needs confirmation before you apply.',
    to: '/discover',
    link: 'See requirements',
  },
  {
    icon: '≋',
    tone: 'amber',
    title: 'Costs in context',
    description: 'Look beyond tuition with living-cost context, currency comparisons and planning support.',
    to: '/finance',
    link: 'Plan finances',
  },
  {
    icon: '✳',
    tone: 'violet',
    title: 'Scholarship guidance',
    description: 'Review funding options with clearly labelled conditions and source-backed notes.',
    to: '/scholarships',
    link: 'Explore scholarships',
  },
  {
    icon: '⇄',
    tone: 'peach',
    title: 'Side-by-side comparisons',
    description: 'Keep fees, fit, evidence and priorities visible when evaluating multiple programmes.',
    to: '/compare',
    link: 'Compare choices',
  },
  {
    icon: '↗',
    tone: 'sky',
    title: 'Outcomes in context',
    description: 'Explore outcomes and ROI indicators while keeping assumptions and limitations visible.',
    to: '/roi',
    link: 'View outcomes',
  },
]

const destinations = [
  { flag: '🇺🇸', country: 'United States', caption: 'Explore US study options', code: 'US', tint: 'rose' },
  { flag: '🇬🇧', country: 'United Kingdom', caption: 'Explore UK study options', code: 'GB', tint: 'sky' },
  { flag: '🇩🇪', country: 'Germany', caption: 'Explore German study options', code: 'DE', tint: 'amber' },
  { flag: '🇨🇦', country: 'Canada', caption: 'Explore Canadian study options', code: 'CA', tint: 'mint' },
]

let teardown: (() => void) | undefined

onMounted(() => {
  const page = document.querySelector<HTMLElement>('.landing-page')
  if (!page || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

  const revealTargets = page.querySelectorAll<HTMLElement>(
    '.landing-section-head, .landing-step-card, .landing-feature-card, .landing-destination-card, .landing-trust-art, .landing-trust-copy, .landing-final-cta, .landing-proof-card',
  )

  let observer: IntersectionObserver | undefined
  if ('IntersectionObserver' in window) {
    observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        entry.target.classList.add('landing-visible')
        observer?.unobserve(entry.target)
      })
    }, { threshold: 0.12, rootMargin: '0px 0px -10% 0px' })

    revealTargets.forEach((target) => {
      target.classList.add('landing-reveal')
      observer?.observe(target)
    })
  }

  const visual = page.querySelector<HTMLElement>('.landing-model-shell')
  const hero = page.querySelector<HTMLElement>('.landing-hero')
  const supportsPointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches

  const handleMove = (event: PointerEvent) => {
    if (!visual || !hero) return
    const rect = visual.getBoundingClientRect()
    const x = ((event.clientX - rect.left) / rect.width - 0.5) * 2
    const y = ((event.clientY - rect.top) / rect.height - 0.5) * 2
    const clamp = (value: number, limit: number) => Math.max(-limit, Math.min(limit, value))
    visual.style.setProperty('--tilt-x', `${(-clamp(y, 1) * 7).toFixed(2)}deg`)
    visual.style.setProperty('--tilt-y', `${(clamp(x, 1) * 9).toFixed(2)}deg`)
    hero.style.setProperty('--hero-glow-x', `${((x + 1) * 50).toFixed(1)}%`)
    hero.style.setProperty('--hero-glow-y', `${((y + 1) * 50).toFixed(1)}%`)
  }

  const reset = () => {
    if (!visual || !hero) return
    visual.style.setProperty('--tilt-x', '0deg')
    visual.style.setProperty('--tilt-y', '0deg')
    hero.style.setProperty('--hero-glow-x', '72%')
    hero.style.setProperty('--hero-glow-y', '28%')
  }

  if (visual && supportsPointer) {
    visual.addEventListener('pointermove', handleMove)
    visual.addEventListener('pointerleave', reset)
  }

  teardown = () => {
    observer?.disconnect()
    if (visual && supportsPointer) {
      visual.removeEventListener('pointermove', handleMove)
      visual.removeEventListener('pointerleave', reset)
    }
  }
})

onBeforeUnmount(() => teardown?.())
</script>

<template>
  <div class="landing-page">
    <section class="landing-hero" aria-labelledby="landing-heading">
      <div class="landing-burst landing-burst-a" aria-hidden="true"></div>
      <div class="landing-burst landing-burst-b" aria-hidden="true"></div>
      <div class="landing-grid-glow" aria-hidden="true"></div>

      <div class="landing-container landing-hero-layout">
        <div class="landing-copy-column">
          <p class="landing-eyebrow"><span class="landing-eyebrow-dot"></span> GRADORBIT · YOUR GLOBAL MASTER'S JOURNEY</p>
          <h1 id="landing-heading">
            Explore the world.<br />
            <span>Shape your future.</span>
          </h1>
          <p class="landing-lead">
            Discover Master's programmes with clearer fit, cleaner design and smarter planning.
            GradOrbit helps you explore universities, understand eligibility and shortlist with confidence.
          </p>

          <div class="landing-actions">
            <RouterLink :to="startPath" class="landing-button landing-button-primary">
              {{ startLabel }} <span aria-hidden="true">↗</span>
            </RouterLink>
            <RouterLink to="/discover" class="landing-button landing-button-secondary">
              Explore programmes <span aria-hidden="true">→</span>
            </RouterLink>
          </div>

          <div class="landing-assurance" aria-label="GradOrbit value points">
            <span><i aria-hidden="true">✓</i> Transparent matching</span>
            <span><i aria-hidden="true">✓</i> Costs in context</span>
            <span><i aria-hidden="true">✓</i> Sources you can check</span>
          </div>

          <div class="landing-proof-grid">
            <article class="landing-proof-card">
              <strong>Profile-led guidance</strong>
              <p>Build around your goals, not generic rankings.</p>
            </article>
            <article class="landing-proof-card">
              <strong>Evidence-first discovery</strong>
              <p>See what is verified, estimated or still pending.</p>
            </article>
            <article class="landing-proof-card">
              <strong>Smoother decision flow</strong>
              <p>Discover, compare, shortlist and plan in one place.</p>
            </article>
          </div>
        </div>

        <div class="landing-visual-column">
          <div class="landing-model-shell">
            <div class="landing-orbit landing-orbit-one" aria-hidden="true"></div>
            <div class="landing-orbit landing-orbit-two" aria-hidden="true"></div>
            <div class="landing-orbit landing-orbit-three" aria-hidden="true"></div>
            <div class="landing-model-burst" aria-hidden="true">
              <span v-for="n in 18" :key="`ray-${n}`" class="landing-burst-ray" :style="{ '--ray-index': n }"></span>
            </div>

            <div class="landing-float-card landing-float-card-top">
              <span class="landing-float-icon" aria-hidden="true">▤</span>
              <div>
                <strong>Find Master's programmes</strong>
                <small>Explore study options abroad</small>
              </div>
            </div>
            <div class="landing-float-card landing-float-card-right">
              <span class="landing-float-icon success" aria-hidden="true">✓</span>
              <div>
                <strong>Understand eligibility</strong>
                <small>See requirements and fit in context</small>
              </div>
            </div>
            <div class="landing-float-card landing-float-card-bottom">
              <span class="landing-float-icon info" aria-hidden="true">⇄</span>
              <div>
                <strong>Compare & shortlist</strong>
                <small>Save options and compare side by side</small>
              </div>
            </div>

            <div class="landing-model-stage">
              <svg class="landing-campus-svg" viewBox="0 0 760 680" fill="none" aria-hidden="true">
                <defs>
                  <linearGradient id="stageTop" x1="111" y1="258" x2="640" y2="502" gradientUnits="userSpaceOnUse">
                    <stop stop-color="#E7FAEF"/>
                    <stop offset="0.54" stop-color="#A7E4C5"/>
                    <stop offset="1" stop-color="#4AB786"/>
                  </linearGradient>
                  <linearGradient id="stageSide" x1="143" y1="463" x2="608" y2="584" gradientUnits="userSpaceOnUse">
                    <stop stop-color="#7BC7A4"/>
                    <stop offset="1" stop-color="#2B8761"/>
                  </linearGradient>
                  <linearGradient id="buildingFront" x1="238" y1="182" x2="520" y2="462" gradientUnits="userSpaceOnUse">
                    <stop stop-color="#FFFFFF"/>
                    <stop offset="0.58" stop-color="#ECF7F0"/>
                    <stop offset="1" stop-color="#C7E3D5"/>
                  </linearGradient>
                  <linearGradient id="roofFill" x1="210" y1="118" x2="546" y2="222" gradientUnits="userSpaceOnUse">
                    <stop stop-color="#0A8E68"/>
                    <stop offset="1" stop-color="#0A5A46"/>
                  </linearGradient>
                  <linearGradient id="capFill" x1="299" y1="64" x2="472" y2="182" gradientUnits="userSpaceOnUse">
                    <stop stop-color="#0A8E68"/>
                    <stop offset="1" stop-color="#08513E"/>
                  </linearGradient>
                  <linearGradient id="pillarShade" x1="0" y1="0" x2="1" y2="1">
                    <stop stop-color="#FFFFFF"/>
                    <stop offset="1" stop-color="#D6EBDD"/>
                  </linearGradient>
                  <radialGradient id="glowCenter" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(380 312) rotate(90) scale(252 264)">
                    <stop stop-color="#80E0AF" stop-opacity="0.42"/>
                    <stop offset="1" stop-color="#80E0AF" stop-opacity="0"/>
                  </radialGradient>
                  <filter id="softShadow" x="93" y="250" width="572" height="308" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
                    <feFlood flood-opacity="0" result="BackgroundImageFix"/>
                    <feColorMatrix in="SourceAlpha" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 127 0" result="hardAlpha"/>
                    <feOffset dy="28"/>
                    <feGaussianBlur stdDeviation="22"/>
                    <feColorMatrix type="matrix" values="0 0 0 0 0.09 0 0 0 0 0.37 0 0 0 0 0.25 0 0 0 0.25 0"/>
                    <feBlend mode="normal" in2="BackgroundImageFix" result="effect1_dropShadow_1_1"/>
                    <feBlend mode="normal" in="SourceGraphic" in2="effect1_dropShadow_1_1" result="shape"/>
                  </filter>
                </defs>

                <ellipse class="landing-scene-shadow" cx="385" cy="548" rx="220" ry="28" fill="#1B6A4C"/>
                <ellipse class="landing-scene-aura" cx="385" cy="325" rx="290" ry="256" fill="url(#glowCenter)"/>

                <g class="landing-scene-island">
                <g filter="url(#softShadow)">
                  <path d="M142 431C202 377 532 366 610 420L562 508C480 544 267 544 177 504L142 431Z" fill="url(#stageTop)"/>
                  <path d="M142 431L177 504C267 544 480 544 562 508L610 420L609 461C531 516 203 528 144 473L142 431Z" fill="url(#stageSide)"/>
                  <ellipse cx="378" cy="452" rx="182" ry="40" fill="#FFFFFF" fill-opacity="0.28"/>
                </g>

                <g class="landing-scene-rotor">
                  <path d="M388 96L505 152L388 208L272 152L388 96Z" fill="url(#capFill)" stroke="#074F3D" stroke-width="8" stroke-linejoin="round"/>
                  <path class="landing-cap-highlight" d="M286 151L388 102L490 151" stroke="#95F4CB" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
                  <path d="M316 181V230C316 252 348 272 388 272C428 272 460 252 460 230V181L388 217L316 181Z" fill="#0A664E"/>
                  <path d="M502 152V218" stroke="#D5A347" stroke-width="7" stroke-linecap="round"/>
                  <circle cx="502" cy="232" r="11" fill="#F0C56D"/>
                </g>

                <g>
                  <path d="M264 212H512L548 260H228L264 212Z" fill="url(#roofFill)"/>
                  <rect x="238" y="260" width="284" height="188" rx="8" fill="url(#buildingFront)" stroke="#D1E8DA" stroke-width="6"/>
                  <rect x="252" y="280" width="256" height="25" rx="8" fill="#D7EEDF"/>
                  <path d="M210 260H550L575 292H185L210 260Z" fill="#E6F8EE" stroke="#CFE8D8" stroke-width="4"/>

                  <g fill="url(#pillarShade)">
                    <rect x="268" y="308" width="34" height="114" rx="17"/>
                    <rect x="318" y="308" width="34" height="114" rx="17"/>
                    <rect x="424" y="308" width="34" height="114" rx="17"/>
                    <rect x="474" y="308" width="34" height="114" rx="17"/>
                  </g>
                  <g fill="#D4E8DB">
                    <rect x="278" y="314" width="8" height="102" rx="4"/>
                    <rect x="328" y="314" width="8" height="102" rx="4"/>
                    <rect x="434" y="314" width="8" height="102" rx="4"/>
                    <rect x="484" y="314" width="8" height="102" rx="4"/>
                  </g>

                  <path d="M364 330C364 310 380 294 399 294C418 294 434 310 434 330V422H364V330Z" fill="#0D7759"/>
                  <path d="M378 334C378 320 388 309 400 309C412 309 422 320 422 334V410H378V334Z" fill="#0A4E3B"/>
                  <path d="M274 430H490" stroke="#BBDAC9" stroke-width="6" stroke-linecap="round"/>

                  <path d="M314 448H486L515 474H285L314 448Z" fill="#F3FBF6" stroke="#D2EADF" stroke-width="4"/>
                  <path d="M330 474H470L498 500H302L330 474Z" fill="#E2F3E9" stroke="#C5E2D4" stroke-width="4"/>
                  <path d="M345 500H455L478 522H322L345 500Z" fill="#D2EBDE" stroke="#BCDCCB" stroke-width="4"/>
                </g>

                <g>
                  <ellipse cx="231" cy="402" rx="27" ry="16" fill="#2E9D70"/>
                  <rect x="227" y="404" width="8" height="28" rx="4" fill="#7A5A3E"/>
                  <ellipse cx="531" cy="402" rx="27" ry="16" fill="#2E9D70"/>
                  <rect x="527" y="404" width="8" height="28" rx="4" fill="#7A5A3E"/>
                  <ellipse cx="207" cy="434" rx="20" ry="12" fill="#64C397"/>
                  <ellipse cx="555" cy="434" rx="20" ry="12" fill="#64C397"/>
                </g>
                </g>
              </svg>
            </div>

            <span class="landing-spark landing-spark-a" aria-hidden="true">✦</span>
            <span class="landing-spark landing-spark-b" aria-hidden="true">✧</span>
            <span class="landing-spark landing-spark-c" aria-hidden="true">✦</span>
            <span class="landing-model-footnote">Your Master's journey, designed with more clarity.</span>
          </div>
        </div>
      </div>
    </section>

    <div class="landing-benefit-strip">
      <div class="landing-container landing-benefits">
        <p><span aria-hidden="true">✳</span><strong>Built around your goals</strong><small>Not a one-size-fits-all list</small></p>
        <p><span aria-hidden="true">◈</span><strong>Clarity over claims</strong><small>Assumptions made visible</small></p>
        <p><span aria-hidden="true">⊙</span><strong>Evidence in every detail</strong><small>Know what has been verified</small></p>
      </div>
    </div>

    <section id="how-it-works" class="landing-section landing-container" aria-labelledby="landing-how-heading">
      <div class="landing-section-head landing-section-head-centered">
        <p class="landing-kicker">SIMPLE BY DESIGN</p>
        <h2 id="landing-how-heading">A smoother path from <span>confusion to confidence.</span></h2>
        <p>From your first search to your final shortlist, each step is easier to understand.</p>
      </div>
      <div class="landing-step-grid">
        <article v-for="(step, index) in steps" :key="step.number" class="landing-step-card">
          <div class="landing-step-card-top">
            <span>{{ step.number }}</span>
            <span v-if="index < steps.length - 1" class="landing-step-arrow" aria-hidden="true">→</span>
          </div>
          <div class="landing-step-icon" aria-hidden="true">
            <svg v-if="index === 0" viewBox="0 0 48 48" fill="none"><rect x="12" y="9" width="24" height="30" rx="5" /><circle cx="24" cy="21" r="4" /><path d="M17 32c1.4-4 12.6-4 14 0" /></svg>
            <svg v-else-if="index === 1" viewBox="0 0 48 48" fill="none"><rect x="7" y="12" width="34" height="26" rx="6" /><path d="M14 20h15M14 27h10M14 33h7" /><circle cx="35" cy="29" r="7" fill="currentColor" stroke="none" /><path d="m32 29 2 2 4-4" stroke="white" /></svg>
            <svg v-else viewBox="0 0 48 48" fill="none"><rect x="7" y="10" width="34" height="28" rx="5" /><path d="M14 20h20M14 27h11M29 29l3 3 6-7" /></svg>
          </div>
          <p class="landing-step-tag">{{ step.tag }}</p>
          <h3>{{ step.title }}</h3>
          <p>{{ step.description }}</p>
        </article>
      </div>
    </section>

    <section id="features" class="landing-feature-wrap" aria-labelledby="landing-features-heading">
      <div class="landing-container landing-section">
        <div class="landing-section-head landing-feature-heading">
          <div>
            <p class="landing-kicker">ALL THE TOOLS, ONE PLACE</p>
            <h2 id="landing-features-heading">A better way to <span>choose what comes next.</span></h2>
          </div>
          <p>Every part of your study-abroad decision matters. GradOrbit keeps the full picture visible.</p>
        </div>
        <div class="landing-feature-grid">
          <article v-for="feature in features" :key="feature.title" class="landing-feature-card">
            <span class="landing-feature-icon" :class="`landing-tone-${feature.tone}`" aria-hidden="true">{{ feature.icon }}</span>
            <h3>{{ feature.title }}</h3>
            <p>{{ feature.description }}</p>
            <RouterLink :to="feature.to">{{ feature.link }} <span aria-hidden="true">↗</span></RouterLink>
          </article>
        </div>
      </div>
    </section>

    <section id="destinations" class="landing-section landing-container" aria-labelledby="landing-destinations-heading">
      <div class="landing-section-head landing-destination-heading">
        <div>
          <p class="landing-kicker">THINKING BEYOND BORDERS?</p>
          <h2 id="landing-destinations-heading">Explore where your <span>future could take you.</span></h2>
        </div>
        <RouterLink class="landing-text-link" to="/destinations">See all destinations <span aria-hidden="true">→</span></RouterLink>
      </div>
      <div class="landing-destinations-grid">
        <RouterLink v-for="country in destinations" :key="country.code" class="landing-destination-card" :class="`landing-country-${country.tint}`" :to="`/destinations/${country.code}`">
          <span class="landing-country-flag" aria-hidden="true">{{ country.flag }}</span>
          <span class="landing-country-info"><strong>{{ country.country }}</strong><small>{{ country.caption }}</small></span>
          <span class="landing-country-arrow" aria-hidden="true">↗</span>
        </RouterLink>
      </div>
      <p class="landing-destination-note">Destination information depends on currently reviewed catalogue data. Requirements and policies may change.</p>
    </section>

    <section class="landing-container landing-trust-section" aria-labelledby="landing-trust-heading">
      <div class="landing-trust-art" aria-hidden="true">
        <div class="landing-trust-symbol">✳</div>
        <div class="landing-trust-document"><span /><span /><span /><div>✓ <small>Source attached</small></div></div>
      </div>
      <div class="landing-trust-copy">
        <p class="landing-kicker">CONFIDENCE COMES FROM CONTEXT</p>
        <h2 id="landing-trust-heading">No magic promises.<br /><span>Just better information.</span></h2>
        <p>Students deserve to know where a recommendation comes from, what it means and what still needs review.</p>
        <ul>
          <li><span aria-hidden="true">✓</span> Clear explanations of programme fit and eligibility</li>
          <li><span aria-hidden="true">✓</span> Visible sources, estimates and missing information</li>
          <li><span aria-hidden="true">✓</span> Transparent cost and funding considerations</li>
        </ul>
        <RouterLink to="/discover" class="landing-text-link">See how discovery works <span aria-hidden="true">→</span></RouterLink>
      </div>
    </section>

    <section class="landing-container landing-final-wrap" aria-labelledby="landing-final-heading">
      <div class="landing-final-cta">
        <div class="landing-final-glow" aria-hidden="true"></div>
        <p class="landing-kicker">IT STARTS WITH ONE STEP</p>
        <h2 id="landing-final-heading">Your future is worth<br /><span>exploring thoughtfully.</span></h2>
        <p>Build a profile, discover your options and make your next move with confidence.</p>
        <RouterLink :to="startPath" class="landing-button landing-button-light">{{ startLabel }} <span aria-hidden="true">↗</span></RouterLink>
      </div>
      <p class="landing-disclaimer">
        GradOrbit is a decision-support tool, not an admissions or financial adviser. It does not guarantee admissions, scholarships, visas, employment or return on investment. Some catalogue records may be illustrative or incomplete.
        <RouterLink to="/terms">Read the terms and limitations</RouterLink>.
      </p>
    </section>
  </div>
</template>

<style scoped>
.landing-page {
  --lp-green: #0b8765;
  --lp-green-dark: #095342;
  --lp-teal: #12a77b;
  --lp-dark: #173831;
  --lp-muted: #5f786f;
  --lp-card: rgba(255, 255, 255, 0.88);
  color: var(--lp-dark);
  background: #ffffff;
  overflow: clip;
}

.landing-container {
  width: 100%;
  max-width: none;
  margin: 0;
  padding-inline: clamp(20px, 3.3vw, 72px);
  box-sizing: border-box;
}

#how-it-works,
#features,
#destinations { scroll-margin-top: 95px; }

.landing-hero {
  --hero-glow-x: 72%;
  --hero-glow-y: 28%;
  position: relative;
  overflow: hidden;
  isolation: isolate;
  background:
    radial-gradient(circle at var(--hero-glow-x) var(--hero-glow-y), rgba(88, 213, 157, 0.26), transparent 22%),
    radial-gradient(circle at 15% 100%, rgba(103, 205, 155, 0.12), transparent 28%),
    linear-gradient(110deg, #f8fcf9 0%, #eef9f3 46%, #e3f6ec 100%);
}

.landing-burst,
.landing-grid-glow {
  position: absolute;
  pointer-events: none;
}

.landing-burst {
  border-radius: 50%;
  border: 1px solid rgba(12, 135, 101, 0.08);
}

.landing-burst-a {
  width: min(70vw, 920px);
  aspect-ratio: 1;
  right: -18%;
  top: -40%;
  box-shadow: 0 0 0 90px rgba(18, 163, 118, 0.03), 0 0 0 180px rgba(18, 163, 118, 0.018);
  animation: orbitHalo 16s ease-in-out infinite alternate;
}

.landing-burst-b {
  width: 360px;
  aspect-ratio: 1;
  left: -180px;
  bottom: -170px;
  box-shadow: 0 0 0 55px rgba(13, 124, 94, 0.03);
  animation: orbitHalo 22s ease-in-out infinite alternate-reverse;
}

.landing-grid-glow {
  inset: 0;
  background-image:
    linear-gradient(rgba(8, 119, 85, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(8, 119, 85, 0.035) 1px, transparent 1px);
  background-size: 86px 86px;
  mask-image: linear-gradient(to bottom, rgba(0, 0, 0, 0.35), transparent 82%);
  opacity: 0.35;
}

.landing-hero-layout {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1.02fr 0.98fr;
  gap: clamp(20px, 3vw, 48px);
  align-items: center;
  min-height: 710px;
  padding-block: 58px 86px;
}

.landing-copy-column {
  position: relative;
  z-index: 2;
  max-width: 720px;
}

.landing-eyebrow,
.landing-kicker {
  font-size: 0.72rem;
  letter-spacing: 0.18em;
  line-height: 1.7;
  font-weight: 800;
  color: var(--lp-green);
  text-transform: uppercase;
}

.landing-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 20px;
  padding: 10px 15px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(13, 138, 104, 0.11);
  box-shadow: 0 12px 30px rgba(15, 74, 54, 0.06);
  backdrop-filter: blur(10px);
}

.landing-eyebrow-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--lp-teal);
  box-shadow: 0 0 0 5px rgba(17, 172, 121, 0.13);
  animation: pulseDot 2.6s ease-in-out infinite;
}

.landing-hero h1 {
  margin: 0 0 22px;
  font-size: clamp(3rem, 4.6vw, 5.6rem);
  line-height: 0.98;
  letter-spacing: -0.075em;
  font-weight: 860;
  text-wrap: balance;
}

.landing-hero h1 span,
.landing-section-head h2 span,
.landing-trust-copy h2 span,
.landing-final-cta h2 span {
  background: linear-gradient(100deg, #075a45 0%, #0dac7c 55%, #117961 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.landing-lead {
  margin: 0;
  max-width: 590px;
  color: var(--lp-muted);
  font-size: 1.03rem;
  line-height: 1.9;
}

.landing-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 30px;
}

.landing-button {
  min-height: 54px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 22px;
  padding: 12px 24px;
  border-radius: 14px;
  font-size: 0.95rem;
  font-weight: 760;
  letter-spacing: -0.01em;
  transition: transform 0.28s cubic-bezier(.2,.8,.2,1), box-shadow 0.28s ease, border-color 0.28s ease, background 0.28s ease;
}

.landing-button span {
  font-size: 1.15rem;
  line-height: 1;
}

.landing-button:hover { text-decoration: none; transform: translateY(-4px); }

.landing-button-primary {
  color: white;
  background: linear-gradient(135deg, #0d9f74 0%, #0a6c52 100%);
  border: 1px solid rgba(9, 100, 74, 0.28);
  box-shadow: 0 18px 34px rgba(10, 109, 80, 0.22);
}

.landing-button-primary:hover,
.landing-button-primary:focus-visible {
  color: white;
  background: linear-gradient(135deg, #0c936b 0%, #085843 100%);
  box-shadow: 0 24px 40px rgba(10, 109, 80, 0.28);
}

.landing-button-secondary {
  color: var(--lp-dark);
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid #d3e7da;
  box-shadow: 0 10px 22px rgba(14, 65, 47, 0.05);
}

.landing-button-secondary:hover,
.landing-button-secondary:focus-visible {
  color: var(--lp-dark);
  background: white;
  box-shadow: 0 18px 28px rgba(14, 65, 47, 0.08);
}

.landing-assurance {
  display: flex;
  flex-wrap: wrap;
  row-gap: 8px;
  column-gap: 18px;
  margin-top: 24px;
  color: #4d675f;
  font-size: 0.8rem;
  font-weight: 700;
}

.landing-assurance span {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.landing-assurance i {
  display: inline-grid;
  place-items: center;
  width: 20px;
  height: 20px;
  font-style: normal;
  border-radius: 50%;
  background: #dff7e8;
  color: var(--lp-green);
}

.landing-proof-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 28px;
}

.landing-proof-card {
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(212, 232, 220, 0.92);
  border-radius: 18px;
  backdrop-filter: blur(12px);
  box-shadow: 0 18px 40px rgba(13, 72, 53, 0.07);
}

.landing-proof-card {
  padding: 16px 16px 14px;
}

.landing-proof-card strong {
  display: block;
  font-size: 0.9rem;
  letter-spacing: -0.02em;
  margin-bottom: 6px;
}

.landing-proof-card p {
  margin: 0;
  font-size: 0.76rem;
  line-height: 1.7;
  color: #6a8078;
}

.landing-visual-column {
  position: relative;
  min-width: 0;
}

.landing-model-shell {
  --tilt-x: 0deg;
  --tilt-y: 0deg;
  position: relative;
  height: 620px;
  display: grid;
  place-items: center;
  isolation: isolate;
  perspective: 1300px;
}

.landing-orbit {
  position: absolute;
  inset: 50% auto auto 50%;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  pointer-events: none;
}

.landing-orbit-one {
  width: min(85%, 530px);
  aspect-ratio: 1;
  border: 1px solid rgba(22, 148, 107, 0.14);
  background: radial-gradient(circle, rgba(110, 230, 175, 0.18), transparent 68%);
  animation: campusOrbit 22s linear infinite;
}

.landing-orbit-two {
  width: min(103%, 650px);
  aspect-ratio: 1;
  border: 1px dashed rgba(24, 155, 111, 0.16);
  animation: spinReverse 32s linear infinite;
}

.landing-orbit-one::before,
.landing-orbit-two::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  width: 8px;
  height: 8px;
  translate: -50% -50%;
  border-radius: 50%;
  background: #1eab81;
  box-shadow: 0 0 0 4px rgba(37, 186, 142, 0.14), 0 0 14px #77e8bd;
}

.landing-orbit-two::before {
  top: 100%;
  width: 5px;
  height: 5px;
  background: #50bc99;
}

.landing-orbit-three {
  width: 70%;
  height: 180px;
  border: 1px dashed rgba(18, 144, 105, 0.18);
  animation: wobbleOrbit 12s ease-in-out infinite alternate;
}

.landing-model-burst {
  position: absolute;
  width: 420px;
  height: 420px;
  left: 50%;
  top: 51%;
  transform: translate(-50%, -50%);
  pointer-events: none;
}

.landing-burst-ray {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 130px;
  height: 2px;
  transform-origin: 0 50%;
  transform:
    rotate(calc(var(--ray-index) * 20deg))
    translateX(46px)
    scaleX(0.84);
  background: linear-gradient(90deg, rgba(24, 199, 133, 0), rgba(24, 199, 133, 0.38), rgba(24, 199, 133, 0));
  opacity: 0.7;
  filter: blur(0.4px);
  animation: burstRay 4.8s ease-in-out infinite;
  animation-delay: calc(var(--ray-index) * -0.18s);
}

.landing-model-stage {
  position: relative;
  width: min(100%, 620px);
  transform-style: preserve-3d;
  transform: rotateX(var(--tilt-x)) rotateY(var(--tilt-y));
  transition: transform 0.25s cubic-bezier(.22,.8,.32,1);
}

.landing-campus-svg {
  display: block;
  width: 100%;
  height: auto;
}

.landing-scene-island { animation: floatCampus 5.8s ease-in-out infinite; }
.landing-scene-rotor,
.landing-scene-shadow,
.landing-scene-aura { transform-box: fill-box; transform-origin: center; }
.landing-scene-rotor { animation: floatCap 4.8s ease-in-out infinite -0.8s; }
.landing-scene-shadow {
  opacity: 0.19;
  filter: blur(8px);
  animation: campusShadow 5.8s ease-in-out infinite;
}
.landing-scene-aura { animation: campusAura 5.8s ease-in-out infinite; }
.landing-cap-highlight {
  opacity: 0.35;
  animation: campusGlint 5.8s ease-in-out infinite;
}

.landing-float-card {
  --card-rise: -12px;
  --card-drift: 5px;
  position: absolute;
  display: inline-flex;
  align-items: center;
  gap: 12px;
  min-width: 195px;
  padding: 14px 15px;
  border-radius: 18px;
  background: linear-gradient(135deg, #fff 0%, #f3fcf7 100%);
  border: 1px solid #d2ebdf;
  box-shadow: inset 0 1px 0 #fff, 0 14px 28px rgba(11, 72, 53, 0.13);
  z-index: 3;
}

.landing-float-card strong,
.landing-float-card small {
  display: block;
}

.landing-float-card strong {
  font-size: 0.86rem;
  letter-spacing: -0.02em;
}

.landing-float-card small {
  font-size: 0.72rem;
  line-height: 1.55;
  color: #4d685f;
}

.landing-float-card-top {
  top: 11%;
  left: 12px;
  animation: floatCard 5.8s ease-in-out infinite;
}

.landing-float-card-right {
  --card-rise: -15px;
  --card-drift: -5px;
  top: 23%;
  right: 0;
  animation: floatCard 6.3s ease-in-out infinite -1.6s;
}

.landing-float-card-bottom {
  --card-drift: -4px;
  right: 18px;
  bottom: 60px;
  animation: floatCard 6.1s ease-in-out infinite -2.8s;
}

.landing-float-icon {
  display: inline-grid;
  place-items: center;
  width: 42px;
  height: 42px;
  flex: none;
  border-radius: 12px;
  background: #eef8f3;
  color: var(--lp-green);
  font-size: 1.1rem;
  box-shadow: inset 0 0 0 1px rgba(11, 135, 101, 0.08);
}

.landing-float-icon.success {
  background: #e8f7ee;
  color: #13885f;
}

.landing-float-icon.info {
  background: #ebf2ff;
  color: #4776b2;
}

.landing-spark {
  position: absolute;
  z-index: 2;
  color: rgba(11, 148, 107, 0.72);
  text-shadow: 0 10px 24px rgba(15, 154, 107, 0.28);
}

.landing-spark-a {
  left: 74px;
  bottom: 150px;
  font-size: 1.4rem;
  animation: blinkSpark 4s ease-in-out infinite;
}

.landing-spark-b {
  right: 112px;
  top: 118px;
  font-size: 1.7rem;
  animation: blinkSpark 5.2s ease-in-out infinite -1.2s;
}

.landing-spark-c {
  left: 52%;
  top: 144px;
  font-size: 1.1rem;
  animation: blinkSpark 3.6s ease-in-out infinite -2s;
}

.landing-model-footnote {
  position: absolute;
  right: 18px;
  bottom: 18px;
  font-size: 0.72rem;
  color: #506e62;
}

.landing-benefit-strip {
  position: relative;
  z-index: 2;
  margin-top: -1px;
  background: rgba(255, 255, 255, 0.88);
  border-top: 1px solid #edf4ef;
  border-bottom: 1px solid #edf4ef;
  box-shadow: 0 16px 38px rgba(18, 72, 54, 0.06);
}

.landing-benefits {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.landing-benefits p {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: 92px;
  padding: 18px 22px;
}

.landing-benefits p + p { border-left: 1px solid #e8efea; }

.landing-benefits p > span {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  flex: none;
  font-size: 1.05rem;
  color: var(--lp-green);
  background: #e8f8ef;
  box-shadow: inset 0 0 0 1px rgba(11, 135, 101, 0.08);
  transition: transform 0.25s ease, background 0.25s ease;
}

.landing-benefits strong,
.landing-benefits small { display: block; }
.landing-benefits strong { font-size: 0.95rem; letter-spacing: -0.02em; }
.landing-benefits small { margin-top: 4px; color: #6f7d76; font-size: 0.78rem; }
.landing-benefits p:hover > span { transform: translateY(-3px) rotate(-5deg); }

.landing-section {
  padding-block: 95px;
}

.landing-section-head {
  margin-bottom: 34px;
}

.landing-section-head h2,
.landing-trust-copy h2,
.landing-final-cta h2 {
  margin: 0;
  font-size: clamp(2rem, 3vw, 3rem);
  line-height: 1.18;
  letter-spacing: -0.055em;
  text-wrap: balance;
}

.landing-section-head > p:not(.landing-kicker),
.landing-section-head > div + p {
  margin: 14px 0 0;
  max-width: 560px;
  color: var(--lp-muted);
  font-size: 0.95rem;
  line-height: 1.8;
}

.landing-step-grid,
.landing-feature-grid,
.landing-destinations-grid {
  display: grid;
  align-items: stretch;
}

.landing-step-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.landing-step-card,
.landing-feature-card,
.landing-destination-card {
  position: relative;
  overflow: hidden;
  background: #fff;
  border: 1px solid #dcece2;
  border-radius: 22px;
  box-shadow: 0 12px 28px rgba(20, 82, 49, 0.055);
  transition: transform 0.32s cubic-bezier(.2,.8,.2,1), box-shadow 0.32s ease, border-color 0.32s ease;
}

.landing-step-card::before,
.landing-feature-card::before,
.landing-destination-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 20px;
  right: 20px;
  height: 4px;
  background: linear-gradient(90deg, transparent, rgba(25, 189, 123, 0.75), transparent);
  transform: scaleX(0.45);
  opacity: 0;
  transition: transform 0.3s ease, opacity 0.3s ease;
}

.landing-step-card:hover,
.landing-feature-card:hover,
.landing-destination-card:hover {
  transform: translateY(-8px);
  border-color: #abd7bf;
  box-shadow: 0 25px 48px rgba(10, 83, 52, 0.13);
}

.landing-step-card:hover::before,
.landing-feature-card:hover::before,
.landing-destination-card:hover::before {
  opacity: 1;
  transform: scaleX(1);
}

.landing-step-card {
  padding: 27px;
}

.landing-step-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.82rem;
  font-weight: 900;
  color: #8fb4a5;
}

.landing-step-arrow { color: #adc0b5; font-size: 1.4rem; }

.landing-step-icon {
  display: grid;
  place-items: center;
  width: 66px;
  height: 66px;
  margin: 16px 0 22px;
  border-radius: 20px;
  color: var(--lp-green);
  background: #e7f6ee;
  box-shadow: inset 0 0 0 1px rgba(19, 126, 90, 0.07);
  transition: transform 0.35s ease;
}

.landing-step-card:nth-child(2) .landing-step-icon { color: #4377b9; background: #eaf2ff; }
.landing-step-card:nth-child(3) .landing-step-icon { color: #ab8024; background: #fef6df; }
.landing-step-card:hover .landing-step-icon { transform: rotate(-7deg) scale(1.06); }

.landing-step-icon svg {
  width: 42px;
  height: 42px;
  stroke: currentColor;
  stroke-width: 2.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.landing-step-tag {
  margin: 0 0 8px;
  color: var(--lp-green);
  text-transform: uppercase;
  font-size: 0.68rem;
  letter-spacing: 0.13em;
  font-weight: 800;
}

.landing-step-card h3,
.landing-feature-card h3 {
  margin: 0 0 10px;
  font-size: 1.18rem;
  line-height: 1.3;
  letter-spacing: -0.02em;
}

.landing-step-card > p:last-child,
.landing-feature-card > p {
  margin: 0;
  color: #6b7b73;
  font-size: 0.86rem;
  line-height: 1.75;
}

.landing-feature-wrap {
  background:
    radial-gradient(circle at 4% 15%, rgba(46, 170, 112, 0.07), transparent 26%),
    linear-gradient(180deg, #f7fbf8, #f1f8f3);
}

.landing-feature-heading,
.landing-destination-heading {
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: 30px;
}

.landing-feature-heading > div,
.landing-destination-heading > div { max-width: 580px; }
.landing-feature-heading > p { max-width: 360px !important; margin-bottom: 2px !important; }

.landing-feature-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 17px;
}

.landing-feature-card {
  min-height: 265px;
  padding: 26px 26px 24px;
  background: linear-gradient(156deg, #ffffff, #fcfffd);
  display: flex;
  flex-direction: column;
}

.landing-feature-icon {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  margin-bottom: 20px;
  border-radius: 16px;
  font-size: 1.85rem;
  line-height: 1;
  transition: transform 0.3s ease;
}

.landing-feature-card:hover .landing-feature-icon { transform: translateY(-3px) rotate(-8deg); }
.landing-tone-mint { background: #e5f8ed; color: #10815b; }
.landing-tone-blue { background: #e8f1ff; color: #4173b5; }
.landing-tone-amber { background: #fff5dc; color: #aa8124; }
.landing-tone-violet { background: #f0eaff; color: #8360b8; }
.landing-tone-peach { background: #fff0e9; color: #bf795a; }
.landing-tone-sky { background: #e6f7fa; color: #3e8d9f; }

.landing-feature-card > a,
.landing-text-link {
  margin-top: auto;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--lp-green);
  font-size: 0.8rem;
  font-weight: 800;
}

.landing-feature-card > a span,
.landing-text-link span { transition: translate 0.22s ease; }
.landing-feature-card:hover > a span,
.landing-text-link:hover span { translate: 3px -2px; }

.landing-text-link { white-space: nowrap; }

.landing-destinations-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 15px;
}

.landing-destination-card {
  min-height: 138px;
  padding: 24px 20px;
  display: flex;
  align-items: center;
  gap: 14px;
  color: var(--lp-dark);
}

.landing-destination-card:hover { text-decoration: none; }
.landing-country-rose { background: #fff7f4; }
.landing-country-sky { background: #f3f9fd; }
.landing-country-amber { background: #fffbef; }
.landing-country-mint { background: #f2fbf6; }

.landing-country-flag {
  width: 50px;
  height: 50px;
  flex: none;
  display: grid;
  place-items: center;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.85);
  font-size: 2rem;
  box-shadow: 0 10px 24px rgba(20, 71, 50, 0.09);
  transition: transform 0.35s cubic-bezier(.25,.8,.25,1);
}

.landing-destination-card:hover .landing-country-flag { transform: rotate(-9deg) scale(1.12); }

.landing-country-info { flex: 1; }
.landing-country-info strong,
.landing-country-info small { display: block; }
.landing-country-info strong { font-size: 0.94rem; }
.landing-country-info small { margin-top: 4px; color: #788881; font-size: 0.73rem; }
.landing-country-arrow { font-size: 1.2rem; color: var(--lp-green); }
.landing-destination-note { margin: 18px 0 0; text-align: center; color: #8a978f; font-size: 0.76rem; }

.landing-trust-section {
  position: relative;
  overflow: hidden;
  display: grid;
  grid-template-columns: 1fr 1.12fr;
  gap: 64px;
  align-items: center;
  padding: 62px 70px;
  margin-bottom: 104px;
  border: 1px solid #d1e9db;
  border-radius: 24px;
  background: linear-gradient(128deg, #e3f7eb 0%, #f6fcf8 55%, #eaf9ef 100%);
  box-shadow: 0 22px 60px rgba(11, 82, 57, 0.1);
}

.landing-trust-art {
  position: relative;
  min-height: 305px;
  display: grid;
  place-items: center;
}

.landing-trust-symbol {
  position: absolute;
  top: 6px;
  left: 18px;
  font-size: 14rem;
  line-height: 1;
  color: #c8e9d5;
  animation: spinSlow 26s linear infinite;
}

.landing-trust-document {
  position: relative;
  width: 248px;
  min-height: 230px;
  padding: 36px 24px;
  border-radius: 16px;
  transform: rotate(-7deg);
  background: #fff;
  box-shadow: 0 18px 40px rgba(56, 99, 66, 0.13);
  animation: floatDocument 7s ease-in-out infinite;
}

.landing-trust-document > span {
  display: block;
  height: 10px;
  width: 80%;
  margin-bottom: 15px;
  border-radius: 4px;
  background: #e5eee7;
}

.landing-trust-document > span:nth-child(2) { width: 65%; }
.landing-trust-document > span:nth-child(3) { width: 90%; }

.landing-trust-document div {
  margin-top: 23px;
  padding: 13px;
  border-radius: 10px;
  font-size: 1.08rem;
  font-weight: 900;
  color: #087855;
  background: #dcf5e6;
}

.landing-trust-document small { font-size: 0.77rem; }
.landing-trust-copy > p:not(.landing-kicker) {
  margin-top: 20px;
  max-width: 440px;
  color: #687971;
  line-height: 1.8;
  font-size: 0.93rem;
}

.landing-trust-copy ul {
  list-style: none;
  padding: 0;
  margin: 22px 0 25px;
  display: grid;
  gap: 12px;
}

.landing-trust-copy li {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-size: 0.85rem;
  color: #375547;
}

.landing-trust-copy li span { color: var(--lp-green); font-weight: 900; }

.landing-final-wrap { margin-bottom: 35px; }

.landing-final-cta {
  position: relative;
  overflow: hidden;
  padding: 76px 24px 78px;
  border: 1px solid rgba(129, 218, 173, 0.18);
  border-radius: 24px;
  color: white;
  text-align: center;
  box-shadow: 0 24px 60px rgba(8, 78, 57, 0.18);
  background: radial-gradient(circle at 78% 18%, rgba(56, 159, 113, 0.32), transparent 40%), linear-gradient(125deg, #13634f, #064636 72%, #04392e);
}

.landing-final-cta > *:not(.landing-final-glow) { position: relative; z-index: 1; }
.landing-final-glow {
  position: absolute;
  width: 580px;
  height: 580px;
  right: -160px;
  top: -250px;
  border-radius: 50%;
  border: 1px solid rgba(108, 188, 164, 0.3);
  box-shadow: 0 0 0 80px rgba(255, 255, 255, 0.04), 0 0 0 160px rgba(255, 255, 255, 0.03);
  animation: orbitHalo 19s ease-in-out infinite alternate;
}

.landing-final-cta .landing-kicker { color: #97dfbb; margin-bottom: 16px; }
.landing-final-cta > p:not(.landing-kicker) {
  margin: 0 auto 26px;
  max-width: 470px;
  color: #d0e4d9;
  font-size: 0.93rem;
}

.landing-button-light {
  background: white;
  color: #125c47;
  min-height: 50px;
}

.landing-button-light:hover,
.landing-button-light:focus-visible {
  color: #125c47;
  background: #eaf8ef;
  box-shadow: 0 16px 30px rgba(0, 0, 0, 0.15);
}

.landing-disclaimer {
  max-width: 870px;
  margin: 22px auto 0;
  text-align: center;
  color: #7c8982;
  font-size: 0.73rem;
  line-height: 1.68;
}

.landing-disclaimer a { color: #1b7055; text-decoration: underline; }

.landing-reveal {
  opacity: 0;
  transform: translateY(26px) scale(0.988);
  transition: opacity 0.72s ease, transform 0.72s cubic-bezier(.19,1,.22,1);
}

.landing-visible {
  opacity: 1;
  transform: none;
}

.landing-step-card:nth-child(2),
.landing-feature-card:nth-child(2),
.landing-destination-card:nth-child(2) { transition-delay: 60ms; }
.landing-step-card:nth-child(3),
.landing-feature-card:nth-child(3),
.landing-destination-card:nth-child(3) { transition-delay: 120ms; }
.landing-proof-card:nth-child(2),
.landing-stat-card:nth-child(2) { transition-delay: 85ms; }
.landing-proof-card:nth-child(3) { transition-delay: 150ms; }

@keyframes pulseDot {
  0%, 100% { box-shadow: 0 0 0 5px rgba(17, 172, 121, 0.13); }
  55% { box-shadow: 0 0 0 12px rgba(17, 172, 121, 0.05); }
}

@keyframes orbitHalo {
  from { transform: translate(0, 0) scale(1); }
  to { transform: translate(-20px, 24px) scale(1.08); }
}

@keyframes spinSlow { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
@keyframes spinReverse { from { transform: translate(-50%, -50%) rotate(360deg); } to { transform: translate(-50%, -50%) rotate(0deg); } }
@keyframes campusOrbit {
  from { transform: translate(-50%, -50%) rotate(-50deg); }
  to { transform: translate(-50%, -50%) rotate(310deg); }
}

@keyframes wobbleOrbit {
  from { transform: translate(-50%, -50%) rotate(22deg) scale(0.96); }
  to { transform: translate(-50%, -50%) rotate(37deg) scale(1.05); }
}

@keyframes burstRay {
  0%, 100% { opacity: 0.2; transform: rotate(calc(var(--ray-index) * 20deg)) translateX(42px) scaleX(0.58); }
  45% { opacity: 0.72; }
  60% { opacity: 0.95; transform: rotate(calc(var(--ray-index) * 20deg)) translateX(54px) scaleX(1); }
}

@keyframes floatCampus {
  0%, 100% { transform: translate(0, 4px); }
  50% { transform: translate(0, -23px); }
}

@keyframes campusShadow {
  0%, 100% { opacity: 0.23; transform: scale(1); }
  50% { opacity: 0.11; transform: scale(0.78, 0.69); }
}

@keyframes campusAura {
  0%, 100% { opacity: 0.62; transform: scale(0.96); }
  50% { opacity: 1; transform: scale(1.08); }
}

@keyframes campusGlint {
  0%, 32%, 72%, 100% { opacity: 0.24; }
  50% { opacity: 0.86; }
}

@keyframes floatCap {
  0%, 100% { transform: translateY(0) rotate(-0.5deg); }
  50% { transform: translateY(-10px) rotate(2deg); }
}

@keyframes floatCard {
  0%, 100% { translate: 0 0; }
  50% { translate: var(--card-drift) var(--card-rise); }
}

@keyframes blinkSpark {
  0%, 100% { opacity: 0.4; transform: scale(0.9); }
  50% { opacity: 1; transform: scale(1.15); }
}

@keyframes floatDocument {
  0%, 100% { translate: 0 0; }
  50% { translate: 0 -10px; }
}

@media (max-width: 1180px) {
  .landing-proof-grid { grid-template-columns: 1fr; max-width: 470px; }
}

@media (max-width: 1050px) {
  .landing-hero-layout { gap: 18px; }
  .landing-destinations-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 900px) {
  .landing-hero-layout {
    grid-template-columns: 1fr;
    min-height: 0;
    padding-block: 52px 80px;
  }
  .landing-model-shell { height: 560px; }
  .landing-float-card-top { top: 70px; left: 6px; }
  .landing-float-card-right { top: 145px; }
  .landing-float-card-bottom { right: 14px; bottom: 72px; }
  .landing-step-grid,
  .landing-feature-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .landing-trust-section {
    grid-template-columns: 1fr;
    gap: 12px;
    padding: 48px 34px;
    margin-bottom: 78px;
  }
  .landing-trust-art { min-height: 215px; }
  .landing-trust-symbol { font-size: 11rem; left: 20%; top: -20px; }
  .landing-trust-document { transform: rotate(-5deg) scale(0.8); }
}

@media (max-width: 780px) {
  .landing-container { padding-inline: 20px; }
  .landing-hero h1 { font-size: clamp(2.65rem, 9vw, 4.2rem); }
  .landing-model-shell { height: 500px; }
  .landing-model-stage { width: min(100%, 540px); }
  .landing-float-card { min-width: 0; padding: 11px 12px; gap: 10px; }
  .landing-float-card strong { font-size: 0.75rem; }
  .landing-float-card small { font-size: 0.64rem; }
  .landing-float-icon { width: 34px; height: 34px; border-radius: 10px; font-size: 0.95rem; }
  .landing-benefits { grid-template-columns: 1fr; }
  .landing-benefits p + p { border-left: 0; border-top: 1px solid #e8efea; }
  .landing-feature-heading,
  .landing-destination-heading { display: block; }
  .landing-feature-heading > p { max-width: 520px !important; margin-top: 18px !important; }
  .landing-destination-heading .landing-text-link { margin-top: 20px; }
}

@media (max-width: 640px) {
  .landing-actions { flex-direction: column; align-items: stretch; }
  .landing-button { width: 100%; justify-content: space-between; }
  .landing-proof-grid,
  .landing-step-grid,
  .landing-feature-grid,
  .landing-destinations-grid { grid-template-columns: 1fr; }
  .landing-model-shell { height: 430px; }
  .landing-model-stage { width: min(100%, 470px); }
  .landing-float-card-top { top: 20px; left: 0; }
  .landing-float-card-right { top: 104px; right: 0; }
  .landing-float-card-bottom { bottom: 42px; right: 0; }
  .landing-model-footnote { font-size: 0.62rem; right: 0; bottom: 8px; }
}

@media (max-width: 480px) {
  .landing-container { padding-inline: 16px; }
  .landing-eyebrow { max-width: 100%; font-size: 0.64rem; }
  .landing-hero h1 { font-size: clamp(2.4rem, 11vw, 3.25rem); }
  .landing-lead { font-size: 0.92rem; }
  .landing-model-shell { height: 382px; }
  .landing-model-stage { width: min(100%, 390px); }
  .landing-model-burst { width: 300px; height: 300px; }
  .landing-burst-ray { width: 98px; }
  .landing-float-card { max-width: 200px; border-radius: 14px; }
  .landing-float-card strong { font-size: 0.68rem; }
  .landing-float-card small { font-size: 0.58rem; }
  .landing-float-icon { width: 29px; height: 29px; font-size: 0.8rem; }
  .landing-trust-section { padding: 32px 21px 40px; }
  .landing-final-cta { padding: 56px 22px; }
}

@media (prefers-reduced-motion: reduce) {
  .landing-page *,
  .landing-page *::before,
  .landing-page *::after {
    animation: none !important;
    transition: none !important;
    scroll-behavior: auto !important;
  }
  .landing-reveal,
  .landing-visible {
    opacity: 1 !important;
    transform: none !important;
  }
}
</style>
