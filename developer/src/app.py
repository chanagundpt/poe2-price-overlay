"""Price Overlay: the control window. Run: python src/app.py

No login, no account data, no game memory or files, no clicks or keys sent to the game.
"""
import ctypes
import pathlib
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

import lookup
import overlay
import panel
import prices
import tray
import update
from panel import GOLD, GREEN, RED

NAME = 'Price Overlay'
ICON, ON, OFF = (pathlib.Path(__file__).parent / f for f in ('icon.ico', 'on.ico', 'off.ico'))      # ON and OFF have a green or red dot
REFRESH = 30 * 60       # s between price downloads
RETRY = 60              # s before the next try after a failed one, and the shortest time between two clicks
STATUS = {'off': ('ปิดอยู่', 'กดปุ่มด้านล่างเพื่อเปิด', RED),
          'nogame': ('พร้อม รอเปิดเกม', 'เปิด Path of Exile 2 แบบวินโดว์แบบเต็มจอ', GOLD),
          'back': ('พร้อม เจอเกมแล้ว', 'กลับไปที่เกม แล้วกด F1 เพื่ออ่านราคา', GREEN),
          'ready': ('พร้อม', 'กด F1 ในเกมเพื่ออ่านราคา', GREEN),
          'busy': ('กำลังอ่านราคา', 'รอสักครู่', GREEN),
          'show': ('กำลังแสดงราคา', '{} ชิ้น', GREEN)}

# words, colour of the button, can be clicked
VERSION_TEXT = {'': ('v{old}', None, False),
                'check': ('v{old} · กำลังเช็กเวอร์ชันใหม่...', None, False),
                'latest': ('v{old} ล่าสุดแล้ว · กดเพื่อเช็กอีกครั้ง', None, True),
                'unknown': ('v{old} · เช็กเวอร์ชันไม่ได้ กดเพื่อลองใหม่', None, True),
                'new': ('มีเวอร์ชันใหม่ {new} · กดเพื่ออัปเดต', GOLD, True),
                'install': ('กำลังดาวน์โหลด {new} แล้วจะเปิดใหม่เอง...', None, False),
                'failed': ('อัปเดตไม่ได้ · กดเพื่อเปิดหน้าดาวน์โหลด', RED, True)}


