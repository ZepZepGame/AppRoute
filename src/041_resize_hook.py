# ---------------------------------------------------------------------------
# WR1: تغییر اندازه‌ی سبک پنجره — هنگام کشیدن لبه فقط کادر خط‌چین جابه‌جا می‌شود
# و اندازه‌ی واقعی با رها کردن ماوس یک‌باره اعمال می‌شود (Esc = لغو)
# ---------------------------------------------------------------------------
def resize_rect(ht, rect, dx, dy, min_w, min_h):
    """ht = کد HT ویندوز (10..17)؛ rect = (l, t, r, b). تابع خالص."""
    l, t, r, b = rect
    if ht in (10, 13, 16):
        l = min(l + dx, r - min_w)
    if ht in (11, 14, 17):
        r = max(r + dx, l + min_w)
    if ht in (12, 13, 14):
        t = min(t + dy, b - min_h)
    if ht in (15, 16, 17):
        b = max(b + dy, t + min_h)
    return l, t, r, b


class ResizeHook:
    WM_NCLBUTTONDOWN = 0x00A1
    GWL_WNDPROC = -4
    BAR = 4

    def __init__(self, root):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.root = root
        self.old = None
        self.hwnd = None
        self.drag = None
        self.busy = False
        self.pending = None          # کد HT لبه؛ _wndproc فقط همین را پر می‌کند و _pump روی Tk برمی‌دارد
        u32 = self.u32 = ctypes.WinDLL("user32")
        LRESULT = ctypes.c_ssize_t
        self.WNDPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_void_p, ctypes.c_uint,
                                          ctypes.c_size_t, ctypes.c_ssize_t)
        self.SetLong = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
        self.SetLong.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        self.SetLong.restype = ctypes.c_void_p
        u32.CallWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                        ctypes.c_size_t, ctypes.c_ssize_t]
        u32.CallWindowProcW.restype = LRESULT
        u32.GetParent.argtypes = [ctypes.c_void_p]
        u32.GetParent.restype = ctypes.c_void_p
        u32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        u32.GetCursorPos.argtypes = [ctypes.c_void_p]
        u32.GetAsyncKeyState.restype = ctypes.c_short
        u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        u32.IsZoomed.argtypes = [ctypes.c_void_p]
        u32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        self._proc = self.WNDPROC(self._wndproc)   # نگه داشته شود تا GC نشود

    def hook(self):
        self.root.update_idletasks()
        inner = self.root.winfo_id()
        self.hwnd = self.u32.GetParent(inner) or inner
        self.old = self.SetLong(self.hwnd, self.GWL_WNDPROC,
                                self.ct.cast(self._proc, self.ct.c_void_p))
        self._pump()

    def _pump(self):
        self.root.after(30, self._pump)
        ht, self.pending = self.pending, None
        if ht is not None:
            self._begin(ht)

    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == self.WM_NCLBUTTONDOWN and 10 <= wp <= 17 and not self.u32.IsZoomed(hwnd):
            if not self.busy:             # اینجا هیچ فراخوانی Tk مجاز نیست (کرش سخت)
                self.busy = True
                self.pending = int(wp)
            return 0
        if not self.old:
            return 0
        return self.u32.CallWindowProcW(self.old, hwnd, msg, wp, lp)

    def _down(self):
        vk = 0x02 if self.u32.GetSystemMetrics(23) else 0x01     # دکمه‌های جابه‌جاشده
        return bool(self.u32.GetAsyncKeyState(vk) & 0x8000)

    def _cursor(self):
        p = self.wt.POINT()
        self.u32.GetCursorPos(self.ct.byref(p))
        return p.x, p.y

    def _begin(self, ht):
        try:
            self.u32.SetForegroundWindow(self.hwnd)
            if not self._down():
                self.busy = False
                return
            rc = self.wt.RECT()
            self.u32.GetWindowRect(self.hwnd, self.ct.byref(rc))
            rect = (rc.left, rc.top, rc.right, rc.bottom)
            inset = (0, 0, 0, 0)          # حاشیه‌ی نامرئی پنجره در Win10/11
            try:
                vis = self.wt.RECT()
                dwm = self.ct.WinDLL("dwmapi")
                if dwm.DwmGetWindowAttribute(self.ct.c_void_p(self.hwnd), 9,
                                             self.ct.byref(vis), self.ct.sizeof(vis)) == 0:
                    inset = (vis.left - rc.left, vis.top - rc.top,
                             rc.right - vis.right, rc.bottom - vis.bottom)
            except (OSError, AttributeError):
                pass
            mw, mh = self.root.minsize()
            min_w = max(220, mw + (rc.right - rc.left) - self.root.winfo_width())
            min_h = max(150, mh + (rc.bottom - rc.top) - self.root.winfo_height())
            frame = (rc.right - rc.left - self.root.winfo_width(),
                     rc.bottom - rc.top - self.root.winfo_height())
            self.drag = {"ht": ht, "rect": rect, "new": rect, "start": self._cursor(),
                         "inset": inset, "min": (min_w, min_h), "bars": [], "frame": frame}
            self._poll()
        except Exception:
            self._end(False)

    def _poll(self):
        d = self.drag
        if d is None:
            return
        try:
            if self.u32.GetAsyncKeyState(0x1B) & 0x8000:      # Esc
                self._end(False)
                return
            x, y = self._cursor()
            new = resize_rect(d["ht"], d["rect"], x - d["start"][0], y - d["start"][1], *d["min"])
            if new != d["new"]:
                d["new"] = new
                self._draw()
            if not self._down():
                self._end(True)
                return
            self.root.after(15, self._poll)
        except Exception:
            self._end(False)

    def _make_bars(self):
        long_w = self.root.winfo_vrootwidth() + 200
        long_h = self.root.winfo_vrootheight() + 200
        bars = []
        for horiz in (True, True, False, False):
            top = tk.Toplevel(self.root)
            top.withdraw()
            top.overrideredirect(True)
            top.attributes("-topmost", True)
            cv = tk.Canvas(top, bg="#111111", highlightthickness=0, bd=0,
                           width=1, height=1)
            cv.pack(fill="both", expand=True)
            for p in range(0, long_w if horiz else long_h, 14):
                box = (p, 0, p + 8, self.BAR) if horiz else (0, p, self.BAR, p + 8)
                cv.create_rectangle(*box, fill="#ffffff", width=0)
            bars.append(top)
        return bars

    def _draw(self):
        d = self.drag
        if not d["bars"]:
            d["bars"] = self._make_bars()
        l, t, r, b = d["new"]
        il, it, ir, ib = d["inset"]
        l, t, r, b = l + il, t + it, r - ir, b - ib
        w, h, n = max(1, r - l), max(1, b - t), self.BAR
        geoms = ((w, n, l, t), (w, n, l, b - n), (n, h, l, t), (n, h, r - n, t))
        for top, (gw, gh, gx, gy) in zip(d["bars"], geoms):
            top.geometry("%dx%d+%d+%d" % (gw, gh, gx, gy))
            top.deiconify()

    def _end(self, apply):
        d, self.drag = self.drag, None
        self.busy = False
        if d is None:
            return
        for top in d["bars"]:
            try:
                top.destroy()
            except tk.TclError:
                pass
        if apply and d["new"] != d["rect"]:
            l, t, r, b = d["new"]
            # با خود Tk اعمال شود؛ SetWindowPos از ctypes پیام‌ها را تودرتو داخل _wndproc می‌برد
            fw, fh = d["frame"]
            self.root.geometry("%dx%d+%d+%d" % (r - l - fw, b - t - fh, l, t))


