<script lang="ts">
  import { APP_VERSION } from '../lib/version'
  import { t } from '../state/i18n.svelte'
  import { checkForUpdates } from '../state/update'

  /** The app's version, and a way to check right now whether there's a newer one. */
  let { compact = false }: { compact?: boolean } = $props()
</script>

{#if compact}
  <button
    type="button"
    class="version"
    onclick={checkForUpdates}
    title={t('update.check')}
    aria-label="{t('about.version', { version: APP_VERSION })} · {t('update.check')}"
    >{t('about.versionShort', { version: APP_VERSION })}</button
  >
{:else}
  <p class="line small muted">
    {t('about.version', { version: APP_VERSION })} ·
    <button type="button" class="link" onclick={checkForUpdates}>{t('update.check')}</button>
  </p>
{/if}

<style>
  .version {
    appearance: none;
    border: 0;
    background: none;
    font: inherit;
    font-size: 0.8rem;
    color: var(--ink-2);
    opacity: 0.7;
    padding: 8px 4px;
    cursor: pointer;
  }
  .version:hover {
    opacity: 1;
  }
  .link {
    appearance: none;
    border: 0;
    background: none;
    padding: 0;
    font: inherit;
    color: var(--accent);
    text-decoration: underline;
    cursor: pointer;
  }
</style>
