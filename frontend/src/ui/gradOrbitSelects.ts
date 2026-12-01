/**
 * GradOrbit native-select visual adapter.
 *
 * Vue continues to own every real <select> and its option values, v-model,
 * @change events, validation and form submission. This module adds a styled,
 * keyboard-operable companion rather than rewriting existing page logic.
 *
 * Installs once, including select elements added by Vue router navigation.
 */
import '../styles/gradorbit-selects.css'

type Choice = { index: number; text: string; disabled: boolean }

type Control = {
  select: HTMLSelectElement
  trigger: HTMLButtonElement
  label: HTMLSpanElement
  panel: HTMLDivElement | null
  choices: Choice[]
  activeIndex: number
  cleanup: () => void
  sync: () => void
  close: () => void
  position: () => void
}

let nextId = 0
let installed = false
const controls = new Map<HTMLSelectElement, Control>()
let openControl: Control | null = null

const optionText = (option: HTMLOptionElement) =>
  option.label || option.textContent?.trim() || 'Unnamed option'

function readChoices(select: HTMLSelectElement): Choice[] {
  return Array.from(select.options).map((option, index) => ({
    index,
    text: optionText(option),
    disabled: option.disabled || Boolean(option.parentElement?.closest('optgroup[disabled]')),
  }))
}

function displayText(select: HTMLSelectElement): string {
  const selected = select.options.item(select.selectedIndex)
  return selected ? optionText(selected) : 'Select an option'
}

function getAccessibleLabel(select: HTMLSelectElement): string {
  const explicit = select.getAttribute('aria-label')
  if (explicit?.trim()) return explicit
  if (select.id) {
    const label = Array.from(document.querySelectorAll<HTMLLabelElement>('label[for]'))
      .find((candidate) => candidate.htmlFor === select.id)
    if (label?.textContent?.trim()) return label.textContent.trim()
  }
  const enclosing = select.closest('label')
  return enclosing?.textContent?.trim() || 'Select an option'
}

function ensureInViewport(control: Control): void {
  if (!control.panel) return
  const rect = control.trigger.getBoundingClientRect()
  const panel = control.panel
  if (rect.width < 1 || rect.height < 1) {
    control.close()
    return
  }

  const horizontalMargin = 10
  const width = Math.min(
    Math.max(rect.width, Math.min(235, window.innerWidth - horizontalMargin * 2)),
    window.innerWidth - horizontalMargin * 2,
  )
  const left = Math.max(horizontalMargin, Math.min(rect.left, window.innerWidth - width - horizontalMargin))
  const below = window.innerHeight - rect.bottom - 9
  const above = rect.top - 9
  const useAbove = below < 220 && above > below
  const available = Math.max(105, Math.min(useAbove ? above : below, 360))

  panel.style.width = `${width}px`
  panel.style.left = `${left}px`
  panel.style.maxHeight = `${available}px`
  panel.style.top = useAbove
    ? `${Math.max(8, rect.top - Math.min(panel.scrollHeight, available) - 8)}px`
    : `${Math.min(window.innerHeight - 8, rect.bottom + 8)}px`
  panel.dataset.position = useAbove ? 'above' : 'below'
}

function closeAllExcept(control?: Control): void {
  if (openControl && openControl !== control) openControl.close()
}

