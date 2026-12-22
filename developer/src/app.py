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
from tkinter import messagebox, ttk

import lookup
import overlay
import prices
import tray
import update

NAME = 'Price Overlay'
ICON, ON, OFF = (pathlib.Path(__file__).parent / f for f in ('icon.ico', 'on.ico', 'off.ico'))      # ON and OFF have a green or red dot
REFRESH = 30 * 60       # s between price downloads
RETRY = 60              # s before the next try after a failed one, and the shortest time between two clicks
BG, CARD, TEXT, DIM = '#15161b', '#20222a', '#f0ece2', '#9a9da8'
GOLD, GREEN, RED = '#ffd24a', '#6fd08c', '#ff7b72'
SAFE = ('✓ ไม่มีการล็อกอิน ไม่ขอรหัสผ่านหรือข้อมูลบัญชี\n'
        '✓ เป็นแค่ overlay: ดูภาพหน้าจอแล้ววางป้ายราคาทับ\n'
        '✓ อ่านข้อความที่คัดลอก เฉพาะตอนกด Ctrl+C ในเกม\n'
        '✓ ไม่อ่านหน่วยความจำเกม ไม่แก้ไฟล์เกม\n'
        '✓ ไม่กดปุ่มหรือคลิกแทนผู้เล่น')
SETUP = 'ตั้งค่าจอในเกมเป็น "วินโดว์แบบเต็มจอ" (Windowed Fullscreen) ไม่ใช่ Fullscreen'
STATUS = {'off': ('ปิดอยู่', 'กดปุ่มด้านล่างหรือ F1 เพื่อเปิด', DIM),
          'nogame': ('พร้อม รอเปิดเกม', 'เปิด Path of Exile 2 แบบวินโดว์แบบเต็มจอ', GOLD),
          'back': ('พร้อม เจอเกมแล้ว', 'กลับไปที่เกม', GREEN),
          'wait': ('พร้อม', 'เปิดหน้าต่าง Favours หรือหน้าที่มีชื่อไอเทมในเกม', GREEN),
          'show': ('กำลังแสดงราคา', '{} ชิ้น', GREEN),
          'error': ('อ่านหน้าจอไม่ได้', 'กำลังลองใหม่เอง', RED)}

VERSION_TEXT = {'': ('v{old}', CARD, DIM),
                'check': ('v{old} · กำลังเช็กเวอร์ชันใหม่...', CARD, DIM),
                'latest': ('v{old} ล่าสุดแล้ว · กดเพื่อเช็กอีกครั้ง', CARD, TEXT),
                'unknown': ('v{old} · เช็กเวอร์ชันไม่ได้ กดเพื่อลองใหม่', CARD, TEXT),
                'new': ('มีเวอร์ชันใหม่ {new} · กดเพื่ออัปเดต', GOLD, BG),
                'install': ('กำลังดาวน์โหลด {new} แล้วจะเปิดใหม่เอง...', CARD, DIM),
                'failed': ('อัปเดตไม่ได้ · กดเพื่อเปิดหน้าดาวน์โหลด', RED, BG)}


