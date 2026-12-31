# ---------- 10.1/10.2/10.3: تم (پالت روشن/تیره + accent + استایل ttk + DWM + Animator) ----------
# تصمیم 10.1: Tk/ttk می‌ماند و روی پایه‌ی تم "clam" استایل خودمان اعمال می‌شود؛ sv-ttk/ttkbootstrap و Pillow اضافه نشد.
# دلیل: (1) رنگ ردیف‌ها با tag است و Canvasهای خودنوشت (آیکون‌ها/نقشه/Mini) دارند که با تم‌های تصویری ترکیب نمی‌شوند،
# (2) بدون وابستگی جدید = بسته‌بندی و پایداری ساده‌تر برای کاربری که pip/GitHub بلاک دارد، (3) DPI/فونت فارسی کنترل‌شده.
# تمام تنظیم‌ها در settings: theme (system|light|dark)، accent، effects (on|reduced|off)، font_scale (درصد).
THEME_DEFAULTS = {"accent": "blue", "effects": "on", "font_scale": 100, "font_family": ""}      # V8: font_family "" = پیش‌فرض (Vazirmatn/Segoe UI)
DEFAULT_SETTINGS.update(THEME_DEFAULTS)
ADD_BG, ADD_HOVER, ADD_DOWN = "#267a44", "#2e8b4f", "#1d6035"      # RQ5: دکمه‌ی افزودن (متن سفید در هر دو تم)
ACCENTS = {"blue": ("#1a6fd1", "#5aa9ff"), "teal": ("#0f8a8a", "#3cc9c9"), "green": ("#2e8b4f", "#58c77d"),
           "purple": ("#7b4fd1", "#a98aff"), "orange": ("#b35706", "#ffa04d"), "pink": ("#c2377a", "#ff7ab6")}
EFFECT_LEVELS = (("on", "On"), ("reduced", "Reduced"), ("off", "Off"))
FONT_SCALES = (90, 100, 110, 125, 150)
DANGER_BG = "#c42b1c"            # ZH6: کلیدهای خطرناک (Kill/Delete)؛ متن سفید در هر دو تم
THEME_PALETTES = {
    "light": {"bg": "#f3f4f7", "surface": "#ffffff", "surface2": "#e9ecf2", "fg": "#1c2130", "dim": "#4f596b",
              "border": "#cfd5e0", "hover": "#dde3ee", "press": "#cdd5e4", "field": "#ffffff", "zebra": "#eaeff7"},
    "dark": {"bg": "#1b1e27", "surface": "#232733", "surface2": "#2d3242", "fg": "#e8ebf2", "dim": "#adb5c6",
             "border": "#3a4155", "hover": "#38405a", "press": "#454e6a", "field": "#1f2330", "zebra": "#2b3040"}}
THEME_REMAP_KEYS = ("bg", "surface", "surface2", "fg", "dim", "field", "border", "hover", "press", "zebra")


def hex_rgb(color):
    c = str(color or "").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return (0, 0, 0)
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def mix(c1, c2, t):
    """ترکیب دو رنگ hex؛ t=0 -> c1، t=1 -> c2."""
    a, b = hex_rgb(c1), hex_rgb(c2)
    t = max(0.0, min(1.0, float(t)))
    return rgb_hex(tuple(x + (y - x) * t for x, y in zip(a, b)))


def luminance(color):
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in hex_rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_fg(bg):
    """متن سفید یا تقریبا مشکی، هرکدام که روی bg خواناتره."""
    return "#ffffff" if luminance(bg) < 0.18 else "#111111"


def theme_resolve(setting, system_light=True):
    """settings["theme"] -> "light" | "dark" (system = تم فعلی ویندوز)."""
    if setting in ("light", "dark"):
        return setting
    return "light" if system_light else "dark"


def theme_palette(mode, accent="blue"):
    """پالت کامل (dict) برای mode و accent؛ ورودی نامعتبر = light/blue."""
    mode = mode if mode in THEME_PALETTES else "light"
    pal = dict(THEME_PALETTES[mode])
    light_acc, dark_acc = ACCENTS.get(accent) or ACCENTS["blue"]
    acc = dark_acc if mode == "dark" else light_acc
    pal.update({"mode": mode, "accent": acc, "accent_fg": contrast_fg(acc),
                "accent_hover": mix(acc, "#ffffff" if mode == "dark" else "#000000", 0.12),
                "accent_press": mix(acc, "#000000", 0.22), "accent_soft": mix(pal["bg"], acc, 0.22),
                "sel_bg": acc, "sel_fg": contrast_fg(acc)})
    return pal


