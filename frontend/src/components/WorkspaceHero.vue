<script setup lang="ts">
defineProps<{ eyebrow: string; title: string; description: string; compact?: boolean }>()
</script>

<template>
  <header class="workspace-hero" :class="{ 'workspace-hero-compact': compact }">
    <div class="hero-copy">
      <span class="hero-eyebrow"><span aria-hidden="true">✦</span> {{ eyebrow }}</span>
      <h1>{{ title }}</h1>
      <p>{{ description }}</p>
      <div v-if="$slots.meta" class="hero-meta"><slot name="meta" /></div>
    </div>
    <div v-if="$slots.actions" class="hero-actions"><slot name="actions" /></div>
  </header>
</template>

<style scoped>
.workspace-hero { position: relative; isolation: isolate; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 18px 26px; padding: clamp(19px, 3vw, 38px); border: 1px solid #205d4e; border-radius: 20px; overflow: hidden; color: #f7fffb; background: linear-gradient(115deg, #113d33, #145a48 72%, #18755b); box-shadow: 0 12px 28px #173f3018; }
.workspace-hero::before { content: ''; position: absolute; z-index: -1; inset: 0; pointer-events: none; background: repeating-radial-gradient(circle at 94% -30%, transparent 0 37px, #d2f8e516 38px 39px, transparent 40px 68px); }
.workspace-hero-compact { padding: clamp(18px, 2vw, 27px) clamp(19px, 2.8vw, 35px); }
.workspace-hero-compact::before { background: radial-gradient(circle at 90% -50%, #dbfff023, transparent 60%); }
.workspace-hero-compact .hero-copy h1 { font-size: clamp(1.8rem, 2.8vw, 2.45rem); }
.workspace-hero-compact .hero-copy p { max-width: 72ch; }
.hero-copy { flex: 1 1 340px; min-width: 0; }
.hero-eyebrow { display: inline-flex; align-items: center; gap: 8px; color: #b8ebd3; font-size: .72rem; font-weight: 800; letter-spacing: .13em; text-transform: uppercase; }
.hero-copy h1 { margin: 7px 0; color: #fff; font-size: clamp(1.8rem, 3.2vw, 2.8rem); font-weight: 820; letter-spacing: -.04em; line-height: 1.1; }
.hero-copy p { max-width: 60ch; margin: 0; color: #dcefe7; font-size: .9rem; line-height: 1.55; }
.hero-meta, .hero-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.hero-meta { margin-top: 12px; }
.hero-meta :slotted(span) { padding: 4px 9px; border: 1px solid #c4ecd653; border-radius: 7px; background: #f0fff414; color: #f1fcf6; font-size: .74rem; font-weight: 660; }
.hero-actions :slotted(.btn) { background: #ddf7e9; border-color: #ddf7e9; color: #124d3a; box-shadow: none; }
.hero-actions :slotted(.btn:focus-visible) { outline: 2px solid #fff; outline-offset: 3px; }
</style>
