import { activeTemplates, applies, deckTags } from '../deck/items'
import type { Card, Deck, Template } from '../deck/types'
import type { ProfileSave } from '../storage/schema'
import { cardLevel } from './stats'

/**
 * Which cards to practise: all, the ones seen so far, the ones not seen yet, the ones seen but not
 * mastered yet, the ones whose last answer (in the chosen direction) was wrong, one or
 * more tags (`tag:hakwoord+zingwoord`: cards with any of them), or a given list.
 */
export type CardSet = 'all' | 'seen' | 'unseen' | 'learning' | 'wrong' | `tag:${string}` | 'list'

/** The tags of a tag set (none for other sets). */
export function setTags(set: CardSet): string[] {
  return set.startsWith('tag:') ? set.slice(4).split('+').filter(Boolean) : []
}

/**
 * Add a tag to a tag set or take it out (another kind of set becomes just that tag). The tags
 * keep the deck's order, so the same choice is always the same set (and keeps its records).
 * Taking out the last tag gives all cards.
 */
export function toggleTag(deck: Deck, set: CardSet, tag: string): CardSet {
  const chosen = new Set(setTags(set))
  if (chosen.has(tag)) chosen.delete(tag)
  else chosen.add(tag)
  const tags = deckTags(deck).filter((t) => chosen.has(t))
  return tags.length ? `tag:${tags.join('+')}` : 'all'
}

export function setOptions(deck: Deck): CardSet[] {
  return [
    'all',
    'seen',
    'unseen',
    'learning',
    'wrong',
    ...deckTags(deck).map((t) => `tag:${t}` as const),
  ]
}

/** Sets whose cards don't change as you learn: only those keep best scores. */
export const isFixedSet = (set: CardSet): boolean => set === 'all' || set.startsWith('tag:')

/** Cards that were answered at least once, in any direction and any mode. */
export function seenCards(deck: Deck, save: ProfileSave): Set<string> {
  const seen = new Set<string>()
  for (const [card, items] of Object.entries(save.decks[deck.id]?.items ?? {}))
    if (Object.values(items).some((r) => r.state !== 0)) seen.add(card)
  for (const e of save.log) if (e.deck === deck.id) seen.add(e.card)
  return seen
}

/**
 * Cards whose last answer in this direction (any mode: "not yet" in Flip, a wrong choice, a typing
 * mistake) was wrong. Introducing a new card isn't an answer.
 */
export function wrongLastTime(deck: Deck, template: Template, save: ProfileSave): Set<string> {
  const last = new Map<string, boolean>()
  for (const e of save.log)
    if (e.deck === deck.id && e.template === template.id && !e.intro) last.set(e.card, e.correct)
  return new Set([...last].filter(([, correct]) => !correct).map(([card]) => card))
}

/** "Seen so far" when that's enough cards to practise with, else all of them. */
export function defaultSet(deck: Deck, save: ProfileSave, min = 4): CardSet {
  return seenCards(deck, save).size >= min ? 'seen' : 'all'
}

export function cardsInSet(
  deck: Deck,
  template: Template,
  set: CardSet,
  save: ProfileSave,
  list: string[] = [],
): Card[] {
  const progress = save.decks[deck.id]
  const templates = activeTemplates(deck, progress?.templates)
  const seen =
    set === 'seen' || set === 'unseen' || set === 'learning' ? seenCards(deck, save) : undefined
  const wrong = set === 'wrong' ? wrongLastTime(deck, template, save) : undefined
  return deck.cards.filter((card) => {
    if (!applies(template, card)) return false
    if (set === 'all') return true
    if (set === 'list') return list.includes(card.id)
    if (set === 'wrong') return wrong!.has(card.id)
    if (set === 'seen') return seen!.has(card.id)
    if (set === 'unseen') return !seen!.has(card.id)
    if (set === 'learning')
      return seen!.has(card.id) && cardLevel(card, templates, progress) !== 'mastered'
    const tags = setTags(set)
    return (card.tags ?? []).some((t) => tags.includes(t))
  })
}