def theme_remap(old, new):
    """{رنگ قدیمی: رنگ جدید} برای ویجت‌های tk که با تغییر تم باید رنگشان عوض شود."""
    out = {}
    for k in THEME_REMAP_KEYS:
        if old.get(k) and new.get(k) and old[k] != new[k]:
            out.setdefault(old[k].lower(), new[k])      # رنگ تکراری (surface == field در تم روشن): کلید اول برنده است
    return out


def theme_normalize(settings):
    """مقدار نامعتبر theme/accent/effects/font_scale در settings را به پیش‌فرض برمی‌گرداند (json قدیمی هم سالم لود شود)."""
    if settings.get("theme") not in ("system", "light", "dark"):
        settings["theme"] = "dark"                     # 10.9: پیش‌فرض Dark
    if settings.get("accent") not in ACCENTS:
        settings["accent"] = "blue"
    if settings.get("effects") not in dict(EFFECT_LEVELS):
        settings["effects"] = "on"
    try:
        scale = int(settings.get("font_scale", 100))
    except (TypeError, ValueError):
        scale = 100
    settings["font_scale"] = scale if scale in FONT_SCALES else 100
    fam = settings.get("font_family")
    settings["font_family"] = fam.strip()[:60] if isinstance(fam, str) else ""
    return settings


def theme_fonts(scale):
    """اندازه‌ی فونت‌ها (pt) از درصد: base / small / head."""
    base = max(8, int(round(10 * int(scale) / 100.0)))
    return {"base": base, "small": max(7, base - 1), "head": base + 2}


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def fx_ms(base_ms, level):
    """مدت انیمیشن برای سطح افکت: on = کامل، reduced = حداکثر 90ms، off = 0 (فوری)."""
    if level == "off" or base_ms <= 0:
        return 0
    return min(int(base_ms), 90) if level == "reduced" else int(base_ms)


