# Brewed to Perfection — A Sleepy Owl

A tiny, very sleepy owl barista in a cozy morning cafe pours steamed milk
into an oversized ceramic mug — and produces a gloriously crooked latte
heart: one huge lobe, one small droopy lobe, and a tip bent sideways.

The whole illustration is procedural, drawn with a small pure-stdlib
rasterizer (supersampled 2x, then box-downscaled for smooth edges).

## Run

```sh
python3 main.py
```

Writes a 1024x1024 PNG to `/output/entry.png`
(override the destination with the `OUTPUT_PATH` environment variable).
No dependencies beyond the Python 3 standard library.
