"""Puts transparent renders on a flat sky-like background and builds a contact sheet."""
import sys, glob, os
from PIL import Image
src = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(src, "sheet.jpg")
ims = []
for f in sorted(glob.glob(os.path.join(src, "*.png"))):
    im = Image.open(f).convert("RGBA")
    bg = Image.new("RGBA", im.size, (196, 214, 232, 255))
    bg.alpha_composite(im)
    bg.convert("RGB").save(f[:-4] + ".jpg", quality=90)
    ims.append(bg.convert("RGB"))
if ims:
    H = 700
    th = [i.resize((int(i.width * H / i.height), H)) for i in ims]
    sheet = Image.new("RGB", (sum(t.width for t in th), H), "white")
    x = 0
    for t in th:
        sheet.paste(t, (x, 0)); x += t.width
    sheet.save(out, quality=88)
