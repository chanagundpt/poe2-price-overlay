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
user32.SetProcessDPIAware()
W, H = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def keys(*codes):
    for up, order in ((0, codes), (2, codes[::-1])):
        for k in order:
            user32.keybd_event(k, 0, up, 0)
    time.sleep(.4)


def click(x, y, right=False):
    user32.SetCursorPos(x, y)
    time.sleep(.3)
    for event in (8, 16) if right else (2, 4):
        user32.mouse_event(event, 0, 0, 0, 0)
    time.sleep(1.5)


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
while not user32.FindWindowW('PriceOverlayTray', None):
    assert time.monotonic() < end and start.poll() is None, 'did not start'
    time.sleep(.05)
time.sleep(1.5)
photo('1-start')
time.sleep(8)
ICON = W - 218, H - 24     # where the taskbar of the build machine has the ^, and after promote() our icon
click(*ICON)
photo('2-list')
click(W // 3, H // 2)
print('promoted:', promote())
time.sleep(3)
photo('3-on')
click(*ICON, right=True)
photo('4-menu')
user32.SetCursorPos(ICON[0] + 50, ICON[1] - 40)     # the on/off line, just above the mouse
time.sleep(2)       # until the tip of the icon is gone, it lies over the menu
click(ICON[0] + 50, ICON[1] - 40)
user32.SetCursorPos(W // 3, H // 2)
time.sleep(1)
photo('5-off')
click(*ICON)
time.sleep(1.5)
ImageGrab.grab().save(HERE.parent / 'tray-6-window.png')
click(*ICON, right=True)
click(ICON[0] + 50, ICON[1] - 12)       # the last line: exit
time.sleep(3)
print('closed from the menu:', start.poll() is not None)
subprocess.run(['taskkill', '/im', EXE.name, '/f'], check=False)
