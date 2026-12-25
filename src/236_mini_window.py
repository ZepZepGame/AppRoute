# ---------- M5.2: پنجره‌ی Mini (نوار بدون قاب بالای نوار وظیفه) ----------
MINI_EX_TOOLWINDOW = 0x00000080
MINI_EX_APPWINDOW = 0x00040000
MINI_EX_NOACTIVATE = 0x08000000
MINI_EDGES = {0: "left", 1: "top", 2: "right", 3: "bottom"}
MINI_STRIP = 2      # px ارتفاع نوار در حالت Auto-hide
MINI_DEFAULTS = {"enabled": False, "rows": 1, "names": False, "single_click": False, "reserve": False,
                 "side": "ltr", "tab": "programs", "monitor": 0, "width_mode": "full",
                 "autohide": False, "close_to": "full", "edge": "bottom"}
MINI_TITLE = "SMMiniBar"      # برای پیدا کردن نوار نسخه‌های دیگر


def mini_ex_style(ex):
    """WS_EX جدید: بدون دکمه‌ی نوار وظیفه/Alt-Tab و بدون گرفتن فوکوس (تابع خالص)."""
    return (int(ex) | MINI_EX_TOOLWINDOW | MINI_EX_NOACTIVATE) & ~MINI_EX_APPWINDOW & 0xFFFFFFFF


def mini_snap_target(point, monitors):
    """U32: نقطه‌ی رها شدن موس -> (شماره‌ی مانیتور، لبه‌ی چسبیدن) (تابع خالص).
    monitors = [(l, t, r, b, ...)] به ترتیب mini_monitors() (اصلی اول). نقطه‌ی بیرون از همه = نزدیک‌ترین مانیتور.
    لبه = نزدیک‌ترین لبه‌ی همان مانیتور؛ برابری = ترتیب bottom, top, left, right. بدون مانیتور = None."""
    if not monitors:
        return None
    px, py = int(point[0]), int(point[1])
    best, best_d = 0, None
    for i, m in enumerate(monitors):
        l, t, r, b = m[:4]
        dx = max(l - px, 0, px - (r - 1))
        dy = max(t - py, 0, py - (b - 1))
        d = dx * dx + dy * dy
        if best_d is None or d < best_d:
            best, best_d = i, d
    l, t, r, b = monitors[best][:4]
    px, py = min(max(px, l), r - 1), min(max(py, t), b - 1)
    dist = {"bottom": b - 1 - py, "top": py - t, "left": px - l, "right": r - 1 - px}
    edge = min(("bottom", "top", "left", "right"), key=lambda k: dist[k])
    return best, edge


def menu_fg_install():
    """منوی بازشده از پنجره‌ای که فوکوس نمی‌گیرد (Mini: WS_EX_NOACTIVATE) در ویندوز با کلیک بیرون بسته نمی‌شود.
    قبل از هر tk_popup، اگر برنامه جلو نیست پنجره‌ی زیر موس جلو آورده می‌شود؛ بعد از بستن، پنجره‌ی قبلی برمی‌گردد."""
    if not IS_WIN or getattr(tk.Menu, "_sm_fg", False):
        return False
    original = tk.Menu.tk_popup

    def tk_popup(self, x, y, entry=""):
        restore = menu_take_foreground(self, x, y)
        try:
            original(self, x, y, entry)
        finally:
            if restore is not None:
                self._root().after(150, restore)          # اول دستور انتخاب‌شده اجرا شود

    tk.Menu.tk_popup, tk.Menu._sm_fg = tk_popup, True
    return True


