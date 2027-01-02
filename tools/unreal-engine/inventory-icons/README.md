# Unreal inventory icons

The basketball, hand, apple, pear, orange, banana, flashlight, bread, baguette, plate, glass-of-milk, kitchen knife, cheese, cucumber, butter, egg, hot dog, pea pod, ice cream, screwdriver,
pizza, dumpling, fish, shark, oyster (the blue mussel, #2969), crossed-swords, bow-and-arrow, trident and pistol graphics are from
[Twemoji v16.0.1](https://github.com/jdecked/twemoji/tree/v16.0.1/assets/72x72).
Copyright Twitter, Inc. and the Twemoji contributors. Licensed under
[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).
Those PNGs are unmodified.

The artist palette (spray cans), wastebasket (tied rubbish bag), hot beverage (coffee cup), cooking (fried egg), fried shrimp (fish
finger), poultry leg (chicken piece), soft ice cream (ice cream cone), French fries and popcorn graphics (#3097), and the spoon (the
sandbox's spade), broom (rake), bucket, star (mould) and worm graphics (#3581), are the same
project's SVG files, from the npm package [@twemoji/svg 15.0.0](https://www.npmjs.com/package/@twemoji/svg/v/15.0.0), rendered
unchanged at 72 x 72 pixels with a transparent ground. The graphics keep their CC BY 4.0 licence; the package itself is MIT.

`tests/plain_words_test.py` checks that every icon a carry item names has its picture here. The attribution shipped with the
game is in `notices.mjs`. Unreal imports them as UI textures and scales them to fit each inventory place.
