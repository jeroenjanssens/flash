<script lang="ts">
  import { BLOCK_TYPES, type Block, type PaintType } from '../lib/deck/blocks'
  import { audio } from '../state/app.svelte'
  import { t } from '../state/i18n.svelte'
  import Icon from './Icon.svelte'

  /**
   * Split a word into sound blocks and colour them ("taal in blokjes"): tap between two letters
   * to join them into one block (or split them again), pick a colour, tap a block to colour it.
   */
  let {
    expected,
    lang,
    disabled = false,
    wrong = [],
  }: {
    expected: Block[]
    lang?: string
    disabled?: boolean
    /** Indexes of the learner's blocks (see `result`) to mark as wrong. */
    wrong?: number[]
  } = $props()

  /** The letters to split, and what's fixed between them (a space or an apostrophe). */
  const items = $derived.by(() => {
    const out: ({ letter: string; index: number } | { fixed: string })[] = []
    let index = 0
    for (const b of expected)
      if (b.type === 'x') out.push({ fixed: b.text })
      else for (const letter of b.text) out.push({ letter, index: index++ })
    return out
  })
  const count = $derived(items.filter((x) => 'letter' in x).length)
  /** Letters after which a fixed character comes: they can't be joined to the next one. */
  const fixedAfter = $derived.by(() => {
    const set = new Set<number>()
    items.forEach((x, i) => {
      if ('fixed' in x) {
        const before = items.slice(0, i).findLast((y) => 'letter' in y)
        if (before && 'letter' in before) set.add(before.index)
      }
    })
    return set
  })

  /** joined[i]: letter i and letter i + 1 are in one block. */
  let joined = $state<boolean[]>([])
  /** The kind given to each block, by the index of its first letter. */
  let kinds = $state<Record<number, PaintType>>({})
  let tool = $state<PaintType>()

  /** The first letter of the block a letter is in. */
  function startOf(i: number): number {
    while (i > 0 && joined[i - 1]) i--
    return i
  }

  /** What it looked like before each tap, to undo it. */
  let history = $state<{ joined: boolean[]; kinds: Record<number, PaintType> }[]>([])

  function remember() {
    history = [...history, { joined: [...joined], kinds: { ...kinds } }]
  }

  function undo() {
    const last = history.at(-1)
    if (!last || disabled) return
    joined = last.joined
    kinds = last.kinds
    history = history.slice(0, -1)
    audio.sfx('tap')
  }

  function toggleJoin(i: number) {
    if (disabled || fixedAfter.has(i)) return
    remember()
    // The blocks on both sides change: their colours no longer apply.
    const a = startOf(i)
    const b = startOf(i + 1)
    delete kinds[a]
    delete kinds[b]
    joined[i] = !joined[i]
    audio.sfx('tap')
  }

  function paint(i: number) {
    if (disabled || !tool || kinds[startOf(i)] === tool) return
    remember()
    kinds[startOf(i)] = tool
    audio.sfx('tap')
  }

  /** Hint: split the word the right way (the colours are kept where the blocks stay). */
  export function showSplit() {
    const next: boolean[] = []
    let index = 0
    for (const b of expected) {
      if (b.type === 'x') continue
      for (let k = 0; k < b.text.length; k++) {
        next[index] = k < b.text.length - 1
        index++
      }
    }
    remember()
    const before = { ...kinds }
    joined = next
    kinds = Object.fromEntries(
      Object.entries(before).filter(([start]) => startOf(+start) === +start),
    )
  }

  /** Show these blocks (the learner's, after joining what belongs together). */
  export function show(blocks: Block[]) {
    const next: boolean[] = []
    const nextKinds: Record<number, PaintType> = {}
    let index = 0
    for (const b of blocks) {
      if (b.type === 'x') continue
      nextKinds[index] = b.type
      for (let k = 0; k < b.text.length; k++) next[index + k] = k < b.text.length - 1
      index += b.text.length
    }
    joined = next
    kinds = nextKinds
  }

  /** The learner's blocks (with the fixed characters), or undefined if a block has no colour. */
  export function result(): Block[] | undefined {
    const out: Block[] = []
    let current: Block | undefined
    for (const x of items) {
      if ('fixed' in x) {
        if (current) out.push(current)
        current = undefined
        out.push({ text: x.fixed, type: 'x' })
        continue
      }
      if (current && joined[x.index - 1]) current.text += x.letter
      else {
        if (current) out.push(current)
        const kind = kinds[x.index]
        if (!kind) return undefined
        current = { text: x.letter, type: kind }
      }
    }
    if (current) out.push(current)
    return out
  }

  /** Which of the learner's blocks each letter is in (to mark wrong blocks). */
  const blockOf = $derived.by(() => {
    const out: number[] = []
    let block = -1
    for (const x of items) {
      if ('fixed' in x) {
        block++
        continue
      }
      if (x.index === 0 || !joined[x.index - 1] || fixedAfter.has(x.index - 1)) block++
      out[x.index] = block
    }
    return out
  })
</script>

