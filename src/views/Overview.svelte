<script lang="ts">
  import CardFace from '../components/CardFace.svelte'
  import Header from '../components/Header.svelte'
  import Icon from '../components/Icon.svelte'
  import SetupPicker from '../components/SetupPicker.svelte'
  import { cardsInSet, defaultSet, type CardSet } from '../lib/study/sets'
  import { save, setView, viewOn } from '../state/app.svelte'
  import type { LoadedDeck } from '../state/decks.svelte'
  import { t } from '../state/i18n.svelte'
  import { href } from '../state/router.svelte'
  import { pickVoice } from '../state/speak'

  /**
   * Every card in a table, to check a deck quickly: the front on the left, the back on the right,
   * drawn exactly as in Flip (same size, same fields), with the sides whose content doesn't fit
   * marked. Doesn't touch the schedule.
   */
  let { loaded }: { loaded: LoadedDeck } = $props()
  const deck = $derived(loaded.deck)
  const s = save()
  const templates = $derived(deck.templates.filter((x) => !x.methods?.every((m) => m === 'blocks')))
  let template = $state((() => templates[0]?.id ?? '')())
  let set = $state<CardSet>((() => defaultSet(deck, s))())
  const tpl = $derived(deck.templates.find((x) => x.id === template))
  const cards = $derived(tpl ? cardsInSet(deck, tpl, set, s) : [])
  const voice = $derived(pickVoice(deck.voices, s.settings.voice))
  const showBlocks = $derived(tpl ? viewOn('blocks', deck.id, tpl.id) : false)
  const showGroups = $derived(tpl ? viewOn('groups', deck.id, tpl.id) : false)
  const hasBlocks = $derived(
    deck.cards.some((c) => Object.values(c.fields).some((v) => 'blocks' in v && !!v.blocks)),
  )
  const hasGroups = $derived(
    deck.cards.some((c) => Object.values(c.fields).some((v) => 'syllables' in v && !!v.syllables)),
  )

  /** The sides whose content doesn't fit, as `<card id>/front` and `<card id>/back`. */
  let tooBig = $state<Record<string, boolean>>({})
  let onlyTooBig = $state(false)
  const tooBigCards = $derived(
    cards.filter((c) => tooBig[`${c.id}/front`] || tooBig[`${c.id}/back`]),
  )
  const shown = $derived(onlyTooBig ? tooBigCards : cards)

  /** A page of cards at a time: big decks stay quick, and the sides get measured as you go. */
  const PAGE_SIZE = 20
  let page = $state(0)
  const pages = $derived(Math.max(1, Math.ceil(shown.length / PAGE_SIZE)))
  const onPage = $derived(shown.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE))
  let table = $state<HTMLElement>()
  // Another direction, set or filter starts at the first page.
  $effect(() => {
    void [template, set, onlyTooBig]
    page = 0
  })
  $effect(() => {
    if (page >= pages) page = pages - 1
  })
  function go(to: number) {
    page = Math.min(pages - 1, Math.max(0, to))
    table?.scrollIntoView({ block: 'start' })
  }

  /** Watch whether a side's content is bigger than the side (after pictures load, on resizes). */
  function fits(node: HTMLElement, key: string) {
    let current = key
    const check = () => {
      const face = node.firstElementChild as HTMLElement | null
      if (!face) return
      const over =
        face.scrollHeight > face.clientHeight + 1 || face.scrollWidth > face.clientWidth + 1
      if (tooBig[current] !== over) tooBig[current] = over
    }
    const observer = new ResizeObserver(check)
    observer.observe(node)
    const face = node.firstElementChild
    if (face) {
      observer.observe(face)
      for (const child of face.children) observer.observe(child)
    }
    node.addEventListener('load', check, true)
    requestAnimationFrame(check)
    return {
      update(next: string) {
        current = next
        check()
      },
      destroy() {
        observer.disconnect()
        node.removeEventListener('load', check, true)
      },
    }
  }

  /** Shrink the sides when two of them don't fit next to each other, keeping their shape. */
  let listWidth = $state(0)
  const zoom = $derived.by(() => {
    if (!listWidth) return 1
    const card = Math.min(600, window.innerWidth - 40)
    return Math.min(1, (listWidth - 56) / 2 / card)
  })
