# -*- coding: utf-8 -*-
"""Crop a template from a screenshot.

Example:
    python tools/crop_template.py --image shot.png --box 207,1380,347,1520 --out assets/templates/target_银币.png
"""
from __future__ import print_function

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def parse_box(text):
    parts = [int(v.strip()) for v in text.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("box 格式应为 x1,y1,x2,y2")
    return tuple(parts)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--image", required=True)
    p.add_argument("--box", required=True, type=parse_box)
    p.add_argument("--out", required=True)
    p.add_argument("--preview", default=None, help="可选：在原图上画框并保存预览")
    args = p.parse_args()

    src = Path(args.image)
    im = Image.open(str(src)).convert("RGB")
    x1, y1, x2, y2 = args.box
    crop = im.crop((x1, y1, x2, y2))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    crop.save(str(out))
    print("saved %s  size=%s  box=%s" % (out, crop.size, args.box))

    if args.preview:
        preview = im.copy()
        d = ImageDraw.Draw(preview)
        d.rectangle([x1, y1, x2, y2], outline=(255, 0, 0), width=4)
        preview.save(str(args.preview))
        print("preview %s" % args.preview)


if __name__ == "__main__":
    main()
