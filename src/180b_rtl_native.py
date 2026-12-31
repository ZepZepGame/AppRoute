# ---------- تایپ فارسی: کادر خود ویندوز روی کادرهای متنی Tk ----------
# Tk 8.6/9.0 متن راست‌به‌چپ را در Entry/Text درست ویرایش نمی‌کند (ترتیب، کرسر، انتخاب). وقتی کادری فوکوس دارد و
# زبان کیبورد راست‌به‌چپ است (یا متنش فارسی است) یک EDIT ویندوز به‌عنوان فرزند همان کادر ساخته می‌شود و متن
# دو طرفه همگام می‌ماند؛ بقیه‌ی برنامه همان ویجت Tk را می‌بیند. ویندوزپروسیجرها هیچ‌وقت Tk را صدا نمی‌زنند (فقط صف).
RTLN_LANGS = (0x01, 0x0D, 0x20, 0x29)          # عربی، عبری، اردو، فارسی
RTLN_CLASSES = ("Entry", "TEntry", "TCombobox", "Text")


def rtln_to_edit(text):
    return str(text).replace("\r\n", "\n").replace("\n", "\r\n")


def rtln_from_edit(text):
    return str(text).replace("\r\n", "\n")


def rtln_colorref(color, default):
    s = str(color or "")
    if len(s) == 7 and s[0] == "#":
        try:
            return int(s[5:7] + s[3:5] + s[1:3], 16)
        except ValueError:
            pass
    return default


