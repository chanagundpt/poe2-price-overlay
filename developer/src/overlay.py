"""Price labels over the Ritual Favours window in Path of Exile 2. Run: python src/app.py

Only looks at screen pixels: no game memory, no game files, no clicks or keys sent to the game.
"""
import ctypes
import os

os.environ.setdefault('OPENBLAS_NUM_THREADS', '4')   # before numpy loads: leave the CPU to the game

import pathlib
import time
import tkinter as tk
from ctypes import wintypes

import cv2
import numpy as np
from PIL import ImageGrab

import match as M

TITLE = 'Path of Exile 2'
HOTKEY, HOTKEY_NAME = 0x75, 'F6'    # virtual key code
TICK = 400                          # ms between looks at the screen
KEY = '#010203'                     # this colour is see-through
ANCHOR = (283, 137, 40)             # x, y, size at 1080: the round "i" button of the Favours window

user32 = ctypes.windll.user32
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]


def game_rect():
    """Client area (x, y, w, h) of the game in screen px, or None when it is not the window in front."""
    h = user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(64)
    user32.GetWindowTextW(wintypes.HWND(h), buf, 64)
    if buf.value != TITLE:
        return None
    r, p = wintypes.RECT(), wintypes.POINT(0, 0)
    user32.GetClientRect(wintypes.HWND(h), ctypes.byref(r))
    user32.ClientToScreen(wintypes.HWND(h), ctypes.byref(p))
    return (p.x, p.y, r.right, r.bottom) if r.bottom > 400 else None


def price_text(chaos, divine, exalted):
    if chaos >= divine:
        return f'{chaos / divine:.1f}d', '#ffd24a'
    if chaos >= 1:
        return f'{chaos:.0f}c' if chaos >= 10 else f'{chaos:.1f}c', '#ffffff' if chaos >= 5 else '#b8c4d0'
    return f'{chaos / exalted:.0f}ex', '#7d8894'


class Reader:
    """Turns a screen grab of the grid into labels; re-reads only the cells whose pixels changed."""

    def __init__(self, items):
        self.items = items
        self.divine, self.exalted = items['Divine Orb']['chaos'], items['Exalted Orb']['chaos']
        self.h = None

    def resize(self, h):
        self.h = h
        self.k = h / 1080
        self.gx, self.gy, self.cell = M.grid(h)
        sizes = {}
        for n, i in self.items.items():
            sizes.setdefault(tuple(i.get('size', (1, 1))), {})[n] = i['icon']
        self.matchers = {s: M.Matcher(icons, self.cell, s) for s, icons in sizes.items()}
        a = M.imread(pathlib.Path(__file__).parent / 'anchor.png', 0)
        n = round(ANCHOR[2] * self.k)
        self.anchor = cv2.resize(a, (n, n), interpolation=cv2.INTER_AREA)
        self.cells, self.hits, self.dim, self.shown = {}, {}, {}, []

    def box(self):
        """Part of the game window to grab: anchor button down to the last grid row."""
        m = 12
        return (round(ANCHOR[0] * self.k) - m, round(ANCHOR[1] * self.k) - m,
                round(self.gx + M.COLS * self.cell) + m, round(self.gy + M.ROWS * self.cell) + m)

    def open(self, img):
        n = self.anchor.shape[0] + 24
        return cv2.matchTemplate(cv2.cvtColor(img[:n, :n], cv2.COLOR_BGR2GRAY), self.anchor, cv2.TM_CCOEFF_NORMED).max() > .7

    def read(self, img):
        """[(column, row, width, text, colour)] for a grab of box(), or [] when the Favours window is closed."""
        if not self.open(img):
            return []
        x0, y0 = self.box()[:2]
        s = round(self.cell)
        at = {(c, r): (self.gx + c * self.cell - x0, self.gy + r * self.cell - y0) for r in range(M.ROWS) for c in range(M.COLS)}
        changed = set()
        for k, (x, y) in at.items():
            core = img[round(y):round(y) + s, round(x):round(x) + s]
            now = cv2.resize(core, (12, 12), interpolation=cv2.INTER_AREA).astype(np.int16)
            if k not in self.cells or np.abs(now - self.cells[k][0]).mean() > 3:
                self.cells[k] = now, M.occupied(core[6:-6, 6:-6].astype(np.float32))
                changed.add(k)
        if not changed:
            return self.shown
        # every place where an item of each size fits, then keep the best ones that do not overlap
        for k, (x, y) in at.items():
            for size, m in self.matchers.items():
                area = cover(k, size)
                if (k, size) not in self.hits or not changed.isdisjoint(area):
                    ok = all(a in at and self.cells[a][1] for a in area)
                    hit = self.hits[k, size] = m.match(img, x, y) if ok else None
                    self.dim[k, size] = M.sure(hit) and m.grey(img, x, y, hit[0])
        taken, out = set(), []
        for (k, size), hit in sorted(((a, h) for a, h in self.hits.items() if M.sure(h)), key=lambda p: -p[1][1]):
            area = cover(k, size)
            if taken.isdisjoint(area):
                taken |= area
                if self.dim[k, size]:
                    continue
                out.append((k[0], k[1] + size[1] - 1, size[0], *self.label(hit)))
        self.shown = sorted(out)
        return self.shown

    def label(self, hit):
        name, _, gap, other = hit
        it = self.items[name]
        text, colour = price_text(it['chaos'], self.divine, self.exalted)
        if it.get('unique'):
            text = '~' + text       # average of that unique: rolls can change it a lot
        # two look-alikes with very different prices: show the doubt
        if other and gap > M.TIE and not .5 < (self.items[other]['chaos'] + .1) / (it['chaos'] + .1) < 2:
            text += '?'
        return text, colour


