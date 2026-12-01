<script lang="ts">
  import { promptField } from '../lib/deck/parse'
  import type { Card, Template, Voice } from '../lib/deck/types'
  import type { LoadedDeck } from '../state/decks.svelte'
  import FieldView from './FieldView.svelte'

  /**
   * One side of a card, as a paper flashcard: the front is the template's prompt, the back its
   * answer and what it reveals. Flip turns it over; the overview shows both sides next to each other.
   */
  let {
    loaded,
    card,
    template,
    side,
    voice,
    blocks = false,
    groups = false,
    hint = '',
  }: {
    loaded: LoadedDeck
    card: Card
    template: Template
    side: 'front' | 'back'
    voice?: Voice
    blocks?: boolean
    groups?: boolean
    /** A small text at the bottom of the front ("tap to flip"). */
    hint?: string
  } = $props()

  let answerView = $state<FieldView>()
  /** A picture that shares the front with other fields is a bit smaller, so everything fits. */
  const shared = $derived(template.prompt.filter((p) => card.fields[promptField(p)]).length > 1)

  /** Play the answer (on the back). */
  export function play() {
    return answerView?.play()
  }
</script>

<div class="face {side}">
  {#if side === 'front'}
    {#each template.prompt as item (promptField(item))}
      <FieldView
        {loaded}
        {card}
        field={promptField(item)}
        as={typeof item === 'string' ? 'text' : (item.as ?? 'text')}
        size={shared && loaded.deck.fields.find((f) => f.id === promptField(item))?.type === 'image'
          ? 'medium'
          : 'big'}
        {voice}
        {blocks}
        {groups}
      />
    {/each}
    {#if hint}<span class="tap muted small">{hint}</span>{/if}
  {:else}
    <FieldView
      bind:this={answerView}
      {loaded}
      {card}
      field={template.answer}
      {voice}
      withAudio
      {blocks}
      {groups}
    />
    {#each template.reveal ?? [] as item (promptField(item))}
      <FieldView {loaded} {card} field={promptField(item)} size="small" {blocks} {groups} />
    {/each}
  {/if}
</div>

<style>
  .face {
    position: relative;
    height: 100%;
    box-sizing: border-box;
    background: var(--surface);
    border-radius: 28px;
    box-shadow: var(--shadow-lg);
    display: grid;
    place-content: center;
    justify-items: center;
    gap: 16px;
    padding: 24px;
  }
  .back {
    background: color-mix(in srgb, var(--accent) 8%, var(--surface));
  }
  .tap {
    position: absolute;
    bottom: 16px;
    left: 0;
    right: 0;
    text-align: center;
  }
</style>
