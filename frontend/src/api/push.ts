import { api } from './client'

export type PushDevice = { id: number; endpoint: string; user_agent: string; created_at: string }

export const getVapidKey = () => api<{ public_key: string }>('/api/push/vapid-public-key/')

export const listDevices = () => api<PushDevice[]>('/api/push/subscriptions/')

export const addDevice = (input: { endpoint: string; keys: { p256dh: string; auth: string } }) =>
    api<PushDevice>('/api/push/subscriptions/', { method: 'POST', body: input })

export const removeDevice = (id: number) => api(`/api/push/subscriptions/${id}/`, { method: 'DELETE' })

export const sendTestPush = () => api<{ sent: number }>('/api/push/test/', { method: 'POST' })