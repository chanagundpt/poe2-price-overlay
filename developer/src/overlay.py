"""Price labels over the Ritual Favours window and next to item names in Path of Exile 2. Run: python src/app.py

Only looks at screen pixels, and at item text the player copies with Ctrl+C: no game memory, no game files, no clicks or keys sent to the game.
"""
import ctypes
import os

os.environ.setdefault('OPENBLAS_NUM_THREADS', '4')   # before numpy loads: leave the CPU to the game

import pathlib
import threading
import time
import tkinter as tk
from ctypes import wintypes
from tkinter import font as tkfont

import cv2
import numpy as np
from PIL import ImageGrab

import lookup
import match as M
import ocr

TITLE = 'Path of Exile 2'
HOTKEY, HOTKEY_NAME = 0x70, 'F1'    # virtual key code
TICK = 400                          # ms between looks at the screen
SCAN = 1.0                          # s between two readings of all text on the screen, longer on a slow PC
TIP = 6                             # s that the price of a copied item stays
KEY = '#010203'                     # this colour is see-through
ANCHOR = (283, 137, 40)             # x, y, size at 1080: the round "i" button of the Favours window

cv2.setNumThreads(2)                # leave the CPU to the game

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
    return f'{chaos / exalted:.0f}ex' if chaos >= exalted else '<1ex', '#7d8894'


class Reader:
    """Turns a screen grab of the grid into labels; re-reads only the cells whose pixels changed."""

    def __init__(self, items, table=None):
        self.items, self.table = items, table or items
        self.names = lookup.Names(self.table)
        self.divine, self.exalted = items['Divine Orb']['chaos'], items['Exalted Orb']['chaos']
        self.h = None

    def price(self, name, count=1):
        """(text, colour) for a stack; uniques get a ~ because rolls can change the price a lot."""
        it = self.table[name]
        text, colour = price_text(it['chaos'] * count, self.divine, self.exalted)
        return '~' * bool(it.get('unique')) + text, colour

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


def over(root):
    """A see-through window over the game that never gets the mouse or the focus."""
    top = tk.Toplevel(root)
    top.overrideredirect(True)
    top.attributes('-topmost', True, '-transparentcolor', KEY)
    canvas = tk.Canvas(top, bg=KEY, highlightthickness=0)
    canvas.pack(fill='both', expand=True)
    top.geometry('1x1+0+0')
    top.update()
    h = user32.GetAncestor(top.winfo_id(), 2)
    # layered, click-through, no taskbar button, never takes focus from the game
    user32.SetWindowLongPtrW(h, -20, user32.GetWindowLongPtrW(h, -20) | 0x80000 | 0x20 | 0x80 | 0x08000000)
    # keep our labels out of the screen grab: a label over an icon hides it, so labels would blink on and off
    if not user32.SetWindowDisplayAffinity(wintypes.HWND(h), 0x11):
        raise OSError('needs Windows 10 version 2004 or later')
    return top, canvas


def game_font():
    """The game's look: Fontin when the player has installed it (its licence does not let us include it), else Alegreya, which is close."""
    if 'Fontin' in tkfont.families():
        return 'Fontin'
    f = pathlib.Path(__file__).parent / 'font' / 'Alegreya-Bold.ttf'
    return 'Alegreya' if ctypes.windll.gdi32.AddFontResourceExW(str(f), 0x10, None) else 'Segoe UI'     # FR_PRIVATE: only for this program


def same(img, old):
    """Is this text still here? A light behind it, such as the mouse over a row, does not matter."""
    return img.shape == old.shape and cv2.matchTemplate(img, old, cv2.TM_CCOEFF_NORMED).max() > .8


