import { createApp } from 'vue'
import { expect, it } from 'vitest'
import FitBreakdown from '../features/shortlist/FitBreakdown.vue'

it('explains preferences without exposing scores or implying verified eligibility', () => {
  const el = document.createElement('div')
  const app = createApp(FitBreakdown, {
    subject: 'Mathematics',
    country: 'Germany',
    demo: true,
    factors: [
      { dimension: 'career_fit', score: 1, weight: 0.2, note: 'Program field matches your chosen field exactly.' },
      { dimension: 'destination', score: 1, weight: 0.1, note: 'Country is preference #1 in your profile.' },
      { dimension: 'affordability', score: null, weight: 0.2, note: null },
      { dimension: 'academic_fit', score: 0.9, weight: 0.2, note: 'Grade ratio 0.90' },
    ],
  })
  app.mount(el)
  expect(el.textContent).toContain('You chose Mathematics.')
  expect(el.textContent).toContain('Germany is on your list of preferred countries.')
  expect(el.textContent).toContain('We couldn’t compare the total cost')
  expect(el.textContent).toContain('no verified entry requirements')
  expect(el.textContent).not.toMatch(/weight|0\.90|90%/)
  app.unmount()
})
