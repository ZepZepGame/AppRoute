# ---------------------------------------------------------------------------
# Entry با کپی/پیست/کات/سلکت‌آل/آندو مثل بقیه‌ی ویندوز (مستقل از زبان کیبورد)
# ---------------------------------------------------------------------------
class EditEntry(ttk.Entry):
    VK = {65: "a", 67: "c", 86: "v", 88: "x", 89: "y", 90: "z"}   # کد کلیدهای ویندوز

    def __init__(self, master, var, **kw):
        super().__init__(master, textvariable=var, **kw)
        self.var = var
        self._hist, self._redo = [], []
        self._prev, self._skip, self._t = var.get(), False, 0.0
        var.trace_add("write", self._on_change)
        self.bind("<Control-KeyPress>", self._ctrl)
        self.bind("<Button-3>", self._popup)
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Undo", command=self.undo)
        self.menu.add_separator()
        self.menu.add_command(label="Cut", command=self.cut)
        self.menu.add_command(label="Copy", command=self.copy)
        self.menu.add_command(label="Paste", command=self.paste)
        self.menu.add_command(label="Delete", command=self.delete_sel)
        self.menu.add_separator()
        self.menu.add_command(label="Select All", command=self.select_all)

    # --- history ---
    def _on_change(self, *_):
        cur = self.var.get()
        if self._skip:
            self._prev = cur
            return
        now = time.time()
        if now - self._t > 1.0 or abs(len(cur) - len(self._prev)) > 1:
            self._hist.append(self._prev)
            del self._hist[:-100]
        self._t = now
        self._redo.clear()
        self._prev = cur

    def reset_history(self):
        self._hist.clear()
        self._redo.clear()
        self._prev = self.var.get()

    def _set(self, v):
        self._skip = True
        try:
            self.var.set(v)
        finally:
            self._skip = False
        self.icursor("end")

    def undo(self):
        if self._hist:
            self._redo.append(self.var.get())
            self._set(self._hist.pop())

    def redo(self):
        if self._redo:
            self._hist.append(self.var.get())
            self._set(self._redo.pop())

    # --- clipboard ---
    def _sel(self):
        try:
            if self.selection_present():
                return self.index("sel.first"), self.index("sel.last")
        except tk.TclError:
            pass
        return None

    def copy(self):
        s = self._sel()
        if s:
            self.clipboard_clear()
            self.clipboard_append(self.get()[s[0]:s[1]])

    def cut(self):
        s = self._sel()
        if s:
            self.copy()
            self.delete(s[0], s[1])

    def delete_sel(self):
        s = self._sel()
        if s:
            self.delete(s[0], s[1])

    def paste(self):
        try:
            txt = self.clipboard_get()
        except tk.TclError:
            return
        txt = re.sub(r"[\r\n\t]+", " ", txt)
        s = self._sel()
        if s:
            self.delete(s[0], s[1])
        self.insert("insert", txt)

    def select_all(self):
        self.focus_set()
        self.select_range(0, "end")
        self.icursor("end")

    def _ctrl(self, e):
        if IS_WIN:
            if e.state & 0x20000:    # AltGr
                return None
            k = self.VK.get(e.keycode)
        else:
            ks = (e.keysym or "").lower()
            k = ks if ks in ("a", "c", "v", "x", "y", "z") else None
        if not k:
            return None
        {"a": self.select_all, "c": self.copy, "v": self.paste, "x": self.cut,
         "z": self.undo, "y": self.redo}[k]()
        return "break"

    def _popup(self, e):
        self.focus_set()
        has_sel = self._sel() is not None
        self.menu.entryconfigure("Undo", state="normal" if self._hist else "disabled")
        for lbl in ("Cut", "Copy", "Delete"):
            self.menu.entryconfigure(lbl, state="normal" if has_sel else "disabled")
        self.menu.tk_popup(e.x_root, e.y_root)