class RtlNative:
    TAG = "RtlNativeGuard"

    def __init__(self, root):
        import ctypes
        from ctypes import wintypes as wt
        self.root, self.ct = root, ctypes
        u = self.u32 = ctypes.WinDLL("user32")
        g = self.gdi = ctypes.WinDLL("gdi32")
        H, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        LP, WP = ctypes.c_ssize_t, ctypes.c_size_t
        self.WNDPROC = ctypes.WINFUNCTYPE(LP, H, U, WP, LP)

        def sig(fn, res, *args):
            fn.restype, fn.argtypes = res, list(args)
        sig(u.CreateWindowExW, H, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, I, I, I, I, H, H, H, H)
        sig(u.DestroyWindow, I, H)
        sig(u.IsWindow, I, H)
        sig(u.SendMessageW, LP, H, U, WP, LP)
        sig(u.MoveWindow, I, H, I, I, I, I, I)
        sig(u.SetFocus, H, H)
        sig(u.GetFocus, H)
        sig(u.GetAncestor, H, H, U)
        sig(u.GetWindowTextLengthW, I, H)
        sig(u.GetWindowTextW, I, H, wt.LPWSTR, I)
        sig(u.SetWindowTextW, I, H, wt.LPCWSTR)
        sig(u.GetKeyboardLayout, H, wt.DWORD)
        sig(u.GetKeyState, ctypes.c_short, I)
        sig(u.GetAsyncKeyState, ctypes.c_short, I)
        sig(u.GetCursorPos, I, ctypes.POINTER(wt.POINT))
        sig(u.WindowFromPoint, H, wt.POINT)
        sig(u.GetClassNameW, I, H, wt.LPWSTR, I)
        sig(u.IsClipboardFormatAvailable, I, U)
        sig(u.CallWindowProcW, LP, H, H, U, WP, LP)
        self.setlong = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        sig(self.setlong, H, H, I, H)
        sig(g.CreateFontW, H, *([I] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]))
        sig(g.CreateSolidBrush, H, wt.DWORD)
        sig(g.DeleteObject, I, H)
        sig(g.SetTextColor, wt.DWORD, H, wt.DWORD)
        sig(g.SetBkColor, wt.DWORD, H, wt.DWORD)
        self.point = wt.POINT
        self.edit = self.host = self.widget = None
        self.events, self.old = [], {}
        self.text, self.size, self.hold, self.errors, self.mouse = "", (0, 0), 0.0, 0, False
        self.font = self.brush = None
        self.fg = self.bg = 0
        self.multi, self.forward_return = False, True
        self._edit_proc = self.WNDPROC(self._on_edit)          # باید زنده بمانند
        self._host_proc = self.WNDPROC(self._on_host)
        root.bind_class(self.TAG, "<FocusOut>", lambda e: "break" if self.edit else None)
        root.bind_all("<ButtonPress>", self.release_view, add="+")
        root.after(200, self.tick)

    # ---------- ویندوزپروسیجرها (بدون هیچ فراخوانی Tk) ----------
    def _on_edit(self, hwnd, msg, wp, lp):
        if msg == 0x0100:                                        # WM_KEYDOWN
            ctrl, shift = self.u32.GetKeyState(0x11) < 0, self.u32.GetKeyState(0x10) < 0
            if wp == 0x0D and self.forward_return and not (shift and self.multi):
                self.events.append(("return", shift, ctrl))
                return 0
            if wp == 0x1B:
                self.events.append(("escape", shift, ctrl))
                return 0
            if wp == 0x09 and not ctrl:
                self.events.append(("tab", shift, ctrl))
                return 0
            if ctrl and wp == 0x41:                              # Ctrl+A
                self.u32.SendMessageW(hwnd, 0x00B1, 0, -1)
                return 0
            if ctrl and wp == 0x56 and not self.u32.IsClipboardFormatAvailable(13):      # تصویر، نه متن
                self.events.append(("image", shift, ctrl))
                return 0
        elif msg == 0x0102:                                      # WM_CHAR
            if wp in (0x1B, 0x09, 0x01) or (wp == 0x0D and self.forward_return
                                            and not (self.u32.GetKeyState(0x10) < 0 and self.multi)):
                return 0
        return self.u32.CallWindowProcW(self.old.get(hwnd), hwnd, msg, wp, lp)

    def _on_host(self, hwnd, msg, wp, lp):
        if msg == 0x0133 and lp == self.edit and self.brush:     # WM_CTLCOLOREDIT: رنگ تم
            self.gdi.SetTextColor(wp, self.fg)
            self.gdi.SetBkColor(wp, self.bg)
            return self.brush
        return self.u32.CallWindowProcW(self.old.get(hwnd), hwnd, msg, wp, lp)

    def _subclass(self, hwnd, proc):
        self.old[hwnd] = self.setlong(hwnd, -4, self.ct.cast(proc, self.ct.c_void_p))

    # ---------- ویجت Tk ----------
    def release_view(self, e):
        """کلیک روی ویجت Tk وقتی فوکوس ویندوز در کادر نمایش متن (فقط‌خواندنی) مانده: Tk خودش آن را پس نمی‌گیرد
        و تایپ به هیچ کادری نمی‌رسید."""
        try:
            if RTLN_VIEWS and self.u32.GetFocus() in RTLN_VIEWS:
                self.u32.SetFocus(self.u32.GetAncestor(e.widget.winfo_id(), 2))
        except (AttributeError, tk.TclError, OSError):          # e.widget گاهی فقط نام ویجت است
            pass

    def focused(self):
        try:
            return self.root.focus_get()
        except (KeyError, tk.TclError):                          # لیست بازشوی Combobox
            return None

    def value(self, w):
        return w.get("1.0", "end-1c") if w.winfo_class() == "Text" else str(w.get())

    def rtl_keyboard(self):
        return (int(self.u32.GetKeyboardLayout(0) or 0) & 0x3FF) in RTLN_LANGS

    def wants(self, w):
        if w is None or getattr(w, "winfo_class", None) is None or w.winfo_class() not in RTLN_CLASSES:
            return False
        kind = w.winfo_class()
        if kind in ("TEntry", "TCombobox"):
            if w.instate(["disabled"]) or w.instate(["readonly"]):
                return False
        elif str(w.cget("state")) != "normal":
            return False
        if kind != "Text" and "show" in w.keys() and str(w.cget("show")):       # رمز و کلید
            return False
        if not w.winfo_viewable() or w.winfo_width() < 30:
            return False
        return self.rtl_keyboard() or has_rtl(self.value(w))

    def geometry(self, w):
        """جای EDIT داخل کادر (حاشیه‌ی خود Tk دیده بماند؛ Combobox دکمه‌ی فلش دارد)."""
        right = 22 if w.winfo_class() == "TCombobox" else 2
        return 2, 2, max(10, w.winfo_width() - 2 - right), max(10, w.winfo_height() - 4)

    # ---------- ساخت و برداشتن ----------
    def attach(self, w):
        import tkinter.font as tkfont
        self.root.crash_note(f"rtl attach {w.winfo_class()} {w}")
        self.widget, self.multi = w, w.winfo_class() == "Text"
        self.forward_return = not self.multi or bool(w.bind("<Return>"))
        self.host = w.winfo_id()
        text = self.value(w)
        select_all = not self.multi and bool(w.selection_present())
        pal = getattr(self.root, "_pal", None) or {}
        self.bg = rtln_colorref(pal.get("field"), 0xFFFFFF)
        self.fg = rtln_colorref(pal.get("fg"), 0x000000)
        self.brush = self.gdi.CreateSolidBrush(self.bg)
        style = 0x50000000 | 0x2                                 # CHILD | VISIBLE | ES_RIGHT
        style |= (0x4 | 0x40 | 0x1000 | 0x00200000) if self.multi else 0x80
        self._subclass(self.host, self._host_proc)
        x, y, wd, ht = self.geometry(w)
        self.size = (w.winfo_width(), w.winfo_height())
        self.edit = self.u32.CreateWindowExW(0x2000 | 0x1000, "EDIT", "", style, x, y, wd, ht,
                                             self.host, None, None, None)
        if not self.edit:
            self.detach()
            raise OSError("cannot create EDIT")
        self._subclass(self.edit, self._edit_proc)
        try:
            spec = w.cget("font") or "TkTextFont"
        except tk.TclError:                                      # ttk بدون گزینه‌ی font
            spec = "TkTextFont"
        f = tkfont.Font(w, font=str(spec)).actual()
        px = int(f["size"])
        px = -px if px < 0 else round(px * float(w.winfo_fpixels("1p")))
        self.font = self.gdi.CreateFontW(-px, 0, 0, 0, 700 if f["weight"] == "bold" else 400, 0, 0, 0, 1, 0, 0, 5,
                                         0, f["family"])
        self.u32.SendMessageW(self.edit, 0x0030, self.font or 0, 1)          # WM_SETFONT
        self.u32.SendMessageW(self.edit, 0x00C5, 0, 0)                       # بدون سقف طول
        self.text = text
        self.u32.SetWindowTextW(self.edit, rtln_to_edit(text))
        end = len(rtln_to_edit(text))
        self.u32.SendMessageW(self.edit, 0x00B1, 0 if select_all else end, end)
        w.bindtags((self.TAG,) + tuple(t for t in w.bindtags() if t != self.TAG))
        self.u32.SetFocus(self.edit)

    def read(self):
        n = self.u32.GetWindowTextLengthW(self.edit)
        buf = self.ct.create_unicode_buffer(n + 1)
        self.u32.GetWindowTextW(self.edit, buf, n + 1)
        return rtln_from_edit(buf.value)

    def sync(self):
        """EDIT -> ویجت (تغییر کاربر)؛ ویجت -> EDIT (تغییر برنامه، مثل خالی شدن بعد از ارسال)."""
        w = self.widget
        now, mine = self.value(w), self.read()
        if now != self.text:
            self.text = now
            self.u32.SetWindowTextW(self.edit, rtln_to_edit(now))
            end = len(rtln_to_edit(now))
            self.u32.SendMessageW(self.edit, 0x00B1, end, end)
        elif mine != self.text:
            if self.multi:
                w.delete("1.0", "end")
                w.insert("1.0", mine, ("rtl",) if has_rtl(mine) else ())
            else:
                w.delete(0, "end")
                w.insert(0, mine)
            self.text = self.value(w)
            self.key_release(w)

    def key_release(self, w):
        """Tk بدون فوکوس رویداد کلید نمی‌سازد؛ اسکریپت‌های <KeyRelease> (جستجوی زنده و ...) مستقیم اجرا می‌شوند."""
        for tag in (str(w), str(w.winfo_toplevel())):
            script = w.tk.call("bind", tag, "<KeyRelease>")
            if script:
                try:
                    code = re.sub(r"%.", "??", str(script).replace("%#", "0").replace("%W", str(w)))
                    w.tk.eval("foreach _rtln 1 {%s}" % code)
                except tk.TclError:
                    pass

    def detach(self):
        w, edit, host = self.widget, self.edit, self.host
        if edit:
            self.root.crash_note("rtl detach")
        self.widget = self.edit = self.host = None
        self.events.clear()
        if edit and self.u32.IsWindow(edit):
            self.u32.DestroyWindow(edit)
        if host and self.u32.IsWindow(host) and self.old.get(host):
            self.setlong(host, -4, self.old[host])
        self.old.pop(edit, None)
        self.old.pop(host, None)
        for obj in (self.font, self.brush):
            if obj:
                self.gdi.DeleteObject(obj)
        self.font = self.brush = None
        try:
            if w is not None and w.winfo_exists():
                w.bindtags(tuple(t for t in w.bindtags() if t != self.TAG))
        except tk.TclError:
            pass

    def leave(self):
        """همگام‌سازی آخر، برداشتن EDIT و برگرداندن فوکوس ویندوز به پنجره‌ی Tk."""
        w = self.widget
        if not w.winfo_exists():
            return self.detach()
        self.sync()
        top = self.u32.GetAncestor(self.host, 2)
        self.detach()
        if self.u32.GetFocus() not in RTLN_VIEWS:
            self.u32.SetFocus(top)
        self.hold = time.monotonic() + 0.25

    def forward(self, kind, shift, ctrl):
        w = self.widget
        self.leave()
        w.focus_force()

        def fire():
            if not w.winfo_exists():
                return
            if kind == "tab":
                target = w.tk_focusPrev() if shift else w.tk_focusNext()
                if target is not None:
                    target.focus_force()
            elif kind == "image":
                w.event_generate("<Control-KeyPress>", keycode=86)
            else:
                state = (0x1 if shift else 0) | (0x4 if ctrl else 0)
                w.event_generate("<Return>" if kind == "return" else "<Escape>", state=state)
        w.after(40, fire)

    # ---------- حلقه ----------
    def clicked_outside(self):
        down = any(self.u32.GetAsyncKeyState(vk) & 0x8000 for vk in (1, 2))
        fresh, self.mouse = down and not self.mouse, down
        if not fresh:
            return False
        pt = self.point()
        self.u32.GetCursorPos(self.ct.byref(pt))
        under = self.u32.WindowFromPoint(pt)
        if under == self.edit:
            return False
        name = self.ct.create_unicode_buffer(16)
        self.u32.GetClassNameW(under, name, 16)
        return name.value != "#32768"                            # منوی راست‌کلیک خود EDIT

    def step(self):
        if RTLN_VIEWS and self.u32.GetFocus() in RTLN_VIEWS:    # کاربر در کادر نمایش متن است؛ فوکوس دزدیده نشود
            if self.edit is not None:
                self.sync()
                self.detach()
            return
        if self.edit is None:
            self.mouse = False
            w = self.focused()
            if time.monotonic() >= self.hold and self.wants(w):
                self.attach(w)
            return
        w = self.widget
        if not self.u32.IsWindow(self.edit) or not w.winfo_exists() or not w.winfo_viewable():
            self.detach()
            return
        self.sync()
        if self.events:
            self.forward(*self.events.pop(0))
            return
        focus = self.u32.GetFocus()
        if self.clicked_outside():
            self.leave()
        elif focus and focus != self.edit:                       # برنامه فوکوس را جای دیگری برد
            self.detach()
            self.hold = time.monotonic() + 0.25
            if self.focused() is not w:
                w.event_generate("<FocusOut>")
        elif (w.winfo_width(), w.winfo_height()) != self.size:
            self.size = (w.winfo_width(), w.winfo_height())
            self.u32.MoveWindow(self.edit, *self.geometry(w), 1)

    def tick(self):
        try:
            self.step()
            self.errors = 0
        except Exception as e:                                   # برنامه نباید به‌خاطر این از کار بیفتد
            self.errors += 1
            try:
                if self.edit is not None:
                    self.detach()
                if self.errors in (1, 20):
                    self.root.log(f"rtl input: {type(e).__name__}")
            except Exception:
                pass
        if self.errors >= 20:
            return                                               # خطای پی‌درپی = خاموش؛ کادرهای Tk می‌مانند
        self.root.after(30 if self.edit else 120, self.tick)