def menu_take_foreground(menu, x, y, u32=None, pid=None):
    """-> تابع برگرداندن فوکوس، یا None اگر برنامه خودش جلو بود / خطا."""
    try:
        import ctypes
        if u32 is None:
            u32 = ctypes.WinDLL("user32")
            u32.GetForegroundWindow.restype = ctypes.c_void_p
            u32.GetAncestor.restype = ctypes.c_void_p
            u32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
            u32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        prev = u32.GetForegroundWindow()
        owner = ctypes.c_ulong(0)
        u32.GetWindowThreadProcessId(prev, ctypes.byref(owner))
        if owner.value == (os.getpid() if pid is None else pid):
            return None
        under = menu._root().winfo_containing(x, y) or menu.master
        win = under.winfo_toplevel()
        h = win.winfo_id()
        hwnd = u32.GetAncestor(h, 2) or h                 # GA_ROOT
        if not u32.SetForegroundWindow(hwnd):
            return None

        def restore():
            if prev and u32.GetForegroundWindow() == hwnd:   # کاربر جای دیگر کلیک نکرده و پنجره‌ای باز نشده
                u32.SetForegroundWindow(prev)

        return restore
    except Exception:
        return None


def mini_win_noactivate(win, click_through=False):
    """U32: Toplevel بی‌قاب را بدون فعال‌سازی/دکمه‌ی نوار وظیفه می‌کند (WS_EX_TOOLWINDOW|NOACTIVATE)؛
    click_through = موس از آن رد می‌شود (WS_EX_TRANSPARENT). خطا/غیرویندوز = False، بدون کرش."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        u32 = ctypes.WinDLL("user32")
        u32.GetAncestor.restype = ctypes.c_void_p
        u32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        get = getattr(u32, "GetWindowLongPtrW", None) or u32.GetWindowLongW
        setl = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
        get.restype, get.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int]
        setl.restype, setl.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        u32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        win.update_idletasks()
        h = win.winfo_id()
        hwnd = ctypes.c_void_p(u32.GetAncestor(ctypes.c_void_p(h), 2) or h)      # GA_ROOT
        ex = mini_ex_style(get(hwnd, -20))
        if click_through:
            ex |= 0x00000020                                                   # WS_EX_TRANSPARENT
        setl(hwnd, -20, ex)
        # SWP_NOMOVE|NOSIZE|NOZORDER|NOACTIVATE|FRAMECHANGED
        u32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
        return True
    except Exception:
        return False


def mini_avoid(rect, others, edge):
    """(x, y, w, h) را از روی نوارهای دیگر به سمت داخل صفحه هل می‌دهد (تابع خالص). others = (l, t, r, b)."""
    x, y, w, h = rect
    for _ in range(len(others)):
        hit = next((o for o in others if x < o[2] and o[0] < x + w and y < o[3] and o[1] < y + h), None)
        if not hit:
            break
        if edge == "top":
            y = hit[3]
        elif edge == "left":
            x = hit[2]
        elif edge == "right":
            x = hit[0] - w
        else:
            y = hit[1] - h
    return x, y, w, h


def mini_other_bars():
    """مستطیل نوار Mini نسخه‌های دیگر برنامه؛ غیرویندوز/خطا = []."""
    if not IS_WIN:
        return []
    out = []
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.WinDLL("user32")
        u32.FindWindowExW.restype = wintypes.HWND
        u32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
        u32.IsWindowVisible.argtypes = [wintypes.HWND]
        u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        hwnd = u32.FindWindowExW(None, None, None, MINI_TITLE)
        while hwnd and len(out) < 16:
            pid, rc = wintypes.DWORD(0), wintypes.RECT()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != os.getpid() and u32.IsWindowVisible(hwnd) and u32.GetWindowRect(hwnd, ctypes.byref(rc)):
                out.append((rc.left, rc.top, rc.right, rc.bottom))
            hwnd = u32.FindWindowExW(None, hwnd, None, MINI_TITLE)
    except Exception:
        return []
    return out


def mini_theme(light):
    """رنگ‌های نوار Mini؛ هماهنگ با نوار وظیفه‌ی ویندوز (روشن/تیره)."""
    if light:
        return {"bg": "#f3f3f3", "fg": "#1b1b1b", "dim": "#6b6b6b", "hover": "#e0e0e0",
                "accent": "#0067c0", "line": "#d0d0d0"}
    return {"bg": "#202020", "fg": "#f0f0f0", "dim": "#9a9a9a", "hover": "#3a3a3a",
            "accent": "#4cc2ff", "line": "#3a3a3a"}


def mini_system_light():
    """True اگر ویندوز روی تم روشن باشد (AppsUseLightTheme)؛ نامعلوم = روشن."""
    if not IS_WIN:
        return True
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return bool(winreg.QueryValueEx(k, "AppsUseLightTheme")[0])
    except Exception:
        return True


def mini_system_info(widget, point=None):
    """اطلاعات مانیتور/نوار وظیفه برای mini_geometry.

    خروجی: dict(monitor, work, edge, rect, dpi, autohide)؛ مستطیل‌ها (l, t, r, b).
    point = نقطه‌ای روی مانیتور دلخواه؛ پیش‌فرض مانیتور اصلی (جای نوار وظیفه).
    هر خطای API = fallback به اندازه‌ی صفحه‌ی Tk (edge=None)، بدون کرش.
    """
    sw, sh = widget.winfo_screenwidth(), widget.winfo_screenheight()
    try:
        dpi = int(round(widget.winfo_fpixels("1i")))
    except Exception:
        dpi = 96
    info = {"monitor": (0, 0, sw, sh), "work": (0, 0, sw, sh), "edge": None,
            "rect": None, "dpi": dpi, "autohide": False}
    if not IS_WIN:
        return info
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.windll.user32

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        class APPBARDATA(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
                        ("uCallbackMessage", wintypes.UINT), ("uEdge", wintypes.UINT),
                        ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]
        u32.MonitorFromPoint.restype = wintypes.HANDLE
        u32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        pt = wintypes.POINT(int(point[0]), int(point[1])) if point else wintypes.POINT(0, 0)
        hmon = u32.MonitorFromPoint(pt, 1)            # MONITOR_DEFAULTTOPRIMARY
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        u32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
        primary = True
        if u32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            primary = bool(mi.dwFlags & 1)       # MONITORINFOF_PRIMARY
            m, w = mi.rcMonitor, mi.rcWork
            info["monitor"] = (m.left, m.top, m.right, m.bottom)
            info["work"] = (w.left, w.top, w.right, w.bottom)
        try:
            shell = ctypes.windll.shell32
            shell.SHAppBarMessage.restype = ctypes.c_size_t
            shell.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(APPBARDATA)]
            abd = APPBARDATA()
            abd.cbSize = ctypes.sizeof(APPBARDATA)
            if primary and shell.SHAppBarMessage(5, ctypes.byref(abd)):   # ABM_GETTASKBARPOS (فقط مانیتور اصلی)
                r = abd.rc
                info["rect"] = (r.left, r.top, r.right, r.bottom)
                info["edge"] = MINI_EDGES.get(int(abd.uEdge))
            info["autohide"] = bool(shell.SHAppBarMessage(4, ctypes.byref(abd)) & 1)   # ABM_GETSTATE
        except Exception:
            pass
    except Exception:
        pass
    return info


class MiniBar(tk.Toplevel):
    """نمای Mini: Toplevel بدون قاب، topmost، بدون دکمه‌ی نوار وظیفه، بدون گرفتن فوکوس.
    فقط ظرف است (self.body)؛ محتوا در M6 پر می‌شود و منطق برنامه اینجا تکرار نمی‌شود."""

    def __init__(self, app, rows=1, width_mode="full", content_w=0, light=None, reserve=False, edge="bottom"):
        super().__init__(app)
        self.app = app
        self.edge = edge
        self.title(MINI_TITLE)
        self.rows = rows
        self.width_mode = width_mode
        self.content_w = content_w
        self.reserved_h = 0          # M5.3: ارتفاعی که AppBar از work area گرفته (قبل از چینش برمی‌گردد)
        self.last_geo = None
        self.reserve = bool(reserve)   # M5.3: AppBar (رزرو جا) در برابر Overlay
        self.collapsed = False         # M5.4: Auto-hide = نوار 2px
        self.full_rect = None          # مستطیل بازِ نوار (برای hover)
        self.monitor = None
        self.point = None              # M5.4: نقطه‌ی روی مانیتور انتخابی (None = اصلی)
        self.appbar = None
        self._sig = None
        self.set_theme(mini_system_light() if light is None else light)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.body = tk.Frame(self, bg=self.theme["bg"], highlightthickness=1,
                             highlightbackground=self.theme["line"])
        self.body.pack(fill="both", expand=True)

    def set_theme(self, light):
        self.theme = mini_theme(light)
        self.configure(bg=self.theme["bg"])
        if hasattr(self, "body"):
            self.body.configure(bg=self.theme["bg"], highlightbackground=self.theme["line"])

    def compute(self):
        info = mini_system_info(self, self.point)
        wl, wt, wr, wb = info["work"]
        r = self.reserved_h or 0          # ضخامت رزرو شده‌ی خودمان به work area برگردد
        wl -= r if self.edge == "left" else 0
        wt -= r if self.edge == "top" else 0
        wr += r if self.edge == "right" else 0
        wb += r if self.edge == "bottom" else 0
        geo = mini_geometry(info["monitor"], (wl, wt, wr, wb), info["edge"], info["rect"], info["dpi"],
                            self.rows, self.width_mode, self.content_w, self.edge)
        return geo, info

    def preview_rect(self, edge, point):
        """U32: مستطیل (x, y, w, h) نوار اگر به لبه‌ی edge از مانیتور point بچسبد (فقط پیش‌نمایش درگ؛ چیزی را عوض نمی‌کند)."""
        info = mini_system_info(self, point)
        wl, wt, wr, wb = info["work"]
        r = self.reserved_h or 0
        if r and info["monitor"] == self.monitor:     # work area همین مانیتور شامل رزرو خودمان است؛ مثل compute() برگردانده می‌شود
            wl -= r if self.edge == "left" else 0
            wt -= r if self.edge == "top" else 0
            wr += r if self.edge == "right" else 0
            wb += r if self.edge == "bottom" else 0
        geo = mini_geometry(info["monitor"], (wl, wt, wr, wb), info["edge"], info["rect"], info["dpi"],
                            self.rows, self.width_mode, self.content_w, edge)
        return geo["x"], geo["y"], geo["w"], geo["h"]

    def place_bar(self):
        """موقعیت/اندازه را حساب و اعمال می‌کند؛ اگر عوض شد True."""
        geo, info = self.compute()
        self.monitor = info["monitor"]
        x, y, w, h = geo["x"], geo["y"], geo["w"], geo["h"]
        rect = None
        if self.reserve and not self.collapsed:
            if self.edge in ("left", "right"):
                rect = self.reserve_rect((x, y, x + w, y + h))
            else:
                rect = self.reserve_rect((info["monitor"][0], y, info["monitor"][2], y + h))
        if rect:
            x, y, w, h = rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1]
        else:                             # Overlay: روی نوار نسخه‌ی دیگر نیفتد (AppBar خودش می‌چیند)
            x, y, w, h = mini_avoid((x, y, w, h), mini_other_bars(), self.edge)
        self.full_rect = (x, y, w, h)
        if self.collapsed:
            if self.edge == "top":
                h = MINI_STRIP
            elif self.edge == "left":
                w = MINI_STRIP
            elif self.edge == "right":
                x, w = x + w - MINI_STRIP, MINI_STRIP
            else:
                y, h = y + h - MINI_STRIP, MINI_STRIP
        key = (x, y, w, h)
        if key == self.last_geo:
            return False
        self.last_geo = key
        self.geometry(f"{w}x{h}{x:+d}{y:+d}")
        self._sig = self.signature()
        return True

    def set_collapsed(self, flag):
        flag = bool(flag)
        if flag == self.collapsed:
            return
        self.collapsed = flag
        self.last_geo = None
        if self.winfo_viewable():
            self.place_bar()

    def signature(self):
        info = mini_system_info(self, self.point)
        return (info["monitor"], info["work"], info["edge"], info["rect"], info["dpi"])

    def reserve_rect(self, want):
        """AppBar را ثبت/جابه‌جا می‌کند؛ مستطیل نهایی یا None (fallback = Overlay)."""
        if not IS_WIN:
            return None
        try:
            if self.appbar is None:
                self.appbar = MiniAppBar(log=lambda m: self.app.log(m))
            if not self.appbar.register(self._hwnd()):
                self.reserved_h = 0
                return None
            self.appbar.edge = self.edge
            rect = self.appbar.position(want)
        except Exception as e:
            self.app.log(f"mini: reserve failed: {type(e).__name__}")
            rect = None
        side = self.edge in ("left", "right")
        self.reserved_h = ((rect[2] - rect[0]) if side else (rect[3] - rect[1])) if rect else 0
        if rect and rect != getattr(self, "_chk_rect", None):
            self._chk_rect = rect
            self.after(500, self.verify_reserve)          # V7: بعد از رزرو، work area واقعی باید با جای رزروشده بخوند
        return rect

    def verify_reserve(self):
        """V7: اگر work area ویندوز با مستطیل رزروشده متفاوت بود (جای خالی/عدم رزرو)، برای این نشست Overlay."""
        try:
            if not (self.reserve and self.appbar and self.appbar.rect and self.winfo_exists()):
                return
            info = mini_system_info(self, self.point)
            wl, wt, wr, wb = info["work"]
            r = self.appbar.rect
            gap = {"bottom": wb - r[1], "top": r[3] - wt, "left": r[2] - wl, "right": wr - r[0]}[self.edge]
            self.app.log(f"mini: reserve check edge={self.edge} rect={r} work={info['work']} "
                         f"monitor={info['monitor']} dpi={info['dpi']} gap={gap}")
            if abs(gap) > 4:
                self.app.log("mini: reserve mismatch -> Overlay for this session")
                self.set_reserve(False)
        except Exception as e:
            self.app.log(f"mini: reserve check failed: {type(e).__name__}")

    def set_reserve(self, on):
        """Reserve space روشن/خاموش (Overlay)؛ جای رزرو شده برمی‌گردد."""
        self.reserve = bool(on)
        if not self.reserve:
            self.release()
        self.last_geo = None
        if self.winfo_viewable():
            self.place_bar()

    def release(self):
        if self.appbar is not None:
            try:
                self.appbar.remove()
            except Exception:
                pass
        self.reserved_h = 0

    def poll(self):
        """هر ~1 ثانیه از tick صدا بزن: تغییر work area/نوار وظیفه/رزولوشن/DPI → بازچینی. True = عوض شد."""
        if not self.winfo_viewable():
            return False
        if self.signature() == self._sig:
            return False
        self.last_geo = None
        return self.place_bar()

    def _hwnd(self):
        import ctypes
        h = self.winfo_id()
        root = ctypes.windll.user32.GetAncestor(ctypes.c_void_p(h), 2)    # GA_ROOT
        return root or h

    def _native_style(self):
        """WS_EX_TOOLWINDOW|NOACTIVATE + topmost بدون فعال‌سازی؛ خطا = فقط لاگ."""
        if not IS_WIN:
            return False
        try:
            import ctypes
            u32 = ctypes.windll.user32
            hwnd = ctypes.c_void_p(self._hwnd())
            get = getattr(u32, "GetWindowLongPtrW", None) or u32.GetWindowLongW
            setl = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
            get.restype, get.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int]
            setl.restype, setl.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
            ex = get(hwnd, -20)                                          # GWL_EXSTYLE
            setl(hwnd, -20, mini_ex_style(ex))
            u32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                         ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            # HWND_TOPMOST، SWP_NOMOVE|NOSIZE|NOACTIVATE|SHOWWINDOW|FRAMECHANGED
            u32.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0040 | 0x0020)
            u32.ShowWindow(hwnd, 4)                                      # SW_SHOWNOACTIVATE
            return True
        except Exception as e:
            try:
                self.app.log(f"mini: native style failed: {type(e).__name__}")
            except Exception:
                pass
            return False

    def show(self):
        self.update_idletasks()
        self.last_geo = None
        self.place_bar()
        self.deiconify()
        self.update_idletasks()
        self._native_style()
        self.lift()

    def hide(self):
        self.release()
        self.last_geo = None
        self.withdraw()

    def destroy(self):
        self.release()
        super().destroy()


def mini_cfg(raw):
    """settings["mini"] را کامل و اعتبارسنجی می‌کند (فایل قدیمی بدون این کلید سالم لود می‌شود)."""
    raw = raw if isinstance(raw, dict) else {}
    cfg = {}
    for k, d in MINI_DEFAULTS.items():
        v = raw.get(k, d)
        if isinstance(d, bool):
            cfg[k] = v if isinstance(v, bool) else d
        elif isinstance(d, int):
            cfg[k] = v if isinstance(v, int) and not isinstance(v, bool) else d
        else:
            cfg[k] = v if isinstance(v, str) else d
    cfg["rows"] = max(1, min(MINI_MAX_ROWS, cfg["rows"]))
    cfg["monitor"] = max(0, cfg["monitor"])
    for key, ok in (("width_mode", ("full", "compact")), ("side", ("ltr", "rtl")),
                    ("tab", ("programs", "tunnel", "traffic", "ai")), ("close_to", ("full", "tray")),
                    ("edge", ("bottom", "top", "left", "right"))):
        if cfg[key] not in ok:
            cfg[key] = MINI_DEFAULTS[key]
    return cfg


def mini_is_fullscreen(rect, monitor, cls=""):
    """پنجره‌ی پیش‌زمینه کل مانیتور را پوشانده (بازی/ویدیو تمام‌صفحه)؟ (تابع خالص)
    Maximize عادی نوار وظیفه را نمی‌پوشاند و شامل نمی‌شود؛ دسکتاپ/نوار وظیفه هم نه."""
    if not rect or not monitor or cls in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return False
    l, t, r, b = rect
    ml, mt, mr, mb = monitor
    return l <= ml and t <= mt and r >= mr and b >= mb


def mini_foreground():
    """(rect, class, pid) پنجره‌ی پیش‌زمینه؛ خطا یا غیرویندوز = (None, "", 0)."""
    if not IS_WIN:
        return None, "", 0
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.windll.user32
        u32.GetForegroundWindow.restype = wintypes.HWND
        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return None, "", 0
        rc = wintypes.RECT()
        u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        if not u32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return None, "", 0
        buf = ctypes.create_unicode_buffer(64)
        u32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u32.GetClassNameW(hwnd, buf, 64)
        pid = wintypes.DWORD(0)
        u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return (rc.left, rc.top, rc.right, rc.bottom), buf.value, int(pid.value)
    except Exception:
        return None, "", 0


def mini_monitors():
    """[(l, t, r, b, primary)] همه‌ی مانیتورها؛ اصلی اول، بقیه از چپ به راست. غیرویندوز/خطا = []."""
    if not IS_WIN:
        return []
    out = []
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.windll.user32

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        u32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
        proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HANDLE, wintypes.HDC,
                                  ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        def cb(hmon, _hdc, _rc, _lp):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if u32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcMonitor
                out.append((r.left, r.top, r.right, r.bottom, bool(mi.dwFlags & 1)))
            return 1
        u32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, proc, wintypes.LPARAM]
        u32.EnumDisplayMonitors(None, None, proc(cb), 0)
    except Exception:
        return []
    out.sort(key=lambda m: (not m[4], m[0], m[1]))
    return out


def mini_monitor_point(idx, monitors=None):
    """مرکز مانیتور شماره‌ی idx (0 = اصلی → None). شماره‌ی نامعتبر (مانیتور جدا شده) = None = اصلی."""
    ms = mini_monitors() if monitors is None else monitors
    if idx <= 0 or idx >= len(ms):
        return None
    l, t, r, b = ms[idx][:4]
    return ((l + r) // 2, (t + b) // 2)