def theme_style(style, pal, family, scale=100, rowheight=26):
    """استایل ttk را روی پایه‌ی clam با پالت pal تنظیم می‌کند. (توی App و توی تست xvfb یکسان صدا زده می‌شود.)"""
    f = theme_fonts(scale)
    base, head = (family, f["base"]), (family, f["base"], "bold")
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    bg, surf, surf2, fg, dim, border = pal["bg"], pal["surface"], pal["surface2"], pal["fg"], pal["dim"], pal["border"]
    acc = pal["accent"]
    style.configure(".", background=bg, foreground=fg, fieldbackground=pal["field"], bordercolor=border,
                    lightcolor=bg, darkcolor=bg, troughcolor=surf2, focuscolor=acc, font=base,
                    selectbackground=pal["sel_bg"], selectforeground=pal["sel_fg"], insertcolor=fg)
    style.map(".", foreground=[("disabled", dim)], background=[("disabled", bg)])
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=fg)
    style.configure("TLabelframe", background=bg, bordercolor=border, lightcolor=bg, darkcolor=bg)
    style.configure("TLabelframe.Label", background=bg, foreground=dim)
    style.configure("TSeparator", background=border)
    style.configure("TButton", background=surf2, foreground=fg, bordercolor=border, lightcolor=surf2, darkcolor=surf2,
                    padding=(10, 4), relief="flat", borderwidth=1, anchor="center")
    style.map("TButton", background=[("disabled", bg), ("pressed", pal["press"]), ("active", pal["hover"])],
              lightcolor=[("disabled", bg), ("pressed", pal["press"]), ("active", pal["hover"])],
              darkcolor=[("disabled", bg), ("pressed", pal["press"]), ("active", pal["hover"])],
              bordercolor=[("disabled", dim), ("focus", acc), ("active", acc)], foreground=[("disabled", dim)])   # دکمه‌ی خاموش هم کادر دارد
    style.configure("Accent.TButton", background=acc, foreground=pal["accent_fg"], bordercolor=acc, lightcolor=acc,
                    darkcolor=acc, padding=(12, 4), font=head)
    style.map("Accent.TButton", background=[("disabled", surf2), ("pressed", pal["accent_press"]), ("active", pal["accent_hover"])],
              lightcolor=[("pressed", pal["accent_press"]), ("active", pal["accent_hover"])],
              darkcolor=[("pressed", pal["accent_press"]), ("active", pal["accent_hover"])],
              foreground=[("disabled", dim)])
    style.configure("Big.Accent.TButton", padding=(24, 9))        # ZH8: Start/Stop تب Tunnel
    style.configure("Add.TButton", background=ADD_BG, foreground="#ffffff", padding=(12, 4), font=head)      # RQ5
    style.map("Add.TButton", background=[("disabled", surf2), ("pressed", ADD_DOWN), ("active", ADD_HOVER)],
              foreground=[("disabled", dim)])
    style.configure("Add.TMenubutton", background=ADD_BG, foreground="#ffffff", arrowcolor="#ffffff",
                    padding=(10, 4), font=head, relief="flat")
    style.map("Add.TMenubutton", background=[("disabled", surf2), ("pressed", ADD_DOWN), ("active", ADD_HOVER)],
              foreground=[("disabled", dim)])
    style.configure("Danger.TButton", background=DANGER_BG, foreground="#ffffff", padding=(10, 4))     # ZH6
    style.map("Danger.TButton", foreground=[("disabled", dim)])
    style.configure("Toolbutton", padding=(6, 3), background=bg)
    style.map("Toolbutton", background=[("selected", pal["accent_soft"]), ("pressed", pal["press"]), ("active", pal["hover"])])
    style.configure("TMenubutton", background=surf2, foreground=fg, bordercolor=border, arrowcolor=fg, padding=(10, 4),
                    relief="flat")
    style.map("TMenubutton", background=[("disabled", bg), ("active", pal["hover"]), ("pressed", pal["press"])],
              bordercolor=[("disabled", dim)], foreground=[("disabled", dim)])
    for name in ("TEntry", "TSpinbox", "TCombobox"):
        style.configure(name, fieldbackground=pal["field"], foreground=fg, bordercolor=border, lightcolor=pal["field"],
                        darkcolor=pal["field"], insertcolor=fg, padding=(4, 3), arrowcolor=fg)
        style.map(name, bordercolor=[("focus", acc)], lightcolor=[("focus", acc)], darkcolor=[("focus", acc)],
                  fieldbackground=[("readonly", pal["field"]), ("disabled", bg)], foreground=[("disabled", dim)])
    style.configure("TCheckbutton", background=bg, foreground=fg, indicatorcolor=pal["field"], indicatormargin=(0, 0, 4, 0))
    style.configure("TRadiobutton", background=bg, foreground=fg, indicatorcolor=pal["field"])
    for name in ("TCheckbutton", "TRadiobutton"):
        style.map(name, indicatorcolor=[("selected", acc), ("pressed", pal["press"])],
                  background=[("active", bg)], foreground=[("disabled", dim)])
    style.configure("TNotebook", background=bg, borderwidth=0, tabmargins=(8, 6, 8, 0))
    style.configure("TNotebook.Tab", background=surf2, foreground=dim, padding=(16, 7), borderwidth=0,
                    lightcolor=surf2, darkcolor=surf2, bordercolor=bg, font=base)
    style.map("TNotebook.Tab", background=[("selected", bg), ("active", pal["hover"])],   # هم‌رنگ صفحه = تب متصل
              darkcolor=[("selected", bg)],
              foreground=[("selected", acc), ("active", fg)], lightcolor=[("selected", acc)],
              padding=[("selected", (16, 7))],           # clam خودش تب انتخاب‌شده را کوچک می‌کند؛ این جلویش را می‌گیرد
              expand=[("selected", (0, 0, 0, 0))])       # ZH4: تب ساده؛ تب فعال با خط زیرش مشخص می‌شود
    style.configure("Treeview", background=surf, fieldbackground=surf, foreground=fg, bordercolor=border,
                    lightcolor=surf, darkcolor=surf, rowheight=rowheight, borderwidth=0, font=base)
    style.map("Treeview", background=[("selected", pal["sel_bg"])], foreground=[("selected", pal["sel_fg"])])
    style.configure("Treeview.Heading", background=surf2, foreground=fg, bordercolor=border, lightcolor=surf2,
                    darkcolor=surf2, relief="flat", padding=(8, 5), font=head)
    style.map("Treeview.Heading", background=[("active", pal["hover"]), ("pressed", pal["press"])])
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"{orient}.TScrollbar", background=surf2, troughcolor=bg, bordercolor=bg, lightcolor=surf2,
                        darkcolor=surf2, arrowcolor=dim, gripcount=0, relief="flat", arrowsize=13)
        style.map(f"{orient}.TScrollbar", background=[("pressed", pal["press"]), ("active", pal["hover"])],
                  arrowcolor=[("active", fg)])
    style.configure("TProgressbar", background=acc, troughcolor=surf2, bordercolor=border, lightcolor=acc, darkcolor=acc)
    style.configure("TScale", background=bg, troughcolor=surf2)
    style.configure("TPanedwindow", background=bg)
    style.configure("Sash", sashthickness=6, background=border)
    style.configure("Card.TFrame", background=surf, bordercolor=border, relief="solid", borderwidth=1)
    style.configure("Card.TLabel", background=surf, foreground=fg)
    style.configure("Dim.TLabel", background=bg, foreground=dim)
    theme_round(style, pal)                 # UI1/UI2-1: کلید و تب گوشه‌گرد (157a)
    fn = globals().get("table_theme")       # TL1 (157d)
    if fn:
        fn(pal)
    return style


