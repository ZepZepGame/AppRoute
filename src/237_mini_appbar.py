# ---------- M5.3: رزرو جا با AppBar واقعی (Maximize شدن پنجره‌ها زیر نوار Mini نمی‌رود) ----------
ABM_NEW, ABM_REMOVE, ABM_QUERYPOS, ABM_SETPOS = 0, 1, 2, 3
ABE_BOTTOM = 3
ABE_EDGES = {"left": 0, "top": 1, "right": 2, "bottom": ABE_BOTTOM}


def mini_appbar_adjust(rc, size, edge="bottom"):
    """بعد از ABM_QUERYPOS ویندوز لبه‌ی چسبیده را کنار نوار وظیفه می‌برد؛ ضخامت را دوباره از همان لبه می‌سازیم."""
    left, top, right, bottom = rc
    if edge == "top":
        return (left, top, right, top + size)
    if edge == "left":
        return (left, top, left + size, bottom)
    if edge == "right":
        return (right - size, top, right, bottom)
    return (left, bottom - size, right, bottom)


class MiniAppBar:
    """AppBar پایین برای نوار Mini. همه‌ی خطاها = ok=False (fallback به Overlay، بدون کرش).
    محدودیت: AppBar همیشه کل عرض مانیتور را رزرو می‌کند (حتی در Compact)؛
    اگر explorer ری‌استارت شود ثبت از بین می‌رود و با register دوباره باید ساخته شود."""
    CALLBACK = 0x8000 + 0x21          # WM_APP+0x21؛ پیام‌ها نادیده گرفته می‌شوند (پایش با poll)

    def __init__(self, log=None):
        self.hwnd = None
        self.ok = False
        self.rect = None
        self.edge = "bottom"
        self.log = log or (lambda m: None)

    def _msg(self, msg, rc=None):
        """SHAppBarMessage؛ خروجی (نتیجه, rc) یا (0, rc) در خطا."""
        if not IS_WIN:
            return 0, rc
        try:
            import ctypes
            from ctypes import wintypes

            class APPBARDATA(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
                            ("uCallbackMessage", wintypes.UINT), ("uEdge", wintypes.UINT),
                            ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]
            shell = ctypes.windll.shell32
            shell.SHAppBarMessage.restype = ctypes.c_size_t
            shell.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(APPBARDATA)]
            abd = APPBARDATA()
            abd.cbSize = ctypes.sizeof(APPBARDATA)
            abd.hWnd = self.hwnd
            abd.uCallbackMessage = self.CALLBACK
            abd.uEdge = ABE_EDGES.get(self.edge, ABE_BOTTOM)
            if rc:
                abd.rc.left, abd.rc.top, abd.rc.right, abd.rc.bottom = (int(v) for v in rc)
            ret = shell.SHAppBarMessage(msg, ctypes.byref(abd))
            r = abd.rc
            return int(ret), (r.left, r.top, r.right, r.bottom)
        except Exception as e:
            self.log(f"mini: appbar api failed: {type(e).__name__}")
            return 0, rc

    def register(self, hwnd):
        if self.ok:
            return True
        self.hwnd = hwnd
        self.ok = bool(self._msg(ABM_NEW)[0])
        return self.ok

    def position(self, rc):
        """rc = مستطیل دلخواه (l, t, r, b) با لبه‌ی پایین روی لبه‌ی پایین work area؛
        خروجی: مستطیل نهایی بعد از QUERYPOS/SETPOS یا None (ثبت نشده/خطا)."""
        if not self.ok:
            return None
        size = rc[2] - rc[0] if self.edge in ("left", "right") else rc[3] - rc[1]
        ret, out = self._msg(ABM_QUERYPOS, rc)
        if not out:
            return None
        out = mini_appbar_adjust(out, size, self.edge)
        ret, out2 = self._msg(ABM_SETPOS, out)
        if not ret and out2 is None:
            return None
        self.rect = out
        return out

    def remove(self):
        if self.ok:
            self._msg(ABM_REMOVE)
        self.ok = False
        self.rect = None
