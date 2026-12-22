"""Windows only: python tests/tray_photos.py. Starts ../PriceOverlay.exe like a user does and takes pictures of its icon next to the clock."""
import ctypes
import pathlib
import subprocess
import time
import winreg

from PIL import ImageGrab

HERE = pathlib.Path(__file__).parent
EXE = (HERE.parents[1] / 'PriceOverlay.exe').resolve()
user32 = ctypes.WinDLL('user32')
user32.FindWindowW.restype = ctypes.c_void_p
user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
user32.SetProcessDPIAware()
W, H = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def keys(*codes):
    for up, order in ((0, codes), (2, codes[::-1])):
        for k in order:
            user32.keybd_event(k, 0, up, 0)
    time.sleep(.4)


def photo(name):
    ImageGrab.grab((W - 480, H - 400, W, H)).save(HERE.parent / f'tray-{name}.png')


def promote():
    """Show the icon on the taskbar itself, like dragging it out of the ^ list."""
    root = r'Control Panel\NotifyIconSettings'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as k:
        for i in range(winreg.QueryInfoKey(k)[0]):
            with winreg.OpenKey(k, winreg.EnumKey(k, i), 0, winreg.KEY_ALL_ACCESS) as s:
                if 'PriceOverlay' in winreg.QueryValueEx(s, 'ExecutablePath')[0]:
                    winreg.SetValueEx(s, 'IsPromoted', 0, winreg.REG_DWORD, 1)
                    return True


keys(0x5B, 0x4D)        # Win+M: put the other windows away
start = subprocess.Popen([str(EXE)])
end = time.monotonic() + 60
while not (tray := user32.FindWindowW('PriceOverlayTray', None)):
    assert time.monotonic() < end and start.poll() is None, 'did not start'
    time.sleep(.05)
time.sleep(1.5)
photo('1-start')
time.sleep(8)
keys(0x5B, 0x42)        # Win+B, Enter: the ^ list
keys(0x0D)
time.sleep(1.5)
photo('2-list')
keys(0x1B)
print('promoted:', promote())
time.sleep(3)
photo('3-on')
user32.SetCursorPos(W - 190, H - 60)
user32.PostMessageW(tray, 0x8001, 0, 0x0205)       # right click
time.sleep(1.5)
photo('4-menu')
keys(0x28)      # down, down, Enter: turn it off
keys(0x28)
keys(0x0D)
time.sleep(1.5)
photo('5-off')
user32.PostMessageW(tray, 0x8001, 0, 0x0202)       # left click
time.sleep(1.5)
ImageGrab.grab().save(HERE.parent / 'tray-6-window.png')
subprocess.run(['taskkill', '/im', EXE.name, '/f'], check=False)
