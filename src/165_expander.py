# ---------- 9P/P1 + V13: جملات ذخیره‌شده (میان‌بر مثل Ctrl+Shift+V -> پیست جمله؛ ترکیب تایپی هم اختیاری) ----------
SNIP_MUTEX = "Local\\ShortcutManager-Expander"      # بین همه‌ی نسخه‌ها مشترک: فقط یکی پیست کند
SNIP_MIN, SNIP_MAX, SNIP_IDLE_S = 2, 40, 15
_SNIP_RESET = {0x09, 0x0D, 0x1B, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}
_SNIP_MODS = {0x10, 0x11, 0x12, 0x14, 0x5B, 0x5C, 0x90, 0x91, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}


def snip_normalize(raw):
    raw = raw if isinstance(raw, dict) else {}
    items = []
    for x in raw.get("items") or []:
        if not isinstance(x, dict):
            continue
        trig, text = str(x.get("trigger") or "").strip(), str(x.get("text") or "")
        hot = str(x.get("hotkey") or "").strip()
        if text and (trig or hot):
            items.append({"id": str(x.get("id") or uuid.uuid4().hex[:8]), "hotkey": hot, "trigger": trig, "text": text})
    return {"enabled": raw.get("enabled") is True, "items": items}


def snip_check(trigger, text, others, hotkey="", reserved=()):
    """متن خطا یا "". others = بقیه‌ی آیتم‌ها؛ reserved = [(mods, vk)] میان‌برهای رزروشده‌ی خود برنامه.
    هر آیتم باید میان‌بر (Ctrl/Alt/Win + کلید) یا ترکیب تایپی داشته باشد."""
    if not hotkey and not trigger:
        return fa_text('A shortcut (e.g. Ctrl+Shift+V) or a typed trigger is required.')
    if hotkey:
        p = parse_hotkey(hotkey)
        if not p:
            return fa_text('Invalid shortcut (example: Ctrl+Shift+V; at least one of Ctrl/Alt/Win).')
        norm = (p[0] & 0x000F, p[1])
        if norm in {(m & 0x000F, v) for m, v in reserved}:
            return fa_text('This shortcut is reserved for another part of the program.')
        for o in others:
            q = parse_hotkey(o.get("hotkey"))
            if q and (q[0] & 0x000F, q[1]) == norm:
                return fa_text('This shortcut is used by another phrase.')
    if not trigger:
        return "" if text else fa_text('The phrase is empty.')
    if not SNIP_MIN <= len(trigger) <= SNIP_MAX:
        return fa_text('The trigger must be {0} to {1} characters.').format(SNIP_MIN, SNIP_MAX)
    if "\n" in trigger or "\t" in trigger:
        return fa_text('The trigger must be a single line.')
    if not text:
        return fa_text('The phrase is empty.')
    for o in others:
        if o["trigger"] and (trigger in o["trigger"] or o["trigger"] in trigger):
            return fa_text('Conflicts with trigger "{0}" (one contains the other).').format(o['trigger'])
    return ""


def snip_match(buf, items):
    return next((x for x in items if x.get("trigger") and buf.endswith(x["trigger"])), None)