class Overlay:
    """The see-through window over the game. `status` says what it is doing, for the control window."""

    def __init__(self, root):
        self.reader, self.on, self.shown, self.down, self.next = None, True, None, False, 0
        self.status, self.count = 'nogame', 0
        self.words, self.ritual = True, False       # read item names on the screen; the Favours window is open
        self.read, self.wshown = None, []           # last reading: (reader, game rect, [(box, name, count, picture)])
        self.font = game_font()
        self.root, self.canvas = over(root)
        self.wroot, self.wcanvas = over(root)
        self.tip, self.paper = over(root)
        self.tip_end, self.copied = 0, user32.GetClipboardSequenceNumber()
        threading.Thread(target=self.scan, daemon=True).start()
        self.loop()

    def toggle(self):
        self.on = not self.on
        self.next = 0
        rect = game_rect()
        if rect:
            self.flash(rect)

    def loop(self):
        down = bool(user32.GetAsyncKeyState(HOTKEY) & 0x8000)
        if down and not self.down:
            self.toggle()
        self.down = down
        self.look_clipboard()
        if time.monotonic() >= self.next:
            try:
                self.tick()
            except Exception as e:    # screen grab fails while the PC is locked or switching display mode
                print('screen grab failed:', e)
                self.status = 'error'
                self.draw(None, [])
                self.draw_words(None, [])
            self.next = time.monotonic() + TICK / 1000
        self.root.after(40, self.loop)

    def look_clipboard(self):
        """Price of an item copied with Ctrl+C. The clipboard is read only when it changed while the game was in front."""
        if self.tip_end and time.monotonic() > self.tip_end:
            self.tip_end = 0
            self.paper.delete('all')
            self.tip.geometry('1x1+0+0')
        now = user32.GetClipboardSequenceNumber()
        if now == self.copied:
            return
        rect = game_rect() if self.on and self.reader else None
        if rect and user32.IsClipboardFormatAvailable(13):      # CF_UNICODETEXT
            try:
                item = lookup.read_item(self.reader.table, self.root.clipboard_get()[:5000])
            except tk.TclError:     # the game still holds it: look again in a moment
                return
            if item:
                self.show_tip(rect, *item)
        self.copied = now

    def scan(self):
        """Background thread: reads all text in the game window and keeps the lines that are item names."""
        reader = ocr.Ocr()
        while True:
            start = time.monotonic()
            try:
                rd, rect = self.reader, game_rect()
                if rd and rect and self.on and self.words and not self.ritual:
                    x, y, w, h = rect
                    img = cv2.cvtColor(np.array(ImageGrab.grab((x, y, x + w, y + h), all_screens=True)), cv2.COLOR_RGB2BGR)
                    hits = rd.names.lines(reader.read(img))
                    self.read = rd, rect, [(b, n, c, cv2.cvtColor(img[b[1]:b[3], b[0]:b[2]], cv2.COLOR_BGR2GRAY)) for b, n, c in hits]
                else:
                    self.read = None
            except Exception as e:      # the screen cannot be grabbed while the PC is locked
                print('reading text failed:', e)
                self.read = None
            time.sleep(max(SCAN, 3 * (time.monotonic() - start)))

    def look_words(self, rect):
        """Labels for the names that are still where they were read: moving ones, such as loot while walking, get none."""
        read = self.read
        if not (self.words and read and read[0] is self.reader and read[1] == rect and read[2]):
            return []
        x0, y0 = (min(h[0][i] for h in read[2]) for i in (0, 1))
        x1, y1 = (max(h[0][i] for h in read[2]) for i in (2, 3))
        grab = ImageGrab.grab((rect[0] + x0, rect[1] + y0, rect[0] + x1, rect[1] + y1), all_screens=True)
        now = cv2.cvtColor(np.array(grab), cv2.COLOR_RGB2GRAY)
        return [(b, *self.reader.price(n, c)) for b, n, c, old in read[2] if same(now[b[1] - y0:b[3] - y0, b[0] - x0:b[2] - x0], old)]

    def draw_words(self, rect, labels):
        """Prices to the left of the names, or to the right when there is no room."""
        if (rect, labels) == self.wshown:
            return
        self.wshown = rect, labels
        c = self.wcanvas
        c.delete('all')
        if not labels:
            return self.wroot.geometry('1x1+0+0')
        size = max(13, round(rect[3] / 1080 * 16))
        for (x0, y0, x1, y1), text, colour in labels:
            room = x0 > size * 5
            t = c.create_text(x0 - 6 if room else x1 + 6, (y0 + y1) / 2, text=text, fill=colour, anchor='e' if room else 'w', font=(self.font, -size, 'bold'))
            a, b, d, e = c.bbox(t)
            c.tag_lower(c.create_rectangle(a - 4, b, d + 4, e, fill='#101014', outline=colour), t)
        a, b, d, e = c.bbox('all')      # only as big as needed
        c.move('all', -a, -b)
        self.wroot.geometry(f'{d - a}x{e - b}+{rect[0] + a}+{rect[1] + b}')
        self.wroot.lift()

    def flash(self, rect):
        """A green or red dot at the top of the game for a moment: the game covers the icon next to the clock."""
        text, colour = ('เปิดราคา', '#3dff7c') if self.on else ('ปิดราคา', '#ff4a3d')
        size = max(14, round(rect[3] / 1080 * 17))
        self.paper.delete('all')
        t = self.paper.create_text(size * 2, 6, text=text, fill='#f0ece2', anchor='nw', font=('Segoe UI', -size, 'bold'))
        _, y1, x2, y2 = self.paper.bbox(t)
        w, h, r = x2 + 12, y2 + 6, size * .4
        self.paper.tag_lower(self.paper.create_rectangle(0, 0, w - 1, h - 1, fill='#101014', outline='#8a6a2f'), t)
        self.paper.create_oval(size - r, h / 2 - r, size + r, h / 2 + r, fill=colour, outline='')
        self.tip.geometry(f'{w}x{h}+{rect[0] + (rect[2] - w) // 2}+{rect[1] + round(rect[3] * .04)}')
        self.tip.lift()
        self.tip_end = time.monotonic() + 1.5

    def show_tip(self, rect, title, name, count):
        rd = self.reader
        if name:
            text, colour = rd.price(name)
            if count > 1:
                text += f'  (x{count} = {rd.price(name, count)[0]})'
        else:
            text, colour = 'ไม่มีราคาในระบบ', '#b8c4d0'
        size = max(14, round(rect[3] / 1080 * 17))
        self.paper.delete('all')
        t = self.paper.create_text(12, 8, text=f'{title}\n{text}', fill=colour, anchor='nw', font=(self.font, -size, 'bold'))
        x1, y1, x2, y2 = self.paper.bbox(t)
        w, h = x2 + 12, y2 + 8
        self.paper.tag_lower(self.paper.create_rectangle(0, 0, w - 1, h - 1, fill='#101014', outline=colour), t)
        at = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(at))
        x = max(rect[0], min(at.x + 24, rect[0] + rect[2] - w))
        y = max(rect[1], min(at.y + 24, rect[1] + rect[3] - h))
        self.tip.geometry(f'{w}x{h}+{x}+{y}')
        self.tip.lift()
        self.tip_end = time.monotonic() + TIP

    def tick(self):
        rect = game_rect() if self.on and self.reader else None
        if not rect:
            self.ritual = False
            self.draw_words(None, [])
            self.status = 'off' if not self.on else 'back' if user32.FindWindowW(None, TITLE) else 'nogame'
            return self.draw(None, [])
        x, y, w, h = rect
        if self.reader.h != h:
            self.reader.resize(h)
        b = self.reader.box()
        grab = ImageGrab.grab((x + b[0], y + b[1], x + b[2], y + b[3]), all_screens=True)
        labels = self.reader.read(cv2.cvtColor(np.array(grab), cv2.COLOR_RGB2BGR))
        self.ritual = bool(labels)
        words = [] if labels else self.look_words(rect)
        self.count = len(labels) + len(words)
        self.status = 'show' if self.count else 'wait'
        self.draw((x, y), labels)
        self.draw_words(rect, words)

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
            t = self.canvas.create_text((c + w / 2) * s, (r + 1) * s - 1, text=text, fill=colour, anchor='s', font=(self.font, -round(s * .27), 'bold'))
            x1, y1, x2, y2 = self.canvas.bbox(t)
            self.canvas.tag_lower(self.canvas.create_rectangle(x1 - 2, y1 + 1, x2 + 2, y2, fill='#101014', outline=colour), t)
