import { ages, bodyOf, breeds, partsOf } from './cat-body.js'
import { hideSteps } from './four-legs-skin.js'
import { never } from './steps.js'

export { details, jointNames } from './four-legs-skin.js'

/** The skin of a breed of cat in plain numbers, as `hideSteps` describes. Nothing here needs Three.js, so a worker can do it. */
export function* catSkinSteps({ breed, age = 'adult', detail = 'full' }, spent = never) {
  if (!Object.hasOwn(breeds, breed)) throw RangeError('Unknown breed: ' + breed)
  if (!Object.hasOwn(ages, age)) throw RangeError('Unknown age: ' + age)
  return { breed, age, ...yield* hideSteps({ partsOf }, bodyOf({ breed, age }), detail, spent) }
}
