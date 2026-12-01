<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'

interface SearchOption {
  value: string
  label: string
}

const props = withDefaults(defineProps<{
  id: string
  modelValue: string
  options: SearchOption[]
  anyLabel: string
  searchPlaceholder: string
  emptyMessage: string
  loading?: boolean
  hasError?: boolean
}>(), {
  loading: false,
  hasError: false,
})
const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void
  (event: 'retry'): void
}>()

const root = ref<HTMLElement | null>(null)
const input = ref<HTMLInputElement | null>(null)
const open = ref(false)
const searchText = ref('')
const highlighted = ref(-1)
const listId = `discover-options-${useId()}`

const selected = computed(() => props.options.find((option) => option.value === props.modelValue))
const displayLabel = computed(() => selected.value?.label ?? (props.modelValue || ''))
const matches = computed(() => {
  const needle = searchText.value.trim().toLocaleLowerCase()
  return needle
    ? props.options.filter((option) =>
        option.label.toLocaleLowerCase().includes(needle) ||
        option.value.toLocaleLowerCase().includes(needle),
      )
    : props.options
})

watch([displayLabel, open], () => {
  if (!open.value) searchText.value = displayLabel.value
}, { immediate: true })
watch(matches, () => { highlighted.value = -1 })

function showOptions() {
  if (!open.value) {
    open.value = true
    searchText.value = ''
    highlighted.value = -1
  }
}
function hideOptions() {
  open.value = false
  highlighted.value = -1
  searchText.value = displayLabel.value
}
function choose(value: string) {
  emit('update:modelValue', value)
  open.value = false
  highlighted.value = -1
  searchText.value = props.options.find((option) => option.value === value)?.label ?? ''
}
function clearSelection() {
  choose('')
  void nextTick(() => input.value?.focus())
}
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    hideOptions()
    return
  }
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    showOptions()
    if (!matches.value.length) return
    const direction = event.key === 'ArrowDown' ? 1 : -1
    highlighted.value = (highlighted.value + direction + matches.value.length) % matches.value.length
    return
  }
  if (event.key === 'Enter' && open.value) {
    event.preventDefault()
    if (highlighted.value >= 0 && matches.value[highlighted.value]) {
      choose(matches.value[highlighted.value].value)
    } else if (matches.value.length === 1) {
      choose(matches.value[0].value)
    }
  }
}
function onOutsidePointer(event: PointerEvent) {
  if (root.value && !root.value.contains(event.target as Node)) hideOptions()
}
function onFocusOut(event: FocusEvent) {
  const next = event.relatedTarget
  if (!next || !root.value?.contains(next as Node)) hideOptions()
}
onMounted(() => document.addEventListener('pointerdown', onOutsidePointer))
onBeforeUnmount(() => document.removeEventListener('pointerdown', onOutsidePointer))
</script>

<template>
  <div ref="root" class="searchable-filter" @focusout="onFocusOut">
    <div class="searchable-filter-box" :class="{ 'is-open': open }">
      <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4.5 4.5"/></svg>
      <input
        :id="id"
        ref="input"
        v-model="searchText"
        type="search"
        role="combobox"
        aria-autocomplete="list"
        :aria-expanded="open"
        :aria-controls="listId"
        :aria-activedescendant="open && highlighted >= 0 ? `${listId}-${highlighted}` : undefined"
        :aria-label="searchPlaceholder"
        :placeholder="searchPlaceholder"
        autocomplete="off"
        spellcheck="false"
        @focus="showOptions"
        @input="showOptions"
        @keydown="onKeydown"
      />
      <button
        v-if="modelValue"
        type="button"
        class="clear-filter"
        :aria-label="`Clear ${anyLabel.toLowerCase()} filter`"
        title="Clear selection"
        @click="clearSelection"
      >×</button>
      <svg v-else class="down-icon" :class="{ 'is-open': open }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
    </div>
    <div v-if="open" :id="listId" class="searchable-filter-menu" role="listbox">
      <button
        type="button"
        class="searchable-filter-option any-option"
        role="option"
        :aria-selected="!modelValue"
        @pointerdown.prevent
        @click="choose('')"
      >{{ anyLabel }}</button>
      <div class="searchable-filter-results">
        <button
          v-for="(option, index) in matches"
          :id="`${listId}-${index}`"
          :key="option.value"
          type="button"
          role="option"
          :aria-selected="option.value === modelValue"
          class="searchable-filter-option"
          :class="{ 'is-selected': option.value === modelValue, 'is-highlighted': index === highlighted }"
          @pointerdown.prevent
          @mouseenter="highlighted = index"
          @click="choose(option.value)"
        >{{ option.label }}<span class="option-code">{{ option.value.toUpperCase() }}</span></button>
        <p v-if="!matches.length && !loading && !hasError" class="filter-message">{{ emptyMessage }}</p>
      </div>
      <p v-if="loading" class="filter-message">Loading options…</p>
      <p v-else-if="hasError" class="filter-message">
        Could not load options.
        <button type="button" class="retry-button" @click="emit('retry')">Retry</button>
      </p>
      <p v-else class="filter-count">{{ matches.length }} of {{ options.length }} available</p>
    </div>
  </div>