def theme_tk_options(root, pal, family, scale=100):
    """option_add برای ویجت‌های tk (غیر ttk) که بعد از این صدا ساخته می‌شوند (Text/Listbox/Menu/Toplevel...)."""
    f = theme_fonts(scale)
    opts = {"*Text.background": pal["field"], "*Text.foreground": pal["fg"], "*Text.insertBackground": pal["fg"],
            "*Text.selectBackground": pal["sel_bg"], "*Text.selectForeground": pal["sel_fg"], "*Text.relief": "flat",
            "*Text.highlightThickness": 1, "*Text.highlightBackground": pal["border"], "*Text.highlightColor": pal["accent"],
            "*Listbox.background": pal["field"], "*Listbox.foreground": pal["fg"], "*Listbox.selectBackground": pal["sel_bg"],
            "*Listbox.selectForeground": pal["sel_fg"], "*Listbox.relief": "flat", "*Listbox.highlightThickness": 1,
            "*Listbox.highlightBackground": pal["border"], "*Listbox.highlightColor": pal["accent"],
            "*Menu.background": pal["surface"], "*Menu.foreground": pal["fg"], "*Menu.activeBackground": mix(pal["surface"], pal["accent"], 0.3),
            "*Menu.activeForeground": pal["fg"], "*Menu.disabledForeground": pal["dim"], "*Menu.relief": "flat",
            "*Menu.borderWidth": 1, "*Menu.selectColor": pal["fg"], "*Toplevel.background": pal["bg"], "*Frame.background": pal["bg"],
            "*Label.background": pal["bg"], "*Label.foreground": pal["fg"],
            "*TCombobox*Listbox.background": pal["field"], "*TCombobox*Listbox.foreground": pal["fg"],
            "*TCombobox*Listbox.selectBackground": pal["sel_bg"], "*TCombobox*Listbox.selectForeground": pal["sel_fg"]}
    for key, val in opts.items():
        root.option_add(key, val, 60)
    try:
        import tkinter.font as tkfont
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkCaptionFont", "TkTooltipFont", "TkSmallCaptionFont"):
            tkfont.nametofont(name).configure(family=family, size=f["base"])
        tkfont.nametofont("TkHeadingFont").configure(family=family, size=f["base"], weight="bold")
    except (tk.TclError, RuntimeError):
        pass


def theme_recolor(widget, table):
    """رنگ ویجت‌های tk (و فرزندانشان) که دقیقا یکی از رنگ‌های پالت قدیمی بود به رنگ جدید برمی‌گردد؛ رنگ دلخواه
    (مثل پنل AI/Canvasها) دست‌نخورده می‌ماند. -> تعداد ویجت‌های تغییرکرده."""
    changed = 0
    opts = ("background", "foreground", "insertbackground", "selectbackground", "selectforeground", "activebackground",
            "activeforeground", "highlightbackground", "highlightcolor", "disabledforeground")
    cls = widget.winfo_class()
    if cls in ("Frame", "Label", "Text", "Listbox", "Toplevel", "Tk", "Menu", "Button", "Checkbutton", "Radiobutton",
               "Scale", "Spinbox", "Entry", "Labelframe", "Message", "Scrollbar"):
        for opt in opts:
            try:
                cur = str(widget.cget(opt)).lower()
            except tk.TclError:
                continue
            new = table.get(cur)
            if new:
                try:
                    widget.configure(**{opt: new})
                    changed += 1
                except tk.TclError:
                    pass
    for child in widget.winfo_children():
        changed += theme_recolor(child, table)
    return changed


