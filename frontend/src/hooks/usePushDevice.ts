import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toApiError } from '../api/client'
import { addDevice, getVapidKey, listDevices, removeDevice, sendTestPush } from '../api/push'
import { isInstalled, isIos, pushSupport, subscriptionPayload, urlBase64ToUint8Array } from '../lib/push'

export type PushState = 'loading' | 'error' | 'unsupported' | 'needs-install' | 'denied' | 'off' | 'on'

export class PermissionNotGrantedError extends Error {
    constructor() {
        super('Notifications were not allowed on this device.')
        this.name = 'PermissionNotGrantedError'
    }
}

export function describePushError(error: unknown): string {
    return error instanceof PermissionNotGrantedError ? error.message : toApiError(error).message
}

const DEVICES_KEY = ['push-devices'] as const
const ENDPOINT_KEY = ['push-endpoint'] as const

/** The address of this browser's own subscription, or null if it has none. */
async function currentEndpoint(): Promise<string | null> {
    const registration = await navigator.serviceWorker.ready
    const subscription = await registration.pushManager.getSubscription()
    return subscription?.endpoint ?? null
}

export function usePushDevice() {
    const queryClient = useQueryClient()
    const supported = pushSupport() === 'supported'
    const devices = useQuery({ queryKey: DEVICES_KEY, queryFn: listDevices, enabled: supported })
    const endpoint = useQuery({ queryKey: ENDPOINT_KEY, queryFn: currentEndpoint, enabled: supported })

    const refresh = () =>
        Promise.all([
            queryClient.invalidateQueries({ queryKey: DEVICES_KEY }),
            queryClient.invalidateQueries({ queryKey: ENDPOINT_KEY }),
        ])

    const enable = useMutation({
        mutationFn: async () => {
            // Ask first: some browsers only show the prompt right after a tap.
            const permission = await Notification.requestPermission()
            if (permission !== 'granted') throw new PermissionNotGrantedError()
            const { public_key } = await getVapidKey()
            const registration = await navigator.serviceWorker.ready
            const subscription =
                (await registration.pushManager.getSubscription()) ??
                (await registration.pushManager.subscribe({
                    userVisibleOnly: true,
                    applicationServerKey: urlBase64ToUint8Array(public_key),
                }))
            await addDevice(subscriptionPayload(subscription))
        },
        onSettled: refresh,
    })

    const disable = useMutation({
        mutationFn: async () => {
            const registration = await navigator.serviceWorker.ready
            const subscription = await registration.pushManager.getSubscription()
            if (!subscription) return
            const known = (await listDevices()).find((device) => device.endpoint === subscription.endpoint)
            if (known) await removeDevice(known.id)
            await subscription.unsubscribe()
        },
        onSettled: refresh,
    })

    const test = useMutation({ mutationFn: sendTestPush })

    let state: PushState
    if (isIos() && !isInstalled()) state = 'needs-install'
    else if (!supported) state = 'unsupported'
    else if (Notification.permission === 'denied') state = 'denied'
    else if (devices.isError || endpoint.isError) state = 'error'
    else if (devices.isPending || endpoint.isPending) state = 'loading'
    else {
        const mine = endpoint.data !== null && devices.data.some((device) => device.endpoint === endpoint.data)
        state = mine ? 'on' : 'off'
    }

    const retry = () => {
        void devices.refetch()
        void endpoint.refetch()
    }

    return { state, enable, disable, test, retry }
}