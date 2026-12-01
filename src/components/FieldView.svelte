<script lang="ts">
  import { parseBlocks, parseSyllables } from '../lib/deck/blocks'
  import { fieldOf, langOf } from '../lib/deck/items'
  import { isMedia, isText, type Card, type Voice } from '../lib/deck/types'
  import { mediaUrl, type LoadedDeck } from '../state/decks.svelte'
  import AudioButton from './AudioButton.svelte'
  import Blocks from './Blocks.svelte'

  /** One field of a card: a picture, a word, or (spoken) a play button. */
  let {
    loaded,
    card,
    field,
    as = 'text',
    voice,
    size = 'big',
    withAudio = false,
    blocks = false,
    groups = false,
  }: {
    loaded: LoadedDeck
    card: Card
    field: string
    as?: 'text' | 'audio'
    voice?: Voice
    size?: 'big' | 'medium' | 'small'
    withAudio?: boolean
    /** Show text in coloured sound blocks, if it has them. */
    blocks?: boolean
    /** Show text in coloured klankgroepen, if it has them. */
    groups?: boolean
  } = $props()

  const def = $derived(fieldOf(loaded.deck, field))
  const value = $derived(card.fields[field])
  const soundBlocks = $derived(
    blocks && isText(value) ? parseBlocks(value.blocks, value.text) : undefined,
  )
  const syllables = $derived(
    groups && isText(value) ? parseSyllables(value.syllables, value.text) : undefined,
  )
  /** Long texts (a meaning, an answer in a sentence) get a smaller font, so they fit. */
  const length = $derived(isText(value) ? value.text.length : 0)
  let button = $state<AudioButton>()

  export function play() {
    return button?.play()
  }
</script>

{#if def && value}
  {#if as === 'audio' && isText(value)}
    <AudioButton bind:this={button} {loaded} {field} {value} {voice} size="huge" />
  {:else if def.type === 'image' && isMedia(value)}
    <img
      class="picture {size}"
      src={mediaUrl(loaded, value.src)}
      alt=""
      width={value.width}
      height={value.height}
      draggable="false"
    />
  {:else if isText(value)}
    <div
      class="text {size}"
      class:long={length > 20}
      class:longer={length > 60}
      class:longest={length > 140}
    >
      {#if soundBlocks || syllables}
        <Blocks blocks={soundBlocks} groups={syllables} lang={langOf(loaded.deck, field, value)} />
      {:else}
        <span class="word" lang={langOf(loaded.deck, field, value)}>{value.text}</span>
      {/if}
      {#if withAudio && def.speak}
        <AudioButton bind:this={button} {loaded} {field} {value} {voice} size="small" />
      {/if}
    </div>
  {/if}
{/if}

<style>
  .picture {
    display: block;
    object-fit: contain;
    margin: 0 auto;
    border-radius: 16px;
    background: #fff;
    padding: 6px;
    box-sizing: content-box;
    user-select: none;
    -webkit-user-select: none;
    -webkit-touch-callout: none;
  }
  .picture.big {
    padding: 16px;
    width: auto;
    height: auto;
    max-width: min(calc(100% - 32px), 440px);
    max-height: min(34vh, 300px);
    min-height: min(22vh, 160px);
  }
  .picture.medium {
    max-height: 160px;
    max-width: calc(100% - 12px);
  }
  .picture.small {
    max-height: 100px;
    max-width: calc(100% - 12px);
  }
  .text {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    flex-wrap: wrap;
    text-align: center;
  }
  .text.big :global(.word) {
    font-size: clamp(2.2rem, 8vw, 3.4rem);
    line-height: 1.1;
  }
  .text.medium :global(.word) {
    font-size: 1.6rem;
  }
  .text.small :global(.word) {
    font-size: 1.1rem;
  }
  .text.long :global(.word) {
    text-wrap: balance;
  }
  .text.big.long :global(.word) {
    font-size: clamp(1.6rem, 5.5vw, 2.4rem);
    line-height: 1.15;
  }
  .text.big.longer :global(.word) {
    font-size: clamp(1.25rem, 3.8vw, 1.6rem);
    line-height: 1.35;
    font-weight: 600;
    text-wrap: pretty;
  }
  .text.big.longest :global(.word) {
    font-size: clamp(1.05rem, 3vw, 1.3rem);
    line-height: 1.4;
  }
  .text.medium.longer :global(.word) {
    font-size: 1.15rem;
    line-height: 1.3;
    font-weight: 600;
    text-wrap: pretty;
  }
  .text.medium.longest :global(.word) {
    font-size: 0.95rem;
    line-height: 1.35;
  }
  .text.small.longest :global(.word) {
    font-size: 0.95rem;
    line-height: 1.35;
    font-weight: 600;
  }
</style>
