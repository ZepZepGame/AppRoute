# ---------- نشانگر «صبر کن» با ساعت شنی: پنجره‌ی Win32 در رشته‌ی جدا، تا وقتی رشته‌ی رابط قفل است هم بچرخد ----------
BUSY_STALL_SEC = 0.7                       # رابط این‌قدر جواب ندهد = حس هنگ


def hourglass_shapes(phase, cx, cy, r):
    """phase = ثانیه در [0,1). -> (قاب، شن‌ها)؛ 0.3 ثانیه‌ی اول چرخش 180 درجه، بعد ریختن شن."""
    turn = min(1.0, phase / 0.3)
    turn = turn * turn * (3 - 2 * turn)
    ang = math.pi * (1 - turn)
    fill = max(0.0, (phase - 0.3) / 0.7)          # 0 = همه بالا، 1 = همه پایین
    w, h = r * 0.62, r

    def rot(pts):
        c, s = math.cos(ang), math.sin(ang)
        return [(round(cx + x * c - y * s), round(cy + x * s + y * c)) for x, y in pts]
    frame = [rot([(-w, -h), (w, -h), (0, 0)]), rot([(0, 0), (w, h), (-w, h)])]
    sand = []
    top = h * (1 - fill) * 0.85
    if top > 1:
        sand.append(rot([(-w * top / h, -top), (w * top / h, -top), (0, 0)]))
    low = h * (1 - fill * 0.85)                   # سطح شن پایین (y مثبت = پایین)
    if h - low > 1:
        sand.append(rot([(-w * low / h, low), (w * low / h, low), (w, h), (-w, h)]))
    return frame, sand


