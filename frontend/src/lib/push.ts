/** Browser-side helpers for Web Push. The Settings screen (V1-F6) builds on these. */

export function urlBase64ToUint8Array(base64: string): Uint8Array<ArrayBuffer> {
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=')
    const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'))
    const bytes = new Uint8Array(new ArrayBuffer(raw.length))
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
    return bytes
}

export type PushSupport = 'supported' | 'unsupported'

export function pushSupport(): PushSupport {
    return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
        ? 'supported'
        : 'unsupported'
}

/** True when the app was opened from the home screen rather than a browser tab. */
export function isInstalled(): boolean {
    const standalone = (navigator as Navigator & { standalone?: boolean }).standalone === true
    return standalone || window.matchMedia('(display-mode: standalone)').matches
}

/** iPhone and iPad only allow push for an installed app. */
export function isIos(): boolean {
    return /iphone|ipad|ipod/i.test(navigator.userAgent)
}

export function subscriptionPayload(subscription: PushSubscription): {
    endpoint: string
    keys: { p256dh: string; auth: string }
} {
    const json = subscription.toJSON()
    const p256dh = json.keys?.p256dh
    const auth = json.keys?.auth
    if (!json.endpoint || !p256dh || !auth) throw new Error('The browser gave an incomplete push subscription.')
    return { endpoint: json.endpoint, keys: { p256dh, auth } }
}

export async function registerServiceWorker(): Promise<ServiceWorkerRegistration | null> {
    if (!('serviceWorker' in navigator)) return null
    return navigator.serviceWorker.register('/sw.js')
}