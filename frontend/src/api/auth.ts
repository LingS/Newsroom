import { api } from './client'
import type { LoginResult, UserInfo } from '../types'

export const authApi = {
  login: (username: string, password: string) => api.post<LoginResult>('/auth/login', { username, password }),
  register: (username: string, display_name: string, password: string) => api.post<UserInfo>('/auth/register', { username, display_name, password }),
  me: () => api.get<UserInfo>('/auth/me'),
  logout: () => api.post<null>('/auth/logout'),
  changePassword: (old_password: string, new_password: string) => api.post<null>('/auth/change-password', { old_password, new_password }),
}
