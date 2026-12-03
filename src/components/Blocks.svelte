<script lang="ts">
  import type { Block } from '../lib/deck/blocks'

  /**
   * A word in coloured sound blocks ("taal in blokjes"), in coloured klankgroepen, or both: then
   * the blocks get a line under them in the colour of their klankgroep.
   */
  let {
    blocks,
    groups,
    lang,
    wrong = [],
  }: {
    blocks?: Block[]
    /** The klankgroepen, which together spell the word. */
    groups?: string[]
    lang?: string
    /** Indexes of blocks to mark as wrong. */
    wrong?: number[]
  } = $props()

  /**
   * With both: the klankgroepen, each with the pieces of blocks in it. A block that's in two
   * klankgroepen (eeuw in eeu-wen) is cut in two pieces.
   */
  const grouped = $derived.by(() => {
    if (!blocks || !groups) return []
    const out: { pieces: { text: string; type: Block['type']; block: number; open: string }[] }[] =
      groups.map(() => ({ pieces: [] }))
    // Where each klankgroep ends.
    const ends: number[] = []
    groups.reduce((at, g) => (ends.push(at + g.length), at + g.length), 0)
    let at = 0
    blocks.forEach((b, i) => {
      let rest = b.text
      let first = true
      while (rest) {
        const g = ends.findIndex((end) => at < end)
        const take = Math.min(rest.length, ends[g] - at)
        const last = take === rest.length
        out[g].pieces.push({
          text: rest.slice(0, take),
          type: b.type,
          block: i,
          // Which side of a cut block is open (no rounded corner there).
          open: `${first ? '' : 'left'} ${last ? '' : 'right'}`,
        })
        rest = rest.slice(take)
        at += take
        first = false
      }
    })
    return out
  })
</script>

<span class="blocks word" class:grouped={!!(blocks && groups)} {lang}>
  {#if blocks && groups}
    {#each grouped as group, g (g)}
      <span class="group-line g{g % 2}">
        {#each group.pieces as piece, k (k)}
          {#if piece.type === 'x'}<span class="gap">{piece.text}</span>{:else}<span
              class="block t-{piece.type} {piece.open}"
              class:wrong={wrong.includes(piece.block)}>{piece.text}</span
            >{/if}
        {/each}
      </span>
    {/each}
  {:else if blocks}
    {#each blocks as block, i (i)}
      {#if block.type === 'x'}<span class="gap">{block.text}</span>{:else}<span
          class="block t-{block.type}"
          class:wrong={wrong.includes(i)}>{block.text}</span
        >{/if}
    {/each}
  {:else if groups}
    {#each groups as group, i (i)}<span class="group g{i % 2}">{group}</span>{/each}
  {/if}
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
  /* A box of its own (not an inline background, which ends where the font says, above the tail
     of j, g, p and y), with room below for those tails. */
  .block {
    display: inline-block;
    border-radius: 0.18em;
    padding: 0.06em 0.1em 0.22em;
    line-height: 1;
  }
  .wrong {
    outline: 3px solid var(--bad);
    outline-offset: 2px;
  }
  /* Klankgroepen on their own: the letters in the klankgroep's colour, just apart. */
  .group {
    white-space: pre;
  }
  .group + .group {
    margin-left: 0.08em;
  }
  .group.g0 {
    color: var(--group-a);
  }
  .group.g1 {
    color: var(--group-b);
  }
  /* With blocks: the blocks of each klankgroep together, with a line under them in its colour. */
  .grouped {
    gap: 0.3em;
  }
  .group-line {
    display: inline-flex;
    gap: 0.12em;
    padding-bottom: 0.14em;
    border-bottom: 0.12em solid var(--group-a);
  }
  .group-line.g1 {
    border-bottom-color: var(--group-b);
  }
  .block.left {
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
  }
  .block.right {
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
  }
</style>
