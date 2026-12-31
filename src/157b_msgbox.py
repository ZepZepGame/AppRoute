# ---------- مسیج‌باکس هم‌تم: در حالت تیره به‌جای پنجره‌ی سفید ویندوز ----------
MSG_PAL = [None]          # پالت تیره‌ی فعلی؛ None = تم روشن (همان مسیج‌باکس خود ویندوز)
MSG_BUTTONS = {"ok": ("OK", "تأیید"), "yes": ("Yes", "بله"), "no": ("No", "خیر"),
               "cancel": ("Cancel", "انصراف"), "retry": ("Retry", "تلاش دوباره")}
MSG_KINDS = {   # نام تابع -> (آیکون, دکمه‌ها, {دکمه: مقدار برگشتی}, مقدار بستن/Esc)
    "showinfo": ("info", ("ok",), {"ok": "ok"}, "ok"),
    "showwarning": ("warning", ("ok",), {"ok": "ok"}, "ok"),
    "showerror": ("error", ("ok",), {"ok": "ok"}, "ok"),
    "askquestion": ("question", ("yes", "no"), {"yes": "yes", "no": "no"}, "no"),
    "askyesno": ("question", ("yes", "no"), {"yes": True, "no": False}, False),
    "askokcancel": ("question", ("ok", "cancel"), {"ok": True, "cancel": False}, False),
    "askretrycancel": ("warning", ("retry", "cancel"), {"retry": True, "cancel": False}, False),
    "askyesnocancel": ("question", ("yes", "no", "cancel"), {"yes": True, "no": False, "cancel": None}, None),
}


def msgbox_theme(pal):
    """با هر تغییر تم از theme_apply صدا زده می‌شود."""
    dark = False
    if pal:
        h = str(pal.get("bg", "")).lstrip("#")
        if len(h) == 6:
            r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
            dark = 0.299 * r + 0.587 * g + 0.114 * b < 128
    MSG_PAL[0] = pal if dark else None


