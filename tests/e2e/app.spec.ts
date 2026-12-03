import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

/** The built-in Colours deck: Dutch → English, to type right answers. */
const deck = JSON.parse(readFileSync('public/decks/colours/deck.json', 'utf8'))
const english = new Map<string, string>(
  deck.cards.map((c: { fields: Record<string, { text: string }> }) => [
    c.fields.translation.text,
    c.fields.word.text,
  ]),
)

async function createProfile(page: Page, name = 'Florien') {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Welkom bij Flash!' })).toBeVisible()
  await page.getByLabel('Naam').fill(name)
  await page.getByRole('button', { name: 'Aan de slag!' }).click()
  await expect(page.getByRole('heading', { name: new RegExp(name) })).toBeVisible()
}

/** The English word for the current question: from the picture's file name or the Dutch word. */
async function expected(page: Page): Promise<string> {
  const img = page.locator('.prompt img')
  if (await img.count()) return (await img.getAttribute('src'))!.match(/(\w+)\.svg$/)![1]
  return english.get((await page.locator('.prompt .word').first().textContent())!.trim())!
}

/** Answer the current question right (or wrong). */
async function answer(page: Page, right = true) {
  const word = await expected(page)
  const input = page.getByPlaceholder('Typ het woord')
  if (await input.isVisible()) {
    await input.fill(right ? word : 'zzz')
    await page.getByRole('button', { name: /Kijk na/ }).click()
    return
  }
  const options = page.locator('.option')
  await options.first().waitFor()
  const match = options.filter({ hasText: new RegExp(`^\\s*${word}\\s*\\d?\\s*$`) })
  await (right ? match : options.filter({ hasNot: page.locator(`text=${word}`) })).first().click()
}

/** Answer everything right until the session summary shows. */
async function finishSession(page: Page) {
  for (let i = 0; i < 200; i++) {
    if (await page.getByRole('heading', { name: /Perfect!|Goed gedaan!/ }).isVisible()) return
    const gotIt = page.getByRole('button', { name: /Begrepen/ })
    const next = page.getByRole('button', { name: /Verder/ })
    if (await gotIt.isVisible()) await gotIt.click()
    else if (await next.isVisible()) await next.click()
    else if (await page.locator('.prompt').isVisible()) await answer(page)
    await page.waitForTimeout(30)
  }
  throw new Error('the session did not finish')
}

test('a first visit creates a profile and shows the decks', async ({ page }) => {
  await createProfile(page)
  await expect(page.getByText('Er wachten 50 kaarten op je.')).toBeVisible()
  await expect(page.getByRole('link', { name: /Stepping Stones Jr\. Thema 1/ })).toBeVisible()
  await expect(page.getByRole('link', { name: /Kleuren/ })).toBeVisible()
})

