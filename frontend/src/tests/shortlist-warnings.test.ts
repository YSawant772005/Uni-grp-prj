import { describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'
import ShortlistDataWarnings from '../components/ShortlistDataWarnings.vue'

describe('shortlist data warnings', () => {
  it('groups exchange-rate warnings and explains demo data without raw codes', async () => {
    const element = document.createElement('div')
    const app = createApp(ShortlistDataWarnings, {
      demo: true,
      warnings: [
        'fictional_demo_preview_only_client_data_pending_not_real_university_offers',
        'living_unknown',
        'no_fx_rate_EUR_to_USD',
        'no_fx_rate_GBP_to_USD',
        'no_fx_rate_EUR_to_USD',
      ],
    })
    app.mount(element)
    await nextTick()
    const text = element.textContent ?? ''
    expect(text).toContain('Fictional university data')
    expect(text).toContain('Budget comparison is incomplete')
    expect(text).toContain('living costs, exchange rates')
    expect(element.querySelectorAll('.quality-row')).toHaveLength(1)
    expect(text).not.toContain('Fictional Demo Preview Only')
    expect(text).not.toContain('no_fx_rate_')
    app.unmount()
  })
})