class BusyOverlay:
    """رشته‌ی رابط فقط فیلدها را می‌نویسد (beat/set)؛ ساخت و رسم پنجره کامل در رشته‌ی خودش است."""

    def __init__(self):
        self.text, self.wait_text = "", ""
        self.anchor = None                        # (x, y, w, h) پنجره‌ی دیده‌شده؛ None = پایین صفحه
        self.colors = ("#2b2f3a", "#ffffff", "#e8b339", "#4a5060")    # زمینه، متن، شن، خط
        self.last_beat = 0.0
        self.main_tid = threading.get_native_id()
        self.ok = sys.platform == "win32"
        if self.ok:
            threading.Thread(target=self._run, daemon=True).start()

    @staticmethod
    def foreground_ours():
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.WinDLL("user32")
            u.GetForegroundWindow.restype = wintypes.HWND
            u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
            return pid.value == os.getpid()
        except Exception:
            return False

    def _run(self):
        try:
            self._loop()
        except Exception:
            self.ok = False                       # بدون نشانگر، همان toast قبلی می‌ماند

    def _loop(self):
        import ctypes
        from ctypes import wintypes as W
        u, g, k = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("kernel32")
        H = ctypes.c_void_p                       # همه‌ی هندل‌ها؛ بدون argtypes روی 64بیت بریده می‌شوند
        I, U32 = ctypes.c_int, W.DWORD

        def sig(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f

        class WNDCLASS(ctypes.Structure):
            _fields_ = [("style", W.UINT), ("proc", H), ("ce", I), ("we", I), ("inst", H), ("icon", H),
                        ("cursor", H), ("brush", H), ("menu", W.LPCWSTR), ("name", W.LPCWSTR)]

        class GUIINFO(ctypes.Structure):
            _fields_ = [("size", U32), ("flags", U32), ("a", H), ("b", H), ("c", H), ("d", H), ("e", H),
                        ("f", H), ("rc", W.RECT)]
        P = ctypes.POINTER
        inst = sig(k, "GetModuleHandleW", H, W.LPCWSTR)(None)
        register = sig(u, "RegisterClassW", W.ATOM, P(WNDCLASS))
        create = sig(u, "CreateWindowExW", H, U32, W.LPCWSTR, W.LPCWSTR, U32, I, I, I, I, H, H, H, H)
        layered = sig(u, "SetLayeredWindowAttributes", W.BOOL, H, U32, W.BYTE, U32)
        setpos = sig(u, "SetWindowPos", W.BOOL, H, H, I, I, I, I, W.UINT)
        show = sig(u, "ShowWindow", W.BOOL, H, I)
        peek = sig(u, "PeekMessageW", W.BOOL, P(W.MSG), H, W.UINT, W.UINT, W.UINT)
        dispatch = sig(u, "DispatchMessageW", H, P(W.MSG))
        getdc = sig(u, "GetDC", H, H)
        reldc = sig(u, "ReleaseDC", I, H, H)
        fillrect = sig(u, "FillRect", I, H, P(W.RECT), H)
        framerect = sig(u, "FrameRect", I, H, P(W.RECT), H)
        drawtext = sig(u, "DrawTextW", I, H, W.LPCWSTR, I, P(W.RECT), W.UINT)
        guiinfo = sig(u, "GetGUIThreadInfo", W.BOOL, U32, P(GUIINFO))
        sysparam = sig(u, "SystemParametersInfoW", W.BOOL, W.UINT, W.UINT, H, W.UINT)
        memdc = sig(g, "CreateCompatibleDC", H, H)
        membmp = sig(g, "CreateCompatibleBitmap", H, H, I, I)
        select = sig(g, "SelectObject", H, H, H)
        delete = sig(g, "DeleteObject", W.BOOL, H)
        deldc = sig(g, "DeleteDC", W.BOOL, H)
        brush = sig(g, "CreateSolidBrush", H, U32)
        pen = sig(g, "CreatePen", H, I, I, U32)
        polygon = sig(g, "Polygon", W.BOOL, H, P(W.POINT), I)
        nullbrush = sig(g, "GetStockObject", H, I)(5)
        textcolor = sig(g, "SetTextColor", U32, H, U32)
        bkmode = sig(g, "SetBkMode", I, H, I)
        extent = sig(g, "GetTextExtentPoint32W", W.BOOL, H, W.LPCWSTR, I, P(W.SIZE))
        blit = sig(g, "BitBlt", W.BOOL, H, I, I, I, I, H, I, I, U32)
        caps = sig(g, "GetDeviceCaps", I, H, I)
        mkfont = sig(g, "CreateFontW", H, I, I, I, I, I, U32, U32, U32, U32, U32, U32, U32, U32, W.LPCWSTR)

        screen = getdc(None)
        scale = (caps(screen, 88) or 96) / 96.0
        reldc(None, screen)
        wc = WNDCLASS()
        wc.proc = ctypes.cast(u.DefWindowProcW, H)    # بدون callback پایتون
        wc.inst, wc.name = inst, "AppBusyOverlay"
        register(ctypes.byref(wc))
        # TOPMOST | TOOLWINDOW | NOACTIVATE | TRANSPARENT (کلیک رد می‌شود) | LAYERED؛ WS_POPUP
        hwnd = create(0x8 | 0x80 | 0x08000000 | 0x20 | 0x80000, wc.name, "", 0x80000000,
                      0, 0, 10, 10, None, None, inst, None)
        if not hwnd:
            raise OSError("overlay window")
        layered(hwnd, 0, 245, 2)
        font = mkfont(-round(14 * scale), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")

        def rgb(c):
            return int(c[5:7] + c[3:5] + c[1:3], 16)
        msg, visible, since = W.MSG(), False, 0.0
        while True:
            while peek(ctypes.byref(msg), None, 0, 0, 1):
                dispatch(ctypes.byref(msg))
            now = time.monotonic()
            stalled = bool(self.last_beat) and now - self.last_beat > BUSY_STALL_SEC
            if stalled:
                gi = GUIINFO()
                gi.size = ctypes.sizeof(gi)
                if guiinfo(self.main_tid, ctypes.byref(gi)) and gi.flags & 0x1E:   # منو باز / جابه‌جایی پنجره
                    stalled = False
            text = self.text or (self.wait_text if stalled else "")
            if not text or not self.foreground_ours():
                if visible:
                    show(hwnd, 0)
                    visible = False
                time.sleep(0.1)
                continue
            if not visible:
                since = now
            screen = getdc(None)
            dc = memdc(screen)
            oldf = select(dc, font)
            size = W.SIZE()
            extent(dc, text, len(text), ctypes.byref(size))
            pad, icon, hh = round(14 * scale), round(22 * scale), round(40 * scale)
            ww = min(size.cx, round(560 * scale)) + icon + pad * 3
            bmp = membmp(screen, ww, hh)
            oldb = select(dc, bmp)
            bg, fg, sandc, border = (rgb(c) for c in self.colors)
            full = W.RECT(0, 0, ww, hh)
            for color, fn in ((bg, fillrect), (border, framerect)):
                br = brush(color)
                fn(dc, ctypes.byref(full), br)
                delete(br)
            frame, sand = hourglass_shapes((now - since) % 1.0, ww - pad - icon // 2, hh // 2, icon // 2)
            sbr, spen, fpen = brush(sandc), pen(0, 1, sandc), pen(0, max(1, round(1.6 * scale)), fg)
            for shapes, p, b in ((sand, spen, sbr), (frame, fpen, nullbrush)):
                op, ob = select(dc, p), select(dc, b)
                for pts in shapes:
                    arr = (W.POINT * len(pts))(*[W.POINT(x, y) for x, y in pts])
                    polygon(dc, arr, len(pts))
                select(dc, op)
                select(dc, ob)
            for obj in (sbr, spen, fpen):
                delete(obj)
            bkmode(dc, 1)
            textcolor(dc, fg)
            tr = W.RECT(pad, 0, ww - pad * 2 - icon, hh)
            rtl = 0x20000 if any("\u0600" <= ch <= "\u06ff" for ch in text) else 0
            drawtext(dc, text, -1, ctypes.byref(tr), 0x1 | 0x4 | 0x20 | 0x8000 | rtl)
            a = self.anchor
            if a is None:
                wa = W.RECT()
                sysparam(0x30, 0, ctypes.byref(wa), 0)
                a = (wa.left, wa.top, wa.right - wa.left, wa.bottom - wa.top)
            x = a[0] + (a[2] - ww) // 2
            y = a[1] + a[3] - hh - round(16 * scale) if a[3] > hh * 3 else a[1] - hh - 6
            if y < 0:
                y = a[1] + a[3] + 6                    # نوار Mini بالای صفحه
            setpos(hwnd, H(-1), x, y, ww, hh, 0x10 | 0x40)      # NOACTIVATE | SHOWWINDOW
            win = getdc(hwnd)
            blit(win, 0, 0, ww, hh, dc, 0, 0, 0x00CC0020)
            reldc(hwnd, win)
            select(dc, oldb)
            select(dc, oldf)
            delete(bmp)
            deldc(dc)
            reldc(None, screen)
            visible = True
            time.sleep(0.03)
