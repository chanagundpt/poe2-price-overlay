"""The control window: glass cards drawn with Pillow, liquid capsules and soft fades. Knows nothing about prices or the game."""
import ctypes
import functools
import math
import sys
import time
import tkinter as tk

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

W, H = 440, 640         # at 100 % display scale; everything is multiplied by the scale of the screen
TOP, LOW = (26, 21, 26), (13, 11, 16)       # plain dark background, a little lighter at the top
INK, TEXT, DIM = (24, 18, 20), (240, 236, 226), (160, 152, 148)
GOLD, GREEN, RED = (255, 206, 104), (111, 208, 140), (255, 116, 98)
FONT = 'Segoe UI'
FLOW, FADE = 1.1, .8        # s: a capsule flowing to the next choice; colours of text following it
TABS = 'ราคา', 'วิธีใช้และความปลอดภัย'
HEAD, SWITCH, TAB, BODY = (18, 18, 404, 84), (18, 114, 404, 46), (18, 172, 404, 38), (18, 222, 404, 334)
LEAGUE, STAT, FIND = (34, 262, 372, 40), (34, 314, 372, 76), (34, 426, 372, 40)
REFRESH, VERSION = (276, 332, 114, 38), (18, 570, 404, 36)
ROWS = 3


def bezier(x1, y1, x2, y2):
    """The CSS cubic-bezier() timing function."""
    def at(a, b, t):
        return 3 * a * t * (1 - t) ** 2 + 3 * b * t * t * (1 - t) + t ** 3

    def ease(x):
        lo, hi = 0, 1
        for _ in range(18):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if at(x1, x2, mid) < x else (lo, mid)
        return at(y1, y2, lo) if 0 < x < 1 else float(x >= 1)
    return ease


SOFT, LIQUID = bezier(.16, 1, .3, 1), bezier(.45, .05, .25, 1)


def mix(a, b, t):
    return tuple(round(p + (q - p) * t) for p, q in zip(a, b))


def colour(rgb):
    return '#%02x%02x%02x' % tuple(rgb[:3])


@functools.lru_cache(64)
def rounded(w, h, r, inset=0):
    """Smooth mask of a rounded box."""
    big = Image.new('L', (w * 4, h * 4))
    i = inset * 4
    ImageDraw.Draw(big).rounded_rectangle((i, i, w * 4 - 1 - i, h * 4 - 1 - i), max(0, min(r, h / 2, w / 2) * 4 - i), fill=255)
    return big.resize((w, h), Image.BOX)


@functools.lru_cache(64)
def ramp(w, h, top, low):
    """Grey that goes from `top` to `low`."""
    return Image.linear_gradient('L').resize((w, h)).point([round(top + (low - top) * i / 255) for i in range(256)])