test('a Learn session introduces new words and ends with a summary', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/learn`)
  await expect(page.getByText('Nieuw woord')).toBeVisible()
  await finishSession(page)
  await expect(page.getByRole('heading', { name: 'Perfect!' })).toBeVisible()
  await page.getByRole('link', { name: 'Klaar' }).click()
  // Back on the deck: the 10 new cards of today are done; 1 is left for tomorrow.
  await expect(page.getByText('Klaar voor vandaag!')).toBeVisible()
  // Practice counts for the daily goal and the streak.
  await page.goto('/')
  await expect(page.locator('.streak strong')).toHaveText('1')
})

test('typing practice accepts the right word and explains a near miss', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('link', { name: /Kleuren/ }).click()
  await page.getByRole('link', { name: /Typen/ }).click()
  await page.getByRole('button', { name: 'Nederlands → Engels' }).click()
  await page.getByRole('button', { name: /Start met 11 kaarten/ }).click()
  // First question: type it with one letter missing, then fix it.
  const dutch = (await page.locator('.prompt .word').textContent())!.trim()
  const word = english.get(dutch)!
  const input = page.getByPlaceholder('Typ het woord')
  if (word.length >= 4) {
    await input.fill(word.slice(0, -1))
    await page.getByRole('button', { name: /Kijk na/ }).click()
    await expect(page.getByText('Bijna! Kijk nog eens:')).toBeVisible()
  }
  await input.fill(word.toUpperCase())
  await page.getByRole('button', { name: /Kijk na/ }).click()
  await expect(page.getByText('Goed zo!')).toBeVisible()
  // Hints show the letters.
  await page.getByRole('button', { name: /Verder/ }).click()
  await page.getByRole('button', { name: /Hint/ }).click()
  await expect(page.locator('.hint')).toContainText('_')
})

test('choose practice marks the right answer', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('link', { name: /Kleuren/ }).click()
  await page.getByRole('link', { name: /Kiezen/ }).click()
  await page.getByRole('button', { name: 'Engels → plaatje' }).click()
  await page.getByRole('button', { name: /Start met/ }).click()
  await expect(page.locator('.option')).toHaveCount(4)
  await page.locator('.option').first().click()
  await expect(page.locator('.option.is-right')).toHaveCount(1)
})

test('a sprint counts down and saves a record', async ({ page }) => {
  await page.clock.install()
  await createProfile(page)
  await page.getByRole('link', { name: /Kleuren/ }).click()
  await page.getByRole('link', { name: /Sprint/ }).click()
  await expect(page.getByText('Nog geen record')).toBeVisible()
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.locator('.clock')).toHaveText('1:00')
  await page.locator('.option').first().click()
  await page.clock.runFor(61_000)
  await expect(page.getByRole('heading', { name: /goed!|record/i })).toBeVisible()
  await page.getByRole('button', { name: 'Nog een keer' }).isVisible()
})

test('a race goes through every card', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('link', { name: /Kleuren/ }).click()
  await page.getByRole('link', { name: /Race/ }).click()
  await page.getByRole('button', { name: /Go!/ }).click()
  for (let i = 0; i < 11; i++) {
    await answer(page)
    await page.waitForTimeout(450)
  }
  await expect(page.getByRole('heading', { name: /Finish!|Nieuw record!/ })).toBeVisible()
})

test('flip cards turn over and count what you knew', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('link', { name: /Kleuren/ }).click()
  await page.getByRole('link', { name: /Omdraaien/ }).click()
  await page.getByRole('button', { name: /Start met 11 kaarten/ }).click()
  await page.getByRole('button', { name: 'Draai de kaart om' }).click()
  await page.getByRole('button', { name: /Wist ik!/ }).click()
  await expect(page.locator('.session .right')).toHaveText('1 / 11')
})

test('the cards page shows every card with both voices', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/cards`)
  await expect(page.locator('.grid .card')).toHaveCount(11)
  await page.getByPlaceholder('Zoeken').fill('rood')
  await expect(page.locator('.grid .card')).toHaveCount(1)
  await page.locator('.grid .card').click()
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Juf' })).toBeVisible()
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Meester' })).toBeVisible()
})

test('deck settings switch templates and set a test date', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/settings`)
  await page.getByText('Luisteren → plaatje').click()
  await page.locator('.chip').first().click()
  await page.getByRole('link', { name: 'Terug' }).click()
  await expect(page.getByText(/Toets op/)).toBeVisible()
  await expect(page.getByText(/Luisteren → plaatje/)).toBeVisible()
})

test('statistics show after practising', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/learn`)
  await finishSession(page)
  await page.goto(`/#/deck/${deck.id}/stats`)
  await expect(
    page
      .getByRole('heading', { name: 'Kaarten die je kent' })
      .or(page.getByText('Kaarten die je kent')),
  ).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Moeilijkste woorden' })).toBeVisible()
})