def dwm_style(hwnd, dark, caption=None, effects=True, border=None):
    """DWM: عنوان تیره، رنگ عنوان، گوشه‌ی گرد و Mica (Win11) با fallback بی‌صدا. -> True اگه چیزی اعمال شد."""
    if not IS_WIN or not hwnd:
        return False
    import ctypes
    from ctypes import wintypes
    try:
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    except (OSError, AttributeError):
        return False
    done = False

    def put(attr, value):
        v = ctypes.c_int(int(value))
        try:
            return dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0
        except OSError:
            return False
    if put(20, 1 if dark else 0) or put(19, 1 if dark else 0):      # USE_IMMERSIVE_DARK_MODE (جدید / قدیمی)
        done = True
    if caption:
        r, g, b = hex_rgb(caption)
        done = put(35, r | (g << 8) | (b << 16)) or done                 # CAPTION_COLOR (Win11)
    if border:
        r, g, b = hex_rgb(border)
        put(34, r | (g << 8) | (b << 16))                                # BORDER_COLOR (Win11)
    if effects:
        put(33, 2)                                                       # گوشه‌ی گرد (Win11)
        done = put(38, 2) or done                                        # SYSTEMBACKDROP = Mica (22H2+؛ نشد = رد)
    return done


class Animator:
    """10.6: انیمیشن‌های کوتاه با after (≤60fps). level off یا پنجره‌ی مینیمایز = مقدار نهایی فوری. وقتی انیمیشنی در کار
    نیست هیچ تایمری نیست (CPU بیکار ≈ 0)."""
    FRAME_MS = 16

    def __init__(self, root, level_fn):
        self.root, self.level_fn, self.jobs = root, level_fn, {}

    def busy(self):
        return bool(self.jobs)

    def cancel(self, key):
        job = self.jobs.pop(key, None)
        if job:
            try:
                self.root.after_cancel(job)
            except (tk.TclError, ValueError):
                pass

    def cancel_all(self):
        for key in list(self.jobs):
            self.cancel(key)

    def _hidden(self):
        try:
            return self.root.state() in ("iconic", "withdrawn")
        except tk.TclError:
            return True

    def run(self, key, ms, step, done=None, ease=ease_out):
        """step(t) با t از 0..1 صدا زده می‌شود؛ done() آخرش. هر key فقط یک انیمیشن."""
        self.cancel(key)
        ms = 0 if self._hidden() else fx_ms(ms, self.level_fn())
        if ms <= 0:
            step(1.0)
            if done:
                done()
            return
        t0 = time.monotonic()

        def frame():
            self.jobs.pop(key, None)
            t = min(1.0, (time.monotonic() - t0) * 1000.0 / ms)
            try:
                step(ease(t))
            except tk.TclError:
                return
            if t >= 1.0:
                if done:
                    done()
            else:
                self.jobs[key] = self.root.after(self.FRAME_MS, frame)
        self.jobs[key] = self.root.after(0, frame)


# ---------- 10.4: ردیف زبرا/hover و tooltip هم‌تم ----------
def row_tag(state, index, hover=False):
    """تگ ردیف Treeview: وضعیت‌های رنگی (running/cooldown/soon) همان قبلی؛ idle زبرا (ردیف‌های فرد) و hover. همیشه یک تگ."""
    if state != "idle":
        return state
    if hover:
        return "idle_h"
    return "idle_z" if index % 2 else "idle"


# ---------- 10.5: چیپ وضعیت، نوار کول‌داون داخل ردیف، بج تونل (توابع خالص؛ Treeview رنگ سلولی ندارد پس چیپ = متن) ----------
STATUS_HUES = {"running": "#2e9d57", "cooldown": "#d64545", "soon": "#d9a400", "done": "#2ecc71"}
STATUS_CHIPS = {"running": "\u25cf Running", "cooldown": "\u25cf Cooldown", "soon": "\u25d4 Ends < 2 min", "idle": "\u25cb Idle"}
STATUS_PULSE = {"running": "\u25c9 Running"}                     # 10.6: پالس Running با عوض شدن نشانه روی همان تیک یک‌ثانیه‌ای (بدون تایمر اضافه)
CD_BAR_CELLS = 6