def glass(w, h, r, fill=(255, 255, 255), top=26, low=10, edge=GOLD, line=62, px=1):
    """A see-through box: light from above, a thin gold rim and a bright upper edge."""
    mask = rounded(w, h, r)
    out = Image.new('RGBA', (w, h), (*fill, 0))
    out.putalpha(ImageChops.multiply(mask, ramp(w, h, top, low)))
    rim = ImageChops.subtract(mask, rounded(w, h, r, px))
    for rgb, a, b in ((edge, line, line // 3), ((255, 255, 255), 70, 0)):
        layer = Image.new('RGBA', (w, h), (*rgb, 0))
        layer.putalpha(ImageChops.multiply(rim, ramp(w, h, a, b)))
        out.alpha_composite(layer)
    return out


def capsule(w, h, rgb, px=1):
    """The solid capsule behind the chosen button."""
    mask = rounded(w, h, h)
    out = Image.composite(Image.new('RGB', (w, h), mix(rgb, (255, 255, 255), .22)), Image.new('RGB', (w, h), mix(rgb, INK, .12)), ramp(w, h, 255, 0)).convert('RGBA')
    out.putalpha(mask)
    shine = Image.new('RGBA', (w, h), (255, 255, 255, 0))
    shine.putalpha(ImageChops.multiply(ImageChops.subtract(mask, rounded(w, h, h, px)), ramp(w, h, 190, 0)))
    out.alpha_composite(shine)
    return out


def still():
    """The player turned animations off in Windows."""
    if sys.platform != 'win32':
        return False
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)      # SPI_GETCLIENTAREAANIMATION
    return not on.value


class Panel:
    def __init__(self, root, icon, number_font, on_switch, on_league, on_refresh, on_version):
        self.root = root
        self.k = max(.8, min(root.winfo_fpixels('1i') / 96, (root.winfo_screenheight() - 100) / H))     # never higher than the screen
        self.number_font = number_font
        self.ticking = False
        self.areas = []         # buttons, see touch()
        self.moves = {}         # running animations {name: (start, seconds, ease, step)}
        self.images = {}        # canvas items do not keep their picture alive
        self.texts = {}         # {item: [colour, tab or None, how visible 0-1]}
        self.now = {}           # last values given to set()
        self.tab, self.busy, self.level = 0, False, {}
        w, h = self.px(W), self.px(H)
        root.configure(bg=colour(LOW))
        root.resizable(False, False)
        if sys.platform == 'win32':     # dark title bar
            root.update_idletasks()
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(ctypes.windll.user32.GetParent(root.winfo_id())), 20, ctypes.byref(ctypes.c_int(1)), 4)
        c = self.c = tk.Canvas(root, width=w, height=h, bg=colour(LOW), highlightthickness=0, bd=0)
        c.pack()
        self.backs = [self.backdrop(i, icon) for i in range(2)]
        self.back = self.backs[0]
        self.picture('back', 0, 0, self.back)
        self.picture('light', 0, 0, Image.new('RGBA', (1, 1)))

        self.dots = {rgb: [self.dot(rgb, i / 11) for i in range(12)] for rgb in (GREEN, RED)}
        self.picture('dot', 384, 36, self.dots[RED][0], centre=True)
        self.head = self.text(100, 47, 19, TEXT, bold=True)
        self.sub = self.text(100, 76, 13, DIM)

        self.pills = {}
        for name, box, words, call in (('switch', SWITCH, ('เปิดใช้งาน', 'ปิด'), lambda i: i == self.pills['switch']['at'] or on_switch()), ('tab', TAB, TABS, self.go)):
            x, y, bw, bh = box
            shares = (.5, .5) if name == 'switch' else (.32, .68)
            segments, left = [], x + 4
            for s in shares:
                segments.append((left, y + 4, (bw - 8) * s, bh - 8))
                left += (bw - 8) * s
            self.pills[name] = {'segments': segments, 'at': 0, 'rgb': GREEN if name == 'switch' else (240, 226, 196)}
            self.picture(name, 0, 0, Image.new('RGBA', (1, 1)))
            self.pills[name]['labels'] = [self.text(sx + sw / 2, sy + sh / 2, 15 if name == 'switch' else 13, INK if i == 0 else DIM, bold=True, anchor='center', value=word)
                                          for i, ((sx, sy, sw, sh), word) in enumerate(zip(segments, words))]
            for i, s in enumerate(segments):
                self.touch(s, lambda i=i, call=call: call(i))
            self.pill(name, *segments[0])

        self.text(38, 246, 13, DIM, tab=0, value='ลีก')
        self.league = self.text(50, 282, 14, TEXT, tab=0)
        self.text(388, 281, 13, GOLD, tab=0, anchor='center', value='▾')
        self.text(50, 332, 13, DIM, tab=0, value='1 Divine Orb')
        self.divine = self.text(50, 354, 24, GOLD, tab=0, font=number_font)
        self.time = self.text(50, 377, 12, DIM, tab=0)
        self.text(38, 409, 13, DIM, tab=0, value='ค้นหาราคา (พิมพ์ชื่อภาษาอังกฤษบางส่วน)')
        self.rows = [(self.text(50, 486 + i * 24, 14, TEXT, tab=0), self.text(390, 486 + i * 24, 16, GOLD, tab=0, anchor='e', font=number_font)) for i in range(ROWS)]
        self.menu = tk.Menu(root, tearoff=False, bg=colour((32, 26, 30)), fg=colour(TEXT), activebackground=colour(GOLD), activeforeground=colour(INK), bd=0, font=(FONT, -self.px(14)))
        self.on_league = on_league
        self.touch(LEAGUE, self.choose, tab=0, hover=True, r=20)
        self.find = tk.Entry(root, font=(FONT, -self.px(15)), relief='flat', bd=0, highlightthickness=0, insertbackground=colour(GOLD), insertwidth=2)
        self.entry = c.create_window(self.px(52), self.px(FIND[1] + 20), window=self.find, anchor='w', width=self.px(330), height=self.px(24))
        self.picture('focus', FIND[0] - 4, FIND[1] - 4, Image.new('RGBA', (1, 1)))
        self.find.bind('<FocusIn>', lambda e: self.glow('focus', 1))
        self.find.bind('<FocusOut>', lambda e: self.glow('focus', 0))

        self.steps = []
        y = 250
        for number, words in (('1', 'ตั้งค่าจอในเกมเป็น "วินโดว์แบบเต็มจอ"\n(Windowed Fullscreen) ไม่ใช่ Fullscreen'),
                              ('2', 'กด F1 ในเกม ราคาไอเทมบนจอจะขึ้น 10 วินาที'), ('3', 'ชี้ไอเทมแล้วกด Ctrl+C เพื่อดูราคาชิ้นนั้น')):
            two = '\n' in words
            self.text(52, y + (10 if two else 0), 22, GOLD, tab=1, anchor='center', font=number_font, value=number)
            self.text(74, y + (10 if two else 0), 13, TEXT, tab=1, value=words)
            y += 52 if two else 32
        self.text(38, 384, 13, DIM, tab=1, value='ความปลอดภัย')
        for i, words in enumerate(('ไม่มีการล็อกอิน ไม่ขอรหัสผ่านหรือข้อมูลบัญชี', 'อ่านจอเฉพาะตอนคุณกด F1 ครั้งละ 1 ภาพ', 'อ่านข้อความที่คัดลอก เฉพาะตอนกด Ctrl+C ในเกม',
                                   'ไม่อ่านหน่วยความจำเกม ไม่แก้ไฟล์เกม', 'ไม่กดปุ่มหรือคลิกแทนผู้เล่น')):
            self.text(52, 412 + i * 26, 13, GREEN, tab=1, anchor='center', value='✓')
            self.text(74, 412 + i * 26, 13, TEXT, tab=1, value=words)

        self.buttons = {}
        for name, box, size, tab, call in (('refresh', REFRESH, 13, 0, on_refresh), ('version', VERSION, 13, None, on_version)):
            x, y, bw, bh = box
            self.picture(name, x, y, Image.new('RGBA', (1, 1)))
            self.buttons[name] = {'box': box, 'tab': tab, 'kind': None, 'on': True, 'label': self.text(x + bw / 2, y + bh / 2, size, TEXT, tab=tab, anchor='center')}
            self.touch(box, lambda n=name, call=call: self.press(n, call), tab=tab, hover=True, r=20)
        self.text(W / 2, 622, 12, DIM, anchor='center', value='ราคาจาก poe2scout.com · ไม่เกี่ยวข้องกับ Grinding Gear Games')
        for event in ('<Motion>', '<Leave>'):
            c.bind(event, self.follow)
            c.bind(event, self.hover, add=True)
        c.bind('<ButtonRelease-1>', self.click)
        c.bind('<Button-1>', lambda e: root.focus_set(), add=True)
        self.home = {item: c.coords(item) for item in self.texts}
        self.under()
        self.paint()
        self.beat()

    # ---- drawing

    def px(self, n):
        return round(n * self.k)

    def backdrop(self, tab, icon):
        """Everything that never moves, for one tab."""
        w, h = self.px(W), self.px(H)
        im = Image.composite(Image.new('RGB', (w, h), TOP), Image.new('RGB', (w, h), LOW), ramp(w, h, 255, 0)).convert('RGBA')
        boxes = [(HEAD, 20, 30, 12, 80), (SWITCH, 23, 6, 14, 40), (TAB, 19, 6, 14, 34), (BODY, 20, 26, 10, 70)]
        shadow = Image.new('L', (w, h))
        for (x, y, bw, bh), r, *_ in boxes:
            ImageDraw.Draw(shadow).rounded_rectangle((self.px(x), self.px(y + 6), self.px(x + bw), self.px(y + bh + 6)), self.px(r), fill=110)
        dark = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        dark.putalpha(shadow.filter(ImageFilter.GaussianBlur(self.px(9))))
        im.alpha_composite(dark)
        if tab == 0:
            boxes += [(LEAGUE, 20, 22, 12, 60), (STAT, 16, 20, 8, 46), (FIND, 20, 10, 16, 60)]
        for (x, y, bw, bh), r, top, low, line in boxes:
            im.alpha_composite(glass(self.px(bw), self.px(bh), self.px(r), top=top, low=low, line=line, px=max(1, round(self.k))), (self.px(x), self.px(y)))
        if tab == 1:
            d = ImageDraw.Draw(im)
            d.line((self.px(38), self.px(366), self.px(402), self.px(366)), fill=(92, 74, 48, 255), width=max(1, round(self.k)))
        with Image.open(icon) as ic:
            size = self.px(54)
            im.alpha_composite(ic.convert('RGBA').resize((size, size), Image.LANCZOS), (self.px(32), self.px(33)))
        return im.convert('RGB')

    def dot(self, rgb, level):
        """The status light at one moment of its slow breath."""
        n = self.px(40) * 2
        im = Image.new('RGBA', (n, n), (*rgb, 0))
        glow, core, c = Image.new('L', (n, n)), Image.new('L', (n, n)), n / 2
        r = n * (.15 + .07 * level)
        ImageDraw.Draw(glow).ellipse((c - r, c - r, c + r, c + r), fill=round(150 - 60 * level))
        r = n * .125
        ImageDraw.Draw(core).ellipse((c - r, c - r, c + r, c + r), fill=255)
        im.putalpha(ImageChops.lighter(glow.filter(ImageFilter.GaussianBlur(n * .06)), core))
        return ImageTk.PhotoImage(im.resize((n // 2, n // 2), Image.LANCZOS))

    def picture(self, name, x, y, im, centre=False):
        """Show or replace a named picture; x and y at 100 %."""
        photo = im if isinstance(im, ImageTk.PhotoImage) else ImageTk.PhotoImage(im)
        if name not in self.images:
            self.c.create_image(0, 0, image=photo, anchor='center' if centre else 'nw', tags=('p-' + name,))
        self.images[name] = photo
        self.c.itemconfigure('p-' + name, image=photo)
        self.c.coords('p-' + name, self.px(x), self.px(y))

    def text(self, x, y, size, rgb, tab=None, bold=False, anchor='w', font=None, value=''):
        item = self.c.create_text(self.px(x), self.px(y), text=value, anchor=anchor, font=(font or FONT, -self.px(size), 'bold' if bold or font else 'normal'))
        self.texts[item] = [rgb, tab, 1.0]
        return item

    def put(self, item, value=None, rgb=None):
        if value is not None and self.c.itemcget(item, 'text') != value:
            self.c.itemconfigure(item, text=value)
        if rgb and self.texts[item][0] != rgb:
            self.texts[item][0] = rgb
            self.tint(item)

    def tint(self, item):
        """Canvas text cannot be see-through, so it fades by taking the colour of the glass behind it."""
        rgb, tab, seen = self.texts[item]
        seen *= self.shown(tab)
        self.c.itemconfigure(item, fill=colour(mix(self.behind[item], rgb, seen)), state='normal' if seen > .01 else 'hidden')

    def shown(self, tab):
        return 1.0 if tab is None else self.level.get(tab, float(tab == self.tab))

    def under(self):
        w, h = self.back.size
        self.behind = {}
        for item in self.texts:
            x, y = self.c.coords(item)
            self.behind[item] = self.back.getpixel((min(w - 1, max(0, round(x))), min(h - 1, max(0, round(y)))))

    def paint(self):
        for item in self.texts:
            self.tint(item)
        seen, ground = self.shown(0), self.back.getpixel((self.px(200), self.px(FIND[1] + 20)))
        self.find.configure(bg=colour(ground), fg=colour(mix(ground, TEXT, seen)))
        self.c.itemconfigure(self.entry, state='normal' if seen > .01 else 'hidden')

    # ---- motion

    def move(self, name, seconds, step, ease=SOFT, wait=0, done=None):
        """Call step(0..1) for a while; a new move with the same name replaces the old one. No motion while the window is hidden."""
        if self.root.state() != 'normal' or still():
            self.moves.pop(name, None)
            step(1.0)
            return done and done()
        self.moves[name] = time.perf_counter() + wait, seconds, ease, step, done
        if not self.ticking:
            self.ticking = True
            self.root.after(1, self.tick)

    def tick(self):
        now = time.perf_counter()
        hidden = self.root.state() != 'normal'
        for name, move in list(self.moves.items()):
            start, seconds, ease, step, done = move
            t = 1.0 if hidden else (now - start) / seconds
            if t < 0:
                continue
            if t >= 1 and self.moves.get(name) is move:
                del self.moves[name]
            step(ease(min(1.0, t)))
            if t >= 1 and done:
                done()
        self.ticking = bool(self.moves)
        if self.moves:
            self.root.after(max(1, 15 - round((time.perf_counter() - now) * 1000)), self.tick)

    def beat(self):
        """The breathing status light stands still while hidden."""
        if self.root.state() == 'normal':
            t = time.perf_counter()
            rgb = GREEN if self.now.get('on') else RED
            level = 0 if still() else (1 - math.cos(t * 2 * math.pi / 2.8)) / 2
            self.c.itemconfigure('p-dot', image=self.dots[rgb][round(level * 11)])
        self.root.after(60, self.beat)

    def pill(self, name, x, y, w, h):
        im = capsule(max(2, self.px(w)), max(2, self.px(h)), self.pills[name]['rgb'], max(1, round(self.k)))
        self.picture(name, x, y, im)
        self.pills[name]['box'] = x, y, w, h

    def flow(self, name, to, rgb=None):
        """The capsule stretches over both buttons like a drop, then settles on the new one."""
        p = self.pills[name]
        if p['at'] == to:
            return
        p['at'] = to
        x0, y0, w0, h0 = p['box']
        x1, y1, w1, h1 = p['segments'][to]
        old, new = p['rgb'], rgb or p['rgb']
        left, right = min(x0, x1), max(x0 + w0, x1 + w1)
        frames = ((0, (x0, y0, w0, h0)), (.42, (left, y1 + h1 * .07, right - left, h1 * .86)), (.8, (x1 - w1 * .01, y1 + h1 * .015, w1 * 1.02, h1 * .97)), (1, (x1, y1, w1, h1)))

        def step(t):
            i = next(i for i in range(1, 4) if t <= frames[i][0] or i == 3)
            (a, one), (b, two) = frames[i - 1], frames[i]
            s = min(1, (t - a) / (b - a))
            p['rgb'] = mix(old, new, t)
            self.pill(name, *(m + (n - m) * s for m, n in zip(one, two)))
        self.move(name, FLOW, step, LIQUID)
        for i, item in enumerate(p['labels']):
            was, goal = self.texts[item][0], INK if i == to else DIM
            self.move(f'{name}-{i}', FADE, lambda t, item=item, was=was, goal=goal: self.put(item, rgb=mix(was, goal, t)), LIQUID, wait=.15)

    def go(self, to):
        """Change tab: one page dissolves into the other, nothing jumps."""
        if to == self.pills['tab']['at']:
            return
        self.flow('tab', to)
        start, was = self.back, dict(self.level) or {0: 1.0, 1: 0.0}
        self.tab = to
        self.root.focus_set()

        def step(t):
            # texts of the old page leave first, so two texts never lie on top of each other
            for tab in (0, 1):
                self.level[tab] = min(1, max(0, t * 2 - 1)) if tab == to else was.get(tab, 0) * max(0, 1 - t * 2)
            self.back = Image.blend(start, self.backs[to], t)
            self.picture('back', 0, 0, self.back)
            self.under()
            self.paint()
            for n, b in self.buttons.items():
                if b['tab'] is not None:
                    self.draw(n)
        self.move('page', .7, step, lambda t: t)

    def arrive(self):
        """The window opens: it fades in and the texts follow from top to bottom."""
        self.move('window', .45, lambda t: self.root.attributes('-alpha', t), SOFT)
        for item, (x, y) in self.home.items():
            if item in self.pills['switch']['labels'] + self.pills['tab']['labels'] or self.shown(self.texts[item][1]) < 1:
                continue

            def step(t, item=item, x=x, y=y):
                self.texts[item][2] = t
                self.c.coords(item, x, y + self.px(12) * (1 - t))
                self.tint(item)
            if self.root.state() == 'normal' and not still():
                step(0)
            self.move(f'in-{item}', 1.15, step, wait=.1 + y / self.px(H) * .5)
        if self.now.get('divine'):
            self.count(self.now['divine'])

    def count(self, value):
        self.move('count', 1.6, lambda t: self.put(self.divine, f'{value if t >= 1 else value * t:.1f} chaos'), lambda t: 1 - (1 - t) ** 4)

    def glow(self, name, to):
        """Gold light around the search box while typing in it."""
        was = self.now.get('glow', 0)
        x, y, w, h = FIND

        def step(t):
            level = self.now['glow'] = was + (to - was) * t
            im = Image.new('RGBA', (self.px(w + 8), self.px(h + 8)), (*GOLD, 0))
            size = im.size
            soft = ImageChops.subtract(rounded(*size, self.px(24)), rounded(*size, self.px(24), self.px(4)))
            sharp = ImageChops.subtract(rounded(*size, self.px(24), self.px(4)), rounded(*size, self.px(24), self.px(4) + max(1, round(self.k))))
            im.putalpha(ImageChops.add(soft.point(lambda v: round(v * .16 * level)), sharp.point(lambda v: round(v * .75 * level))))
            self.picture(name, x - 4, y - 4, im)
        self.move(name, .4, step)

    def follow(self, e):
        """Soft light on the card under the mouse."""
        for box, r in ((HEAD, 20), (BODY, 20)):
            x, y, w, h = (self.px(n) for n in box)
            if x <= e.x < x + w and y <= e.y < y + h:
                n = self.px(260)
                a, b = e.x - n // 2, e.y - n // 2
                mask = Image.new('L', (n, n))
                mask.paste(rounded(w, h, self.px(r)), (x - a, y - b))
                im = Image.new('RGBA', (n, n), (*GOLD, 0))
                im.putalpha(ImageChops.multiply(mask, halo(n)))
                return self.picture('light', a / self.k, b / self.k, im)
        self.picture('light', 0, 0, Image.new('RGBA', (1, 1)))

    # ---- buttons

    def touch(self, box, call, tab=None, hover=False, r=20):
        """An invisible area over a drawn button."""
        x, y, w, h = box
        name = f'hover-{x}-{y}'
        if hover:
            self.picture(name, x, y, Image.new('RGBA', (1, 1)))
        self.areas.append({'box': box, 'call': call, 'tab': tab, 'hover': name if hover else None, 'level': 0.0, 'over': False, 'r': r})

    def area(self, e):
        for a in self.areas:
            x, y, w, h = (self.px(n) for n in a['box'])
            if x <= e.x < x + w and y <= e.y < y + h and a['tab'] in (None, self.tab):
                return a

    def hover(self, e):
        over = self.area(e)
        self.c.configure(cursor='hand2' if over else '')
        for a in self.areas:
            if a['hover'] and a['over'] != (a is over):
                a['over'] = a is over
                was, goal = a['level'], float(a['over'])
                self.move(a['hover'], .35, lambda t, a=a, was=was, goal=goal: self.shine(a, was + (goal - was) * t))

    def shine(self, a, level):
        a['level'] = level
        x, y, w, h = a['box']
        im = Image.new('RGBA', (self.px(w), self.px(h)), (255, 240, 210, 0))
        im.putalpha(rounded(*im.size, self.px(a['r'])).point(lambda v: round(v * .09 * level)))
        self.picture(a['hover'], x, y, im)

    def click(self, e):
        a = self.area(e)
        if a:
            a['call']()

    def press(self, name, call):
        if self.buttons[name]['on']:
            self.move('press-' + name, .4, lambda t: self.draw(name, 1 - .04 * math.sin(math.pi * t)))
            call()

    def draw(self, name, scale=1.0):
        b = self.buttons[name]
        x, y, w, h = b['box']
        bw, bh = self.px(w * scale), self.px(h * scale)
        kind = b['kind']
        im = capsule(bw, bh, kind) if kind else glass(bw, bh, bh, top=34, low=14, line=80, px=max(1, round(self.k)))
        seen = self.shown(b['tab'])
        if seen < 1:
            im.putalpha(im.getchannel('A').point(lambda v: round(v * seen)))
        self.picture(name, x + w * (1 - scale) / 2, y + h * (1 - scale) / 2, im)

    def choose(self):
        if self.now.get('names') and not self.busy:
            self.menu.delete(0, 'end')
            for n in self.now['names']:
                self.menu.add_command(label=('●  ' if n == self.now['league'] else '    ') + n, command=lambda n=n: self.on_league(n))
            self.menu.tk_popup(self.c.winfo_rootx() + self.px(LEAGUE[0]), self.c.winfo_rooty() + self.px(LEAGUE[1] + LEAGUE[3] + 4))

    # ---- values

    def set(self, on, head, sub, rgb, names, league, busy, divine, note, old, refresh, version, kind, version_on, results):
        """Show the state of the program. Called often; only what changed is drawn, and only choices of the player move."""
        now, first = self.now, 'on' not in self.now
        self.busy = busy
        if first or now['on'] != on:
            now['on'] = on
            self.flow('switch', 0 if on else 1, GREEN if on else RED)
        self.put(self.head, head, rgb)
        self.put(self.sub, sub)
        now['names'], now['league'] = names, league
        self.put(self.league, league or 'กำลังโหลดรายชื่อลีก')
        if now.get('divine') != divine:
            was, now['divine'] = now.get('divine'), divine
            if was is None and divine is not None:      # the first number counts up, later ones just change
                self.count(divine)
            else:
                self.moves.pop('count', None)
                self.put(self.divine, 'ยังไม่มีราคา' if divine is None else f'{divine:.1f} chaos')
        self.put(self.time, note, RED if old else DIM)
        for name, words, kind_, active in (('refresh', 'กำลังอัปเดต' if busy else 'อัปเดตราคา', None, refresh), ('version', version, kind, version_on)):
            b = self.buttons[name]
            if first or b['kind'] != kind_:
                b['kind'] = kind_
                self.draw(name)
            b['on'] = active
            self.put(b['label'], words, INK if kind_ else TEXT if active else DIM)
        if now.get('results') != results:
            now['results'] = results
            self.moves = {n: m for n, m in self.moves.items() if not n.startswith('row-')}
            for i, (left, right) in enumerate(self.rows):
                name, price = results[i] if i < len(results) else ('', '')
                changed = self.c.itemcget(left, 'text') != name
                self.put(left, name)
                self.put(right, price)

                def step(t, items=(left, right)):
                    for item in items:
                        self.texts[item][2] = t
                        self.tint(item)
                if changed and name:
                    self.move(f'row-{i}', .6, step, wait=i * .07)
                else:
                    step(1.0)
        if first:
            self.paint()


@functools.lru_cache(4)
def halo(n):
    return Image.radial_gradient('L').resize((n, n)).point([round(26 * max(0, 1 - i / 180) ** 2) for i in range(256)])
