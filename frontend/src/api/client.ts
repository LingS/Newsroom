import type { ApiResponse } from '../types'
import { clearAccessToken, getAccessToken } from './session'

const API_PREFIX = import.meta.env.VITE_API_PREFIX || '/api/news'

export class ApiError extends Error {
  constructor(public status: number, public code: number | string, message: string, public data?: unknown) {
    super(message)
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getAccessToken()
  const response = await fetch(`${API_PREFIX}${path}`, {
    ...init,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init.headers || {}) },
  })
  const contentType = response.headers.get('content-type') || ''
  if (!response.ok) {
    if (response.status === 401) {
      clearAccessToken()
      window.dispatchEvent(new CustomEvent('newsroom-auth-expired'))
    }
    const body = contentType.includes('json') ? await response.json() : null
    throw new ApiError(response.status, body?.code ?? response.status, body?.message || `请求失败（${response.status}）`, body?.data)
  }
  if (contentType.includes('application/json')) {
    const body = await response.json() as ApiResponse<T>
    if (body.code !== 0) throw new ApiError(response.status, body.code, body.message, body.data)
    return body.data
  }
  return (await response.blob()) as T
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) => request<T>(path, { method: 'PUT', body: JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  download: async (path: string): Promise<{ blob: Blob; filename?: string }> => {
    const token = getAccessToken()
    const response = await fetch(`${API_PREFIX}${path}`, {
      credentials: 'include',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      if (response.status === 401) {
        clearAccessToken()
        window.dispatchEvent(new CustomEvent('newsroom-auth-expired'))
      }
      const contentType = response.headers.get('content-type') || ''
      const body = contentType.includes('json') ? await response.json() : null
      throw new ApiError(response.status, body?.code ?? response.status, body?.message || `下载失败（${response.status}）`, body?.data)
    }
    const disposition = response.headers.get('content-disposition') || ''
    const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1]
    const plain = disposition.match(/filename="?([^";]+)"?/i)?.[1]
    return { blob: await response.blob(), filename: encoded ? decodeURIComponent(encoded) : plain }
  },
  upload: async <T>(path: string, file: File): Promise<T> => {
    const token = getAccessToken()
    const form = new FormData()
    form.append('file', file)
    const response = await fetch(`${API_PREFIX}${path}`, {
      method: 'POST',
      body: form,
      credentials: 'include',
      // 只补鉴权头，Content-Type 必须交给浏览器自动生成（含 multipart boundary）
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    const contentType = response.headers.get('content-type') || ''
    const body = contentType.includes('json') ? await response.json() : null
    if (!response.ok || body?.code !== 0) {
      throw new ApiError(response.status, body?.code ?? response.status, body?.message || `上传失败（${response.status}）`, body?.data)
    }
    return body.data as T
  },
}
