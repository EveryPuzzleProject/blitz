import sys
from PIL import Image, ImageOps
# crop.py src out x0 y0 x1 y1 scale [autocontrast]
src, out = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = map(int, sys.argv[3:7]); s = float(sys.argv[7])
im = Image.open(src).convert("L").crop((x0, y0, x1, y1))
im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
if len(sys.argv) > 8: im = ImageOps.autocontrast(im, cutoff=1)
im.save(out)
print(im.size)
