import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AudioEngine, nextSample } from '../../src/lib/audio/engine'

describe('flip samples', () => {
  it('never plays the same sample twice in a row, and uses all of them', () => {
    let last = -1
    const used = new Set<number>()
    for (let n = 0; n < 1000; n++) {
      const i = nextSample(last, 3)
      expect(i).not.toBe(last)
      expect(i).toBeGreaterThanOrEqual(0)
      expect(i).toBeLessThan(3)
      used.add(i)
      last = i
    }
    expect(used.size).toBe(3)
  })
  it('can start with any sample', () => {
    expect([0, 0.5, 0.99].map((r) => nextSample(-1, 3, () => r))).toEqual([0, 1, 2])
  })
})

describe('AudioEngine after sleep', () => {
  /** Every audio context the engine made. */
  let made: FakeContext[] = []
  class FakeContext {
    state = 'running'
    sampleRate = 44100
    destination = {}
    onstatechange: (() => void) | null = null
    constructor() {
      made.push(this)
    }
    resume = () => Promise.resolve()
    close = () => {
      this.state = 'closed'
      return Promise.resolve()
    }
    gains: { gain: { value: number } }[] = []
    createGain = () => {
      const g = {
        gain: {
          value: 1,
          setValueAtTime: () => {},
          linearRampToValueAtTime: () => {},
          exponentialRampToValueAtTime: () => {},
        },
        connect: (node: unknown) => node,
      }
      this.gains.push(g)
      return g
    }
    createOscillator = () => ({
      type: 'sine',
      frequency: { setValueAtTime: () => {} },
      connect: (node: unknown) => node,
      start: () => {},
      stop: () => {},
    })
    currentTime = 0
    createBuffer = () => ({})
    createBufferSource = () => ({ connect: () => {}, start: () => {} })
  }
  beforeEach(() => {
    made = []
    vi.stubGlobal('AudioContext', FakeContext)
    vi.stubGlobal('fetch', () => Promise.reject(new Error('offline')))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('keeps one context while the app is in use', () => {
    const engine = new AudioEngine()
    engine.unlock()
    engine.unlock()
    expect(made).toHaveLength(1)
  })
  it('makes a new context on the first tap after the app was in the background', () => {
    const engine = new AudioEngine()
    engine.unlock()
    engine.background()
    expect(made).toHaveLength(1)
    engine.unlock()
    expect(made).toHaveLength(2)
    expect(made[0].state).toBe('closed')
  })
  it('makes a new context after an interruption', () => {
    const engine = new AudioEngine()
    engine.unlock()
    made[0].state = 'interrupted'
    made[0].onstatechange?.()
    engine.unlock()
    expect(made).toHaveLength(2)
  })
  it('plays spoken words and sound effects at their own volume', () => {
    const engine = new AudioEngine()
    engine.setVolume('speech', 0.5)
    engine.setVolume('sfx', 1)
    engine.unlock()
    engine.sfx('tap')
    const [speech, sfx] = made[0].gains
    expect(speech.gain.value).toBeCloseTo(0.25)
    expect(sfx.gain.value).toBe(1)
    engine.setVolume('sfx', 0.2)
    expect(sfx.gain.value).toBeCloseTo(0.04)
    expect(engine.volume('sfx')).toBe(0.2)
  })
})
