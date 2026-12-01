import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../stores/auth'
import { useSavedStore } from '../stores/saved'

const logoutRequest = vi.fn()
vi.mock('../services/api/account', () => ({
  auth: { logout: () => logoutRequest() },
}))

describe('logout', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    logoutRequest.mockReset()
  })

  it('clears the user and saved cache before the server responds', async () => {
    let finish!: (value: null) => void
    logoutRequest.mockReturnValue(new Promise<null>((resolve) => { finish = resolve }))
    const auth = useAuthStore()
    const saved = useSavedStore()
    auth.user = { id: '1', email: 'student@example.com', display_name: 'Student', roles: ['student'] }
    auth.markSession()
    saved.ids = ['program-1']
    saved.loaded = true

    const pending = auth.logout()
    expect(logoutRequest).toHaveBeenCalledOnce()
    expect(auth.isAuthenticated).toBe(false)
    expect(localStorage.getItem('uni.session')).toBeNull()
    expect(saved.ids).toEqual([])
    expect(saved.loaded).toBe(false)

    finish(null)
    await expect(pending).resolves.toBe(true)
  })

  it('keeps the local session cleared when the logout request fails', async () => {
    logoutRequest.mockRejectedValue(new Error('network unavailable'))
    const auth = useAuthStore()
    auth.user = { id: '1', email: 'student@example.com', display_name: 'Student', roles: ['student'] }
    auth.markSession()

    await expect(auth.logout()).resolves.toBe(false)
    expect(auth.isAuthenticated).toBe(false)
    expect(localStorage.getItem('uni.session')).toBeNull()
  })
})