</script>

<main class="page wide">
  <Header back={href(`deck/${deck.id}`)} title={t('practice.overview')} />
  <div class="panel stack">
    <p class="muted">{t('practice.overviewText')}</p>
    <SetupPicker {deck} {templates} bind:template bind:set />
    <div class="row tools">
      <span class="muted">{t('deck.cards', { count: cards.length })}</span>
      <button
        type="button"
        class="chip"
        class:warn={tooBigCards.length > 0}
        aria-pressed={onlyTooBig}
        onclick={() => (onlyTooBig = !onlyTooBig)}
        >{t('overview.onlyTooBig', { count: tooBigCards.length })}</button
      >
      {#if hasBlocks && tpl}
        <button
          type="button"
          class="chip"
          aria-pressed={showBlocks}
          onclick={() => setView('blocks', deck.id, tpl.id, !showBlocks)}
          ><Icon name="blocks" />{t('blocks.toggle')}</button
        >
      {/if}
      {#if hasGroups && tpl}
        <button
          type="button"
          class="chip"
          aria-pressed={showGroups}
          onclick={() => setView('groups', deck.id, tpl.id, !showGroups)}
          ><Icon name="groups" />{t('groups.toggle')}</button
        >
      {/if}
    </div>
  </div>

  {#if tpl}
    {#snippet pager()}
      {#if pages > 1}
        <nav class="pager" aria-label={t('overview.pages')}>
          <button type="button" class="btn" onclick={() => go(page - 1)} disabled={page === 0}
            ><Icon name="back" />{t('overview.previous')}</button
          >
          <span class="muted">{t('overview.page', { page: page + 1, pages })}</span>
          <button
            type="button"
            class="btn"
            onclick={() => go(page + 1)}
            disabled={page === pages - 1}>{t('overview.next')}<Icon name="next" /></button
          >
        </nav>
      {/if}
    {/snippet}
    <div class="table" bind:this={table} bind:clientWidth={listWidth} style:--zoom={zoom}>
      {@render pager()}
      <div class="head muted small">
        <span></span><span>{t('overview.front')}</span><span>{t('overview.back')}</span>
      </div>
      {#each onPage as card, i (card.id)}
        <div class="row-card">
          <span class="number muted small">{card.ref ?? page * PAGE_SIZE + i + 1}</span>
          {#each ['front', 'back'] as const as side (side)}
            {@const key = `${card.id}/${side}`}
            <div class="slot" class:too-big={tooBig[key]} use:fits={key}>
              <CardFace
                {loaded}
                {card}
                template={tpl}
                {side}
                {voice}
                blocks={showBlocks}
                groups={showGroups}
              />
              {#if tooBig[key]}<span class="flag">{t('overview.tooBig')}</span>{/if}
            </div>
          {/each}
        </div>
      {:else}
        <p class="muted">{t('cards.none')}</p>
      {/each}
      {@render pager()}
    </div>
  {/if}
</main>

<style>
  .page.wide {
    max-width: 1320px;
  }
  .tools {
    align-items: center;
    gap: 10px;
  }
  .chip.warn {
    color: var(--bad);
  }
  .table {
    display: grid;
    gap: 20px;
    margin-top: 20px;
  }
  .table {
    scroll-margin-top: 12px;
  }
  .pager {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 16px;
  }
  .head,
  .row-card {
    display: grid;
    grid-template-columns: 40px repeat(2, minmax(0, 1fr));
    gap: 8px;
    align-items: start;
  }
  .head span {
    text-align: center;
    font-weight: 700;
  }
  .number {
    padding-top: 8px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  /* The same size as the card in Flip, shrunk as a whole when two don't fit side by side. */
  .slot {
    position: relative;
    justify-self: center;
    width: min(600px, calc(100vw - 40px));
    height: min(60vh, 460px);
    zoom: var(--zoom, 1);
  }
  .slot.too-big :global(.face) {
    outline: 4px solid var(--bad);
  }
  .flag {
    position: absolute;
    top: 10px;
    right: 14px;
    background: var(--bad);
    color: #fff;
    font-weight: 800;
    font-size: 0.85rem;
    padding: 2px 10px;
    border-radius: 999px;
  }
</style>
