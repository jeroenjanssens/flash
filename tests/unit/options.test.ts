import { describe, expect, it } from 'vitest'
import { deckTags, mainTextField, tagName, translationField } from '../../src/lib/deck/items'
import type { Card, Deck } from '../../src/lib/deck/types'
import { chooseOptions } from '../../src/lib/study/options'
import { testDeck } from '../fixtures/deck'

describe('chooseOptions', () => {
  const deck = testDeck()
  const tpl = deck.templates[0]
  it('gives four different options including the right one', () => {
    for (let i = 0; i < 20; i++) {
      const options = chooseOptions(deck, deck.cards[0], tpl)
      expect(options).toHaveLength(4)
      expect(options).toContain(deck.cards[0])
      expect(new Set(options.map((o) => o.id)).size).toBe(4)
    }
  })
  it('prefers confusable cards', () => {
    const options = chooseOptions(deck, deck.cards[0], tpl, 3, () => 0.5)
    expect(options.map((o) => o.id).sort()).toEqual(['fork', 'knife', 'spoon'])
  })
  it('gives fewer options for tiny decks', () => {
    const small = { ...deck, cards: deck.cards.slice(0, 2) }
    expect(chooseOptions(small, small.cards[0], tpl)).toHaveLength(2)
  })
})

describe('categories', () => {
  /** A deck where most cards share their answer (a category), like the Staal deck. */
  const categoryDeck = (): Deck => {
    const card = (id: string, category: string, extra = {}): Card => ({
      id,
      fields: { word: { text: id }, category: { text: category, ...extra } },
      tags: [category.toLowerCase()],
    })
    return {
      ...testDeck(),
      fields: [
        { id: 'word', type: 'text', lang: 'nl-NL' },
        { id: 'category', type: 'text', lang: 'nl' },
      ],
      templates: [{ id: 'category', prompt: ['word'], answer: 'category', methods: ['choose'] }],
      tagNames: { zingwoord: { nl: '2 · Zingwoord' }, hakwoord: { nl: '1 · Hakwoord' } },
      cards: [
        card('bericht', 'Luchtwoord', { accept: ['Voorvoegsel'] }),
        card('lucht', 'Luchtwoord'),
        card('beneden', 'Voorvoegsel'),
        card('koning', 'Zingwoord'),
        card('kat', 'Hakwoord'),
        card('boom', 'Hakwoord'),
        card('plank', 'Plankwoord'),
      ],
    }
  }
  it('gives every category once, and not another right one', () => {
    const deck = categoryDeck()
    for (let i = 0; i < 20; i++) {
      const options = chooseOptions(deck, deck.cards[0], deck.templates[0])
      const names = options.map((o) => (o.fields.category as { text: string }).text)
      expect(new Set(names).size).toBe(options.length)
      expect(names).not.toContain('Voorvoegsel')
      expect(options).toContain(deck.cards[0])
    }
  })
  it('shows named tags first, in the deck order, then the others', () => {
    const deck = categoryDeck()
    expect(deckTags(deck)).toEqual([
      'zingwoord',
      'hakwoord',
      'luchtwoord',
      'voorvoegsel',
      'plankwoord',
    ])
    expect(tagName(deck, 'hakwoord', 'nl')).toBe('1 · Hakwoord')
    expect(tagName(deck, 'plankwoord', 'nl')).toBe('#plankwoord')
  })
})

describe('main text field', () => {
  /** A deck with two kinds of cards, each with its own fields (begrippen and facts). */
  const mixed = (): Deck => ({
    ...testDeck(),
    fields: [
      { id: 'begrip', type: 'text', lang: 'nl-NL', optional: true },
      { id: 'betekenis', type: 'text', lang: 'nl-NL', optional: true },
      { id: 'vraag', type: 'text', lang: 'nl-NL', optional: true },
      { id: 'antwoord', type: 'text', lang: 'nl-NL', optional: true },
    ],
    cards: [
      { id: 'b', fields: { begrip: { text: 'kolonie' }, betekenis: { text: 'Een gebied …' } } },
      { id: 'f', fields: { vraag: { text: 'Wanneer?' }, antwoord: { text: '1863' } } },
    ],
  })
  it('is the first text field of the deck without a card', () => {
    expect(mainTextField(mixed())).toBe('begrip')
    expect(translationField(mixed())).toBe('betekenis')
  })
  it('is the first text field the card has', () => {
    const deck = mixed()
    expect(mainTextField(deck, deck.cards[1])).toBe('vraag')
    expect(translationField(deck, deck.cards[1])).toBe('antwoord')
    expect(mainTextField(deck, deck.cards[0])).toBe('begrip')
  })
  it('prefers a spoken field', () => {
    const deck = testDeck()
    expect(mainTextField(deck, deck.cards[0])).toBe(mainTextField(deck))
  })
})