def msgbox_dialog(root, kind, title, message, parent=None, default=None, icon=None):
    pal = MSG_PAL[0]
    kind_icon, names, values, closed = MSG_KINDS[kind]
    icon = str(icon or kind_icon)
    fa = get_lang() == "fa"
    title, message = str(title or ""), str(message if message is not None else "")
    if fa:
        title, message = fa_text(title), fa_text(message)
    parent = parent if parent is not None else root
    result = [closed]
    old_grab = root.grab_current()
    dlg = tk.Toplevel(parent)
    dlg.withdraw()                 # تا جایش تعیین نشده دیده نشود (وگرنه گوشه‌ی صفحه می‌ماند)
    dlg.title(title)
    dlg.configure(background=pal["bg"])
    dlg.resizable(False, False)
    shown = bool(parent.winfo_viewable())
    if shown:
        dlg.transient(parent.winfo_toplevel())
    else:
        DIALOGS.append(dlg)            # MB2: تا پیام باز است نوار Mini جمع نشود
    body = tk.Frame(dlg, bg=pal["bg"], padx=18, pady=16)
    body.pack(fill="both", expand=True)
    mark, color = {"info": ("\u2139", pal.get("accent", "#4da3ff")), "question": ("?", pal.get("accent", "#4da3ff")),
                   "warning": ("\u26a0", "#e0a800"), "error": ("\u2716", "#e5484d")}.get(icon, ("\u2139", pal["fg"]))
    tk.Label(body, text=mark, bg=pal["bg"], fg=color, font=("Segoe UI", 22)).pack(side="right" if fa else "left", anchor="n",
                                                                               padx=(0, 14) if not fa else (14, 0))
    if message.count("\n") > 20 or len(message) > 1500:       # متن بلند: قابل اسکرول
        txt = tk.Text(body, width=64, height=20, wrap="word", bg=pal["bg"], fg=pal["fg"], relief="flat", highlightthickness=0)
        txt.insert("1.0", message)
        txt.configure(state="disabled")
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="left" if fa else "right", fill="y")
        txt.pack(fill="both", expand=True)
    else:
        tk.Label(body, text=message, bg=pal["bg"], fg=pal["fg"], wraplength=460,
                 justify="right" if fa else "left").pack(anchor="e" if fa else "w")
    row = tk.Frame(dlg, bg=pal.get("surface", pal["bg"]), padx=12, pady=10)
    row.pack(fill="x")

    def done(value):
        result[0] = value
        dlg.destroy()

    default = str(default or names[0])
    buttons = {}
    for name in reversed(names):
        b = ttk.Button(row, text=MSG_BUTTONS[name][1 if fa else 0], command=lambda n=name: done(values[n]),
                       **({"style": "Accent.TButton"} if name == default else {}))
        b.pack(side="left" if fa else "right", padx=4)
        b.bind("<Return>", lambda e, n=name: done(values[n]))
        buttons[name] = b

    def copy(_e=None):
        dlg.clipboard_clear()
        dlg.clipboard_append(message)

    dlg.protocol("WM_DELETE_WINDOW", lambda: done(closed))
    dlg.bind("<Escape>", lambda e: done(closed))
    dlg.bind("<Control-c>", copy)
    dlg.update_idletasks()
    w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
    top = parent.winfo_toplevel()
    if shown and top.winfo_width() >= w and top.winfo_height() >= h // 2:   # WP2: روی نوار باریک Mini جا نگیرد
        x = top.winfo_rootx() + (top.winfo_width() - w) // 2
        y = top.winfo_rooty() + (top.winfo_height() - h) // 3
    else:
        x, y = (dlg.winfo_screenwidth() - w) // 2, (dlg.winfo_screenheight() - h) // 3
    pos = f"+{max(0, x)}+{max(0, y)}"
    dlg.geometry(pos)
    dlg.deiconify()
    dlg.geometry(pos)
    dlg.after(30, lambda: dlg.winfo_exists() and dlg.geometry(pos))
    try:
        dlg.attributes("-topmost", True)         # پنجره‌ی اصلی مخفی / Mini همیشه‌رو: زیر آن نماند
        dlg.lift()
        dlg.wait_visibility()
        dlg.grab_set()
        buttons.get(default, buttons[names[0]]).focus_force()
        dlg.bell()
    except tk.TclError:
        pass
    dlg.wait_window()
    if old_grab is not None:
        try:
            if old_grab.winfo_exists():
                old_grab.grab_set()
        except tk.TclError:
            pass
    return result[0]


