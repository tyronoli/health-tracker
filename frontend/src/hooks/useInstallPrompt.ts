import { useEffect, useState } from 'react'

/** Chrome and Edge fire this before offering to install the app. Safari and Firefox do not. */
interface BeforeInstallPromptEvent extends Event {
    prompt: () => Promise<void>
    userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export function useInstallPrompt() {
    const [event, setEvent] = useState<BeforeInstallPromptEvent | null>(null)

    useEffect(() => {
        const onPrompt = (e: Event) => {
            e.preventDefault() // keep it for our own button
            setEvent(e as BeforeInstallPromptEvent)
        }
        const onInstalled = () => setEvent(null)
        window.addEventListener('beforeinstallprompt', onPrompt)
        window.addEventListener('appinstalled', onInstalled)
        return () => {
            window.removeEventListener('beforeinstallprompt', onPrompt)
            window.removeEventListener('appinstalled', onInstalled)
        }
    }, [])

    async function install() {
        if (!event) return
        await event.prompt()
        await event.userChoice
        setEvent(null) // a browser allows the prompt only once per event
    }

    return { canInstall: event !== null, install }
}