test('the parent area opens straight away and can add a learner', async ({ page }) => {
  await createProfile(page)
  await page.goto('/#/parent')
  await expect(page.getByRole('heading', { name: 'Hoe gaat het?' })).toBeVisible()
  await page.getByRole('button', { name: 'Iemand toevoegen' }).click()
  await page.getByLabel('Naam').fill('Olivier')
  await page.getByRole('button', { name: '🦖' }).click()
  await page.locator('form').getByRole('button', { name: 'Iemand toevoegen' }).click()
  await page.goto('/#/profiles')
  await expect(page.getByRole('button', { name: /Olivier/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /Florien/ })).toBeVisible()
})

test('the interface can switch to English', async ({ page }) => {
  await createProfile(page)
  await page.goto('/#/settings')
  await page.getByRole('button', { name: 'English' }).click()
  await page.goto('/#/')
  await expect(page.getByRole('link', { name: /Start learning/ })).toBeVisible()
})

test('undo takes back the last answer in Learn', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/learn`)
  await page.getByRole('button', { name: /Begrepen/ }).click()
  await expect(page.locator('.session .count')).toHaveText('0 / 40')
  await answer(page, false)
  await expect(page.getByText('Het antwoord is')).toBeVisible()
  await page.getByRole('button', { name: /ongedaan maken/ }).click()
  await expect(page.locator('.session .count')).toHaveText('0 / 40')
  // The same question again, unanswered, and nothing was logged.
  await expect(page.getByText('Het antwoord is')).not.toBeVisible()
  await expect(page.locator('.option.is-wrong')).toHaveCount(0)
  const log = await page.evaluate(() => {
    const id = localStorage.getItem('flash:current')
    return JSON.parse(localStorage.getItem(`flash:save:${id}`) ?? '{}').log?.length ?? 0
  })
  expect(log).toBe(0)
})

test('the Learn counter counts up on every answer', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/learn`)
  const bar = page.getByRole('progressbar')
  const count = page.locator('.session .count')
  // 10 new words × 2 directions, each asked twice (they come back once for the learning step).
  await expect(count).toHaveText('0 / 40')
  await expect(bar).toHaveAttribute('aria-valuenow', '0')
  /** Answer the next question (after its introduction, if any). */
  async function next(right: boolean) {
    await page.waitForTimeout(150)
    const gotIt = page.getByRole('button', { name: /Begrepen/ })
    if (await gotIt.isVisible()) {
      await gotIt.click()
      await page.waitForTimeout(150)
    }
    await answer(page, right)
    await page.getByRole('button', { name: /Verder/ }).click()
  }
  await next(true)
  await expect(count).toHaveText('1 / 40')
  await expect(bar).toHaveAttribute('aria-valuenow', String(Math.round(100 / 40)))
  // A mistake: the word comes back once more than planned.
  await next(false)
  await expect(count).toHaveText('2 / 41')
  for (let i = 3; i <= 12; i++) {
    await next(true)
    await expect(count).toHaveText(`${i} / 41`)
  }
})

test('practice can use only the cards seen so far', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/practice/type`)
  await expect(page.getByRole('button', { name: /Al gezien 0/ })).toBeDisabled()
  await expect(page.getByRole('button', { name: /Nog aan het leren 0/ })).toBeDisabled()
  await page.goto(`/#/deck/${deck.id}/learn`)
  await page.getByRole('button', { name: /Begrepen/ }).click()
  await answer(page)
  await page.goto(`/#/deck/${deck.id}/practice/type`)
  await page.getByRole('button', { name: /Al gezien 1/ }).click()
  await expect(page.getByRole('button', { name: /Start met 1 kaart/ })).toBeVisible()
})

