<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 20 })

// Lightweight inline icons: no extra dependency or external font download.
const icons: Record<string, string[]> = {
  grid: ['M3 3h7v7H3z', 'M14 3h7v7h-7z', 'M3 14h7v7H3z', 'M14 14h7v7h-7z'],
  overview: ['M3 11.5 12 4l9 7.5', 'M5.5 10v10h13V10', 'M9.5 20v-6h5v6'],
  identity: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z', 'm9 12 2 2 4-4'],
  university: ['m3 10 9-7 9 7', 'M5 10v10', 'M9.5 10v10', 'M14.5 10v10', 'M19 10v10', 'M3 21h18', 'M3 10h18'],
  programs: ['M4 4.5h12a3 3 0 0 1 3 3V20H7a3 3 0 0 0-3 0z', 'M4 4.5V20', 'M8 9h7', 'M8 13h7'],
  review: ['M4 4h16v16H4z', 'm8 12 2.5 2.5L16 9'],
  sources: ['M4 7h16', 'M4 12h16', 'M4 17h16', 'M7 4v16'],
  jobs: ['M12 3v3', 'M12 18v3', 'M3 12h3', 'M18 12h3', 'm5.7 5.7 2.1 2.1', 'm16.2 16.2 2.1 2.1', 'm18.3 5.7-2.1 2.1', 'm7.8 16.2-2.1 2.1', 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z'],
  audit: ['M7 3h10l4 4v14H7z', 'M17 3v5h4', 'M10 12h8', 'M10 16h8', 'M10 8h3'],
  arrow: ['M5 12h14', 'm13 6 6 6-6 6'],
  chevron: ['m9 18 6-6-6-6'],
  down: ['m6 9 6 6 6-6'],
  menu: ['M4 7h16', 'M4 12h16', 'M4 17h16'],
  close: ['M5 5l14 14', 'M19 5 5 19'],
  logout: ['M9 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4', 'M15 8l4 4-4 4', 'M9 12h10'],
  external: ['M14 4h6v6', 'M10 14 20 4', 'M20 14v6H4V4h6'],
  refresh: ['M20 7v5h-5', 'M4 17v-5h5', 'M5.8 9a7 7 0 0 1 12-2L20 12', 'M4 12l2.2 3.9A7 7 0 0 0 18.2 15'],
  clock: ['M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z', 'M12 7v5l3 2'],
  layers: ['m12 3 9 5-9 5-9-5 9-5z', 'm3 12 9 5 9-5', 'm3 16 9 5 9-5'],
  spark: ['m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z'],
  shield: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'],
  circle: ['M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z', 'm8 12 3 3 5-6'],
  info: ['M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z', 'M12 11v5', 'M12 8h.01'],
}
const paths = computed(() => icons[props.name] ?? icons.grid)
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
    <path v-for="(path, index) in paths" :key="index" :d="path" />
  </svg>
</template>
