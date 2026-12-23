# ---------------------------------------------------------------------------
# 9C.1: آیکون سینی ویندوز (Shell_NotifyIcon) روی thread خودش؛ به Tk دست نمی‌زنه، فقط post(cmd) صدا می‌زنه.
# ---------------------------------------------------------------------------
TRAY_CB, TRAY_SHOW, TRAY_UPDATE, TRAY_QUIT = 0x8001, 0x8002, 0x8003, 0x8004


def tray_class_name():
    return "SMTray-" + hashlib.sha256(SM_DIR.lower().encode("utf-8")).hexdigest()[:16]


def tray_menu_model(programs, visible, ai_paused, autostart, lockdown, mini=None, presets=None, lang=None):
    """programs: [(id, name, state)] -> [(label, cmd, checked)]؛ None = جداکننده. Running ها اول.
    mini: None = آیتم Mini نمایش داده نشود؛ True/False = آیتم «Mini mode» با تیک (M5.4).
    presets: لیست نام پروفایل‌های آماده (Y11) -> آیتم‌های «Preset: نام» با cmd = preset:نام (حداکثر 12)."""
    out = [("Hide" if visible else "Show", "toggle", False)]
    if mini is not None:
        out.append(("Mini mode", "mini", bool(mini)))
    out.append(None)
    for iid, name, st in sorted(programs, key=lambda p: p[2] != "running")[:30]:
        verb = "Kill" if st == "running" else "Start"
        out.append((f"{verb}  {(name or '?')[:60]}".replace("&", "&&"), f"{verb.lower()}:{iid}", False))
    if presets:
        out.append(None)
        for pname in list(presets)[:12]:
            out.append((f"Preset: {str(pname)[:50]}".replace("&", "&&"), f"preset:{pname}", False))
    out += [None, ("Pause AI", "ai", ai_paused), ("Start with Windows", "autostart", autostart)]
    if lockdown:
        out.append(("Restore internet", "restore", False))
    if lang:                                   # تعویض زبان (هر زبان با نام خودش)
        out.append(None)
        out += [(name, f"lang:{code}", code == lang) for code, name in LANGS]
    out += [None, ("Exit", "exit", False)]
    return out


def tray_signal_show():
    """نسخه‌ی دوم: به نسخه‌ی باز بگو پنجره رو نشون بده. True = پیام رسید."""
    try:
        import ctypes
        from ctypes import wintypes as W
        u = ctypes.WinDLL("user32")
        u.FindWindowW.restype = W.HWND
        u.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]
        u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        hwnd = u.FindWindowW(tray_class_name(), None)
        return bool(hwnd and u.PostMessageW(hwnd, TRAY_SHOW, 0, 0))
    except Exception:
        return False


