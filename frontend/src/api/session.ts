import type { ApiResponse, LoginResult } from '../types'

const API_PREFIX = import.meta.env.VITE_API_PREFIX || '/api/news'
let accessToken: string | null = null
let restorePromise: Promise<boolean> | null = null
let restoreGeneration = 0

export function getAccessToken() { return accessToken }
export function setAccessToken(token: string) {
  restoreGeneration += 1
  restorePromise = null
  accessToken = token
}
export function clearAccessToken() {
  restoreGeneration += 1
  restorePromise = null
  accessToken = null
}

export async function restoreSession(): Promise<boolean> {
  if (accessToken) return true
  if (!restorePromise) {
    const generation = restoreGeneration
    restorePromise = fetch(`${API_PREFIX}/auth/restore`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-Newsroom-Request': 'restore' },
    }).then(async response => {
      if (!response.ok) return false
      const body = await response.json() as ApiResponse<LoginResult>
      if (generation !== restoreGeneration || body.code !== 0 || !body.data?.access_token) return false
      accessToken = body.data.access_token
      return true
    }).catch(() => false)
      .finally(() => {
        if (generation === restoreGeneration) restorePromise = null
      })
  }
  return restorePromise
}