def cover(k, size):
    return {(k[0] + i, k[1] + j) for i in range(size[0]) for j in range(size[1])}


class Overlay:
    """The see-through window over the game. `status` says what it is doing, for the control window."""

    def __init__(self, root):
        self.reader, self.on, self.shown, self.down, self.next = None, True, None, False, 0
        self.status, self.count = 'nogame', 0
        self.root = tk.Toplevel(root)
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True, '-transparentcolor', KEY)
        self.canvas = tk.Canvas(self.root, bg=KEY, highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.root.geometry('1x1+0+0')
        self.root.update()
        h = user32.GetAncestor(self.root.winfo_id(), 2)
        # layered, click-through, no taskbar button, never takes focus from the game
        user32.SetWindowLongPtrW(h, -20, user32.GetWindowLongPtrW(h, -20) | 0x80000 | 0x20 | 0x80 | 0x08000000)
        # keep our labels out of the screen grab: a label over an icon hides it, so labels would blink on and off
        if not user32.SetWindowDisplayAffinity(wintypes.HWND(h), 0x11):
            raise OSError('needs Windows 10 version 2004 or later')
        self.loop()

    def toggle(self):
        self.on = not self.on
        self.next = 0

    def loop(self):
        down = bool(user32.GetAsyncKeyState(HOTKEY) & 0x8000)
        if down and not self.down:
            self.toggle()
        self.down = down
        if time.monotonic() >= self.next:
            try:
                self.tick()
            except Exception as e:    # screen grab fails while the PC is locked or switching display mode
                print('screen grab failed:', e)
                self.status = 'error'
                self.draw(None, [])
            self.next = time.monotonic() + TICK / 1000
        self.root.after(40, self.loop)

    def tick(self):
        rect = game_rect() if self.on and self.reader else None
        if not rect:
            self.status = 'off' if not self.on else 'back' if user32.FindWindowW(None, TITLE) else 'nogame'
            return self.draw(None, [])
        x, y, w, h = rect
        if self.reader.h != h:
            self.reader.resize(h)
        b = self.reader.box()
        grab = ImageGrab.grab((x + b[0], y + b[1], x + b[2], y + b[3]), all_screens=True)
        labels = self.reader.read(cv2.cvtColor(np.array(grab), cv2.COLOR_RGB2BGR))
        self.status, self.count = 'show' if labels else 'wait', len(labels)
        self.draw((x, y), labels)

    def draw(self, origin, labels):
        if (origin, labels) == self.shown:
            return
        self.shown = origin, labels
        self.canvas.delete('all')
        if not labels:
            return self.root.geometry('1x1+0+0')
        rd = self.reader
        s = rd.cell
        self.root.geometry(f'{round(s * M.COLS)}x{round(s * M.ROWS)}+{round(origin[0] + rd.gx)}+{round(origin[1] + rd.gy)}')
        for c, r, w, text, colour in labels:
            t = self.canvas.create_text((c + w / 2) * s, (r + 1) * s - 1, text=text, fill=colour, anchor='s', font=('Segoe UI', -round(s * .27), 'bold'))
            x1, y1, x2, y2 = self.canvas.bbox(t)
            self.canvas.tag_lower(self.canvas.create_rectangle(x1 - 2, y1 + 1, x2 + 2, y2, fill='#101014', outline=colour), t)