# ---------------------------------------------------------------------------
# Drag & Drop فایل از اکسپلورر (فقط ویندوز، با ctypes، بدون نصب چیز اضافه)
# ---------------------------------------------------------------------------
class DropHook:
    WM_DROPFILES = 0x0233
    GWL_WNDPROC = -4

    def __init__(self, root, callback):
        import ctypes
        self.ct = ctypes
        self.root = root
        self.callback = callback
        self.old = {}

        self.u32 = ctypes.WinDLL("user32")
        self.s32 = ctypes.WinDLL("shell32")
        u32, s32 = self.u32, self.s32

        LRESULT = ctypes.c_ssize_t
        self.WNDPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_void_p, ctypes.c_uint,
                                          ctypes.c_size_t, ctypes.c_ssize_t)
        self.ENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_ssize_t)

        self.SetLong = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
        self.SetLong.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        self.SetLong.restype = ctypes.c_void_p
        u32.CallWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                        ctypes.c_size_t, ctypes.c_ssize_t]
        u32.CallWindowProcW.restype = LRESULT
        u32.GetParent.argtypes = [ctypes.c_void_p]
        u32.GetParent.restype = ctypes.c_void_p
        u32.EnumChildWindows.argtypes = [ctypes.c_void_p, self.ENUMPROC, ctypes.c_ssize_t]
        u32.ChangeWindowMessageFilterEx.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                                    ctypes.c_uint, ctypes.c_void_p]
        s32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
        s32.DragQueryFileW.restype = ctypes.c_uint
        s32.DragFinish.argtypes = [ctypes.c_void_p]
        s32.DragAcceptFiles.argtypes = [ctypes.c_void_p, ctypes.c_bool]

        self._proc = self.WNDPROC(self._wndproc)   # حتما نگه داشته بشه تا garbage collect نشه
        self.pending = collections.deque()         # فایل‌های رهاشده؛ داخل _wndproc هیچ فراخوانی Tk مجاز نیست (کرش سخت)
        self.root.after(100, self._pump)

    def _pump(self):
        self.root.after(100, self._pump)           # اول زمان‌بندی: دیالوگ داخل callback صف را نگه ندارد
        if self.pending:
            self.callback(self.pending.popleft())

    def hook(self):
        self.root.update_idletasks()
        inner = self.root.winfo_id()
        outer = self.u32.GetParent(inner) or inner
        hwnds = {inner, outer}

        def enum(h, _):
            hwnds.add(h)
            return True

        cb = self.ENUMPROC(enum)
        self.u32.EnumChildWindows(outer, cb, 0)
        for h in hwnds:
            self._hook_one(h)

    def _hook_one(self, h):
        if not h or h in self.old:
            return
        try:  # اگه برنامه با Run as admin باز شده باشه هم Drop کار کنه
            self.u32.ChangeWindowMessageFilterEx(h, self.WM_DROPFILES, 1, None)
            self.u32.ChangeWindowMessageFilterEx(h, 0x0049, 1, None)
        except Exception:
            pass
        self.s32.DragAcceptFiles(h, True)
        old = self.SetLong(h, self.GWL_WNDPROC, self.ct.cast(self._proc, self.ct.c_void_p))
        self.old[h] = old

    def _files(self, hdrop):
        s32, ct = self.s32, self.ct
        n = s32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
        out = []
        for i in range(n):
            ln = s32.DragQueryFileW(hdrop, i, None, 0)
            buf = ct.create_unicode_buffer(ln + 1)
            s32.DragQueryFileW(hdrop, i, buf, ln + 1)
            out.append(buf.value)
        return out

    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == self.WM_DROPFILES:
            files = []
            try:
                files = self._files(wp)
            finally:
                self.s32.DragFinish(wp)
            self.pending.append(files)                         # فقط پایتون خالص؛ _pump روی Tk پردازش می‌کند
            return 0
        old = self.old.get(hwnd)
        if not old:
            return 0
        return self.u32.CallWindowProcW(old, hwnd, msg, wp, lp)


# ---------------------------------------------------------------------------