function buildControl(select: HTMLSelectElement): void {
  if (controls.has(select) || !select.isConnected || select.multiple || select.size > 1) return
  if (select.dataset.goSelectNative === 'off') return

  const existingTabindex = select.getAttribute('tabindex')
  const existingAriaHidden = select.getAttribute('aria-hidden')
  const trigger = document.createElement('button')
  trigger.type = 'button'
  trigger.className = 'go-select-trigger'
  trigger.id = `go-select-control-${++nextId}`
  trigger.setAttribute('aria-label', getAccessibleLabel(select))
  trigger.setAttribute('aria-haspopup', 'listbox')
  trigger.setAttribute('aria-expanded', 'false')

  const label = document.createElement('span')
  label.className = 'go-select-current'
  trigger.append(label)

  const caret = document.createElement('span')
  caret.className = 'go-select-chevron'
  caret.setAttribute('aria-hidden', 'true')
  caret.innerHTML = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m5 7.5 5 5 5-5"/></svg>'
  trigger.append(caret)

  const compact = select.style.width === 'auto' || select.closest('.row') !== null
  if (compact) trigger.classList.add('go-select-trigger--compact')
  if (select.classList.contains('filter-select')) trigger.classList.add('filter-select')

  const control: Control = {
    select,
    trigger,
    label,
    panel: null,
    choices: [],
    activeIndex: -1,
    cleanup: () => {},
    sync: () => {},
    close: () => {},
    position: () => ensureInViewport(control),
  }

  const close = () => {
    if (control.panel) control.panel.remove()
    control.panel = null
    trigger.setAttribute('aria-expanded', 'false')
    trigger.removeAttribute('aria-controls')
    trigger.removeAttribute('aria-activedescendant')
    trigger.classList.remove('go-select-trigger--open')
    if (openControl === control) openControl = null
  }
  control.close = close

  const sync = () => {
    if (!select.isConnected) return
    const text = displayText(select)
    if (label.textContent !== text) label.textContent = text
    const disabled = select.matches(':disabled')
    if (trigger.disabled !== disabled) trigger.disabled = disabled
    if (disabled && control.panel) close()
    if (select.getAttribute('aria-label') && select.getAttribute('aria-label') !== trigger.getAttribute('aria-label')) {
      trigger.setAttribute('aria-label', select.getAttribute('aria-label') || 'Select an option')
    }
    if (control.panel) {
      const current = readChoices(select)
      if (current.length !== control.choices.length || current.some((choice, index) =>
        choice.text !== control.choices[index]?.text || choice.disabled !== control.choices[index]?.disabled)) {
        close() // Avoid stale option menus after Vue updates their contents.
      }
    }
  }
  control.sync = sync

  const commit = (index: number) => {
    const option = select.options.item(index)
    if (!option || option.disabled || option.closest('optgroup[disabled]')) return
    const wasSelected = select.selectedIndex === index
    select.selectedIndex = index
    close()
    if (!wasSelected) {
      select.dispatchEvent(new Event('input', { bubbles: true }))
      select.dispatchEvent(new Event('change', { bubbles: true }))
    }
    sync()
    if (trigger.isConnected) trigger.focus({ preventScroll: true })
  }

  function open(initialSearch = '') {
    if (trigger.disabled || !trigger.isConnected) return
    closeAllExcept(control)
    if (control.panel) return
    control.choices = readChoices(select)
    control.activeIndex = select.selectedIndex

    const panel = document.createElement('div')
    panel.className = 'go-select-menu'
    panel.id = `${trigger.id}-listbox`
    panel.setAttribute('role', 'listbox')
    panel.setAttribute('aria-label', getAccessibleLabel(select))

    const showSearch = control.choices.length > 9
    let search: HTMLInputElement | null = null
    let searchText = initialSearch.toLocaleLowerCase()
    if (showSearch) {
      const searchWrapper = document.createElement('div')
      searchWrapper.className = 'go-select-search-wrap'
      const icon = document.createElement('span')
      icon.className = 'go-select-search-icon'
      icon.setAttribute('aria-hidden', 'true')
      icon.textContent = '⌕'
      search = document.createElement('input')
      search.type = 'search'
      search.className = 'go-select-search'
      search.placeholder = 'Search options…'
      search.setAttribute('aria-label', `Search ${getAccessibleLabel(select)}`)
      search.autocomplete = 'off'
      search.value = initialSearch
      searchWrapper.append(icon, search)
      panel.append(searchWrapper)
    }

    const list = document.createElement('div')
    list.className = 'go-select-options'
    panel.append(list)

    const eligible = () => control.choices.filter((choice) => choice.text.toLocaleLowerCase().includes(searchText))

    const setActive = (newIndex: number) => {
      const rows = Array.from(list.querySelectorAll<HTMLElement>('[role="option"]'))
      if (!rows.length) return
      const pos = rows.findIndex((node) => Number(node.dataset.index) === newIndex)
      const current = pos >= 0 ? pos : 0
      control.activeIndex = Number(rows[current].dataset.index)
      for (let i = 0; i < rows.length; i += 1) {
        rows[i].classList.toggle('go-select-option--active', i === current)
      }
      const active = rows[current]
      trigger.setAttribute('aria-activedescendant', active.id)
      active.scrollIntoView({ block: 'nearest' })
    }

    const render = () => {
      list.replaceChildren()
      const shown = eligible()
      if (!shown.length) {
        const empty = document.createElement('p')
        empty.className = 'go-select-empty'
        empty.textContent = 'No matching options'
        list.append(empty)
        trigger.removeAttribute('aria-activedescendant')
        return
      }
      for (const choice of shown) {
        const row = document.createElement('div')
        row.className = 'go-select-option'
        row.id = `${panel.id}-opt-${choice.index}`
        row.dataset.index = String(choice.index)
        row.setAttribute('role', 'option')
        row.setAttribute('aria-selected', String(select.selectedIndex === choice.index))
        row.textContent = choice.text
        if (select.selectedIndex === choice.index) row.classList.add('go-select-option--selected')
        if (choice.disabled) {
          row.classList.add('go-select-option--disabled')
          row.setAttribute('aria-disabled', 'true')
        } else {
          row.addEventListener('mouseenter', () => setActive(choice.index))
          row.addEventListener('click', () => commit(choice.index))
        }
        list.append(row)
      }
      const candidate = shown.find((c) => c.index === control.activeIndex && !c.disabled)
      const selected = shown.find((c) => c.index === select.selectedIndex && !c.disabled)
      const first = shown.find((c) => !c.disabled)
      const next = candidate ?? selected ?? first
      if (next) {
        control.activeIndex = next.index
        const node = list.querySelector<HTMLElement>(`[data-index="${next.index}"]`)
        node?.classList.add('go-select-option--active')
        if (node) trigger.setAttribute('aria-activedescendant', node.id)
      }
    }

    const move = (step: number) => {
      const options = eligible().filter((choice) => !choice.disabled)
      if (!options.length) return
      const current = options.findIndex((choice) => choice.index === control.activeIndex)
      const next = options[(current + step + options.length) % options.length]
      setActive(next.index)
    }

    const keyboard = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        close()
        trigger.focus({ preventScroll: true })
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault()
        move(event.key === 'ArrowDown' ? 1 : -1)
      } else if (event.key === 'Home' && event.target !== search) {
        event.preventDefault()
        const first = eligible().find((choice) => !choice.disabled)
        if (first) setActive(first.index)
      } else if (event.key === 'End' && event.target !== search) {
        event.preventDefault()
        const last = eligible().filter((choice) => !choice.disabled).at(-1)
        if (last) setActive(last.index)
      } else if (event.key === 'Enter' && control.activeIndex >= 0) {
        event.preventDefault()
        commit(control.activeIndex)
      } else if (event.key === 'Tab') {
        close()
      }
    }

    search?.addEventListener('input', () => {
      searchText = search?.value.toLocaleLowerCase() ?? ''
      control.activeIndex = -1
      render()
      control.position()
    })
    panel.addEventListener('keydown', keyboard)
    document.body.append(panel)
    control.panel = panel
    trigger.setAttribute('aria-expanded', 'true')
    trigger.setAttribute('aria-controls', panel.id)
    trigger.classList.add('go-select-trigger--open')
    openControl = control
    render()
    control.position()
    if (showSearch) search?.focus({ preventScroll: true })
  }

  const click = () => {
    if (control.panel) close()
    else open()
  }
  const keydown = (event: KeyboardEvent) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (!control.panel) open()
      else {
        const enabled = control.choices.filter((choice) => !choice.disabled)
        const idx = enabled.findIndex((choice) => choice.index === control.activeIndex)
        const next = enabled[(idx + (event.key === 'ArrowDown' ? 1 : -1) + enabled.length) % enabled.length]
        if (next) {
          control.activeIndex = next.index
          control.panel?.querySelector<HTMLElement>(`[data-index="${next.index}"]`)?.scrollIntoView({ block: 'nearest' })
          control.panel?.querySelectorAll<HTMLElement>('[role="option"]').forEach((row) => {
            row.classList.toggle('go-select-option--active', Number(row.dataset.index) === next.index)
          })
        }
      }
    } else if (event.key === 'Escape' && control.panel) {
      event.preventDefault()
      close()
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      if (control.panel && control.activeIndex >= 0) commit(control.activeIndex)
      else open()
    } else if (event.key.length === 1 && !event.altKey && !event.metaKey && !event.ctrlKey) {
      open(event.key)
    }
  }

  // The original control stays connected to Vue v-model and HTML forms.
  select.classList.add('go-native-select')
  select.setAttribute('tabindex', '-1')
  select.setAttribute('aria-hidden', 'true')
  select.insertAdjacentElement('afterend', trigger)
  trigger.addEventListener('click', click)
  trigger.addEventListener('keydown', keydown)
  select.addEventListener('change', sync)

  const associatedLabel = select.id
    ? Array.from(document.querySelectorAll<HTMLLabelElement>('label[for]')).find((item) => item.htmlFor === select.id)
    : undefined
  const onLabelClick = (event: MouseEvent) => {
    event.preventDefault()
    trigger.focus()
  }
  associatedLabel?.addEventListener('click', onLabelClick)

  control.cleanup = () => {
    close()
    trigger.removeEventListener('click', click)
    trigger.removeEventListener('keydown', keydown)
    select.removeEventListener('change', sync)
    associatedLabel?.removeEventListener('click', onLabelClick)
    trigger.remove()
    select.classList.remove('go-native-select')
    if (existingTabindex == null) select.removeAttribute('tabindex')
    else select.setAttribute('tabindex', existingTabindex)
    if (existingAriaHidden == null) select.removeAttribute('aria-hidden')
    else select.setAttribute('aria-hidden', existingAriaHidden)
  }

  controls.set(select, control)
  sync()
}

