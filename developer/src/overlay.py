"""Price labels over the Ritual Favours window and next to item names in Path of Exile 2. Run: python src/app.py

Looks at one picture of the game for each press of the key, and at item text the player copies with Ctrl+C: no game memory, no game files, no clicks or keys sent to the game.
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
SHOW = 10                           # s that the labels stay after a press
GREEN, RED = '#3dff7c', '#ff4a3d'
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

    def favours(self, img):
        """Labels (x, y, anchor, size, text, colour) for a picture of the game when the Favours window is open."""
        if self.h != img.shape[0]:
            self.resize(img.shape[0])
        x0, y0, x1, y1 = self.box()
        if x1 > img.shape[1] or y1 > img.shape[0]:      # not a wide screen: the grid cannot be there
            return []
        s = self.cell
        return [(self.gx + (c + w / 2) * s, self.gy + (r + 1) * s - 1, 's', s * .27, text, colour) for c, r, w, text, colour in self.read(img[y0:y1, x0:x1])]

    def words(self, lines, shape):
        """The same for item names found in text: the price left of the name, or right of it when there is no room."""
        size, out = max(15, shape[0] / 1080 * 20), []
        for (x0, y0, x1, y1), name, count in self.names.lines(lines):
            room = x0 > size * 5
            out.append((x0 - 8 if room else x1 + 8, (y0 + y1) / 2, 'e' if room else 'w', size, *self.price(name, count)))
        return out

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
    # keep our labels out of the screen grab: a label over an icon hides it
    if not user32.SetWindowDisplayAffinity(wintypes.HWND(h), 0x11):
        raise OSError('needs Windows 10 version 2004 or later')
    return top, canvas


def place(top, geometry):
    top.geometry(geometry)
    top.update_idletasks()      # move first: a raise forgets a move that is still waiting
    top.lift()


def game_font():
    """The game's look: Fontin when the player has installed it (its licence does not let us include it), else Alegreya, which is close."""
    if 'Fontin' in tkfont.families():
        return 'Fontin'
    f = pathlib.Path(__file__).parent / 'font' / 'Alegreya-Bold.ttf'
    return 'Alegreya' if ctypes.windll.gdi32.AddFontResourceExW(str(f), 0x10, None) else 'Segoe UI'     # FR_PRIVATE: only for this program