class App:
    def __init__(self, root, unlock=lambda: None):
        self.root, self.unlock = root, unlock
        self.league = None              # slug in use
        self.names = {}                 # {league name: slug}
        self.busy, self.done, self.failed = False, None, False
        self.progress, self.due, self.tried = '', 0, -RETRY
        self.closed = False
        self.new, self.version = None, ''     # newer release, and what the version button is doing: see VERSION_TEXT
        self.build()
        self.overlay = overlay.Overlay(root)
        self.overlay.words = prices.settings().get('words') is not False
        self.tray = tray.Tray(ON, NAME, NAME)
        self.told = False
        self.menu = tk.Menu(root, tearoff=False)
        self.menu.add_command(label='เปิดหน้าต่าง', command=self.open)
        self.menu.add_command(label='เปิด/ปิดป้ายราคา (F1)', command=self.toggle)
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
            self.tray.say(first + 'ทำงานอยู่ที่ไอคอนนี้ · F1 เปิด/ปิด · คลิกเพื่อเปิดหน้าต่าง คลิกขวาเพื่อออก')

    def open(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def quit(self):
        self.closed = True
        self.tray.close()
        self.root.destroy()

    def build(self):
        r = self.root
        r.title(NAME)
        r.iconbitmap(default=str(ICON))
        r.configure(bg=BG, padx=18, pady=16)
        r.resizable(False, False)
        style = ttk.Style(r)
        style.theme_use('clam')
        style.configure('TCombobox', fieldbackground=CARD, background=CARD, foreground=TEXT, arrowcolor=TEXT, bordercolor=DIM, padding=5)
        style.map('TCombobox', fieldbackground=[('readonly', CARD)], foreground=[('disabled', DIM), ('readonly', TEXT)],
                  selectbackground=[('readonly', CARD)], selectforeground=[('readonly', TEXT)])
        for k, v in (('background', CARD), ('foreground', TEXT), ('selectBackground', GOLD), ('selectForeground', BG)):
            r.option_add('*TCombobox*Listbox.' + k, v)

        card = tk.Frame(r, bg=CARD, padx=16, pady=12)
        card.pack(fill='x')
        self.dot = tk.Label(card, text='●', bg=CARD, font=('Segoe UI', 15))
        self.dot.pack(side='right', anchor='n')
        self.head = self.text(card, 15, TEXT, True)
        self.sub = self.text(card, 10, DIM)
        self.switch = tk.Button(r, command=self.toggle, font=('Segoe UI', 12, 'bold'), relief='flat', bd=0, pady=9, cursor='hand2')
        self.switch.pack(fill='x', pady=(12, 14))

        self.words = tk.Button(r, command=self.toggle_words, font=('Segoe UI', 10), relief='flat', bd=0, pady=6, bg=CARD, activebackground=CARD, cursor='hand2')
        self.words.pack(fill='x', pady=(0, 12))
        self.text(r, 10, GOLD, value=SETUP)
        self.text(r, 10, DIM, value='ลีก')
        self.box = ttk.Combobox(r, state='disabled', font=('Segoe UI', 10), width=38)
        self.box.pack(fill='x', pady=(2, 10))
        self.box.bind('<<ComboboxSelected>>', self.choose)
        self.price = self.text(r, 10, TEXT)
        self.again = tk.Button(r, text='อัปเดตราคาตอนนี้', command=self.start, font=('Segoe UI', 10), relief='flat', bd=0, pady=6,
                               bg=CARD, fg=TEXT, activebackground=DIM, disabledforeground=DIM, cursor='hand2')
        self.again.pack(fill='x', pady=(8, 14))
        self.text(r, 10, DIM, value='ค้นหาราคา (ชื่อภาษาอังกฤษ) หรือชี้ไอเทมในเกมแล้วกด Ctrl+C')
        self.find = tk.Entry(r, font=('Segoe UI', 11), bg=CARD, fg=TEXT, insertbackground=TEXT, relief='flat', bd=6)
        self.find.pack(fill='x', pady=(2, 4))
        self.found = self.text(r, 10, TEXT)
        self.text(r, 9, GREEN, value=SAFE)
        self.ver = tk.Button(r, command=self.click_version, font=('Segoe UI', 10), relief='flat', bd=0, pady=6,
                             disabledforeground=DIM, cursor='hand2')
        self.ver.pack(fill='x', pady=(12, 8))
        self.text(r, 8, DIM, value='ราคาจาก poe2scout.com · ไม่เกี่ยวข้องกับ Grinding Gear Games')

    @staticmethod
    def text(parent, size, colour, bold=False, value=''):
        w = tk.Label(parent, text=value, bg=parent['bg'], fg=colour, justify='left', anchor='w', wraplength=380,
                     font=('Segoe UI', size, 'bold' if bold else 'normal'))
        w.pack(fill='x', pady=1)
        return w

    def toggle(self):
        self.overlay.toggle()

    def toggle_words(self):
        self.overlay.words = not self.overlay.words
        prices.settings(words=self.overlay.words)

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

    def choose(self, _):
        slug = self.names[self.box.get()]
        self.box.selection_clear()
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
                self.box['values'] = list(names)
                self.box.set(next((n for n, s in names.items() if s == league), ''))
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
            return ''
        names = lookup.search(rd.table, words)
        return '\n'.join(f'{rd.price(n)[0]}   {n}' for n in names) or 'ไม่พบ'

    def show(self):
        o, rd = self.overlay, self.overlay.reader
        if rd or not o.on:
            head, sub, colour = STATUS[o.status]
        elif self.busy:
            head, sub, colour = 'กำลังโหลดราคา', f'รูปไอเทม {self.progress} (ครั้งแรกใช้เวลาสักครู่)' if self.progress else 'รอสักครู่', GOLD
        else:
            head, sub, colour = 'โหลดราคาไม่ได้', 'เช็กอินเทอร์เน็ต โปรแกรมจะลองใหม่เองใน 1 นาที', RED
        put(self.head, text=head, fg=colour)
        put(self.dot, fg=GREEN if o.on else RED)
        self.tray.change(ON if o.on else OFF, f'{NAME} · ' + ('เปิดใช้งาน' if o.on else 'ปิดอยู่') + ' (F1)')
        put(self.sub, text=sub.format(o.count))
        put(self.switch, text='เปิดอยู่ · กดเพื่อปิด (F1)' if o.on else 'ปิดอยู่ · กดเพื่อเปิด (F1)',
            bg=GREEN if o.on else RED, activebackground=GREEN if o.on else RED, fg=BG)
        put(self.words, text='อ่านชื่อไอเทมบนจอ: ' + ('เปิดอยู่' if o.words else 'ปิดอยู่'), fg=GREEN if o.words else DIM, activeforeground=GREEN if o.words else DIM)
        if rd:
            at = time.strftime('%d/%m %H:%M', time.localtime(prices.price_file(self.league).stat().st_mtime))
            old = self.failed and not self.busy
            put(self.price, text=f'1 Divine = {rd.divine:.1f} chaos · ' + (f'โหลดใหม่ไม่ได้ ใช้ราคาเก่า {at}' if old else f'ราคาเมื่อ {at}'), fg=RED if old else TEXT)
        else:
            put(self.price, text='ยังไม่มีราคา', fg=DIM)
        put(self.found, text=self.results(rd))
        put(self.again, text='กำลังอัปเดต...' if self.busy else 'อัปเดตราคาตอนนี้',
            state='disabled' if self.busy or time.monotonic() - self.tried < RETRY else 'normal')
        text, bg, fg = VERSION_TEXT[self.version]
        put(self.ver, text=text.format(old=update.VERSION, new=self.new and self.new['tag']), bg=bg, activebackground=bg, fg=fg,
            state='disabled' if self.version in ('', 'check', 'install') else 'normal')
        put(self.box, state='readonly' if self.names and not self.busy else 'disabled')


def put(widget, **new):
    """Change only what differs: a widget redraws on every configure."""
    new = {k: v for k, v in new.items() if str(widget[k]) != str(v)}
    if new:
        widget.configure(**new)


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
