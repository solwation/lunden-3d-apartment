import { Gunzip } from 'three/addons/libs/fflate.module.js'

/** The bytes of a gzipped base64 text, in steps as in steps.js. */
export function* unpack(text, spent) {
  const found = [], stream = new Gunzip(piece => { found.push(piece) }), chunk = 8192 // Four letters are three bytes.
  for (let i = 0; i < text.length; i += chunk) {
    if (spent()) yield
    stream.push(Uint8Array.from(atob(text.slice(i, i + chunk)), letter => letter.charCodeAt(0)), i + chunk >= text.length)
  }
  if (spent()) yield
  const out = new Uint8Array(found.reduce((sum, piece) => sum + piece.length, 0))
  let at = 0
  for (const piece of found) { out.set(piece, at); at += piece.length }
  return out
}
