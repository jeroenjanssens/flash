<script lang="ts">
  import type { Block } from '../lib/deck/blocks'

  /** A word in coloured sound blocks ("taal in blokjes"). */
  let {
    blocks,
    lang,
    wrong = [],
  }: {
    blocks: Block[]
    lang?: string
    /** Indexes of blocks to mark as wrong. */
    wrong?: number[]
  } = $props()
</script>

<span class="blocks word" {lang}>
  {#each blocks as block, i (i)}
    {#if block.type === 'x'}<span class="gap">{block.text}</span>{:else}<span
        class="block t-{block.type}"
        class:wrong={wrong.includes(i)}>{block.text}</span
      >{/if}
  {/each}
</span>

<style>
  .blocks {
    display: inline-flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 0.12em;
    align-items: stretch;
  }
  .gap {
    white-space: pre;
  }
  .block {
    border-radius: 0.18em;
    padding: 0 0.1em 0.04em;
    line-height: 1.15;
  }
  .wrong {
    outline: 3px solid var(--bad);
    outline-offset: 2px;
  }
</style>
