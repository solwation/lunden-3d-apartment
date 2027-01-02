import { reshapes, shapeVoiceSteps, voiceRecipe, voiceRoom } from './voice-shape.js'

// Plays recorded lines in a room, one turn each, and says how far the mouth is open. It knows nothing of who speaks or
// what is said: the host names a clip, where it comes from and where it is to be heard.

/** What a mouth follows: the loudness of the next `window` seconds, `gain` times over. */
const mouth = { window: .04, gain: 6 }
/** How a voice fades with distance, in metres, for an `AudioListener` in the same coordinates. */
const fading = { panningModel: 'HRTF', distanceModel: 'inverse', refDistance: 1.5, rolloffFactor: .35 }
// How fast a voice follows when it is moved, and how long it takes to go quiet when it is stopped, in seconds.
const follow = .025, hush = .03
// How long the browser is kept at a time while a take is being changed, in milliseconds.
const slice = 6

async function fetched(url, signal) {
  const response = await fetch(url, { signal })
  if (!response.ok) throw Error(`No voice at ${url}: ${response.status}`)
  return response.arrayBuffer()
}
const isBuffer = source => typeof source === 'object' && typeof source?.getChannelData === 'function'
const pause = () => new Promise(resolve => setTimeout(resolve, 0))

/**
 * A player for one AudioContext. `output` is where the voices go, by default the speakers, `limit` how many turns may run
 * at once, those still loading included, and `load` fetches a clip, `(url, signal) => Promise<ArrayBuffer>`.
 */
