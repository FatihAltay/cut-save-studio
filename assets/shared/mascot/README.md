# Mascot art

Pet Cats Pack by LuizMelo, https://luizmelo.itch.io/pet-cat-pack
License: Creative Commons Zero (CC0), see LICENSE.txt. Credit is not required;
it is given here and in the app's About text with thanks.

Files are the original frames (50 x 50 px cells in a horizontal strip), renamed
to lower case without spaces. The pixels are not edited: the app only crops,
scales (nearest-neighbour) and mirrors them. The user picks one of the six cats.

## Sounds

`sounds/*.wav`: "Cat Purr & Meow" by Kerzoven (a real cat, recorded by the
author), https://opengameart.org/content/cat-purr-meow
License: Creative Commons Zero (CC0). One of the four meows plays at random
when the cat is clicked.

`sounds/purr/*.wav`: the two purr loops of the same Kerzoven pack (CC0);
a few seconds play when the cat is petted (right click).

`sounds/snore/snore-1..3.wav`, attribution as given by the author:

Cat Pur Purring Snoring Sleeping Beautiful Real Sounds Of My Kitty by DudeAwesome -- https://freesound.org/s/790281/ -- License: Attribution 4.0

(https://creativecommons.org/licenses/by/4.0/). Changes: three 6-second
excerpts (from 18 s, 27 s and 38 s), processed as below, converted from
96 kHz stereo FLAC to 44.1 kHz mono WAV. One plays
now and then while the cat sleeps and the app is the active window.

## Processing (all sounds)

The owner found the recordings too loud and too obviously a microphone take,
so every file is processed by development/process_mascot_sounds.py from the
original downloads: noise reduction, high-pass and low-pass filtering, a
compressor (more even level), loudness normalisation (meows -32 LUFS, purrs
-36, snores -38; peaks below -14 dBFS) and short fades. The originals are kept
outside the repository with the delivery evidence.
