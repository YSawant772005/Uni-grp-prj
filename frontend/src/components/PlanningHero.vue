<script setup lang="ts">
defineProps<{
  variant: 'cost' | 'loan' | 'funding' | 'career'
  title: string
  description: string
  tags: string[]
}>()
</script>

<template>
  <header class="planning-hero" :class="`planning-hero--${variant}`">
    <div class="planning-hero-copy">
      <p class="planning-eyebrow"><span aria-hidden="true">✦</span> GradOrbit planning studio</p>
      <h1>{{ title }}</h1>
      <p class="planning-hero-lead">{{ description }}</p>
      <ul class="planning-tags" aria-label="Page features">
        <li v-for="tag in tags" :key="tag">{{ tag }}</li>
      </ul>
    </div>
    <div class="planning-art" aria-hidden="true">
      <div class="planning-orbit planning-orbit-outer"></div>
      <div class="planning-orbit planning-orbit-inner"></div>
      <div class="planning-art-shadow"></div>
      <span class="planning-spark planning-spark-one">✦</span>
      <span class="planning-spark planning-spark-two">✧</span>
      <div class="planning-emblem">
        <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <template v-if="variant === 'cost'">
            <path d="M10 15 26 9a4 4 0 0 1 5 3l1 4"/><rect x="9" y="16" width="30" height="23" rx="5"/>
            <path d="M39 23h-9a5 5 0 0 0 0 10h9m-9-5h.1"/>
          </template>
          <template v-else-if="variant === 'loan'">
            <rect x="12" y="7" width="24" height="34" rx="5"/><path d="M17 18h14m-13 8h2m8 0h2m-12 7h2m8 0h2"/>
          </template>
          <template v-else-if="variant === 'funding'">
            <path d="m6 18 18-9 18 9-18 9-18-9Zm8 4v9c5 6 15 6 20 0v-9m7-3v13"/><path d="M41 36h.1"/>
          </template>
          <template v-else>
            <path d="M9 10v28h30M15 30l8-9 6 3 10-12m-7 0h7v7"/>
            <path d="M21 38v-4m8 4v-7"/>
          </template>
        </svg>
      </div>
      <span class="planning-art-dot"></span>
    </div>
  </header>
</template>

<style src="../styles/planning-workspace.css"></style>