export function createVoicePlayer(context, { output = context.destination, limit = 4, load = fetched, space = {} } = {}) {
  if (!Number.isInteger(limit) || limit < 1) throw Error('limit must be a whole number from 1')
  const turns = new Set(), ringing = new Set(), rooms = new Map()
  let closed = false

  function roomBuffer(room) {
    if (!rooms.has(room)) {
      const { sides, level, seconds } = voiceRoom(context.sampleRate, room), buffer = context.createBuffer(2, sides[0].length, context.sampleRate)
      sides.forEach((side, i) => buffer.copyToChannel(side, i))
      rooms.set(room, { buffer, level, seconds })
    }
    return rooms.get(room)
  }

  /** The take as it is to be heard. The same buffer comes back if nothing is to be changed but the room. */
  async function prepare(source, settings = {}, signal) {
    const recipe = voiceRecipe(settings)
    signal?.throwIfAborted()
    let take = source
    if (!isBuffer(source)) {
      const bytes = await load(source, signal)
      signal?.throwIfAborted()
      take = await context.decodeAudioData(bytes)
      signal?.throwIfAborted()
    }
    if (!reshapes(recipe)) return take
    const mono = take.getChannelData(0).slice()
    for (let c = 1; c < take.numberOfChannels; c++) take.getChannelData(c).forEach((x, i) => { mono[i] += (x - mono[i]) / (c + 1) })
    let until = performance.now() + slice
    const steps = shapeVoiceSteps(mono, take.sampleRate, recipe, () => performance.now() > until)
    for (;;) {
      const { done, value } = steps.next()
      if (done) {
        const made = context.createBuffer(1, Math.max(1, value.length), take.sampleRate)
        made.copyToChannel(value, 0)
        return made
      }
      await pause()
      signal?.throwIfAborted()
      until = performance.now() + slice
    }
  }

  function panner(at) {
    if (!context.createPanner) return null
    const pan = context.createPanner()
    Object.assign(pan, fading, space)
    place(pan, at, 0)
    return pan
  }
  function place(pan, { x, y, z }, ease = follow) {
    if (!pan.positionX?.setTargetAtTime) return pan.setPosition(x, y, z)
    for (const [axis, value] of [[pan.positionX, x], [pan.positionY, y], [pan.positionZ, z]]) {
      if (ease) axis.setTargetAtTime(value, context.currentTime, ease)
      else axis.value = value
    }
  }

  /**
   * One line. `source` is a URL or an AudioBuffer. A buffer that is not to be changed starts at once, in this very call.
   * Options are the settings of `voiceSettings` and
   * - `position`: where it is heard, `{x, y, z}` in metres. Without one it is in both ears alike,
   * - `output`: another way out for this turn,
   * - `rate`: as a tape run faster, pitch, size and pace together and free of cost, from 0.5 to 2,
   * - `signal`: an AbortSignal that stops it,
   * - `replace`: whether the oldest turn gives way when `limit` is reached. Otherwise this one is refused.
   */
  function play(source, { position, output: out = output, rate = 1, signal, replace = false, ...settings } = {}) {
    const recipe = voiceRecipe(settings)
    if (!(rate >= .5 && rate <= 2)) throw Error('rate must be from 0.5 to 2')
    const cancel = new AbortController()
    let at = position, state = 'loading', error, voice, finish
    const turn = {
      /** Settles once, and never fails: `ended`, `stopped`, `failed` (see `error`) or `refused`. */
      ended: new Promise(resolve => { finish = resolve }),
      /** `loading`, `playing`, or how it ended. */
      get state() { return state },
      get error() { return error },
      /** How far the mouth is open now, 0 to 1, for `speech` of a live face. */
      speech() {
        if (state !== 'playing' || context.state !== 'running') return 0
        const { samples, start, hz } = voice, first = Math.max(0, Math.floor((context.currentTime - start) * hz))
        const end = Math.min(samples.length, first + Math.round(mouth.window * hz))
        let energy = 0
        for (let i = first; i < end; i++) energy += samples[i] ** 2
        return end > first ? Math.min(1, mouth.gain * Math.sqrt(energy / (end - first))) : 0
      },
      /** To another place, smoothly. Also while it loads. */
      move(to) {
        at = to
        if (voice?.pan) place(voice.pan, to)
      },
      /** Quiet within a few hundredths of a second, its room too. */
      stop() { over('stopped') }
    }
    const aborted = () => over('stopped')

    function over(how) {
      if (state === 'loading' || state === 'playing') {
        state = how
        turns.delete(turn)
        signal?.removeEventListener('abort', aborted)
        cancel.abort()
        finish(how)
      } else if (how !== 'stopped') return
      if (voice) how === 'stopped' || how === 'failed' ? voice.cut() : voice.ring()
    }

    function start(take) {
      const now = context.currentTime, node = context.createBufferSource(), level = context.createGain(), parts = [node, level]
      let gone = false, tail
      const clear = () => {
        if (gone) return
        gone = true
        clearTimeout(tail)
        ringing.delete(turn)
        for (const part of parts) part.disconnect()
      }
      // Known from here on, so that a failure halfway leaves nothing connected.
      voice = {
        // Starting a buffer may take its samples away from the page.
        samples: take.getChannelData(0).slice(), start: now, hz: take.sampleRate * rate, pan: null,
        ring() {
          if (!recipe.room) return clear()
          ringing.add(turn)
          tail = setTimeout(clear, rooms.get(recipe.room).seconds * 1000 + 100)
        },
        cut() {
          if (gone) return
          // A context that stands still never comes to the end of a fade.
          if (context.state !== 'running') return clear()
          const t = context.currentTime
          for (const gain of fades) {
            gain.setValueAtTime(gain.value, t)
            gain.linearRampToValueAtTime(0, t + hush)
          }
          try { node.stop(t + hush) } catch { /* not started, or over */ }
          clearTimeout(tail)
          tail = setTimeout(clear, hush * 1000 + 50)
        }
      }
      const fades = [level.gain]
      node.buffer = take
      if (rate !== 1) node.playbackRate.value = rate
      node.connect(level)
      const pan = at && panner(at)
      if (pan) { parts.push(pan); level.connect(pan); pan.connect(out); voice.pan = pan } else level.connect(out)
      if (recipe.room) {
        // The walls answer from everywhere, so this does not pass the panner.
        const { buffer, level: wet } = roomBuffer(recipe.room), walls = context.createConvolver(), send = context.createGain()
        parts.push(walls, send)
        fades.push(send.gain)
        walls.normalize = false
        walls.buffer = buffer
        send.gain.value = wet
        node.connect(walls)
        walls.connect(send)
        send.connect(out)
      }
      node.onended = () => over('ended')
      node.start()
      state = 'playing'
    }
    const fail = reason => {
      if (state !== 'loading' && state !== 'playing') return
      error = reason
      over('failed')
    }

    if (!closed && !signal?.aborted && turns.size >= limit && replace) turns.values().next().value.stop()
    if (closed || turns.size >= limit) {
      state = 'refused'
      finish(state)
      return turn
    }
    turns.add(turn)
    if (signal?.aborted) { over('stopped'); return turn }
    signal?.addEventListener('abort', aborted, { once: true })
    if (isBuffer(source) && !reshapes(recipe)) {
      try { start(source) } catch (reason) { fail(reason) }
    } else prepare(source, settings, cancel.signal).then(take => { if (state === 'loading') start(take) }).catch(fail)
    return turn
  }

  function stop() {
    for (const turn of [...turns, ...ringing]) turn.stop()
  }
  return {
    play, prepare, stop,
    /** How many turns are under way, those still loading included. */
    get size() { return turns.size },
    /** Stops everything, and plays nothing more. The context is the host's own to close. */
    close() {
      closed = true
      stop()
      rooms.clear()
    }
  }
}
