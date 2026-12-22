"""Windows only: python tests/test_window.py. The real window, tray icon, clipboard and price tip, without the game."""
import pathlib
import sys
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'src'))
import app
import overlay
import panel
import tray
from PIL import Image, ImageGrab

app.ctypes.windll.shcore.SetProcessDpiAwareness(2)
assert isinstance(panel.still(), bool)
panel.still = lambda: False      # the build machine has animations turned off in Windows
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
until('search', lambda: a.panel.now['results'][:1] == [('Divine Orb', '1.0d')], 5)
root.geometry('+40+40')
until('version checked', lambda: a.version not in ('', 'check'), 30)
until('opening motion ends', lambda: not a.panel.moves, 8)


def window(name):
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height())).save(HERE.parent / name)


def click(box):
    """A real mouse click on a part of the window."""
    x, y, w, h = (a.panel.px(n) for n in box)
    overlay.user32.SetCursorPos(root.winfo_rootx() + x + w // 2, root.winfo_rooty() + y + h // 2)
    until('mouse', lambda t=time.monotonic(): time.monotonic() - t > .2, 5)
    overlay.user32.mouse_event(2, 0, 0, 0, 0)
    overlay.user32.mouse_event(4, 0, 0, 0, 0)


window('window.png')
assert a.panel.divine and a.panel.c.itemcget(a.panel.divine, 'text') == f'{a.overlay.reader.divine:.1f} chaos'
work, tick = [], a.panel.tick


def timed():
    t = time.perf_counter()
    tick()
    work.append(time.perf_counter() - t)


a.panel.tick = timed
tab, switch = (a.panel.pills[n]['segments'] for n in ('tab', 'switch'))
click(tab[1])
until('second tab', lambda: a.panel.tab == 1 and not a.panel.moves, 8)
window('window-help.png')
click(switch[1])
until('switch turns it off', lambda: not a.overlay.on and a.panel.now['on'] is False, 5)
until('the drop is on its way', lambda t=time.monotonic(): time.monotonic() - t > .5, 5)
window('window-flow.png')
until('capsule arrived', lambda: not a.panel.moves, 8)
assert a.panel.pills['switch']['box'] == switch[1]
window('window-off.png')
click(switch[0])
until('switch turns it on', lambda: a.overlay.on, 5)
click(tab[0])
until('first tab', lambda: a.panel.tab == 0 and not a.panel.moves, 8)
print('drawing one frame: average %.1f ms, longest %.1f ms' % (sum(work) / len(work) * 1000, max(work) * 1000))
assert sum(work) / len(work) < .016, 'motion is not smooth'
a.panel.tick = tick


def pick(show, dx, dy):
    """Open a menu and click in it. A menu holds up this thread until it closes, so another one moves the mouse."""
    def hand():
        time.sleep(1)
        at = overlay.wintypes.POINT()
        overlay.user32.GetCursorPos(app.ctypes.byref(at))
        overlay.user32.SetCursorPos(at.x + dx, at.y + dy)
        time.sleep(.5)
        ImageGrab.grab().save(HERE.parent / f'menu-{len(done)}.png')
        overlay.user32.mouse_event(2, 0, 0, 0, 0)
        overlay.user32.mouse_event(4, 0, 0, 0, 0)
        time.sleep(1)
        overlay.user32.keybd_event(0x1B, 0, 0, 0)       # Esc, so a menu that ignores the mouse fails the test and does not hang it
        overlay.user32.keybd_event(0x1B, 0, 2, 0)
        done.append(1)
    n = len(done)
    threading.Thread(target=hand, daemon=True).start()
    show()
    until('menu', lambda: len(done) > n, 10)


done, asked = [], []
a.panel.on_league = asked.append
x, y, w, h = panel.LEAGUE
click(panel.LEAGUE)
overlay.user32.SetCursorPos(root.winfo_rootx() + a.panel.px(x + 40), root.winfo_rooty() + a.panel.px(y + h // 2))
pick(lambda: None, 0, a.panel.px(h // 2 + 16))
assert asked == list(a.names)[:1], ('league menu', asked)
overlay.user32.SetCursorPos(700, 500)
pick(lambda: a.tray.events.append(tray.RIGHT), 40, -39)
until('tray menu turns it off', lambda: not a.overlay.on, 5)
overlay.user32.SetCursorPos(700, 500)
pick(lambda: a.tray.events.append(tray.RIGHT), 40, -39)
until('tray menu turns it on', lambda: a.overlay.on, 5)
until('still', lambda: not a.panel.moves, 8)
frames, begin = [], time.monotonic()      # a film of the motion, saved as a moving PNG
plan = [(0, a.hide), (.1, a.open), (3, lambda: a.panel.go(1)), (5, a.toggle), (7, a.toggle), (9, lambda: a.panel.go(0)), (11, None)]
while plan:
    now = time.monotonic() - begin
    if now >= plan[0][0]:
        call = plan.pop(0)[1]
        if call:
            call()
    root.update()
    if root.state() == 'normal' and now - (frames[-1][0] if frames else 0) > .035:
        x, y = root.winfo_rootx(), root.winfo_rooty()
        frames.append((now, ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height()), include_layered_windows=True)))
    time.sleep(.002)
print('film:', len(frames), 'pictures')
times = [t for t, _ in frames] + [now]
frames[0][1].save(HERE.parent / 'window-motion.png', save_all=True, append_images=[f for _, f in frames[1:]],
                  duration=[round((b - a_) * 1000) for a_, b in zip(times, times[1:])])
overlay.user32.SetCursorPos(1, 1)

real = overlay.game_rect
game = tk.Toplevel(root, bg='#202020')      # stands in for the game, showing the Runeshape window
game.geometry('1000x700+0+0')
game.attributes('-topmost', True)
picture = tk.PhotoImage(file=str(HERE / 'samples' / 'runeshape.png'))
tk.Label(game, image=picture, bd=0).place(x=400, y=100)
game.update()
at = game.winfo_rootx(), game.winfo_rooty(), game.winfo_width(), game.winfo_height()
overlay.game_rect = lambda: at
grabs, grab = [], overlay.ImageGrab.grab


def counted(*args, **more):
    grabs.append(1)
    return grab(*args, **more)


overlay.ImageGrab.grab = counted
c = a.overlay.canvas


def press():
    """The F1 key, as the player presses it."""
    overlay.user32.keybd_event(overlay.HOTKEY, 0, 0, 0)
    overlay.user32.keybd_event(overlay.HOTKEY, 0, 2, 0)


until('nothing is read before the key', lambda t=time.monotonic(): time.monotonic() - t > 3, 5)
assert not grabs and not c.find_all()
press()
until('F1 shows prices', lambda: len(c.find_all()) >= 10 and a.overlay.root.winfo_width() > 30, 20)
labels = [c.itemcget(t, 'text') for t in c.find_all() if c.type(t) == 'text']
print(labels)
assert a.overlay.reader.price('Runic Alloy', 2)[0] in labels and a.overlay.reader.price("Artificer's Orb", 3)[0] in labels
assert len(grabs) == 1, grabs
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


photo('demo.png', a.overlay.root, a.overlay.tip)
with Image.open(HERE.parent / 'demo.png') as im:       # just left of "2x Runic Alloy" and "3x Artificer's Orb"
    for top in (450, 494):
        dark = sum(p == (16, 16, 20) for p in im.convert('RGB').crop((650, top, 765, top + 30)).getdata())
        assert dark > 150, ('no label next to the name', top, dark)
grabs.clear()
until('labels go away by themselves', lambda: not c.find_all(), 15)
assert not grabs, 'the screen was read without a key press'
before = a.tray.icon
a.toggle()
until('off: red dot', lambda: a.tray.icon != before and 'ปิดอยู่' in a.tray.tip, 5)
press()
until('F1 while off', lambda: a.overlay.tip_end, 5)
photo('demo-off.png', a.overlay.tip)
assert not grabs[1:], 'only the photo'
a.toggle()
until('on: green dot', lambda: a.tray.icon == before, 5)
press()
until('F1 again', lambda: c.find_all(), 20)
game.destroy()
overlay.game_rect = lambda: None
until('labels go away with the game', lambda: not c.find_all() and not a.overlay.tip_end, 5)

text = 'Item Class: Stackable Currency\r\nRarity: Currency\r\nDivine Orb\r\n--------\r\nStack Size: 3/20\r\n'
overlay.game_rect = lambda: (0, 0, 1000, 700)
root.clipboard_clear()
root.clipboard_append(text)
until('copy without Ctrl+C is ignored', lambda t=time.monotonic(): time.monotonic() - t > 1, 5)
assert not a.overlay.tip_end
a.overlay.copy_key = time.monotonic()       # as if Ctrl+C was pressed; the real keys would stop this test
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