# ---------- نمایش متن فارسی: EDIT فقط‌خواندنی ویندوز روی کادر گفتگو (انتخاب و کپی درست) ----------
RTLN_VIEWS = set()


def rtln_view_text(blocks):
    """[(سرتیتر، متن)] -> متن منطقی برای EDIT: بدون نشانه‌های markdown و بدون شکستن دستی سطر (تابع خالص)."""
    out = []
    for i, (head, body) in enumerate(blocks):
        if i:
            out.append("")
        for text in (head, body):
            if not text:
                continue
            for line, rtl, _code in rtl_layout(text, len, 10 ** 9):
                out.append(bidi_strip(line) if rtl or not line else line + "\u200e")
    return "\r\n".join(out)


class RtlView:
    def __init__(self, widget):
        import ctypes
        from ctypes import wintypes as wt
        self.ct, self.w = ctypes, widget
        u = self.u32 = ctypes.WinDLL("user32")
        g = self.gdi = ctypes.WinDLL("gdi32")
        H, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        LP, WP = ctypes.c_ssize_t, ctypes.c_size_t
        proc = ctypes.WINFUNCTYPE(LP, H, U, WP, LP)

        def sig(fn, res, *args):
            fn.restype, fn.argtypes = res, list(args)
        sig(u.CreateWindowExW, H, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, I, I, I, I, H, H, H, H)
        sig(u.DestroyWindow, I, H)
        sig(u.IsWindow, I, H)
        sig(u.SendMessageW, LP, H, U, WP, LP)
        sig(u.MoveWindow, I, H, I, I, I, I, I)
        sig(u.SetWindowTextW, I, H, wt.LPCWSTR)
        sig(u.CallWindowProcW, LP, H, H, U, WP, LP)
        self.setlong = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        sig(self.setlong, H, H, I, H)
        sig(g.CreateFontW, H, *([I] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]))
        sig(g.CreateSolidBrush, H, wt.DWORD)
        sig(g.DeleteObject, I, H)
        sig(g.SetTextColor, wt.DWORD, H, wt.DWORD)
        sig(g.SetBkColor, wt.DWORD, H, wt.DWORD)
        self.edit = self.host = self.old_host = self.old_edit = None
        self.font = self.brush = None
        self.fg = self.bg = 0
        self.text = None
        self._host_proc = proc(self._on_host)          # باید زنده بمانند
        self._edit_proc = proc(self._on_edit)
        widget.bind("<Configure>", lambda e: self.fit(), add="+")

    def _on_host(self, hwnd, msg, wp, lp):
        if msg in (0x0133, 0x0138) and lp == self.edit and self.brush:     # رنگ تم (فقط‌خواندنی = STATIC)
            self.gdi.SetTextColor(wp, self.fg)
            self.gdi.SetBkColor(wp, self.bg)
            return self.brush
        return self.u32.CallWindowProcW(self.old_host, hwnd, msg, wp, lp)

    def _on_edit(self, hwnd, msg, wp, lp):
        if msg == 0x0100 and wp == 0x41 and self.u32.GetKeyState(0x11) < 0:      # Ctrl+A
            self.u32.SendMessageW(hwnd, 0x00B1, 0, -1)
            return 0
        return self.u32.CallWindowProcW(self.old_edit, hwnd, msg, wp, lp)

    def _create(self):
        import tkinter.font as tkfont
        self.host = self.w.winfo_id()
        self.old_host = self.setlong(self.host, -4, self.ct.cast(self._host_proc, self.ct.c_void_p))
        # CHILD | VISIBLE | VSCROLL | RIGHT | MULTILINE | AUTOVSCROLL | NOHIDESEL | READONLY ؛ RTLREADING | RIGHT | LEFTSCROLLBAR
        self.edit = self.u32.CreateWindowExW(0x2000 | 0x1000 | 0x4000, "EDIT", "", 0x50200000 | 0x2 | 0x4 | 0x40 | 0x100 | 0x800,
                                             0, 0, 10, 10, self.host, None, None, None)
        if not self.edit:
            raise OSError("cannot create EDIT")
        self.old_edit = self.setlong(self.edit, -4, self.ct.cast(self._edit_proc, self.ct.c_void_p))
        RTLN_VIEWS.add(self.edit)
        f = tkfont.Font(self.w, font=str(self.w.cget("font"))).actual()
        px = int(f["size"])
        px = -px if px < 0 else round(px * float(self.w.winfo_fpixels("1p")))
        self.font = self.gdi.CreateFontW(-px, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, f["family"])
        self.u32.SendMessageW(self.edit, 0x0030, self.font or 0, 1)
        self.u32.SendMessageW(self.edit, 0x00C5, 0, 0)

    def fit(self):
        if self.edit and self.u32.IsWindow(self.edit):
            self.u32.MoveWindow(self.edit, 0, 0, self.w.winfo_width(), self.w.winfo_height(), 1)

    def selecting(self):
        """True = کاربر چیزی انتخاب کرده؛ متن فعلا عوض نشود."""
        if not self.edit or self.u32.GetFocus() != self.edit:
            return False
        a, b = self.ct.c_uint(), self.ct.c_uint()
        self.u32.SendMessageW(self.edit, 0x00B0, self.ct.addressof(a), self.ct.addressof(b))     # EM_GETSEL
        return a.value != b.value

    def show(self, text, follow):
        if not self.edit or not self.u32.IsWindow(self.edit):
            self._create()
            self.text = None
        pal = getattr(self.w.winfo_toplevel(), "_pal", None) or getattr(self.w._root(), "_pal", None) or {}
        if self.brush:
            self.gdi.DeleteObject(self.brush)
        self.bg = rtln_colorref(pal.get("field"), 0xFFFFFF)
        self.fg = rtln_colorref(pal.get("fg"), 0x000000)
        self.brush = self.gdi.CreateSolidBrush(self.bg)
        self.fit()
        if text == self.text:
            return
        first = self.u32.SendMessageW(self.edit, 0x00CE, 0, 0)          # EM_GETFIRSTVISIBLELINE
        self.text = text
        self.u32.SetWindowTextW(self.edit, text)
        if follow:
            end = len(text.encode("utf-16-le")) // 2
            self.u32.SendMessageW(self.edit, 0x00B1, end, end)
            self.u32.SendMessageW(self.edit, 0x00B7, 0, 0)              # EM_SCROLLCARET
        else:
            self.u32.SendMessageW(self.edit, 0x00B6, 0, first)          # EM_LINESCROLL

    def hide(self):
        if self.edit:
            RTLN_VIEWS.discard(self.edit)
            if self.u32.IsWindow(self.edit):
                self.u32.DestroyWindow(self.edit)
            if self.u32.IsWindow(self.host) and self.old_host:
                self.setlong(self.host, -4, self.old_host)
            if self.font:
                self.gdi.DeleteObject(self.font)
        self.edit = self.font = None
        self.text = None


def rtl_view(widget):
    if not IS_WIN:
        return None
    try:
        return RtlView(widget)
    except (OSError, AttributeError):
        return None


def rtl_native_install(root):
    if not IS_WIN:
        return None
    try:
        return RtlNative(root)
    except (OSError, AttributeError):
        return None