<div class="painter" class:disabled>
  <div class="word" {lang}>
    {#each items as x, i (i)}
      {#if 'fixed' in x}
        <span class="fixed">{x.fixed}</span>
      {:else}
        {@const start = startOf(x.index)}
        {@const kind = kinds[start]}
        {@const first = x.index === 0 || !joined[x.index - 1]}
        {@const last = x.index === count - 1 || !joined[x.index]}
        <button
          type="button"
          class="letter t-{kind ?? 'none'}"
          class:first
          class:last
          class:wrong={wrong.includes(blockOf[x.index])}
          {disabled}
          aria-label={kind ? `${x.letter}: ${t(`block.${kind}`)}` : x.letter}
          onclick={() => paint(x.index)}>{x.letter}</button
        >
        {#if x.index < count - 1 && !fixedAfter.has(x.index)}
          <button
            type="button"
            class="join t-{joined[x.index] ? (kind ?? 'none') : 'open'}"
            class:joined={joined[x.index]}
            {disabled}
            aria-label={t('blocks.split')}
            aria-pressed={!!joined[x.index]}
            onclick={() => toggleJoin(x.index)}
          ></button>
        {/if}
      {/if}
    {/each}
  </div>
  {#if !disabled}
    <p class="muted small">{t('blocks.split')} {t('blocks.paint')}</p>
    <button type="button" class="btn ghost undo" onclick={undo} disabled={!history.length}>
      <Icon name="undo" />{t('blocks.undo')}
    </button>
    <div class="palette" role="group" aria-label={t('blocks.paint')}>
      {#each BLOCK_TYPES as type (type)}
        <button
          type="button"
          class="swatch"
          aria-pressed={tool === type}
          onclick={() => {
            tool = type
            audio.sfx('tap')
          }}
        >
          <span class="sample t-{type}">{type === 'd' ? 'aai' : type === 'r' ? 'uw' : 'a'}</span>
          <span class="name">{t(`block.${type}`)}</span>
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .painter {
    display: grid;
    gap: 14px;
    justify-items: center;
    width: 100%;
  }
  .word {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: stretch;
    font-family: var(--word);
    font-weight: 700;
    font-size: clamp(2rem, 7vw, 3rem);
    line-height: 1.2;
    row-gap: 10px;
  }
  .fixed {
    white-space: pre;
    padding: 0 0.1em;
  }
  .letter {
    font: inherit;
    border: 0;
    margin: 0;
    padding: 0.05em 0.03em;
    min-width: 0.5em;
    cursor: pointer;
    border-radius: 0;
  }
  /* Not coloured yet, or underlined (like on the colour key): paper. */
  .letter.t-none,
  .letter.t-d,
  .letter.t-r {
    color: var(--ink);
    background: var(--surface-2);
  }
  .letter.t-none {
    box-shadow: inset 0 -3px 0 var(--line);
  }
  /* One line under the whole block, also under the joins. */
  .letter.t-d,
  .letter.t-r {
    text-decoration: none;
  }
  .letter.t-d,
  .join.joined.t-d {
    border-bottom: 5px double var(--ink);
  }
  .letter.t-r,
  .join.joined.t-r {
    border-bottom: 4px dotted var(--ink);
  }
  .letter.t-k {
    background: var(--block-k);
  }
  .letter.t-l {
    background: var(--block-l);
  }
  .letter.t-t {
    background: var(--block-t);
  }
  .letter.t-s {
    background: var(--block-s);
  }
  .letter.t-m {
    background: var(--block-m);
  }
  .letter.first {
    border-top-left-radius: 0.18em;
    border-bottom-left-radius: 0.18em;
  }
  .letter.last {
    border-top-right-radius: 0.18em;
    border-bottom-right-radius: 0.18em;
  }
  .letter.wrong {
    outline: 3px solid var(--bad);
    outline-offset: 1px;
    z-index: 1;
  }
  .join {
    border: 0;
    margin: 0;
    padding: 0;
    width: 16px;
    cursor: pointer;
    background: transparent;
    position: relative;
  }
  .join.t-open::after {
    content: '';
    position: absolute;
    left: 50%;
    top: 20%;
    bottom: 20%;
    border-left: 2px dashed var(--ink-3);
  }
  /* Wide enough to tap; the block's colour runs through, so it still reads as one block. */
  .join.joined {
    width: 10px;
  }
  .undo {
    margin-top: -6px;
  }
  .join.joined.t-none,
  .join.joined.t-d,
  .join.joined.t-r {
    background: var(--surface-2);
  }
  .join.joined.t-k {
    background: var(--block-k);
  }
  .join.joined.t-l {
    background: var(--block-l);
  }
  .join.joined.t-t {
    background: var(--block-t);
  }
  .join.joined.t-s {
    background: var(--block-s);
  }
  .join.joined.t-m {
    background: var(--block-m);
  }
  .palette {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 8px;
  }
  .swatch {
    display: grid;
    justify-items: center;
    gap: 2px;
    border: 2px solid transparent;
    border-radius: 14px;
    padding: 6px 8px;
    background: var(--surface-2);
    cursor: pointer;
    min-width: 76px;
    color: var(--ink);
  }
  .swatch[aria-pressed='true'] {
    border-color: var(--ink);
  }
  .sample {
    font-family: var(--word);
    font-weight: 700;
    font-size: 1.4rem;
    padding: 0 0.3em;
    border-radius: 0.18em;
  }
  .name {
    font-size: 0.75rem;
  }
  .disabled .letter,
  .disabled .join {
    cursor: default;
  }
</style>
