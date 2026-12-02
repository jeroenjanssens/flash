import { describe, expect, it } from 'vitest'
import { grade } from '../../src/lib/srs/scheduler'
import { emptySave } from '../../src/lib/storage/schema'
import {
  cardsInSet,
  defaultSet,
  isFixedSet,
  seenCards,
  toggleTag,
  type CardSet,
} from '../../src/lib/study/sets'
import { DAY } from '../../src/lib/time'
import { testDeck } from '../fixtures/deck'

const NOW = new Date(2026, 10, 3, 16, 0).getTime()

describe('card sets', () => {
  const deck = testDeck()
  const tpl = deck.templates[0]
  const ids = (cards: { id: string }[]) => cards.map((c) => c.id)

  function save() {
    const s = emptySave('p')
    const mastered = { ...grade(undefined, 4, NOW - 60 * DAY), state: 2 as const, stability: 90 }
    s.decks[deck.id] = {
      updatedAt: 0,
      items: {
        // Learning in one direction, never asked in the other.
        fork: { [tpl.id]: grade(undefined, 3, NOW) },
        // Mastered in every direction.
        knife: Object.fromEntries(deck.templates.map((t) => [t.id, mastered])),
        // A record that was never answered doesn't count as seen.
        spoon: { [tpl.id]: { ...grade(undefined, 3, NOW), state: 0 as const } },
      },
    }
    // Seen only in practice.
    s.log.push({
      t: NOW,
      deck: deck.id,
      card: 'cup',
      template: tpl.id,
      mode: 'choose',
      method: 'choose',
      correct: true,
      hints: 0,
      ms: 1,
    })
    return s
  }

  it('seen so far: answered at least once, in any direction or mode', () => {
    expect([...seenCards(deck, save())].sort()).toEqual(['cup', 'fork', 'knife'])
    expect(ids(cardsInSet(deck, tpl, 'seen', save()))).toEqual(
      ids(deck.cards.filter((c) => ['fork', 'knife', 'cup'].includes(c.id))),
    )
  })

  it('not seen yet: the cards that were never answered', () => {
    expect(ids(cardsInSet(deck, tpl, 'unseen', save())).sort()).toEqual(
      ids(cardsInSet(deck, tpl, 'all', save()))
        .filter((id) => !['cup', 'fork', 'knife'].includes(id))
        .sort(),
    )
  })

  it('wrong last time: the last answer in this direction was wrong', () => {
    const s = save()
    const other = deck.templates[1]
    const answer = (card: string, correct: boolean, template = tpl.id, intro = false) =>
      s.log.push({
        t: NOW,
        deck: deck.id,
        card,
        template,
        mode: 'flip',
        method: 'flip',
        correct,
        hints: 0,
        ms: 1,
        ...(intro ? { intro } : {}),
      })
    answer('fork', false) // wrong, then right: not any more
    answer('fork', true)
    answer('spoon', true) // right, then wrong
    answer('spoon', false)
    answer('knife', false, other.id) // wrong only in the other direction
    answer('cup', false) // wrong, then just introduced again: still wrong
    answer('cup', true, tpl.id, true)
    expect(ids(cardsInSet(deck, tpl, 'wrong', s)).sort()).toEqual(['cup', 'spoon'])
    expect(ids(cardsInSet(deck, other, 'wrong', s))).toEqual(['knife'])
  })

  it('still learning leaves out cards that were never seen, and mastered ones', () => {
    const learning = ids(cardsInSet(deck, tpl, 'learning', save()))
    expect(learning).toContain('fork')
    expect(learning).toContain('cup')
    expect(learning).not.toContain('knife')
    expect(learning).not.toContain('spoon')
  })

  it('starts with seen so far once there are enough cards', () => {
    expect(defaultSet(deck, emptySave('p'))).toBe('all')
    expect(defaultSet(deck, save(), 3)).toBe('seen')
    expect(defaultSet(deck, save(), 4)).toBe('all')
  })

  it('keeps records only for sets that stay the same', () => {
    const sets: CardSet[] = ['all', 'tag:kitchen', 'seen', 'unseen', 'learning', 'wrong', 'list']
    expect(sets.map(isFixedSet)).toEqual([true, true, false, false, false, false, false])
  })
})

describe('more tags at once', () => {
  const deck = testDeck()
  const tpl = deck.templates[0]
  const ids = (cards: { id: string }[]) => cards.map((c) => c.id)
  it('adds and takes out tags, in the deck order, and ends with all cards', () => {
    let set = toggleTag(deck, 'seen', 'castle')
    expect(set).toBe('tag:castle')
    set = toggleTag(deck, set, 'kitchen')
    expect(set).toBe('tag:kitchen+castle')
    expect(isFixedSet(set)).toBe(true)
    expect(toggleTag(deck, set, 'kitchen')).toBe('tag:castle')
    expect(toggleTag(deck, 'tag:castle', 'castle')).toBe('all')
  })
  it('has the cards with any of the tags', () => {
    const kitchen = ids(cardsInSet(deck, tpl, 'tag:kitchen', emptySave('p')))
    const castle = ids(cardsInSet(deck, tpl, 'tag:castle', emptySave('p')))
    const both = ids(cardsInSet(deck, tpl, 'tag:kitchen+castle', emptySave('p')))
    expect(both.sort()).toEqual([...kitchen, ...castle].sort())
  })
})
