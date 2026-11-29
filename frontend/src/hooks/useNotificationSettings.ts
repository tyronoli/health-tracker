import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getNotificationSettings, updateNotificationSettings } from '../api/notifications'

const KEY = ['notification-settings'] as const

export function useNotificationSettings() {
    return useQuery({ queryKey: KEY, queryFn: getNotificationSettings })
}

export function useUpdateNotificationSettings() {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: updateNotificationSettings,
        onSuccess: (saved) => queryClient.setQueryData(KEY, saved),
    })
}