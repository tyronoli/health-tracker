import { describe, expect, it } from 'vitest'
import { subscriptionPayload, urlBase64ToUint8Array } from './push'

describe('urlBase64ToUint8Array', () => {
    it('decodes a URL-safe base64 key, with or without padding', () => {
        // "hello" is aGVsbG8 in URL-safe base64 without padding
        expect([...urlBase64ToUint8Array('aGVsbG8')]).toEqual([104, 101, 108, 108, 111])
        expect([...urlBase64ToUint8Array('aGVsbG8=')]).toEqual([104, 101, 108, 108, 111])
    })

    it('handles the URL-safe characters - and _', () => {
        // bytes [251, 255, 191] are "-_-_" in URL-safe base64
        expect([...urlBase64ToUint8Array('-_-_')]).toEqual([251, 255, 191])
    })
})

describe('subscriptionPayload', () => {
    it('keeps only what the server needs', () => {
        const fake = {
            toJSON: () => ({
                endpoint: 'https://push.example.com/abc',
                expirationTime: null,
                keys: { p256dh: 'P', auth: 'A' },
            }),
        } as unknown as PushSubscription
        expect(subscriptionPayload(fake)).toEqual({
            endpoint: 'https://push.example.com/abc',
            keys: { p256dh: 'P', auth: 'A' },
        })
    })

    it('refuses a subscription without keys', () => {
        const broken = { toJSON: () => ({ endpoint: 'https://x.example.com' }) } as unknown as PushSubscription
        expect(() => subscriptionPayload(broken)).toThrow()
    })
})