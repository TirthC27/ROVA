"""Side-by-side visual comparison: LEFT approved reference, RIGHT running-app screenshot.

Usage (from the repo root):
  uv run --with pillow python android/scripts/compare.py <reference.png> <screenshot.png> <out.png> \
      [--crop x0,y0,x1,y1] [--title "text"]

--crop selects one phone from a multi-screen reference board (pixel box in the reference image).
Both panels are scaled to the same height without distortion (aspect ratio kept). Reference
files are only read, never modified.
"""
import argparse
from PIL import Image, ImageDraw, ImageFont

H = 1600
PAD = 24
BAR = 56


def load(path, crop=None):
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(tuple(int(v) for v in crop.split(",")))
    w = round(im.width * H / im.height)
    return im.resize((w, H), Image.LANCZOS)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("reference")
    p.add_argument("screenshot")
    p.add_argument("out")
    p.add_argument("--crop")
    p.add_argument("--title", default="")
    a = p.parse_args()
    left, right = load(a.reference, a.crop), load(a.screenshot)
    W = left.width + right.width + PAD * 3
    canvas = Image.new("RGB", (W, H + BAR + PAD * 2), (236, 236, 236))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    draw.text((PAD, 14), "REFERENCE (approved)", fill=(40, 40, 40), font=font)
    draw.text((left.width + PAD * 2, 14), "RUNNING APP (adb screencap)", fill=(40, 40, 40), font=font)
    if a.title:
        tw = draw.textlength(a.title, font=font)
        draw.text((W - tw - PAD, 14), a.title, fill=(110, 110, 110), font=font)
    canvas.paste(left, (PAD, BAR + PAD))
    canvas.paste(right, (left.width + PAD * 2, BAR + PAD))
    canvas.save(a.out, optimize=True)
    print(a.out, canvas.size)


if __name__ == "__main__":
    main()
