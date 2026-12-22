"""Windows only: python tests/test_exe.py. Starts the built ../PriceOverlay.exe, presses F1 over a window that looks like the game, and waits for price labels."""
import ctypes
import pathlib
import subprocess
import time
import tkinter as tk
from ctypes import wintypes as W

from PIL import ImageGrab

HERE = pathlib.Path(__file__).parent
user32 = ctypes.WinDLL('user32')
ctypes.windll.shcore.SetProcessDpiAwareness(2)
exe = subprocess.Popen([str((HERE.parents[1] / 'PriceOverlay.exe').resolve())])
root = tk.Tk()
root.title('Path of Exile 2')
root.geometry('900x600+20+20')
root.configure(bg='#202020')
picture = tk.PhotoImage(file=str(HERE / 'samples' / 'runeshape.png'))
tk.Label(root, image=picture, bd=0).place(x=300, y=60)


def labels():
    """Size of the see-through windows of other programs that lie over ours: the price labels are much higher than a message."""
    found = []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        r, name, style = W.RECT(), ctypes.create_unicode_buffer(64), user32.GetWindowLongW(W.HWND(h), -20)
        user32.GetClassNameW(W.HWND(h), name, 64)
        user32.GetWindowRect(W.HWND(h), ctypes.byref(r))
        if name.value == 'TkTopLevel' and style & 0x80020 == 0x80020 and user32.IsWindowVisible(W.HWND(h)):
            found.append((r.right - r.left, r.bottom - r.top))
        return True
    user32.EnumWindows(each, 0)
    return found


def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(.02)


begin, seen = time.monotonic(), []
while not any(h > 200 for _, h in seen):
    assert exe.poll() is None, f'closed with code {exe.poll()}'
    assert time.monotonic() - begin < 120, ('no prices on the screen', seen)
    root.lift()
    user32.SetCursorPos(root.winfo_rootx() + 60, root.winfo_rooty() + 60)
    user32.mouse_event(2, 0, 0, 0, 0)       # a click brings our window to the front
    user32.mouse_event(4, 0, 0, 0, 0)
    wait(.5)
    user32.keybd_event(0x70, 0, 0, 0)
    user32.keybd_event(0x70, 0, 2, 0)
    wait(4)
    seen = labels()
print('the built program shows prices after', round(time.monotonic() - begin), 's', seen)
ImageGrab.grab().save(HERE.parent / 'screen.png')
subprocess.run(['taskkill', '/im', 'PriceOverlay.exe', '/f'], check=False)