class Overlay:
    """The see-through windows over the game. `status` says what it is doing, for the control window.

    The screen is read only when the player presses the key, one picture for each press: the rule of Grinding Gear Games for such programs.
    """

    def __init__(self, root):
        self.reader, self.on, self.down = None, True, True
        self.status, self.count, self.next = 'nogame', 0, 0
        self.lines = 0      # how many texts the last reading saw
        self.ocr, self.busy, self.done = None, False, None      # done: result of the reading thread, for loop()
        self.shown, self.end = None, 0      # game rect that has labels, and when they go away
        self.font = game_font()
        self.root, self.canvas = over(root)
        self.tip, self.paper = over(root)
        self.tip_end, self.copied, self.copy_key = 0, user32.GetClipboardSequenceNumber(), -9
        self.loop()

    def toggle(self):
        self.on = not self.on
        self.next = 0
        if not self.on:
            self.clear()

    def loop(self):
        now = time.monotonic()
        key = user32.GetAsyncKeyState(HOTKEY)
        if key & 0x8001 and not self.down:      # held now, or a quick tap since the last look
            self.press()
        self.down = bool(key & 0x8000)
        if user32.GetAsyncKeyState(0x43) & 0x8001 and user32.GetAsyncKeyState(0x11) & 0x8001:       # C and Ctrl
            self.copy_key = now
        self.look_clipboard()
        if self.done:
            done, self.done, self.busy = self.done, None, False
            self.show(*done)
        if self.shown and (now > self.end or game_rect() != self.shown):
            self.clear()
        if self.tip_end and now > self.tip_end:
            self.tip_end = 0
            self.paper.delete('all')
            self.tip.geometry('1x1+0+0')
        if now >= self.next:
            self.next = now + .4
            self.status = ('off' if not self.on else 'busy' if self.busy else 'show' if self.shown else 'ready' if game_rect()
                           else 'back' if user32.FindWindowW(None, TITLE) else 'nogame')
        self.root.after(40, self.loop)

    def press(self):
        """One picture of the game window, read in the background."""
        rect = game_rect()
        if not rect or self.busy:
            return
        if not self.on:
            return self.flash(rect, 'ปิดอยู่', RED)
        if not self.reader:
            return self.flash(rect, 'กำลังโหลดราคา รอสักครู่', RED)
        self.clear()
        x, y, w, h = rect
        try:
            img = cv2.cvtColor(np.array(ImageGrab.grab((x, y, x + w, y + h), all_screens=True)), cv2.COLOR_RGB2BGR)
        except OSError as e:
            print('screen grab failed:', e)
            return self.flash(rect, 'อ่านหน้าจอไม่ได้', RED)
        self.busy = True
        self.flash(rect, 'กำลังอ่านราคา', GREEN, 10)
        threading.Thread(target=self.work, args=(self.reader, rect, img), daemon=True).start()

    def work(self, reader, rect, img):
        """tkinter is not thread-safe, so the result waits in self.done."""
        try:
            labels = reader.favours(img)
            if not labels:
                self.ocr = self.ocr or ocr.Ocr()
                lines = self.ocr.read(img)
                labels = reader.words(lines, img.shape)
                self.lines = len(lines)
            self.done = rect, labels
        except Exception as e:
            print('reading failed:', e)
            self.done = rect, None

    def show(self, rect, labels):
        self.count = len(labels or ())
        if game_rect() != rect or not self.on:
            self.tip_end = .1       # the player went away: drop the message too
        elif not labels:
            self.flash(rect, 'อ่านไม่สำเร็จ กดใหม่อีกครั้ง' if labels is None else
                       f'อ่านได้ {self.lines} ข้อความ แต่ไม่มีชื่อไอเทมที่มีราคา · ชี้ไอเทมแล้วกด Ctrl+C แทนได้', RED, 6)
        else:
            self.flash(rect, f'พบ {len(labels)} ราคา', GREEN)
            self.draw(rect, labels)
            self.shown, self.end = rect, time.monotonic() + SHOW

    def clear(self):
        self.shown = None
        self.canvas.delete('all')
        self.root.geometry('1x1+0+0')

    def draw(self, rect, labels):
        c = self.canvas
        for x, y, anchor, size, text, colour in labels:
            t = c.create_text(x, y, text=text, fill=colour, anchor=anchor, font=(self.font, -round(size), 'bold'))
            x1, y1, x2, y2 = c.bbox(t)
            c.tag_lower(c.create_rectangle(x1 - 3, y1, x2 + 3, y2, fill='#101014', outline=colour), t)
        x1, y1, x2, y2 = c.bbox('all')      # only as big as needed
        c.move('all', -x1, -y1)
        place(self.root, f'{x2 - x1}x{y2 - y1}+{rect[0] + x1}+{rect[1] + y1}')

    def look_clipboard(self):
        """Price of an item copied with Ctrl+C in the game. Read once for each time the player presses it."""
        now = user32.GetClipboardSequenceNumber()
        if now == self.copied:
            return
        rect = game_rect() if self.on and self.reader and time.monotonic() - self.copy_key < 1 else None
        if rect and user32.IsClipboardFormatAvailable(13):      # CF_UNICODETEXT
            try:
                item = lookup.read_item(self.reader.table, self.root.clipboard_get()[:5000])
            except tk.TclError:     # the game still holds it: look again in a moment
                return
            if item:
                self.show_tip(rect, *item)
        self.copied = now

    def flash(self, rect, text, colour, seconds=1.5):
        """A message with a green or red dot at the top of the game: the game covers the icon next to the clock."""
        size = max(14, round(rect[3] / 1080 * 17))
        self.paper.delete('all')
        t = self.paper.create_text(size * 2, 6, text=text, fill='#f0ece2', anchor='nw', font=('Segoe UI', -size, 'bold'))
        _, y1, x2, y2 = self.paper.bbox(t)
        w, h, r = x2 + 12, y2 + 6, size * .4
        self.paper.tag_lower(self.paper.create_rectangle(0, 0, w - 1, h - 1, fill='#101014', outline='#8a6a2f'), t)
        self.paper.create_oval(size - r, h / 2 - r, size + r, h / 2 + r, fill=colour, outline='')
        place(self.tip, f'{w}x{h}+{rect[0] + (rect[2] - w) // 2}+{rect[1] + round(rect[3] * .04)}')
        self.tip_end = time.monotonic() + seconds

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
        place(self.tip, f'{w}x{h}+{x}+{y}')
        self.tip_end = time.monotonic() + TIP