</template>

<style scoped>
.searchable-filter { position:relative; width:100%; min-width:0; }
.searchable-filter-box {
  display:flex; align-items:center; gap:0; width:100%; height:54px; min-width:0;
  border:1px solid #d6e7de; border-radius:13px; background:#fff;
  box-shadow:0 1px 2px rgba(16,61,44,.025);
  transition:border-color .2s ease, box-shadow .2s ease, background .2s ease;
}
.searchable-filter-box:hover { border-color:#a5d4bd; }
.searchable-filter-box:focus-within, .searchable-filter-box.is-open {
  border-color:#18936e; box-shadow:0 0 0 4px rgba(26,157,111,.105); background:#fff;
}
.search-icon { flex:0 0 18px; width:18px; height:18px; margin-left:15px; color:#16936c; }
.searchable-filter-box > input[type='search'] {
  flex:1 1 auto; display:block; width:100%; min-width:0; height:100%; min-height:0!important;
  margin:0!important; padding:0 11px!important; border:0!important; border-radius:0!important;
  outline:0!important; background:transparent!important; box-shadow:none!important;
  font:inherit; font-size:.9rem!important; font-weight:500; color:#183f32; appearance:none;
}
.searchable-filter-box > input[type='search']:focus { outline:0!important; box-shadow:none!important; }
.searchable-filter-box > input[type='search']::placeholder { color:#91a69b; opacity:1; }
.searchable-filter-box > input[type='search']::-webkit-search-cancel-button { display:none; }
.down-icon { flex:0 0 17px; width:17px; height:17px; margin:0 15px 0 4px; color:#6e9985; transition:transform .2s ease; }
.down-icon.is-open { transform:rotate(180deg); }
.clear-filter {
  flex:0 0 28px; width:28px; height:28px; margin-right:11px; border:0; border-radius:8px;
  display:grid; place-items:center; background:#e9f6ee; color:#147454; font-size:20px; line-height:1; cursor:pointer;
}
.clear-filter:hover { background:#d2eee0; }
.searchable-filter-menu {
  position:absolute; z-index:120; top:calc(100% + 9px); left:0; right:0; overflow:hidden;
  background:#fff; border:1px solid #cae5d7; border-radius:15px;
  box-shadow:0 21px 48px rgba(13,72,50,.15),0 4px 15px rgba(13,72,50,.05);
  animation:menu-in .14s ease-out both;
}
.searchable-filter-results { max-height:300px; overflow-y:auto; overscroll-behavior:contain; scrollbar-color:#bedccd transparent; }
.searchable-filter-option {
  display:flex; align-items:center; justify-content:space-between; gap:10px; width:100%;
  padding:11px 15px; border:0; background:#fff; color:#245342; font:inherit; font-size:.87rem;
  text-align:left; cursor:pointer; line-height:1.45; transition:background-color .13s ease;
}
.searchable-filter-option:hover, .searchable-filter-option.is-highlighted { background:#eff9f3; }
.searchable-filter-option.is-selected { background:#ddf5e7; color:#067750; font-weight:750; }
.searchable-filter-option.any-option { border-bottom:1px solid #e4f0e9; color:#158264; font-weight:750; }
.option-code { flex-shrink:0; color:#8aa79a; font-size:.67rem; font-weight:650; letter-spacing:.055em; }
.filter-message,.filter-count { margin:0; padding:11px 15px; color:#708b7f; font-size:.76rem; }
.filter-count { background:#f9fcfa; border-top:1px solid #edf3ef; }
.retry-button { border:0; background:none; color:#00895a; font:inherit; text-decoration:underline; cursor:pointer; }
@keyframes menu-in { from { opacity:0; transform:translateY(-5px); } to { opacity:1; transform:translateY(0); } }
@media(prefers-reduced-motion:reduce){.searchable-filter-box,.down-icon,.searchable-filter-option{transition:none}.searchable-filter-menu{animation:none}}
</style>
