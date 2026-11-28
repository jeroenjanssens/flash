/**
 * Sound blocks, as in "taal in blokjes" (the F&L methode): a word split into its sounds, each
 * with a colour for its kind. Written in a deck as `letters/type` separated by `|`:
 * "b/m|o/l|m/m|e/s|n/m" is bo-men.
 */

/** k korte klinker, l lange klinker, t 2-teken klinker, s stomme klinker, m medeklinker,
 * d 3-teken klinker (aai, ooi, oei), r rest klinker (eeuw, ieuw, uw), x not a block. */
export type BlockType = 'k' | 'l' | 't' | 's' | 'm' | 'd' | 'r' | 'x'

export interface Block {
  text: string
  type: BlockType
}

/** The kinds a learner can give a block, in the order of the colour key. */
export const BLOCK_TYPES = ['k', 'l', 't', 's', 'm', 'd', 'r'] as const satisfies BlockType[]
export type PaintType = (typeof BLOCK_TYPES)[number]

const NOTATION = /^[^|/]+\/[kltsmdrx](\|[^|/]+\/[kltsmdrx])*$/

/** The blocks of a notation, or undefined if it isn't valid (or doesn't spell `text`). */
export function parseBlocks(notation: string | undefined, text?: string): Block[] | undefined {
  if (!notation || !NOTATION.test(notation)) return undefined
  const blocks = notation.split('|').map((part) => {
    const [letters, type] = part.split('/')
    return { text: letters, type: type as BlockType }
  })
  if (text !== undefined && blocks.map((b) => b.text).join('') !== text) return undefined
  return blocks
}

export function formatBlocks(blocks: Block[]): string {
  return blocks.map((b) => `${b.text}/${b.type}`).join('|')
}

/** The letters a learner splits into blocks: everything but spaces and apostrophes. */
export function letters(blocks: Block[]): string[] {
  return blocks.flatMap((b) => (b.type === 'x' ? [] : [...b.text]))
}

/**
 * Join neighbouring blocks of the same kind where together they're one block of the answer:
 * a|a coloured as long vowels is aa, n|g as consonants is ng. Joining too much isn't undone.
 */
export function joinLikeExpected(answer: Block[], expected: Block[]): Block[] {
  // The answer's blocks by where they start in the word.
  const starts = new Map<number, Block>()
  let at = 0
  for (const b of expected) {
    starts.set(at, b)
    at += b.text.length
  }
  const out: Block[] = []
  let pos = 0
  for (let i = 0; i < answer.length; i++) {
    const want = starts.get(pos)
    const b = answer[i]
    if (want && b.type === want.type && b.type !== 'x' && b.text.length < want.text.length) {
      let text = b.text
      let j = i + 1
      while (j < answer.length && answer[j].type === b.type && text.length < want.text.length)
        text += answer[j++].text
      if (text === want.text) {
        out.push({ text, type: b.type })
        pos += text.length
        i = j - 1
        continue
      }
    }
    out.push(b)
    pos += b.text.length
  }
  return out
}

/**
 * Whether a learner's answer is right: the same blocks (the same split) with the same kinds.
 * Blocks that are not blocks (`x`) are left out on both sides.
 */
export function sameBlocks(answer: Block[], expected: Block[]): boolean {
  const real = (bs: Block[]) => bs.filter((b) => b.type !== 'x')
  const a = real(answer)
  const e = real(expected)
  return a.length === e.length && a.every((b, i) => b.text === e[i].text && b.type === e[i].type)
}

/** The klankgroepen of a text ("bo|men" → ["bo", "men"]), or undefined if they don't spell it. */
export function parseSyllables(syllables: string | undefined, text?: string): string[] | undefined {
  if (!syllables) return undefined
  const groups = syllables.split('|')
  if (groups.some((g) => !g)) return undefined
  if (text !== undefined && groups.join('') !== text) return undefined
  return groups
}
