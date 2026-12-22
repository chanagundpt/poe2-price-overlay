"""The small icon next to the Windows clock. Clicks wait in `events`: tkinter must not be called from inside a window procedure."""
import ctypes
from ctypes import wintypes as W

CLASS = 'PriceOverlayTray'
CLICK, LEFT, RIGHT = 0x8001, 0x0202, 0x0205     # our message (WM_APP + 1), WM_LBUTTONUP, WM_RBUTTONUP
ADD, MODIFY, DELETE = 0, 1, 2
LRESULT = ctypes.c_ssize_t
PROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

user32, shell32, kernel32 = (ctypes.WinDLL(n, use_last_error=True) for n in ('user32', 'shell32', 'kernel32'))


class WNDCLASS(ctypes.Structure):
    _fields_ = [('style', W.UINT), ('proc', PROC), ('extra', ctypes.c_int), ('wndextra', ctypes.c_int), ('instance', W.HINSTANCE),
                ('icon', W.HICON), ('cursor', W.HANDLE), ('brush', W.HBRUSH), ('menu', W.LPCWSTR), ('name', W.LPCWSTR)]


class ICONDATA(ctypes.Structure):       # NOTIFYICONDATAW
    _fields_ = [('size', W.DWORD), ('hwnd', W.HWND), ('id', W.UINT), ('flags', W.UINT), ('message', W.UINT), ('icon', W.HICON),
                ('tip', W.WCHAR * 128), ('state', W.DWORD), ('mask', W.DWORD), ('info', W.WCHAR * 256), ('version', W.UINT),
                ('title', W.WCHAR * 64), ('infoflags', W.DWORD), ('guid', ctypes.c_byte * 16), ('balloon', W.HICON)]


user32.DefWindowProcW.restype, user32.DefWindowProcW.argtypes = LRESULT, [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.CreateWindowExW.restype = W.HWND
user32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD] + [ctypes.c_int] * 4 + [W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
user32.LoadImageW.restype = W.HANDLE
user32.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
user32.FindWindowW.restype, user32.FindWindowW.argtypes = W.HWND, [W.LPCWSTR, W.LPCWSTR]
user32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.DestroyWindow.argtypes = [W.HWND]
user32.SetForegroundWindow.argtypes = [W.HWND]
user32.CreatePopupMenu.restype, user32.DestroyMenu.argtypes = W.HMENU, [W.HMENU]
user32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
user32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
kernel32.GetModuleHandleW.restype, kernel32.GetModuleHandleW.argtypes = W.HMODULE, [W.LPCWSTR]
shell32.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(ICONDATA)]


class Tray:
    """`shown` is False when Windows did not take the icon; the program must then keep its window."""

    def __init__(self, icon, title, tip):
        self.events = []
        self.proc = PROC(self.handle)       # keep a reference, Windows only holds the address
        self.restarted = user32.RegisterWindowMessageW('TaskbarCreated')    # Explorer started again and forgot the icons
        me = kernel32.GetModuleHandleW(None)
        user32.RegisterClassW(ctypes.byref(WNDCLASS(proc=self.proc, instance=me, name=CLASS)))
        self.hwnd = user32.CreateWindowExW(0, CLASS, CLASS, 0, 0, 0, 0, 0, None, None, me, None)
        self.icons, self.title = {}, title
        self.icon, self.tip = self.load(icon), tip
        self.shown = self.send(ADD)

    def load(self, icon):
        if icon not in self.icons:
            size = user32.GetSystemMetrics(49)      # SM_CXSMICON
            self.icons[icon] = user32.LoadImageW(None, str(icon), 1, size, size, 0x10)      # IMAGE_ICON, LR_LOADFROMFILE
        return self.icons[icon]

    def change(self, icon, tip):
        new = self.load(icon), tip
        if new != (self.icon, self.tip):
            self.icon, self.tip = new
            self.send(MODIFY)

    def send(self, what, info=''):
        d = ICONDATA(size=ctypes.sizeof(ICONDATA), hwnd=self.hwnd, id=1, flags=1 | 2 | 4 | (16 if info else 0), message=CLICK,
                     icon=self.icon, tip=self.tip, info=info, title=self.title if info else '')
        return bool(shell32.Shell_NotifyIconW(what, ctypes.byref(d)))

    def handle(self, hwnd, msg, w, l):
        if msg == CLICK and l in (LEFT, RIGHT):
            self.events.append(l)
        elif msg == self.restarted:
            self.shown = self.send(ADD)
        return user32.DefWindowProcW(hwnd, msg, w, l)

    def menu(self, names):
        """Show a menu at the mouse and wait. Returns the number of the chosen line, or None. An empty name draws a line."""
        m, at = user32.CreatePopupMenu(), W.POINT()
        for i, name in enumerate(names):
            user32.AppendMenuW(m, 0 if name else 0x800, i + 1, name)
        user32.GetCursorPos(ctypes.byref(at))
        user32.SetForegroundWindow(self.hwnd)       # else a click elsewhere does not close the menu
        picked = user32.TrackPopupMenu(m, 0x100 | 0x80 | 0x20 | 0x2, at.x, at.y, 0, self.hwnd, None)     # RETURNCMD, NONOTIFY, BOTTOMALIGN, RIGHTBUTTON
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(m)
        return picked - 1 if picked else None

    def say(self, text):
        self.send(MODIFY, text)

    def close(self):
        self.send(DELETE)
        user32.DestroyWindow(self.hwnd)


def wake():
    """Ask the copy that is already open to show its window. False when there is none."""
    h = user32.FindWindowW(CLASS, None)
    user32.AllowSetForegroundWindow(-1)
    return bool(h and user32.PostMessageW(h, CLICK, 0, LEFT))
