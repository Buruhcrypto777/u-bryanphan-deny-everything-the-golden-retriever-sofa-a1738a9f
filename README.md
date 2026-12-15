# Deny Everything: The Golden Retriever Sofa Cushion Contest

[![make.fun](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg?utm_source=github&utm_medium=readme)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/Buruhcrypto777/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/rank.svg?utm_source=github&utm_medium=readme)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/Buruhcrypto777/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/reward.svg?utm_source=github&utm_medium=readme)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

An editorial cartoon with no caption, because the dog's face is the caption.

A golden retriever sits bolt upright, chest out and front paws planted
side by side, in the exact centre of a teal sofa whose middle cushion
has exploded. Behind him a jagged blast of white stuffing radiates
outward; torn fabric flaps peel back along a ripped dashed seam, one
loose thread curling away. Fluff hangs in the air, piles up on the sofa
arms and the surviving cushions, drifts across the rug — and sits,
unnoticed, on top of his head and one ear. His eyes are half-lidded and
sliding sideways, one brow raised, mouth hooked into a small smirk: the
unshakeable calm of a dog who is certain nothing happened. Even the
picture frame on the wall hangs crooked. He does not.

## How it is made

`main.py` is pure Python standard library — no Pillow, no numpy, no
image assets, no fonts. A tiny scanline polygon rasteriser draws the
cartoon from hand-placed primitives (ellipses, rotated ellipses,
rounded rectangles, starbursts, thick polylines, and cloud clusters of
circles for the stuffing) onto a 2x supersampled buffer, box-downsamples
it to 1024x1024 for clean anti-aliased edges, and encodes the PNG by
hand with `zlib` and `struct`. The output is fully deterministic: two
runs produce byte-identical files.

## Run it

```sh
python3 main.py            # writes /output/entry.png
OUTPUT_DIR=. python3 main.py   # or choose the output directory
```

The result is a 1024x1024 PNG, well under 1 MiB.

Built for the make.fun bounty:
https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f

https://make.fun/r/1dmvtzwc