def snip_paste(text, backspaces):
    """پاک کردن ترکیب، پیست جمله، برگرداندن کلیپ‌بورد قبلی."""
    import ctypes
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    def sig(dll, name, res, *args):
        f = getattr(dll, name)
        f.restype, f.argtypes = res, list(args)
        return f
    key_state = sig(user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
    key_event = sig(user32, "keybd_event", None, wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_void_p)
    open_cb = sig(user32, "OpenClipboard", wt.BOOL, wt.HWND)
    close_cb = sig(user32, "CloseClipboard", wt.BOOL)
    empty_cb = sig(user32, "EmptyClipboard", wt.BOOL)
    enum_cb = sig(user32, "EnumClipboardFormats", wt.UINT, wt.UINT)
    get_data = sig(user32, "GetClipboardData", wt.HANDLE, wt.UINT)
    set_data = sig(user32, "SetClipboardData", wt.HANDLE, wt.UINT, wt.HANDLE)
    create_window = sig(user32, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int,
                        ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, ctypes.c_void_p)
    destroy_window = sig(user32, "DestroyWindow", wt.BOOL, wt.HWND)
    alloc = sig(kernel32, "GlobalAlloc", wt.HGLOBAL, wt.UINT, ctypes.c_size_t)
    lock = sig(kernel32, "GlobalLock", ctypes.c_void_p, wt.HGLOBAL)
    unlock = sig(kernel32, "GlobalUnlock", wt.BOOL, wt.HGLOBAL)
    size_of = sig(kernel32, "GlobalSize", ctypes.c_size_t, wt.HGLOBAL)
    free = sig(kernel32, "GlobalFree", wt.HGLOBAL, wt.HGLOBAL)
    owner = create_window(0, "STATIC", None, 0, 0, 0, 0, 0, wt.HWND(-3), None, None, None)

    def opened():
        for _ in range(20):
            if open_cb(owner):
                return True
            time.sleep(0.02)
        return False

    def put(fmt, data):
        h = alloc(2, len(data))              # GMEM_MOVEABLE
        p = lock(h) if h else None
        if p:
            ctypes.memmove(p, data, len(data))
            unlock(h)
            if not set_data(fmt, h):
                free(h)

    def tap(vk):
        key_event(vk, 0, 0, None)
        key_event(vk, 0, 2, None)

    try:
        end = time.time() + 2.0              # تا Shift/Ctrl/Alt رها شوند
        while any(key_state(vk) & 0x8000 for vk in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
            if time.time() > end:
                return False
            time.sleep(0.02)
        if not owner or not opened():
            return False
        saved = []
        try:
            fmt = enum_cb(0)
            while fmt:
                if fmt not in (2, 3, 9, 14) and not (0x80 <= fmt <= 0x8E) and not (0x300 <= fmt <= 0x3FF):
                    h = get_data(fmt)
                    n = size_of(h) if h else 0
                    p = lock(h) if n else None
                    if p:
                        saved.append((fmt, ctypes.string_at(p, n)))
                        unlock(h)
                fmt = enum_cb(fmt)
            empty_cb()
            put(13, (text.replace("\r\n", "\n").replace("\n", "\r\n") + "\0").encode("utf-16-le", "replace"))
        finally:
            close_cb()
        for _ in range(backspaces):
            tap(0x08)
        time.sleep(0.05)
        key_event(0x11, 0, 0, None)
        tap(0x56)                            # Ctrl+V
        key_event(0x11, 0, 2, None)
        time.sleep(0.6)                      # تا برنامه‌ی مقصد بخواند
        if opened():
            try:
                empty_cb()
                for fmt, data in saved:
                    put(fmt, data)
            finally:
                close_cb()
        return True
    finally:
        if owner:
            destroy_window(owner)


class TextExpander:
    """WH_KEYBOARD_LL در thread جدا. کلیدهای تایپ‌شده فقط در یک بافر کوتاهِ حافظه‌اند؛ ذخیره/لاگ نمی‌شوند."""
    def __init__(self, log=None):
        self.log = log or (lambda m: None)
        self.items, self.hotkeys = [], {}
        self.thread, self.tid, self.error, self.mutex = None, 0, "", None
        self._lock = threading.Lock()

    def set_items(self, items):
        """V13: لیست جمله‌ها + جدول میان‌بر {(mods, vk): آیتم} (mods: Alt=1 Ctrl=2 Shift=4 Win=8). هوک از همین دو می‌خواند."""
        table = {}
        for x in items:
            p = parse_hotkey(x.get("hotkey"))
            if p:
                table[(p[0] & 0x000F, p[1])] = x
        self.items, self.hotkeys = list(items), table

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        """-> "" ، "busy" (نسخه‌ی دیگری مسئول است) یا متن خطا."""
        if not IS_WIN:
            return fa_text('Windows only')
        if self.running():
            return ""
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = k32.CreateMutexW(None, False, SNIP_MUTEX)
        err = ctypes.get_last_error()
        if err == 183 or not handle:
            if handle:
                k32.CloseHandle(handle)
            return "busy"
        self.mutex = handle
        ready = threading.Event()
        self.error = ""
        self.thread = threading.Thread(target=self._run, args=(ready,), daemon=True)
        self.thread.start()
        if not ready.wait(3):
            self.error = fa_text('The keyboard hook did not respond')
        if self.error:
            err = self.error
            self.stop()
            return err
        return ""

    def stop(self):
        import ctypes
        if self.running() and self.tid:
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)      # WM_QUIT
            self.thread.join(2)
        self.thread, self.tid = None, 0
        if self.mutex:
            k32 = ctypes.WinDLL("kernel32")
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            k32.CloseHandle(self.mutex)
            self.mutex = None

    def _paste(self, text, backspaces):
        with self._lock:
            try:
                if not snip_paste(text, backspaces):
                    self.log("snippets: paste failed")
            except Exception as e:
                self.log(f"snippets: paste error: {type(e).__name__}")

    def _run(self, ready):
        try:
            self._loop(ready)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            ready.set()

    def _loop(self, ready):
        import ctypes
        from ctypes import wintypes as wt
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)

        class KBD(ctypes.Structure):
            _fields_ = [("vk", wt.DWORD), ("scan", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD),
                        ("extra", ctypes.c_void_p)]

        class GUITHREAD(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("flags", wt.DWORD), ("active", wt.HWND), ("focus", wt.HWND),
                        ("capture", wt.HWND), ("menu", wt.HWND), ("move", wt.HWND), ("caret", wt.HWND),
                        ("rc", wt.RECT)]

        def sig(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f
        set_hook = sig(user32, "SetWindowsHookExW", ctypes.c_void_p, ctypes.c_int, HOOKPROC, ctypes.c_void_p, wt.DWORD)
        call_next = sig(user32, "CallNextHookEx", LRESULT, ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        unhook = sig(user32, "UnhookWindowsHookEx", wt.BOOL, ctypes.c_void_p)
        down_state = sig(user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
        key_state = sig(user32, "GetKeyState", ctypes.c_short, ctypes.c_int)
        foreground = sig(user32, "GetForegroundWindow", wt.HWND)
        win_pid = sig(user32, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD))
        gui_info = sig(user32, "GetGUIThreadInfo", wt.BOOL, wt.DWORD, ctypes.POINTER(GUITHREAD))
        layout_of = sig(user32, "GetKeyboardLayout", ctypes.c_void_p, wt.DWORD)
        to_unicode = sig(user32, "ToUnicodeEx", ctypes.c_int, wt.UINT, wt.UINT, ctypes.POINTER(ctypes.c_ubyte),
                         wt.LPWSTR, ctypes.c_int, wt.UINT, ctypes.c_void_p)
        class_name = sig(user32, "GetClassNameW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
        win_long = sig(user32, "GetWindowLongW", wt.LONG, wt.HWND, ctypes.c_int)
        get_msg = sig(user32, "GetMessageW", wt.BOOL, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
        peek_msg = sig(user32, "PeekMessageW", wt.BOOL, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT)
        module = sig(kernel32, "GetModuleHandleW", ctypes.c_void_p, wt.LPCWSTR)
        state = {"buf": "", "hwnd": None, "time": 0.0, "hk": 0.0}

        def down(vk):
            return bool(down_state(vk) & 0x8000)

        def is_password(hwnd):               # فقط کادرهای استاندارد ویندوز قابل تشخیص‌اند
            if not hwnd:
                return False
            name = ctypes.create_unicode_buffer(64)
            class_name(hwnd, name, 64)
            return "edit" in name.value.lower() and bool(win_long(hwnd, -16) & 0x20)

        def key(vk, scan):
            """True = این کلید خورده شود (آخرین حرف ترکیب)."""
            if vk in _SNIP_MODS:
                return False
            hwnd, now = foreground(), time.monotonic()
            hk = self.hotkeys
            if hk and not (down(0xA5) and down(0x11)):         # V13: میان‌بر جمله (AltGr نادیده)
                mask = ((1 if down(0x12) else 0) | (2 if down(0x11) else 0) | (4 if down(0x10) else 0)
                        | (8 if (down(0x5B) or down(0x5C)) else 0))
                item = hk.get((mask, vk)) if mask else None
                if item:
                    own = wt.DWORD()
                    if hwnd:
                        win_pid(hwnd, ctypes.byref(own))
                    if own.value != os.getpid():
                        state["buf"] = ""
                        if now - state["hk"] > 0.4:            # تکرار کلید نگه‌داشته‌شده یک بار پیست شود
                            state["hk"] = now
                            threading.Thread(target=self._paste, args=(item["text"], 0), daemon=True).start()
                        return True
            if hwnd != state["hwnd"] or now - state["time"] > SNIP_IDLE_S or down_state(1) & 0x8001:
                state["buf"] = ""
            state["hwnd"], state["time"] = hwnd, now
            ctrl, alt = down(0x11), down(0x12)
            altgr = down(0xA5) and ctrl
            if vk in _SNIP_RESET or down(0x5B) or down(0x5C) or ((ctrl or alt) and not altgr):
                state["buf"] = ""
                return False
            if vk == 0x08:
                state["buf"] = state["buf"][:-1]
                return False
            pid = wt.DWORD()
            thread = win_pid(hwnd, ctypes.byref(pid)) if hwnd else 0
            if pid.value == os.getpid():
                return False
            gui = GUITHREAD()
            gui.cbSize = ctypes.sizeof(GUITHREAD)
            focus = gui.focus if thread and gui_info(thread, ctypes.byref(gui)) else None
            if focus:
                thread = win_pid(focus, ctypes.byref(pid))
            keys = (ctypes.c_ubyte * 256)()
            for code in (0x10, 0xA0, 0xA1):
                if down(code):
                    keys[code] = 0x80
            if altgr:
                keys[0x11] = keys[0x12] = 0x80
            if key_state(0x14) & 1:
                keys[0x14] = 1
            out = ctypes.create_unicode_buffer(8)
            n = to_unicode(vk, scan, keys, out, 8, 4, layout_of(thread))      # 4 = وضعیت کیبورد دست نخورد
            if n <= 0:
                return False
            chars = out.value[:n]
            state["buf"] = (state["buf"] + chars)[-SNIP_MAX:]
            item = snip_match(state["buf"], self.items)
            if not item or is_password(focus):
                return False
            state["buf"] = ""
            back = max(0, len(item["trigger"]) - len(chars))
            threading.Thread(target=self._paste, args=(item["text"], back), daemon=True).start()
            return True

        def proc(code, wparam, lparam):
            try:
                if code >= 0 and wparam in (0x0100, 0x0104):
                    k = KBD.from_address(lparam)
                    if not k.flags & 0x10 and key(k.vk, k.scan):      # 0x10 = تزریقی (مال خودمان)
                        return 1
            except Exception:
                state["buf"] = ""            # هوک هیچ‌وقت نباید کیبورد را خراب کند
            return call_next(None, code, wparam, lparam)

        msg = wt.MSG()
        peek_msg(ctypes.byref(msg), None, 0, 0, 0)
        self.tid = kernel32.GetCurrentThreadId()
        callback = HOOKPROC(proc)
        hook = set_hook(13, callback, module(None), 0)      # WH_KEYBOARD_LL
        if not hook:
            self.error = f"SetWindowsHookEx error {ctypes.get_last_error()}"
            return
        ready.set()
        try:
            while get_msg(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            unhook(hook)


