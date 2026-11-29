import { api } from './client'
import type { NotificationSettings } from './types'

export const getNotificationSettings = () => api<NotificationSettings>('/api/notification-settings/')

export const updateNotificationSettings = (changes: Partial<NotificationSettings>) =>
    api<NotificationSettings>('/api/notification-settings/', { method: 'PATCH', body: changes })