class App:
    def __init__(self, root, unlock=lambda: None):
        self.root, self.unlock = root, unlock
        self.league = None              # slug in use
        self.names = {}                 # {league name: slug}
        self.busy, self.done, self.failed = False, None, False
        self.progress, self.due, self.tried = '', 0, -RETRY
        self.closed = False
        self.new, self.version = None, ''     # newer release, and what the version button is doing: see VERSION_TEXT
        root.title(NAME)
        root.iconbitmap(default=str(ICON))
        self.overlay = overlay.Overlay(root)
        self.panel = panel.Panel(root, ICON, self.overlay.font, self.toggle, self.choose, self.start, self.click_version)
        self.find = self.panel.find
        self.tray = tray.Tray(ON, NAME, NAME)
        self.told = False
        self.menu = tk.Menu(root, tearoff=False)
        self.menu.add_command(label='เปิดหน้าต่าง', command=self.open)
        self.menu.add_command(label='เปิด/ปิดการใช้งาน', command=self.toggle)
        self.menu.add_separator()
        self.menu.add_command(label='ออกจากโปรแกรม', command=self.quit)
        root.protocol('WM_DELETE_WINDOW', self.hide)
        root.bind('<Unmap>', lambda e: e.widget is root and root.state() == 'iconic' and self.hide())
        self.hide()
        threading.Thread(target=update.clean, daemon=True).start()
        self.poll()

    def hide(self):
        """Keep working behind the small icon next to the clock."""
        if not self.tray.shown:
            return self.quit() if self.root.state() == 'normal' else None
        self.root.withdraw()
        if not self.told:
            self.told = True
            first = '' if any(prices.DIR.glob('prices-*.json')) else 'ครั้งแรกกำลังโหลดราคาและรูป รอสักครู่ · '
            self.tray.say(first + 'ทำงานอยู่ที่ไอคอนนี้ · กด F1 ในเกมเพื่ออ่านราคา · คลิกเพื่อเปิดหน้าต่าง คลิกขวาเพื่อออก')

    def open(self):
        if self.root.state() != 'normal':
            self.show()
            self.root.attributes('-alpha', 0)
            self.root.deiconify()
            self.panel.arrive()
        self.root.lift()
        self.root.focus_force()

    def quit(self):
        self.closed = True
        self.tray.close()
        self.root.destroy()

    def toggle(self):
        self.overlay.toggle()

    def click_version(self):
        if self.version == 'failed' or self.version == 'new' and not update.FROZEN:
            webbrowser.open(update.PAGE)
        elif self.version == 'new':
            self.version = 'install'
            threading.Thread(target=self.install, daemon=True).start()
        else:
            self.check_version()

    def check_version(self):
        self.version = 'check'
        threading.Thread(target=self.look, daemon=True).start()

    def look(self):
        try:
            self.new = update.check()
            self.version = 'new' if self.new else 'latest'
        except Exception as e:
            print('version check failed:', e)
            self.version = 'unknown'

    def install(self):
        try:
            update.install(self.new)
            self.version = 'restart'
        except Exception as e:
            print('update failed:', e)
            self.version = 'failed'

    def choose(self, name):
        slug = self.names[name]
        if slug != self.league:
            self.league = slug
            self.overlay.reader = None      # never show prices of the other league
            prices.settings(league=slug)
            self.start()

    def start(self):
        if not self.busy:
            self.busy, self.progress, self.tried = True, '', time.monotonic()
            threading.Thread(target=self.work, args=(self.league, self.overlay.reader and self.overlay.reader.h), daemon=True).start()

    def work(self, league, height):
        """Download in the background. tkinter is not thread-safe, so results wait in self.done for poll()."""
        names, reader, fresh = None, None, False
        try:
            if not self.names:
                names = prices.leagues()
        except Exception as e:
            print('league list failed:', e)
        league = league or pick(names)
        f = prices.price_file(league)
        before = f.stat().st_mtime_ns if f.exists() else 0
        try:
            items = prices.load(league=league, progress=lambda n, total: setattr(self, 'progress', f'{n}/{total}'))
            fresh = f.stat().st_mtime_ns != before      # load() falls back to the old file without an error
            reader = overlay.Reader(items, prices.table(league))
            if height:
                reader.resize(height)       # slow, so not in the window's thread
        except Exception as e:
            print('price download failed:', e)
        self.done = league, names, reader, fresh

    def poll(self):
        if self.done:
            (league, names, reader, fresh), self.done, self.busy = self.done, None, False
            self.league, self.failed = league, not fresh
            if names:
                self.names = names
            self.overlay.reader = reader or self.overlay.reader
            self.due = time.monotonic() + (REFRESH if fresh else RETRY)
        if not self.busy and time.monotonic() >= self.due:
            self.start()
            if self.version in ('', 'latest', 'unknown'):
                self.check_version()
        if self.version == 'restart':
            self.unlock()       # or the new program says it is already open
            update.restart()
            return self.quit()
        while self.tray.events:
            if self.tray.events.pop(0) == tray.LEFT:
                self.open()
            else:
                self.menu.tk_popup(*self.root.winfo_pointerxy())
            if self.closed:
                return
        self.show()
        self.root.after(200, self.poll)

    def results(self, rd):
        words = self.find.get()
        if not rd or len(words.strip()) < 2:
            return []
        return [(n, rd.price(n)[0]) for n in lookup.search(rd.table, words)][:panel.ROWS] or [('ไม่พบ', '')]

    def show(self):
        o, rd = self.overlay, self.overlay.reader
        if rd or not o.on:
            head, sub, colour = STATUS[o.status]
        elif self.busy:
            head, sub, colour = 'กำลังโหลดราคา', f'รูปไอเทม {self.progress} (ครั้งแรกใช้เวลาสักครู่)' if self.progress else 'รอสักครู่', GOLD
        else:
            head, sub, colour = 'โหลดราคาไม่ได้', 'เช็กอินเทอร์เน็ต จะลองใหม่เองใน 1 นาที', RED
        self.tray.change(ON if o.on else OFF, f'{NAME} · ' + ('เปิดใช้งาน กด F1 ในเกมเพื่ออ่านราคา' if o.on else 'ปิดอยู่'))
        old, note = False, ''
        if rd:
            at = time.strftime('%d/%m %H:%M', time.localtime(prices.price_file(self.league).stat().st_mtime))
            old = self.failed and not self.busy
            note = f'โหลดใหม่ไม่ได้ ใช้ราคาเก่า {at}' if old else f'ราคาเมื่อ {at}'
        words, kind, clickable = VERSION_TEXT.get(self.version, VERSION_TEXT['install'])
        self.panel.set(on=o.on, head=head, sub=sub.format(o.count), rgb=colour,
                       names=list(self.names), league=next((n for n, s in self.names.items() if s == self.league), ''), busy=self.busy,
                       divine=rd and rd.divine, note=note, old=old, refresh=not self.busy and time.monotonic() - self.tried >= RETRY,
                       version=words.format(old=update.VERSION, new=self.new and self.new['tag']), kind=kind, version_on=clickable,
                       results=self.results(rd))


def pick(names):
    """The league the user chose last time while it still runs, else the current softcore one."""
    saved = prices.settings().get('league')
    known = list((names or {'': prices.LEAGUE}).values())
    # league list down: trust the saved one only if we have its prices, which also proves it is a real slug
    if saved in known or not names and isinstance(saved, str) and saved.isalnum() and prices.price_file(saved).exists():
        return saved
    return known[0]


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.CreateMutexW.restype, kernel32.CloseHandle.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    lock = kernel32.CreateMutexW(None, False, NAME)
    running = ctypes.get_last_error() == 183    # ERROR_ALREADY_EXISTS
    root = tk.Tk()
    if running:
        root.withdraw()
        if tray.wake():
            sys.exit()
        messagebox.showinfo(NAME, 'โปรแกรมเปิดอยู่แล้ว')
        sys.exit()
    try:
        App(root, lambda: kernel32.CloseHandle(lock))
    except OSError as e:
        root.withdraw()
        messagebox.showerror(NAME, f'เปิดไม่ได้: {e}')
        sys.exit(1)
    root.mainloop()


if __name__ == '__main__':
    main()