function syncControls(root: Element): void {
  for (const [select, control] of controls) {
    if (!select.isConnected || !root.contains(select)) {
      control.cleanup()
      controls.delete(select)
    } else {
      control.sync()
    }
  }
  root.querySelectorAll<HTMLSelectElement>('select:not(.go-native-select)').forEach(buildControl)
}

/** Called once after Vue mounts; no per-page code or database changes required. */
export function initGradOrbitSelects(): void {
  if (installed) return
  const root = document.querySelector('#app')
  if (!root) return
  installed = true
  syncControls(root)
  let queued = false
  const schedule = () => {
    if (queued) return
    queued = true
    window.requestAnimationFrame(() => {
      queued = false
      syncControls(root)
    })
  }
  const observer = new MutationObserver(schedule)
  observer.observe(root, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['disabled', 'value', 'label', 'selected', 'aria-label'],
  })
  const closeIfOutside = (event: PointerEvent) => {
    if (!openControl) return
    const target = event.target
    if (!(target instanceof Node)) return
    if (!openControl.trigger.contains(target) && !openControl.panel?.contains(target)) {
      openControl.close()
    }
  }
  document.addEventListener('pointerdown', closeIfOutside)
  document.addEventListener('scroll', () => openControl?.position(), true)
  window.addEventListener('resize', () => openControl?.position())
  window.addEventListener('blur', () => openControl?.close())
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) openControl?.close()
  })
  // Vue updates native selectedIndex as a property, not as a DOM attribute.
  // Keep the companion label synchronized without intercepting Vue internals.
  window.setInterval(() => {
    if (document.hidden) return
    for (const control of controls.values()) control.sync()
  }, 550)
}
