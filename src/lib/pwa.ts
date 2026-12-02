/** Service worker registration (offline use and updates). */

let registration: ServiceWorkerRegistration | undefined
let updateSW: ((reload?: boolean) => Promise<void>) | undefined
/** Asked for (by checking for updates): switch to a new version right away. */
let installNow = false

export async function registerPwa(handlers: {
  onNeedRefresh: (update: () => Promise<void>) => void
  onOfflineReady: () => void
}): Promise<void> {
  if (import.meta.env.DEV || !('serviceWorker' in navigator)) return
  const { registerSW } = await import('virtual:pwa-register')
  const update = (updateSW = registerSW({
    onNeedRefresh: () => {
      if (installNow) void update(true)
      else handlers.onNeedRefresh(() => update(true))
    },
    onOfflineReady: handlers.onOfflineReady,
    onRegisteredSW: (_url, r) => (registration = r),
  }))
}

/**
 * Install the newest version and reload. The service worker fetches it and the page reloads once
 * it's ready; without a service worker (or if that takes too long), simply reload.
 */
export async function installUpdate(): Promise<void> {
  installNow = true
  setTimeout(() => location.reload(), 10_000)
  if (!registration) return location.reload()
  // Already downloaded (waiting for a session to end): just switch.
  if (registration.waiting && updateSW) return updateSW(true)
  try {
    await registration.update()
  } catch {
    location.reload()
  }
}

export function isStandalone(): boolean {
  return (
    matchMedia('(display-mode: standalone)').matches ||
    (navigator as unknown as { standalone?: boolean }).standalone === true
  )
}
