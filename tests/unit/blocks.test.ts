import { describe, expect, it } from 'vitest'
import {
  formatBlocks,
  joinLikeExpected,
  letters,
  parseBlocks,
  parseSyllables,
  sameBlocks,
} from '../../src/lib/deck/blocks'
import { parseDeck } from '../../src/lib/deck/parse'
import { mergeSaves } from '../../src/lib/storage/merge'
import { migrate } from '../../src/lib/storage/persistence'
import { emptySave } from '../../src/lib/storage/schema'
import { testDeck } from '../fixtures/deck'

describe('sound blocks', () => {
  it('reads and writes the notation', () => {
    const blocks = parseBlocks('b/m|o/l|m/m|e/s|n/m', 'bomen')!
    expect(blocks.map((b) => b.text)).toEqual(['b', 'o', 'm', 'e', 'n'])
    expect(blocks[1].type).toBe('l')
    expect(formatBlocks(blocks)).toBe('b/m|o/l|m/m|e/s|n/m')
  })
  it("rejects blocks that don't spell the word, or aren't valid", () => {
    expect(parseBlocks('b/m|o/l|m/m', 'bomen')).toBeUndefined()
    expect(parseBlocks('b/q', 'b')).toBeUndefined()
    expect(parseBlocks('', '')).toBeUndefined()
  })
  it('leaves out spaces and apostrophes as letters to split', () => {
    const blocks = parseBlocks("'/x|s/m| /x|o/k|ch/m|t/m|e/s|n/m|d/m|s/m", "'s ochtends")!
    expect(letters(blocks).join('')).toBe('sochtends')
  })
  it('is right with the same split and the same colours', () => {
    const want = parseBlocks('s/m|n/m|eeuw/r|t/m')!
    expect(sameBlocks(parseBlocks('s/m|n/m|eeuw/r|t/m')!, want)).toBe(true)
    expect(sameBlocks(parseBlocks('s/m|n/m|ee/l|uw/r|t/m')!, want)).toBe(false)
    expect(sameBlocks(parseBlocks('s/m|n/m|eeuw/d|t/m')!, want)).toBe(false)
  })
  it('joins neighbours of the same kind that are one block: a|a is aa, n|g is ng', () => {
    const want = parseBlocks('aa/l|n/m|w/m|i/k|n/m|s/m|t/m')!
    const given = parseBlocks('a/l|a/l|n/m|w/m|i/k|n/m|s/m|t/m')!
    expect(sameBlocks(joinLikeExpected(given, want), want)).toBe(true)
    const zing = parseBlocks('z/m|i/k|ng/m')!
    expect(sameBlocks(joinLikeExpected(parseBlocks('z/m|i/k|n/m|g/m')!, zing), zing)).toBe(true)
    // Joining too much stays wrong, and so do different kinds.
    expect(
      sameBlocks(joinLikeExpected(parseBlocks('aa/l|nw/m|i/k|n/m|s/m|t/m')!, want), want),
    ).toBe(false)
    expect(
      sameBlocks(joinLikeExpected(parseBlocks('a/l|a/k|n/m|w/m|i/k|n/m|s/m|t/m')!, want), want),
    ).toBe(false)
    // Across a space or an apostrophe nothing is joined.
    const s = parseBlocks("'/x|s/m| /x|m/m|o/k|r/m|g/m|e/s|n/m|s/m")!
    expect(sameBlocks(joinLikeExpected(s, s), s)).toBe(true)
  })
  it('reads klankgroepen, only when they spell the word', () => {
    expect(parseSyllables('bo|men', 'bomen')).toEqual(['bo', 'men'])
    expect(parseSyllables("'s mor|gens", "'s morgens")).toEqual(["'s mor", 'gens'])
    expect(parseSyllables('bo|men', 'bommen')).toBeUndefined()
    expect(parseSyllables('bo||men', 'bomen')).toBeUndefined()
  })
  it('drops invalid blocks from a deck, with a warning', () => {
    const deck = testDeck()
    ;(deck.cards[0].fields.word as { blocks?: string }).blocks = 'x/m'
    ;(deck.cards[1].fields.word as { blocks?: string }).blocks = 'kn/m|i/k|f/m|e/s'
    const { deck: parsed, warnings } = parseDeck(structuredClone(deck))
    expect((parsed.cards[0].fields.word as { blocks?: string }).blocks).toBeUndefined()
    expect((parsed.cards[1].fields.word as { blocks?: string }).blocks).toBe('kn/m|i/k|f/m|e/s')
    expect(warnings.some((w) => w.includes('blocks'))).toBe(true)
  })
  it('keeps the blokjes choice per template, and syncs the newest', () => {
    const a = emptySave('p')
    a.decks.d = { updatedAt: 1, items: {}, blocks: ['read'] }
    const b = emptySave('p')
    b.decks.d = { updatedAt: 2, items: {}, blocks: ['read', 'dictation'] }
    expect(mergeSaves(a, b).decks.d.blocks).toEqual(['read', 'dictation'])
    a.decks.d.groups = ['read']
    b.decks.d.updatedAt = 0
    expect(mergeSaves(a, b).decks.d.groups).toEqual(['read'])
    expect(migrate(JSON.parse(JSON.stringify(a)), 'p').decks.d.groups).toEqual(['read'])
    expect(migrate(JSON.parse(JSON.stringify(a)), 'p').decks.d.blocks).toEqual(['read'])
  })
})