def level_colors(mode):
    """UI3-1/UI3-2: رنگ متن خوب/متوسط/بد برای جدول‌ها و لاگ؛ در هر دو تم خوانا (معنی رنگ‌ها همان قبلی)."""
    if mode == "dark":
        return {"good": "#7ed6a0", "mid": "#e8c468", "bad": "#ff958c"}
    return {"good": "#176b37", "mid": "#7d5400", "bad": "#a5241d"}


def status_tints(pal):
    """رنگ زمینه‌ی خیلی ملایم ردیف برای هر وضعیت (ترکیب سطح تم با رنگ وضعیت)؛ متن ردیف همان fg تم می‌ماند.
    -> {state: (background, foreground)}"""
    dark = pal.get("mode") == "dark"
    amount = 0.26 if dark else 0.15
    base = pal["surface"]
    return {st: (mix(base, hue, amount), pal["fg"]) for st, hue in STATUS_HUES.items()}


def _sfa(text):
    """Y2: ترجمه‌ی مقدار ثابت حالت/شبکه (state_fa از 156c)؛ اگر 156c لود نشده (تست خالص این قطعه) همان متن."""
    fn = globals().get("state_fa")
    return fn(text) if fn else text


def status_chip(state, pulse=False):
    """متن چیپ ستون Status (نقطه‌ی توپر = فعال/کول‌داون، ربع‌دایره = رو به پایان، حلقه = بیکار). pulse=True نسخه‌ی فاز دوم پالس.
    Y2: در fa مقدار فارسی (در حال اجرا/کول‌داون/آماده)؛ وضعیت داخلی انگلیسی می‌ماند."""
    if pulse and state in STATUS_PULSE:
        return _sfa(STATUS_PULSE[state])
    return _sfa(STATUS_CHIPS.get(state, STATUS_CHIPS["idle"]))


def cooldown_bar(fraction, seconds_text="", cells=CD_BAR_CELLS):
    """نوار کول‌داون متنی: سهم باقی‌مانده (1 = تازه شروع شده) -> '\u25b0\u25b0\u25b0\u25b1\u25b1\u25b1 1:23:45'. fraction<=0 = خالی."""
    try:
        f = float(fraction)
    except (TypeError, ValueError):
        f = 0.0
    if f != f or f <= 0:
        return ""
    f = min(1.0, f)
    n = max(1, min(cells, int(round(f * cells))))
    bar = "\u25b0" * n + "\u25b1" * (cells - n)
    return f"{bar} {seconds_text}".rstrip()


def tunnel_badge(label, cc="", ref_kind=""):
    """بج ستون Tunnel: '\u21c4 [US] name'؛ خالی = مستقیم. ref_kind: group (Auto) / manual / chain (CH زنجیره) / account."""
    if not label:
        return ""
    cc = str(cc or "").strip().upper()[:2]
    head = {"group": "\u2605", "manual": "\u21c4", "chain": "\u26d3"}.get(ref_kind, "\u21c4")
    return f"{head} [{cc}] {label}" if cc else f"{head} [VPN] {label}"       # TN2: کشور نامعلوم = نشان عمومی


def net_badge(kind):
    """ستون Net: Tunnel / Free با نقطه‌ی توپر / حلقه. Y2: در fa «VPN / مستقیم»."""
    return _sfa({"Tunnel": "\u25cf Tunnel", "Free": "\u25cb Free"}.get(kind, kind or ""))


# ---------- 10.6: توابع خالص انیمیشن (fade رنگ ردیف، پالس، اسپینر، count-up، toast) ----------
SPINNER_FRAMES = ("\u280b", "\u2819", "\u2839", "\u2838", "\u283c", "\u2834", "\u2826", "\u2827", "\u2807", "\u280f")


def pulse_on(now, level):
    """فاز پالس Running: فقط وقتی افکت روشن است و ثانیه فرد است (روی همان تیک یک‌ثانیه‌ای؛ تایمر اضافه ندارد). reduced/off = ثابت."""
    return level == "on" and int(now) % 2 == 1


def spinner_frame(i):
    return SPINNER_FRAMES[int(i) % len(SPINNER_FRAMES)]


def count_value(start, end, t):
    """مقدار count-up در لحظه‌ی t (0..1)؛ عدد صحیح و بدون عبور از end."""
    try:
        a, b = float(start), float(end)
    except (TypeError, ValueError):
        return end
    t = max(0.0, min(1.0, t))
    v = a + (b - a) * t
    return int(round(v)) if (a <= b and v <= b) or (a > b and v >= b) else int(round(b))