def msgbox_close_menus(root):
    """منوی راست‌کلیکِ باز، ماوس را نگه می‌دارد و پیام قابل کلیک نمی‌ماند؛ پیش از پیام بسته می‌شود."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.EndMenu()
        except (AttributeError, OSError):
            pass
    try:
        held = root.grab_current()
        if isinstance(held, tk.Menu):
            held.unpost()
            held.grab_release()
    except (tk.TclError, KeyError):
        pass


def msgbox_install():
    if getattr(messagebox, "_sm_dark", False):
        return
    messagebox._sm_dark = True
    for kind in MSG_KINDS:
        def make(kind, orig):
            def show(title=None, message=None, **options):
                root = getattr(tk, "_default_root", None)
                main = root is not None and threading.current_thread() is threading.main_thread()
                if main:
                    msgbox_close_menus(root)
                if MSG_PAL[0] is not None and main:
                    try:
                        return msgbox_dialog(root, kind, title, message, options.get("parent"),
                                             options.get("default"), options.get("icon"))
                    except tk.TclError:
                        pass                     # مثلا parent در حال بسته شدن: مسیج‌باکس معمولی
                return show_owned(root if main else None, orig, (title, message), options)
            return show
        setattr(messagebox, kind, make(kind, getattr(messagebox, kind)))


# ---------- MB9: دیالوگ‌های خود ویندوز (انتخاب فایل / پیام) وقتی پنجره‌ی اصلی پنهان است ----------
def show_owned(root, orig, args, options):
    """اگر والد دیالوگ پنهان است، یک والد موقت نامرئی و topmost می‌سازد تا دیالوگ جلوی نوار Mini باز شود."""
    owner = None
    if root is not None:
        try:
            parent = options.get("parent") or root
            if parent.winfo_toplevel().state() in ("withdrawn", "iconic"):
                owner = tk.Toplevel(root)
                owner.overrideredirect(True)
                owner.geometry(f"1x1+{owner.winfo_screenwidth() // 3}+{owner.winfo_screenheight() // 4}")
                owner.attributes("-alpha", 0.0)
                owner.attributes("-topmost", True)
                owner.lift()
                owner.focus_force()
                DIALOGS.append(owner)                    # نوار Mini تا این دیالوگ باز است جمع نشود
                options = dict(options, parent=owner)
        except (tk.TclError, AttributeError):
            pass
    try:
        return orig(*args, **options)
    finally:
        if owner is not None:
            try:
                owner.destroy()
            except tk.TclError:
                pass


def filedialog_install():
    if getattr(filedialog, "_sm_owned", False):
        return
    filedialog._sm_owned = True
    for name in ("askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory"):
        def make(orig):
            def show(**options):
                main = threading.current_thread() is threading.main_thread()
                return show_owned(getattr(tk, "_default_root", None) if main else None, orig, (), options)
            return show
        setattr(filedialog, name, make(getattr(filedialog, name)))


msgbox_install()
filedialog_install()


# ---------- MB1/MB2: دیالوگ‌ها وقتی پنجره‌ی اصلی پنهان است (Mini / سینی) ----------
# پنجره‌ای که transient یک پنجره‌ی withdraw شده باشد دیده نمی‌شود؛ پس در آن حالت مستقل و جلو باز می‌شود.
DIALOGS = []
WM_TRANSIENT = tk.Wm.wm_transient


def dialog_front(dlg):
    """دیالوگ مستقل: بالای نوار topmost و دارای فوکوس (فوکوسِ داخل خود دیالوگ دست‌نخورده می‌ماند)."""
    try:
        if not dlg.winfo_exists():
            return
        dlg.attributes("-topmost", True)
        dlg.lift()
        cur = dlg.focus_get()
        if cur is None or cur.winfo_toplevel() is not dlg:
            dlg.focus_force()
    except (tk.TclError, KeyError):
        pass


def dialog_transient(self, master=None):
    if master is None:
        return WM_TRANSIENT(self)
    DIALOGS[:] = [w for w in DIALOGS if w.winfo_exists()]
    DIALOGS.append(self)
    try:
        hidden = master.winfo_toplevel().state() in ("withdrawn", "iconic")
    except (tk.TclError, AttributeError):
        hidden = False
    if not hidden:
        return WM_TRANSIENT(self, master)
    self.after(10, dialog_front, self)
    return ""


def dialog_open():
    """دیالوگی باز و دیده می‌شود؟ (Auto-hide نوار Mini تا آن وقت بسته نمی‌شود)."""
    DIALOGS[:] = [w for w in DIALOGS if w.winfo_exists()]
    return any(w.winfo_viewable() for w in DIALOGS)


def dialogs_detach(root):
    """پیش از پنهان شدن پنجره‌ی اصلی: دیالوگ‌های بازِ وابسته به آن مستقل شوند تا با آن پنهان نشوند."""
    DIALOGS[:] = [w for w in DIALOGS if w.winfo_exists()]
    for w in DIALOGS:
        try:
            if str(WM_TRANSIENT(w)) == str(root):
                WM_TRANSIENT(w, "")
                dialog_front(w)
        except tk.TclError:
            pass


tk.Wm.wm_transient = tk.Wm.transient = dialog_transient

FA_UI.setdefault("Start with Windows", "اجرا با ویندوز")
