"""Puts characters side by side at one scale (all 'lineup' renders share one orthographic camera)."""
import os, sys
from PIL import Image, ImageDraw


def lineup(pngs, out, labels=None, bg="#d9dde3", margin=18):
    ims = []
    for i, f in enumerate(pngs):
        im = Image.open(f).convert("RGBA")
        bb = im.getchannel("A").getbbox()
        if not bb:
            continue
        x0, x1 = max(0, bb[0] - margin), min(im.width, bb[2] + margin)
        ims.append((im.crop((x0, 0, x1, im.height)), labels[i] if labels else ""))
    W = sum(i.width for i, _ in ims); H = ims[0][0].height + (30 if labels else 0)
    sheet = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(sheet)
    x = 0
    gy = ims[0][0].height - int(ims[0][0].height * 0.0)
    for im, lab in ims:
        sheet.paste(im, (x, 0), im)
        if lab:
            dr.text((x + 6, H - 24), lab, fill="#333")
        x += im.width
    sheet.save(out)
    return out


if __name__ == "__main__":
    lineup(sys.argv[2:], sys.argv[1])