def flash_tint(pal, t):
    """رنگ هایلایت لحظه‌ای ردیفی که وضعیتش عوض شد: از accent_soft (t=0) به سطح عادی (t=1)."""
    return mix(pal["accent_soft"], pal["surface"], t)


def toast_alpha(t_ms, total_ms, fade_ms=180):
    """شفافیت toast در زمان t_ms از کل total_ms: fade-in/out کوتاه، وسط کامل."""
    if total_ms <= 0 or t_ms < 0 or t_ms >= total_ms:
        return 0.0
    fade = max(1, min(fade_ms, total_ms // 2))
    if t_ms < fade:
        return t_ms / fade
    if t_ms > total_ms - fade:
        return (total_ms - t_ms) / fade
    return 1.0


# ---------- 10.7: توابع خالص داشبورد تب Tunnel (بنر Protected، چیپ delay، sparkline، گیج، آیکون پروتکل) ----------
SPARK_SAMPLES = 60
SPEED_SCALES = (64 << 10, 256 << 10, 1 << 20, 4 << 20, 16 << 20, 64 << 20, 256 << 20, 1 << 30)
PROTO_CHIPS = {"vless": ("VL", "#5b7cfa"), "vmess": ("VM", "#8a5bd6"), "trojan": ("TR", "#d6603b"),
               "shadowsocks": ("SS", "#2e9d8f"), "ss": ("SS", "#2e9d8f"), "hysteria2": ("H2", "#d6a03b"),
               "tuic": ("TU", "#c2377a"), "wireguard": ("WG", "#c0392b"), "socks": ("S5", "#6b7a90"),
               "http": ("HT", "#6b7a90")}
PROTECT_COLORS = {"protected": "#2e9d57", "partial": "#d9a400", "idle": "#6b7a90", "off": "#d64545", "blocked": "#c0392b"}


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if f == f and f not in (float("inf"), float("-inf")) else 0.0


def nice_max(peak):
    """بزرگ‌ترین مقیاس تمیز (B/s) که از peak بزرگ‌تر یا برابر است (سقف = 1 GB/s)."""
    p = _num(peak)
    return next((s for s in SPEED_SCALES if p <= s), SPEED_SCALES[-1])


def spark_points(samples, w, h, vmax=None, pad=2):
    """نمونه‌های سرعت -> لیست مسطح [x0, y0, x1, y1, ...] برای canvas.create_line. کمتر از دو نمونه یا بوم خیلی کوچک = []."""
    vals = [max(0.0, _num(v)) for v in (samples or [])]
    if len(vals) < 2 or w <= 2 * pad + 1 or h <= 2 * pad + 1:
        return []
    vm = _num(vmax) or nice_max(max(vals))
    step = (w - 2 * pad) / (len(vals) - 1)
    out = []
    for i, v in enumerate(vals):
        out += [round(pad + i * step, 1), round(pad + (h - 2 * pad) * (1 - min(1.0, v / vm)), 1)]
    return out


def gauge_fraction(speed, vmax):
    """سهم پر بودن گیج (0..1) با مقیاس ریشه‌ای تا سرعت‌های کم هم دیده شوند."""
    s, m = max(0.0, _num(speed)), _num(vmax)
    if m <= 0:
        return 0.0
    return min(1.0, (s / m) ** 0.5)


def delay_level(ms):
    """none (نامعلوم/تست نشده) | good (<500) | mid (<1500) | bad -- همان آستانه‌های جدول اکانت‌ها."""
    d = _num(ms)
    if d <= 0:
        return "none"
    return "good" if d < 500 else "mid" if d < 1500 else "bad"


def gauge_points(box, f0, f1):
    """نقطه‌های کمان گیج نیم‌دایره از سهم f0 تا f1 (0 = چپ، 1 = راست) برای create_line؛ هیچ‌وقت پایین‌تر از قطر نمی‌رود.
    create_arc در ویندوز کمان خیلی کوتاه را گاهی دایره‌ی کامل می‌کشد. کمان کوتاه‌تر از 1 پیکسل = []."""
    import math
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    f0, f1 = max(0.0, min(1.0, f0)), max(0.0, min(1.0, f1))
    if (f1 - f0) * math.pi * rx < 1:
        return []
    n = max(2, int((f1 - f0) * 48) + 1)
    out = []
    for i in range(n + 1):
        a = math.pi * (1 - (f0 + (f1 - f0) * i / n))
        out += [round(cx + rx * math.cos(a), 2), round(cy - ry * math.sin(a), 2)]
    return out


def smooth_speed(old, new, alpha=0.35):
    """میانگین نرم سرعت (B/s) تا عدد و گیج یک‌باره نپرند؛ مقدار منفی = 0 و ته‌مانده‌ی ناچیز صفر می‌شود."""
    old, new = max(0.0, _num(old)), max(0.0, _num(new))
    v = old + (new - old) * alpha
    return 0.0 if v < 100 else v


def fmt_speed(bps):
    """سرعت خوانا: 812 B/s - 12.3 KB/s - 1.2 MB/s."""
    b = max(0.0, _num(bps))
    if b < 1024:
        return f"{b:.0f} B/s"
    if b < 1024 * 1024:
        return f"{b / 1024:.1f} KB/s"
    return f"{b / 1048576:.1f} MB/s"


def protocol_chip(proto):
    """(متن دوحرفی, رنگ) آیکون پروتکل؛ نامعلوم = دو حرف اول نام با رنگ خنثی."""
    p = str(proto or "").strip().lower()
    if p in PROTO_CHIPS:
        return PROTO_CHIPS[p]
    return (p[:2].upper() or "--", "#6b7a90")


def protected_state(core_running, lockdown, all_on, apps_n, target=""):
    """بنر بالای تب Tunnel -> (level, متن). level: protected | partial | idle | off | blocked.
    off = هسته خاموش (برنامه‌ها آزادند)، blocked = Lockdown روشن و هسته خاموش (بدون اینترنت برای لیست‌شده‌ها)."""
    lock = " \u00b7 Lockdown" if lockdown else ""
    tgt = f" via {target}" if target else ""
    if not core_running:
        if lockdown:
            return "blocked", "Lockdown ON \u2014 core stopped, listed apps have no internet"
        return "off", "Not protected \u2014 core stopped"
    if all_on:
        return "protected", f"Protected \u2014 entire system{tgt}{lock}"
    n = int(apps_n or 0)
    if n > 0:
        return "partial", f"{n} app{'s' if n != 1 else ''} tunneled{tgt} \u00b7 others direct{lock}"
    return "idle", f"Core running \u2014 no app uses the tunnel{lock}"


class Tip:
    """Tooltip سبک برای هر ویجت: بعد از کمی مکث نمایش داده می‌شود، با خروج/کلیک/نابودی بسته می‌شود؛
    تایمر دائم ندارد (فقط یک after هنگام Enter). رنگ‌ها از pal_fn() (پالت تم فعلی)."""
    DELAY = 550

    def __init__(self, widget, text, pal_fn):
        self.w, self.text, self.pal_fn = widget, text, pal_fn
        self.job = self.win = None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def _enter(self, e=None):
        self.hide()
        if self.text:
            try:
                self.job = self.w.after(self.DELAY, self._show)
            except tk.TclError:
                self.job = None

    def hide(self, e=None):
        if self.job:
            try:
                self.w.after_cancel(self.job)
            except (tk.TclError, ValueError):
                pass
            self.job = None
        if self.win:
            try:
                self.win.destroy()
            except tk.TclError:
                pass
            self.win = None

    def _show(self):
        self.job = None
        try:
            if not self.w.winfo_exists():
                return
            pal = self.pal_fn() or {}
            win = tk.Toplevel(self.w)
            win.wm_overrideredirect(True)
            try:
                win.attributes("-topmost", True)
            except tk.TclError:
                pass
            tk.Label(win, text=self.text, justify="left", wraplength=340, padx=8, pady=4,
                     background=pal.get("surface2", "#ffffe0"), foreground=pal.get("fg", "#000000"), relief="flat",
                     highlightthickness=1, highlightbackground=pal.get("border", "#888888")).pack()
            win.update_idletasks()
            x = self.w.winfo_rootx()
            y = self.w.winfo_rooty() + self.w.winfo_height() + 6
            x = max(0, min(x, self.w.winfo_screenwidth() - win.winfo_reqwidth() - 4))
            if y + win.winfo_reqheight() > self.w.winfo_screenheight():
                y = max(0, self.w.winfo_rooty() - win.winfo_reqheight() - 6)
            win.wm_geometry(f"+{x}+{y}")
            self.win = win
        except tk.TclError:
            self.win = None