test('a learner can be downloaded, deleted with all progress, and imported again', async ({
  page,
}) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/learn`)
  await page.getByRole('button', { name: /Begrepen/ }).click()
  await answer(page)
  await page.goto('/#/parent')
  const id = await page.evaluate(() => localStorage.getItem('flash:current'))
  await page.getByRole('button', { name: 'Verwijderen' }).first().click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('heading', { name: 'Florien verwijderen?' })).toBeVisible()
  const download = page.waitForEvent('download')
  await dialog.getByRole('button', { name: /Downloaden en verwijderen/ }).click()
  const file = await download
  expect(file.suggestedFilename()).toMatch(/^flash-florien-\d{4}-\d{2}-\d{2}\.json$/)
  // Gone, progress and all: only an anonymous note of the removal is kept, to sync it.
  await expect(page.getByText('Florien is verwijderd')).toBeVisible()
  const stored = await page.evaluate((id) => {
    return {
      save: localStorage.getItem(`flash:save:${id}`),
      profiles: JSON.parse(localStorage.getItem('flash:profiles') ?? '[]'),
    }
  }, id)
  expect(stored.save).toBeNull()
  expect(stored.profiles).toEqual([
    expect.objectContaining({ id, name: '', deletedAt: expect.any(Number) }),
  ])
  // Back from the file, with the answer.
  await page
    .locator('label', { hasText: 'Iemand importeren' })
    .locator('input')
    .setInputFiles(await file.path())
  await expect(page.getByText('Florien is toegevoegd')).toBeVisible()
  const log = await page.evaluate(
    (id) => JSON.parse(localStorage.getItem(`flash:save:${id}`) ?? '{}').log?.length ?? 0,
    id,
  )
  expect(log).toBe(1)
})

test('the options stay in place after a wrong answer', async ({ page }) => {
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/practice/listen`)
  await page.getByRole('button', { name: /Start met/ }).click()
  const options = page.locator('.option img')
  await expect(options).toHaveCount(4)
  const before = await options.evaluateAll((imgs) => imgs.map((i) => i.getAttribute('src')))
  // Pick a wrong picture: the clip plays, so find the right one from the card shown afterwards.
  await page.locator('.option').first().click()
  if (
    await page
      .locator('.option.is-right')
      .first()
      .evaluate((el) => el === el.parentElement!.firstElementChild)
  ) {
    // The first was right: go to the next question and pick another one.
    await page.getByRole('button', { name: /Verder/ }).click()
    const next = await options.evaluateAll((imgs) => imgs.map((i) => i.getAttribute('src')))
    await page.locator('.option').nth(1).click()
    await page.waitForTimeout(300)
    expect(await options.evaluateAll((imgs) => imgs.map((i) => i.getAttribute('src')))).toEqual(
      next,
    )
    return
  }
  await page.waitForTimeout(300)
  expect(await options.evaluateAll((imgs) => imgs.map((i) => i.getAttribute('src')))).toEqual(
    before,
  )
})

test('My Home is built in, with its pictures and both voices', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('link', { name: /Stepping Stones Jr\. Thema 1: My Home/ }).click()
  await expect(
    page.getByRole('heading', { name: 'Stepping Stones Jr. Thema 1: My Home' }),
  ).toBeVisible()
  await page.getByRole('link', { name: /30 kaarten/ }).click()
  await expect(page.locator('.grid .card')).toHaveCount(30)
  const loaded = await page
    .locator('.grid .card img')
    .first()
    .evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)
  expect(loaded).toBe(true)
  await page.getByPlaceholder('Zoeken').fill('koelkast')
  await page.locator('.grid .card').click()
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Juf' })).toBeVisible()
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Meester' })).toBeVisible()
})

