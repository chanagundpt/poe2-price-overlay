"""Draws the icons in src/: python make_icons.py. An own design in the mood of the game: a dark medallion, worn gold and an ember gem."""
import pathlib

from PIL import Image, ImageDraw, ImageFilter

SIZES = 16, 20, 24, 32, 40, 48, 64, 256
SRC = pathlib.Path(__file__).parent / 'src'
DOTS = {'icon': None, 'on': ('#3dff7c', '#0f7a35'), 'off': ('#ff4a3d', '#8a120b')}


def draw(size, dot):
    n = 1024
    im = Image.new('RGBA', (n, n))
    d = ImageDraw.Draw(im)
    small = size < 32       # fine lines turn to mud in a small icon
    rim = 110 if small else 74

    def disc(r, colour, x=512, y=512):
        d.ellipse((x - r, y - r, x + r, y + r), fill=colour)

    disc(508, '#1a0f08')
    for i in range(rim):    # gold, lit from the outside in
        k = 1 - abs(i / rim - .35)
        disc(494 - i, (int(214 * k + 20), int(164 * k + 12), int(78 * k + 4)))
    disc(494 - rim, '#140b0c')
    if not small:
        disc(388, '#6b4a1e')
        disc(376, '#1c0e10')
        for x, y in ((512, 62), (512, 962), (62, 512), (962, 512)):     # studs
            disc(46, '#2a1809', x, y)
            disc(34, '#f0c766', x, y)
    glow = Image.new('RGBA', (n, n))
    ImageDraw.Draw(glow).ellipse((262, 262, 762, 762), fill=(255, 90, 20, 170))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(70)))
    w, h = (290, 360) if small else (232, 318)
    top, right, low, left, mid = (512, 512 - h), (512 + w, 512), (512, 512 + h), (512 - w, 512), (512, 512)
    for points, colour in (((top, left, mid), '#ffd87a'), ((top, right, mid), '#ff9a2e'), ((low, left, mid), '#d9481a'), ((low, right, mid), '#8f1d10')):
        d.polygon(points, fill=colour)
    d.line((top, right, low, left, top), fill='#fff0b8', width=20, joint='curve')
    if dot:
        x = y = 1024 - 270
        disc(268, '#0a0608', x, y)
        disc(212, dot[1], x, y)
        disc(190, dot[0], x, y)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == '__main__':
    for name, dot in DOTS.items():
        images = [draw(s, dot) for s in SIZES]
        images[-1].save(SRC / f'{name}.ico', sizes=[(s, s) for s in SIZES], append_images=images[:-1])
