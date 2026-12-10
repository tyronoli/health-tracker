import { api } from './client'
import type { RegisterInput, User } from './types'

export const getMe = () => api<User>('/api/auth/me/')

export const login = (email: string, password: string) =>
    api<User>('/api/auth/login/', { method: 'POST', body: { email, password } })

export const register = (input: RegisterInput) =>
    api<User>('/api/auth/register/', { method: 'POST', body: input })

export const logout = () => api('/api/auth/logout/', { method: 'POST' })

export const requestPasswordReset = (email: string) =>
    api('/api/auth/password/reset/', { method: 'POST', body: { email } })

export const confirmPasswordReset = (uid: string, token: string, newPassword: string) =>
    api('/api/auth/password/reset/confirm/', {
        method: 'POST',
        body: { uid, token, new_password: newPassword },
    })

export const changePassword = (oldPassword: string, newPassword: string) =>
    api('/api/auth/password/change/', {
        method: 'POST',
        body: { old_password: oldPassword, new_password: newPassword },
    })

export const exportMyData = () => api<unknown>('/api/export/')

export const exportMyDataExcel = () =>
    api<Blob>('/api/export/', { query: { as: 'xlsx' }, responseType: 'blob' })

export const deleteAccount = (password: string) =>
    api('/api/auth/me/', { method: 'DELETE', body: { password } })

export const updateMe = (changes: Partial<Pick<User, 'display_name' | 'timezone'>>) =>
    api<User>('/api/auth/me/', { method: 'PATCH', body: changes })