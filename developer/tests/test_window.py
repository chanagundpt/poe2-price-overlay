"""Windows only: python tests/test_window.py. The real window, tray icon, clipboard and price tip, without the game."""
import pathlib
import sys
import time
import tkinter as tk
from tkinter import font as tkfont

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'src'))
import app
import overlay
import tray
from PIL import Image, ImageGrab

app.ctypes.windll.shcore.SetProcessDpiAwareness(2)
root = tk.Tk()
errors = []
root.report_callback_exception = lambda *e: (errors.append(e), sys.__excepthook__(*e))
a = app.App(root)


def until(what, test, limit=90):
    end = time.monotonic() + limit
    while not test():
        assert time.monotonic() < end and not errors, what
        root.update()
        time.sleep(.01)
    print(what, 'ok')


assert a.tray.shown, 'no tray icon'
until('starts in the background', lambda: root.state() == 'withdrawn', 5)     
until('prices ready', lambda: a.overlay.reader)
assert tray.wake()
until('click on the icon opens the window', lambda: root.state() == 'normal', 5)
a.find.insert(0, 'divine')
until('search', lambda: 'Divine Orb' in a.found['text'], 5)
root.geometry('+40+40')
until('version checked', lambda: a.version not in ('', 'check'), 30)
until('drawn', lambda t=time.monotonic(): time.monotonic() - t > 1, 5)
x, y = root.winfo_rootx(), root.winfo_rooty()
ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height())).save(HERE.parent / 'window.png')

real = overlay.game_rect
game = tk.Toplevel(root, bg='#202020')      # stands in for the game, showing the Runeshape window
game.geometry('1000x700+0+0')
game.attributes('-topmost', True)
picture = tk.PhotoImage(file=str(HERE / 'samples' / 'runeshape.png'))
tk.Label(game, image=picture, bd=0).place(x=400, y=100)
game.update()
at = game.winfo_rootx(), game.winfo_rooty(), game.winfo_width(), game.winfo_height()
overlay.game_rect = lambda: at      # also called from the reading thread, which must not use tkinter
until('names on the screen get prices', lambda: len(a.overlay.wcanvas.find_all()) >= 10 and a.overlay.wroot.winfo_width() > 30, 20)
labels = [t for _, t, _ in a.overlay.wshown[1]]
print(labels)
assert a.overlay.reader.price('Runic Alloy', 2)[0] in labels and a.overlay.reader.price("Artificer's Orb", 3)[0] in labels
c = a.overlay.wcanvas
assert tkfont.Font(font=(a.overlay.font, -20, 'bold')).actual('family') == a.overlay.font != 'Segoe UI', a.overlay.font


def photo(name, *tops):
    """Our labels are hidden from screen grabs; show them for one picture."""
    for on in (0, 0x11):
        for top in tops:
            overlay.user32.SetWindowDisplayAffinity(overlay.wintypes.HWND(overlay.user32.GetAncestor(top.winfo_id(), 2)), on)
        if not on:
            until('picture', lambda t=time.monotonic(): time.monotonic() - t > .3, 5)
            x, y, w, h = overlay.game_rect()
            ImageGrab.grab((x, y, x + w, y + h), include_layered_windows=True).save(HERE.parent / name)


photo('demo.png', a.overlay.wroot)
with Image.open(HERE.parent / 'demo.png') as im:
    edge = im.convert('RGB').getdata()
assert sum(p == (16, 16, 20) for p in edge) > 500, 'labels are under the game window'
before = a.tray.icon
a.toggle()
until('F1 off: red dot, no labels', lambda: a.tray.icon != before and 'ปิดอยู่' in a.tray.tip and not c.find_all(), 5)
photo('demo-off.png', a.overlay.tip)
a.toggle()
until('F1 on: green dot, labels', lambda: a.tray.icon == before and c.find_all(), 20)
a.toggle_words()
until('the switch turns them off', lambda: not c.find_all(), 5)
a.toggle_words()
until('and on', lambda: c.find_all(), 20)
game.destroy()
overlay.game_rect = real
until('they go away with the game', lambda: not c.find_all(), 5)

text = 'Item Class: Stackable Currency\r\nRarity: Currency\r\nDivine Orb\r\n--------\r\nStack Size: 3/20\r\n'
root.clipboard_clear()
root.clipboard_append(text)
until('dot gone', lambda: not a.overlay.tip_end, 5)
until('copy outside the game is ignored', lambda t=time.monotonic(): time.monotonic() - t > 1, 5)
assert not a.overlay.tip_end
overlay.game_rect = lambda: (0, 0, 1000, 700)
root.clipboard_clear()
root.clipboard_append(text)
until('copied item gets a price', lambda: a.overlay.tip_end and a.overlay.tip.winfo_width() > 50, 5)
shown = a.overlay.paper.itemcget(a.overlay.paper.find_all()[-1], 'text')
assert 'Divine Orb' in shown and 'x3 = 3.0d' in shown, shown
photo('demo-copy.png', a.overlay.tip)
until('the price goes away', lambda: a.overlay.tip.winfo_width() == 1, 10)
overlay.game_rect = real

root.iconify()
until('minimise goes to the icon', lambda: root.state() == 'withdrawn', 5)
a.open()
a.hide()
assert root.state() == 'withdrawn'
a.quit()
assert not tray.wake(), 'tray window left behind'
assert not errors
print('all ok')