test('one more round, a few hours later, with more new words and a nudge before a test', async ({
  page,
}) => {
  // In the afternoon, so "a few hours later" is still the same day.
  const afternoon = new Date()
  afternoon.setHours(16, 0, 0, 0)
  await page.clock.install({ time: afternoon })
  await createProfile(page)
  await page.goto(`/#/deck/${deck.id}/learn`)
  await finishSession(page)
  await page.getByRole('link', { name: 'Klaar' }).click()
  // Everything was just asked: no extra round yet, but more new words are possible.
  await expect(page.getByText('Klaar voor vandaag!')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Nog een rondje' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: '+1 nieuw woord' })).toBeVisible()
  // In the evening, the words she knows least are asked again.
  await page.clock.fastForward('03:00:00')
  await page.goto(`/#/deck/${deck.id}/settings`)
  await page.locator('.chip').first().click() // a test tomorrow
  await page.goto(`/#/deck/${deck.id}`)
  await expect(page.getByText('Morgen is de toets: vanavond nog een rondje?')).toBeVisible()
  await page.getByRole('link', { name: 'Nog een rondje' }).first().click()
  await expect(page.locator('.prompt')).toBeVisible()
  await answer(page)
  await expect(page.getByText(/Goed zo!/)).toBeVisible()
  // It counts for the schedule, as an extra round (progress is saved shortly after).
  await expect
    .poll(() =>
      page.evaluate(() => {
        const id = localStorage.getItem('flash:current')
        const save = JSON.parse(localStorage.getItem(`flash:save:${id}`) ?? '{}')
        return [...new Set(save.log.map((e: { mode: string }) => e.mode))]
      }),
    )
    .toEqual(['learn', 'extra'])
})

test('Staal: categories as practice sets, strict dictation and the rule', async ({ page }) => {
  const staal = JSON.parse(readFileSync('public/decks/staal-groep-5/deck.json', 'utf8'))
  const stroop = staal.cards.find(
    (c: { fields: { word: { text: string } } }) => c.fields.word.text === 'stroop',
  )
  await createProfile(page)
  await page.goto(`/#/deck/${staal.id}/practice/type`)
  await expect(page.getByRole('button', { name: /8 · Langermaakwoord \d+/ })).toBeVisible()
  // One wrong letter is wrong, not "almost": in spelling, that letter is the point.
  await page.goto(`/#/deck/${staal.id}`)
  await page.goto(`/#/deck/${staal.id}/practice/type?cards=${stroop.id}`)
  await page.getByRole('button', { name: /Start met 1 kaart/ }).click()
  await page.getByPlaceholder('Typ het woord').fill('stroob')
  await page.getByRole('button', { name: /Kijk na/ }).click()
  await expect(page.getByText('Bijna!')).toHaveCount(0)
  await expect(page.getByText('Het antwoord is')).toBeVisible()
  await expect(page.getByText('Hakwoord. Ik schrijf het woord zoals ik het hoor.')).toBeVisible()
})

test('Staal: colour a word in sound blocks, and show blocks while reading', async ({ page }) => {
  const staal = JSON.parse(readFileSync('public/decks/staal-groep-5/deck.json', 'utf8'))
  const byWord = (w: string) =>
    staal.cards.find((c: { fields: { word: { text: string } } }) => c.fields.word.text === w)
  await createProfile(page)
  // sneeuwt: s | n | eeuw | t
  await page.goto(`/#/deck/${staal.id}`)
  await page.goto(`/#/deck/${staal.id}/practice/blocks?cards=${byWord('sneeuwt').id}`)
  await page.getByRole('button', { name: /Start met 1 kaart/ }).click()
  for (const gap of [2, 3, 4]) await page.locator('.join').nth(gap).click()
  // Tapping again splits; undo joins it again.
  await page.locator('.join').nth(4).click()
  await expect(page.locator('.join').nth(4)).toHaveAttribute('aria-pressed', 'false')
  await page.getByRole('button', { name: 'Ongedaan maken' }).click()
  await expect(page.locator('.join').nth(4)).toHaveAttribute('aria-pressed', 'true')
  await page.locator('.swatch', { hasText: 'medeklinker' }).click()
  for (const letter of [0, 1, 6]) await page.locator('.letter').nth(letter).click()
  await page.locator('.swatch', { hasText: 'rest klinker' }).click()
  await page.locator('.letter').nth(2).click()
  await page.getByRole('button', { name: /Kijk na/ }).click()
  await expect(page.getByText('Goed zo!')).toBeVisible()
  // Two separate a's, both long vowels, are the block aa.
  await page.goto(`/#/deck/${staal.id}`)
  await page.goto(`/#/deck/${staal.id}/practice/blocks?cards=${byWord('aanwinst').id}`)
  await page.getByRole('button', { name: /Start met 1 kaart/ }).click()
  await page.locator('.swatch', { hasText: 'lange klinker' }).click()
  for (const letter of [0, 1]) await page.locator('.letter').nth(letter).click()
  await page.locator('.swatch', { hasText: 'korte klinker' }).click()
  await page.locator('.letter').nth(4).click()
  await page.locator('.swatch', { hasText: 'medeklinker' }).click()
  for (const letter of [2, 3, 5, 6, 7]) await page.locator('.letter').nth(letter).click()
  await page.getByRole('button', { name: /Kijk na/ }).click()
  await expect(page.getByText('Goed zo!')).toBeVisible()
  // The corner button shows the word being read in blocks, and remembers it.
  await page.goto(`/#/deck/${staal.id}/learn`)
  await page.getByRole('button', { name: /Begrepen/ }).click()
  await expect(page.locator('.prompt .blocks')).toHaveCount(0)
  await page.getByRole('button', { name: 'Blokjes' }).click()
  await expect(page.locator('.prompt .blocks .block').first()).toBeVisible()
  // Klankgroepen too: schit-te-ren in three klankgroepen.
  await page.getByRole('button', { name: 'Klankgroepen', exact: true }).click()
  await expect(page.locator('.prompt .group-line').first()).toBeVisible()
  await page.goto(`/#/deck/${staal.id}/settings`)
  await expect(page.getByRole('checkbox').nth(4)).toBeChecked()
  await expect(page.getByRole('checkbox').nth(7)).toBeChecked()
})

test("a big deck's pronunciation is kept once played, not downloaded up front", async ({
  page,
}) => {
  const big = JSON.parse(readFileSync('public/decks/staal-groep-4/deck.json', 'utf8'))
  const clip = `/decks/staal-groep-4/${big.cards[0].fields.word.audio.male}`
  await page.goto('/')
  await page.evaluate(() => navigator.serviceWorker.ready)
  await page.reload()
  await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true)
  const cached = (url: string) =>
    page.evaluate(
      // Downloaded files are stored with their revision in the URL.
      async (u) => !!(await caches.match(u, { ignoreSearch: true })),
      new URL(url, page.url()).href,
    )
  expect(await cached(clip)).toBe(false)
  // A small deck's pronunciation is part of the download.
  const small = JSON.parse(readFileSync('public/decks/staal-groep-5/deck.json', 'utf8'))
  await expect
    .poll(() => cached(`/decks/staal-groep-5/${small.cards[0].fields.word.audio.male}`))
    .toBe(true)
  await page.evaluate((u) => fetch(u).then((r) => r.arrayBuffer()), clip)
  await expect.poll(() => cached(clip)).toBe(true)
})