class TrayIcon:
    def __init__(self, post, log=None):
        self.post, self.log = post, log or (lambda m: None)
        self.menu, self.tip, self.ok, self.hwnd = [], "AppRoute", False, None
        self._balloons = collections.deque(maxlen=5)
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(3)

    def _send(self, msg):
        if self.hwnd:
            self._u.PostMessageW(self.hwnd, msg, 0, 0)

    def set_tip(self, tip):
        if tip != self.tip:
            self.tip = tip
            self._send(TRAY_UPDATE)

    def notify(self, title, text):
        self._balloons.append((title, text))
        self._send(TRAY_UPDATE)

    def stop(self):
        self._send(TRAY_QUIT)
        self._thread.join(2)
        self.ok = False

    def _run(self):
        try:
            self._loop()
        except Exception as e:
            self.ok = False
            self.log(f"tray: failed: {type(e).__name__}: {e}")
        finally:
            self._ready.set()

    def _loop(self):
        import ctypes
        from ctypes import wintypes as W
        u = self._u = ctypes.WinDLL("user32", use_last_error=True)
        sh = ctypes.WinDLL("shell32")
        k = ctypes.WinDLL("kernel32")
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

        class WNDCLASS(ctypes.Structure):
            _fields_ = [("style", W.UINT), ("proc", WNDPROC), ("cls_extra", ctypes.c_int),
                        ("wnd_extra", ctypes.c_int), ("inst", W.HINSTANCE), ("icon", W.HICON),
                        ("cursor", W.HANDLE), ("brush", W.HBRUSH), ("menu", W.LPCWSTR), ("name", W.LPCWSTR)]

        class NID(ctypes.Structure):
            _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT),
                        ("msg", W.UINT), ("hIcon", W.HICON), ("szTip", W.WCHAR * 128), ("state", W.DWORD),
                        ("mask", W.DWORD), ("szInfo", W.WCHAR * 256), ("version", W.UINT),
                        ("szTitle", W.WCHAR * 64), ("infoFlags", W.DWORD), ("guid", ctypes.c_byte * 16),
                        ("balloonIcon", W.HICON)]

        def sig(fn, res, *args):
            fn.restype, fn.argtypes = res, list(args)
        sig(u.DefWindowProcW, LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        sig(u.RegisterClassW, W.ATOM, ctypes.POINTER(WNDCLASS))
        sig(u.CreateWindowExW, W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID)
        sig(u.PostMessageW, W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        sig(u.GetMessageW, W.BOOL, ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
        sig(u.TranslateMessage, W.BOOL, ctypes.POINTER(W.MSG))
        sig(u.DispatchMessageW, LRESULT, ctypes.POINTER(W.MSG))
        sig(u.PostQuitMessage, None, ctypes.c_int)
        sig(u.DestroyWindow, W.BOOL, W.HWND)
        sig(u.RegisterWindowMessageW, W.UINT, W.LPCWSTR)
        sig(u.CreateIconFromResourceEx, W.HICON, ctypes.c_char_p, W.DWORD, W.BOOL, W.DWORD, ctypes.c_int,
            ctypes.c_int, W.UINT)
        sig(u.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
        sig(u.LoadIconW, W.HICON, W.HINSTANCE, ctypes.c_void_p)
        sig(u.CreatePopupMenu, W.HMENU)
        sig(u.AppendMenuW, W.BOOL, W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR)
        sig(u.TrackPopupMenu, W.BOOL, W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND,
            ctypes.c_void_p)
        sig(u.DestroyMenu, W.BOOL, W.HMENU)
        sig(u.GetCursorPos, W.BOOL, ctypes.POINTER(W.POINT))
        sig(u.SetForegroundWindow, W.BOOL, W.HWND)
        sig(sh.Shell_NotifyIconW, W.BOOL, W.DWORD, ctypes.POINTER(NID))
        sig(k.GetModuleHandleW, W.HMODULE, W.LPCWSTR)

        inst = k.GetModuleHandleW(None)
        want = u.GetSystemMetrics(49)                # SM_CXSMICON: اندازه‌ی آیکون سینی در این DPI
        size = next((s for s in (16, 20, 24, 32) if s >= want), 32)
        png = base64.b64decode(IMG_DATA[f"app{size}"])           # B6 (198)
        hicon = u.CreateIconFromResourceEx(png, len(png), True, 0x00030000, 0, 0, 0)
        if not hicon:
            self.log(f"tray: app icon failed ({ctypes.get_last_error()}); using default")
            hicon = u.LoadIconW(None, 32512)         # IDI_APPLICATION
        taskbar_msg = u.RegisterWindowMessageW("TaskbarCreated")
        nid = NID()
        nid.cbSize = ctypes.sizeof(NID)
        nid.uID, nid.msg, nid.hIcon = 1, TRAY_CB, hicon

        def add():
            nid.uFlags, nid.szTip = 1 | 2 | 4, self.tip[:127]        # MESSAGE | ICON | TIP
            self.ok = bool(sh.Shell_NotifyIconW(0, ctypes.byref(nid)))
            if not self.ok and not getattr(self, "_add_logged", False):
                self._add_logged = True
                self.log("tray: icon could not be added; will retry")

        def popup(hwnd):
            menu = u.CreatePopupMenu()
            cmds = []
            for entry in list(self.menu):
                if entry is None:
                    u.AppendMenuW(menu, 0x800, 0, None)
                    continue
                label, cmd, checked = entry
                cmds.append(cmd)
                u.AppendMenuW(menu, 0x8 if checked else 0, len(cmds), label)
            pt = W.POINT()
            u.GetCursorPos(ctypes.byref(pt))
            u.SetForegroundWindow(hwnd)
            n = u.TrackPopupMenu(menu, 0x100 | 0x2, pt.x, pt.y, 0, hwnd, None)   # RETURNCMD
            u.PostMessageW(hwnd, 0, 0, 0)
            u.DestroyMenu(menu)
            if 0 < n <= len(cmds):
                self.post(cmds[n - 1])

        def proc(hwnd, msg, wp, lp):
            try:
                if msg == TRAY_CB:
                    ev = lp & 0xFFFF
                    if ev == 0x202:                  # کلیک چپ
                        self.post("toggle")
                    elif ev == 0x205:                # کلیک راست
                        popup(hwnd)
                    return 0
                if msg == TRAY_SHOW:
                    self.post("show")
                    return 0
                if msg == TRAY_UPDATE:
                    if not self.ok:          # B5: آیکون ساخته نشده بود (مثلا Explorer هنوز آماده نبود)
                        add()
                    nid.uFlags, nid.szTip = 4, self.tip[:127]
                    if self._balloons:
                        title, text = self._balloons.popleft()
                        nid.uFlags |= 0x10
                        nid.szTitle, nid.szInfo, nid.infoFlags = title[:63], text[:255], 1
                    sh.Shell_NotifyIconW(1, ctypes.byref(nid))
                    return 0
                if msg == TRAY_QUIT:
                    sh.Shell_NotifyIconW(2, ctypes.byref(nid))
                    u.DestroyWindow(hwnd)
                    u.PostQuitMessage(0)
                    return 0
                if msg == taskbar_msg:               # explorer ری‌استارت شد
                    add()
                    return 0
            except Exception as e:
                self.log(f"tray: {type(e).__name__}: {e}")
            return u.DefWindowProcW(hwnd, msg, wp, lp)

        self._proc = WNDPROC(proc)                   # باید زنده بمونه
        wc = WNDCLASS()
        wc.proc, wc.inst, wc.name = self._proc, inst, tray_class_name()
        u.RegisterClassW(ctypes.byref(wc))
        self.hwnd = u.CreateWindowExW(0, wc.name, "AppRoute tray", 0, 0, 0, 0, 0, None, None, inst, None)
        if not self.hwnd:
            raise OSError(ctypes.get_last_error(), "CreateWindowExW failed")
        nid.hWnd = self.hwnd                         # B5: بدون این، ویندوز آیکون را نمی‌سازد و کلیک‌ها نمی‌رسند
        add()
        self._ready.set()
        m = W.MSG()
        while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            u.TranslateMessage(ctypes.byref(m))
            u.DispatchMessageW(ctypes.byref(m))


# ---------------------------------------------------------------------------
# 9C.2: اجرای خودکار  |  9C.5: تاریخچه‌ی نشست‌ها و کول‌داون‌ها (توابع بدون UI)
# ---------------------------------------------------------------------------
AUTO_DEFAULTS = {"start_with_manager": False, "start_delay_s": 0, "start_after_cooldown": False,
                 "restart_on_crash": False, "restart_max": 3, "restart_delay_s": 10, "schedule": "", "days": []}
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
HIST_KEEP_DAYS = 180


def auto_cfg(item):
    raw = item.get("auto")
    return {**AUTO_DEFAULTS, **(raw if isinstance(raw, dict) else {})}


# ---------------------------------------------------------------------------
# 9C.3: گزینه‌های پیشرفته‌ی اجرا (Run as، env، پنجره، اولویت، تاخیر) — توابع بدون UI
# ---------------------------------------------------------------------------
ADV_DEFAULTS = {"run_as": "same", "env": "", "window": "normal", "priority": "normal", "delay_s": 0}
ADV_RUN_AS = (("Same as manager", "same"), ("Administrator", "admin"), ("Normal user (explorer token)", "normal"))
ADV_WINDOW = (("Normal", "normal"), ("Minimized", "min"), ("Maximized", "max"), ("Hidden", "hidden"))
ADV_PRIORITY = (("Normal", "normal"), ("Below normal", "below"), ("Low (idle)", "idle"),
                ("Above normal", "above"), ("High", "high"))
_ADV_SHOW = {"normal": 1, "min": 7, "max": 3, "hidden": 0}
_ADV_PRIO = {"normal": 0, "below": 0x4000, "idle": 0x40, "above": 0x8000, "high": 0x80}


def adv_cfg(item):
    raw = item.get("adv")
    cfg = {**ADV_DEFAULTS, **(raw if isinstance(raw, dict) else {})}
    if cfg["run_as"] not in {m for _l, m in ADV_RUN_AS}:
        cfg["run_as"] = "same"
    if cfg["window"] not in _ADV_SHOW:
        cfg["window"] = "normal"
    if cfg["priority"] not in _ADV_PRIO:
        cfg["priority"] = "normal"
    try:
        cfg["delay_s"] = max(0, min(3600, int(cfg["delay_s"])))
    except (TypeError, ValueError):
        cfg["delay_s"] = 0
    cfg["env"] = str(cfg["env"] or "")
    return cfg


def adv_is_default(cfg):
    return all(cfg.get(k) == v for k, v in ADV_DEFAULTS.items())


def bulk_apply(items, ch):
    """9C.4 Bulk edit (بدون UI، قابل تست). ch: کلیدهای حاضر اعمال می‌شوند، غایب = دست نزن.
    cooldown_h: عدد ساعت یا None (=پیش‌فرض)؛ run_as: مقدار ADV_RUN_AS؛ local_direct: bool؛
    icon: مسیر یا "" (=خودکار). تعداد آیتم‌های تغییرکرده را برمی‌گرداند."""
    run_ok = {m for _l, m in ADV_RUN_AS}
    n = 0
    for it in items:
        before = json.dumps(it, sort_keys=True, default=str)
        if "cooldown_h" in ch:
            h = ch["cooldown_h"]
            if h:
                it["cooldown_h"] = float(h)
            else:
                it.pop("cooldown_h", None)
        if "run_as" in ch and ch["run_as"] in run_ok:
            cfg = adv_cfg(it)
            cfg["run_as"] = ch["run_as"]
            if adv_is_default(cfg):
                it.pop("adv", None)
            else:
                it["adv"] = cfg
        if "local_direct" in ch:
            it["local_direct"] = bool(ch["local_direct"])
        if "icon" in ch:
            it["icon"] = str(ch["icon"] or "").strip()
        if json.dumps(it, sort_keys=True, default=str) != before:
            n += 1
    return n


def merge_visible_order(old_ids, new_visible):
    """9C.4 فیلتر تگ: فقط ردیف‌های دیده‌شده جابه‌جا می‌شوند؛ جای مخفی‌ها ثابت می‌ماند."""
    vis = set(new_visible)
    nxt = iter(new_visible)
    return [next(nxt) if i in vis else i for i in old_ids]


def item_has_tag(item, tag):
    return not tag or tag.casefold() in {str(t).casefold() for t in item.get("tags", [])}


def parse_env_text(text):
    """هر خط KEY=VALUE (خط خالی و # نادیده)؛ dict یا None اگه نامعتبر. %VAR% در مقدار باز می‌شه."""
    out = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, val = line.partition("=")
        key = key.strip()
        if not sep or not key or "\0" in line:
            return None
        out[key] = os.path.expandvars(val.strip())
    return out


def adv_env(cfg, base=None):
    """env کامل پروسه: base (مثلا env پروکسی legacy) یا env فعلی + متغیرهای Advanced؛ بدون متغیر = base."""
    extra = parse_env_text(cfg.get("env", ""))
    if not extra:
        return base
    env = dict(os.environ if base is None else base)
    for key, val in extra.items():
        if os.name == "nt":
            for old in [o for o in env if o.upper() == key.upper()]:
                del env[old]
        env[key] = val
    return env


def split_target(cmd):
    """(فایل, پارامترها) از یه command line؛ پارامتر خالی = None."""
    m = _EXE_TOKEN.match(cmd or "")
    if not m:
        return (cmd or "").strip().strip('"'), None
    return m.group(0).strip().strip('"'), ((cmd[m.end():].strip()) or None)


