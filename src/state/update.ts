import { installUpdate } from '../lib/pwa'
import { APP_VERSION, checkVersion } from '../lib/version'
import { t } from './i18n.svelte'
import { toast } from './ui.svelte'

let checking = false

/** Check right now whether a newer version is out, and if so, install it and reload. */
export async function checkForUpdates(): Promise<void> {
  if (checking) return
  checking = true
  try {
    const result = await checkVersion(import.meta.env.BASE_URL)
    if (result.kind === 'newer') {
      toast(t('update.updating', { version: result.version }), 'info', 0)
      await installUpdate()
    } else if (result.kind === 'latest') {
      toast(t('update.latest', { version: APP_VERSION }))
    } else {
      toast(t('update.failed'), 'error')
    }
  } finally {
    checking = false
  }
}