test('the overview shows every card with its front and back', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('link', { name: /Kleuren/ }).click()
  await page.getByRole('link', { name: /Overzicht/ }).click()
  await expect(page.locator('.row-card')).toHaveCount(11)
  await expect(page.locator('.row-card').first().locator('.face')).toHaveCount(2)
  await expect(page.locator('.row-card').first().locator('.face.back')).toBeVisible()
})

test('the version on the home page checks for updates', async ({ page }) => {
  await createProfile(page)
  await page.getByRole('button', { name: /Zoek naar updates/ }).click()
  await expect(page.getByText(/Je hebt de nieuwste versie/)).toBeVisible()
})

test('the overview shows 20 cards per page', async ({ page }) => {
  await createProfile(page)
  await page.goto('/#/deck/5c8e1f0a-2b7d-4c39-9e64-1a3f7b2d8c50/overview')
  await expect(page.locator('.row-card')).toHaveCount(20)
  await expect(page.getByText('Pagina 1 van 3').first()).toBeVisible()
  await page.getByRole('button', { name: 'Volgende' }).first().click()
  await expect(page.getByText('Pagina 2 van 3').first()).toBeVisible()
  await expect(page.locator('.row-card').first().locator('.number')).toHaveText('3.b04')
  await page.getByRole('button', { name: 'Volgende' }).first().click()
  await expect(page.locator('.row-card')).toHaveCount(6)
})
