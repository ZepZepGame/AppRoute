# ---------- 8.9: پنل شناور ----------
PANEL_SIZE = (460, 470)
PANEL_CLOSE_S = 5
_RE_MD_INLINE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[^\]\n]+\]\([^)\s]+\)|(?<![*\w])\*[^*\s][^*\n]*\*(?![*\w]))")   # 10.8: + لینک و ایتالیک
_RE_MD_LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
_RE_MD_HR = re.compile(r"\s*([-*_])(\s*\1){2,}\s*$")
_RE_MD_LI = re.compile(r"\s*([-*]|\d+[.)])\s+")


# ---------- 10.8: رنگ‌های پنل (هماهنگ با تم برنامه) ----------
def panel_colors(pal):
    """پالت تم برنامه (dict یا None) -> رنگ‌های پنل AI؛ None/ناقص = ظاهر قدیمی روشن. تابع خالص."""
    pal = pal if isinstance(pal, dict) else {}
    dark = pal.get("mode") == "dark"
    bg = pal.get("bg") or "#f3f4f7"
    surface = pal.get("surface") or "#ffffff"
    border = pal.get("border") or "#cfd5e0"
    fg = pal.get("fg") or "#1c2130"
    dim = pal.get("dim") or "#667085"
    acc = pal.get("accent") or "#2b6cb0"
    head_a = mix(acc, "#000000", 0.30)
    head_b = mix(acc, "#ffffff", 0.05) if dark else acc
    return {"mode": "dark" if dark else "light", "bg": bg, "border": mix(border, fg, 0.25), "shadow": mix(bg, "#000000", 0.35 if dark else 0.18),
            "head_a": head_a, "head_b": head_b, "head_fg": contrast_fg(head_b), "head_hover": mix(head_b, "#ffffff", 0.18),
            "card": surface, "card_fg": fg, "card_border": border, "src_bg": mix(bg, surface, 0.5),
            "field": pal.get("field") or "#ffffff", "fg": fg, "dim": dim, "accent": acc,
            "accent_fg": pal.get("accent_fg") or "#ffffff", "code_bg": pal.get("surface2") or "#e9ecf2",
            "ask": mix(acc, fg, 0.15) if not dark else mix(acc, "#ffffff", 0.25), "err": "#ff6b6b" if dark else "#c53030"}


def grad_colors(a, b, n):
    """n رنگ از a تا b (خطی)."""
    n = max(1, int(n))
    return [mix(a, b, i / (n - 1) if n > 1 else 0.0) for i in range(n)]


class GradTitle(tk.Canvas):
    """سربرگ گرادیانی پنل؛ config(text=...) مثل Label (countdown از title_lbl.config(text=) استفاده می‌کند)."""
    def __init__(self, master, pc, text=""):
        super().__init__(master, height=28, highlightthickness=0, bd=0, background=pc["head_b"])
        self.pc, self._text, self._gw = pc, text, 0
        self.bind("<Configure>", self._on_size)

    def _on_size(self, e):
        if e.width != self._gw:
            self._gw = e.width
            self.draw()

    def draw(self):
        pc, w = self.pc, max(self._gw, 2)
        self.delete("all")
        steps = min(48, w)
        cols = grad_colors(pc["head_a"], pc["head_b"], steps)
        for i, c in enumerate(cols):
            self.create_rectangle(i * w / steps, 0, (i + 1) * w / steps + 1, 40, outline=c, fill=c)
        self.create_text(10, 14, text=self._text, fill=pc["head_fg"], anchor="w", font=(ui_font_family(self), 10, "bold"))

    def config(self, cnf=None, **kw):
        if "text" in kw:
            text = kw.pop("text")
            if text != self._text:
                self._text = text
                self.draw()
        if cnf or kw:
            return super().configure(cnf, **kw)
    configure = config


_FONT_CACHE = []
FONT_OVERRIDE = [""]
FONT_CANDIDATES = ("Vazirmatn", "Segoe UI", "Tahoma")


def ui_font_family(root=None):
    """فونت رابط (8.10): اگه Vazirmatn*.ttf کنار برنامه (یا توی fonts\\) بود برای همین پروسه بارگذاری می‌شه
    (AddFontResourceEx با FR_PRIVATE)، وگرنه Segoe UI و بعد Tahoma. نتیجه کش می‌شه."""
    if FONT_OVERRIDE[0]:                         # V8: فونت انتخابی کاربر (Settings > General > Font)
        return FONT_OVERRIDE[0]
    if _FONT_CACHE:
        return _FONT_CACHE[0]
    if IS_WIN:
        import ctypes
        import glob
        for folder in (APP_DIR, os.path.join(APP_DIR, "fonts"), os.path.join(SM_DIR, "fonts")):
            for path in glob.glob(os.path.join(folder, "Vazirmatn*.ttf"))[:6]:
                try:
                    ctypes.windll.gdi32.AddFontResourceExW(ctypes.c_wchar_p(path), 0x10, None)
                except (OSError, AttributeError):
                    pass
    fam = "Segoe UI"
    try:
        import tkinter.font as tkfont
        have = {f.lower() for f in tkfont.families(root)}
        fam = next((f for f in FONT_CANDIDATES if f.lower() in have), fam)
    except (tk.TclError, RuntimeError):
        pass
    _FONT_CACHE.append(fam)
    return fam


def is_rtl(line):
    import unicodedata
    for ch in line:
        kind = unicodedata.bidirectional(ch)
        if kind in ("L", "R", "AL"):
            return kind != "L"
    return False


def md_segments(text):
    """markdown ساده -> [(متن, تگ‌ها)] : تیتر، لیست، bold، code، بلاک کد."""
    out, code = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            code = not code
            continue
        if code:
            out.append((line + "\n", ("code",)))
            continue
        side = ("rtl",) if is_rtl(line) else ()
        head = re.match(r"\s*#{1,6}\s+(.*)", line)
        if head:
            out.append((head.group(1) + "\n", ("head",) + side))
            continue
        if _RE_MD_HR.match(line):                                  # 10.8: خط افقی
            out.append(("\u2500" * 24 + "\n", ("hr",)))
            continue
        quote = re.match(r"\s*>\s?(.*)", line)
        if quote:                                                  # 10.8: نقل‌قول
            line, side = quote.group(1), side + ("quote",)
        else:
            if _RE_MD_LI.match(line):                              # 10.8: لیست با تورفتگی آویزان
                side = side + ("li",)
            line = re.sub(r"^(\s*)[-*]\s+", r"\1• ", line)
        for part in _RE_MD_INLINE.split(line):
            link = _RE_MD_LINK.fullmatch(part) if part else None
            if len(part) > 4 and part.startswith("**") and part.endswith("**"):
                out.append((part[2:-2], ("bold",) + side))
            elif len(part) > 2 and part.startswith("`") and part.endswith("`"):
                out.append((part[1:-1], ("code",) + side))
            elif link:
                out.append((link.group(1), ("link",) + side))
            elif len(part) > 2 and part.startswith("*") and part.endswith("*") and not part.startswith("**"):
                out.append((part[1:-1], ("ital",) + side))
            elif part:
                out.append((part, side))
        out.append(("\n", side))
    return out


# ---------- Q6: کم/زیاد کردن متن گرفته‌شده قبل از ارسال (توابع خالص، بدون UI) ----------
AI_TEXT_MAX = 12000
SEL_UNITS = (("word", "word"), ("sent", "sentence"), ("para", "paragraph"))      # یک انتخاب‌گر واحد + دکمه‌های −/+ برای ابتدا و انتها (به‌جای ۱۰ دکمه‌ی تکراری)
_RE_SENT = re.compile(r"\S.*?(?:[.!?؟…。！？]+[\"'»”’)\]]*(?=\s|$)|$)")


def sel_spans(full, unit):
    """بازه‌های (شروع، پایان) واحدهای متن: word | sent | para. فاصله‌ی ابتدا/انتهای هر بازه حذف شده."""
    if unit == "word":
        return [m.span() for m in re.finditer(r"\S+", full)]
    out = []
    if unit == "para":
        pos = 0
        for m in list(re.finditer(r"\n\s*\n", full)) + [None]:
            seg = full[pos:m.start() if m else len(full)]
            if seg.strip():
                out.append((pos + len(seg) - len(seg.lstrip()), pos + len(seg.rstrip())))
            if m:
                pos = m.end()
        return out
    pos = 0                                   # sent: هر خط جدا؛ توی خط با . ! ? ؟ … تموم می‌شه
    for line in full.split("\n"):
        for m in _RE_SENT.finditer(line):
            out.append((pos + m.start(), pos + m.start() + len(line[m.start():m.end()].rstrip())))
        pos += len(line) + 1
    return out


def sel_norm(full, a, b):
    """(a, b) داخل متن و بدون فاصله‌ی ابتدا/انتها."""
    n = len(full)
    a, b = max(0, min(int(a), n)), max(0, min(int(b), n))
    if a > b:
        a, b = b, a
    seg = full[a:b]
    a += len(seg) - len(seg.lstrip())
    b -= len(seg) - len(seg.rstrip()) if seg.strip() else 0
    return (a, b) if a < b else (0, 0)


def sel_text(full, a, b):
    a, b = sel_norm(full, a, b)
    return full[a:b]


def sel_adjust(full, a, b, unit, edge, delta, spans=None):
    """یک واحد (word/sent/para) از لبه‌ی edge ("start"|"end") کم (delta<0) یا زیاد (delta>0) می‌کنه.
    کم‌کردن هیچ‌وقت انتخاب رو خالی نمی‌کنه؛ جایی نبود -> بدون تغییر. spans = کش sel_spans."""
    a, b = sel_norm(full, a, b)
    spans = sel_spans(full, unit) if spans is None else spans
    if edge == "end":
        if delta > 0:
            ends = [e for _s, e in spans if e > b]
            return (a, min(ends)) if ends else (a, b)
        ends = [e for _s, e in spans if a < e < b]
        return (a, max(ends)) if ends else (a, b)
    if delta > 0:
        starts = [s for s, _e in spans if s < a]
        return (max(starts), b) if starts else (a, b)
    starts = [s for s, _e in spans if a < s < b]
    return (min(starts), b) if starts else (a, b)


def ai_text_limit(text, cap=AI_TEXT_MAX):
    """-> (متن بریده‌شده تا cap، آیا بریده شد)."""
    text = str(text or "")
    return text[:cap], len(text) > cap


def place_panel(px, py, w, h, area):
    """کنار نشانگر و داخل area = (left, top, right, bottom)."""
    left, top, right, bottom = area
    x = px + 12 if px + 12 + w <= right else px - 12 - w
    y = py + 12 if py + 12 + h <= bottom else py - 12 - h
    return max(left, min(x, right - w)), max(top, min(y, bottom - h))


def work_area(widget, px, py):
    if IS_WIN:
        import ctypes
        from ctypes import wintypes as wt

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]
        user32 = ctypes.WinDLL("user32")
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        if user32.GetMonitorInfoW(user32.MonitorFromPoint(wt.POINT(px, py), 2), ctypes.byref(mi)):
            r = mi.rcWork
            return r.left, r.top, r.right, r.bottom
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


HIST_SOURCE_MAX = 4000
HIST_TURN_MAX = 20000


def window_title(hwnd):
    """عنوان پنجره (برای تاریخچه، جایگزین url افزونه). نشد -> ""."""
    if not IS_WIN or not hwnd:
        return ""
    import ctypes
    try:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetWindowTextW(ctypes.c_void_p(int(hwnd)), buf, 256)
        return buf.value
    except (OSError, AttributeError, TypeError, ValueError):
        return ""


def history_matches(entry, query):
    """جستجو: همه‌ی کلمه‌های query باید جایی توی نام/برنامه/عنوان/متن منبع/گفتگو بیاد (بدون حساسیت به بزرگی/کوچکی)."""
    words = (query or "").lower().split()
    if not words:
        return True
    parts = [str(entry.get(k) or "") for k in ("name", "app", "title", "source")]
    parts += [str(t.get("text") or "") for t in entry.get("turns") or [] if isinstance(t, dict)]
    hay = " ".join(parts).lower()
    return all(w in hay for w in words)


def history_export_text(entries):
    out = []
    for e in entries:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(e.get("time") or 0))
        out.append(f"=== {e.get('name') or '?'}  ({e.get('app') or '?'} · {when}) ===")
        if e.get("title"):
            out.append(f"Window: {e['title']}")
        if e.get("source"):
            out.append("Source:\n" + str(e["source"]))
        elif e.get("image"):
            out.append("Source: [image]")
        for t in e.get("turns") or []:
            out.append(("Q: " if t.get("role") == "user" else "A: ") + str(t.get("text") or ""))
        out.append("")
    return "\n".join(out)


class AIHistory:
    """8.12: تاریخچه‌ی گفتگوها توی sm_data\\ai_history.json. هیچ‌وقت عکس و API key ذخیره نمی‌کنه (فقط نشانه‌ی
    image=True)؛ سقف = limit (قدیمی‌ها می‌رن). توی thread های مختلف امنه (قفل داخلی)."""
    def __init__(self, path, limit=200):
        self.path, self.lock = path, threading.Lock()
        self.limit = self.clamp(limit)
        data = atomic_read_json(path, None)
        raw = data.get("items") if isinstance(data, dict) else None
        self.items = [e for e in (raw or []) if isinstance(e, dict) and e.get("id")]
        self.trim()

    @staticmethod
    def clamp(limit):
        try:
            return max(1, min(int(limit), 2000))
        except (TypeError, ValueError):
            return 200

    def trim(self):
        self.items.sort(key=lambda e: e.get("updated") or 0, reverse=True)
        del self.items[self.limit:]

    def record(self, conv_id, name, app, title, source, turns, has_image, scrub=()):
        """گفتگوی جدید اضافه یا (همون conv_id) به‌روز می‌شه. scrub = رشته‌های مخفی (مثل API key) که با *** جایگزین می‌شن."""
        def clean(s, cap):
            s = str(s or "")
            for secret in scrub:
                if secret and len(secret) >= 8:
                    s = s.replace(secret, "***")
            return s[:cap]
        now = int(time.time())
        entry = {"name": clean(name, 80), "app": clean(app, 80), "title": clean(title, 200),
                 "source": clean(source, HIST_SOURCE_MAX), "image": bool(has_image), "updated": now,
                 "turns": [{"role": "user" if t.get("role") == "user" else "assistant",
                            "text": clean(t.get("text"), HIST_TURN_MAX)} for t in turns]}
        with self.lock:
            old = next((e for e in self.items if e.get("id") == conv_id), None)
            if old is None:
                old = {"id": str(conv_id), "time": now}
                self.items.append(old)
            old.update(entry)
            self.trim()

    def save(self):
        with self.lock:
            atomic_write_json(self.path, {"version": 1, "items": self.items})

    def search(self, query=""):
        with self.lock:
            return [dict(e) for e in self.items if history_matches(e, query)]

    def delete(self, ids):
        ids = set(ids)
        with self.lock:
            self.items = [e for e in self.items if e.get("id") not in ids]
        self.save()

    def clear(self):
        with self.lock:
            self.items = []
        self.save()


class AIPanel(tk.Toplevel):
    """send(messages, on_delta, done, cancel) رو برنامه می‌ده؛ on_delta و done توی thread اصلی صدا زده می‌شن."""
    def __init__(self, master, questions, text, send, size=None, on_size=None, note="", image="", on_region=None,
                 on_record=None, on_history=None, on_fill=None):
        super().__init__(master)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.pc = pc = panel_colors(getattr(master, "_pal", None))                  # 10.8
        self.configure(background=pc["border"], padx=1, pady=1)
        tk.Frame(self, background=pc["shadow"], height=3).pack(side="bottom", fill="x")     # سایه‌ی کارت (پایین/راست)
        tk.Frame(self, background=pc["shadow"], width=3).pack(side="right", fill="y")
        body = self.body = tk.Frame(self, background=pc["bg"])
        body.pack(fill="both", expand=True)
        self._typing_stop, self._master_fx = None, getattr(master, "fx_spin", None)
        self.source, self.send, self.on_size = text, send, on_size
        self.src, self.src_box, self.touched, self._setting = None, None, False, False
        self.orig, self.full, self.sel, self._span_cache, self._btns = text, text, (0, len(text)), {}, {}
        self.on_record, self.conv_id, self.meta = on_record, uuid.uuid4().hex[:12], {}
        self.image = image
        self.turns, self.answer, self.error = [], "", ""
        self.cancel, self.busy, self.pinned = None, False, False
        self.left, self._down, self._drag, self._render_job = PANEL_CLOSE_S, True, None, None

        bar = tk.Frame(body, background=pc["head_b"])
        bar.pack(fill="x")
        self.title_lbl = GradTitle(bar, pc, "AI")
        self.title_lbl.pack(side="left", fill="x", expand=True)

        def button(label, cmd):
            b = RoundLabel(bar, pc["head_b"], pc["head_fg"], pc["head_hover"], pc["head_hover"], pc["head_fg"], text=label,
                           padx=7, pady=1, cursor="hand2")
            b.bind("<ButtonRelease-1>",
                   lambda e: cmd() if 0 <= e.x < e.widget.winfo_width() and 0 <= e.y < e.widget.winfo_height() else None, add="+")
            b.pack(side="right", padx=1, pady=2)
            return b
        button("✕", self.close)
        self.pin_btn = button("Pin", self.toggle_pin)
        button("Copy", self.copy_answer)
        if on_history:
            button("History", on_history)
        for w in (bar, self.title_lbl):
            w.bind("<ButtonPress-1>", self.drag_start)
            w.bind("<B1-Motion>", self.drag_move)
            w.bind("<Double-Button-1>", lambda e: self.resize(*PANEL_SIZE, save=True))

        foot = self.foot = tk.Frame(body, background=pc["bg"])
        foot.pack(side="bottom", fill="x")
        grip = tk.Label(foot, text="◢", cursor="sizing", background=pc["bg"], foreground=pc["dim"])
        grip.pack(side="right", anchor="s")
        grip.bind("<B1-Motion>", lambda e: self.resize(e.x_root - self.winfo_x(), e.y_root - self.winfo_y()))
        grip.bind("<ButtonRelease-1>", lambda e: self.resize(self.winfo_width(), self.winfo_height(), save=True))
        self.entry = ttk.Entry(foot, justify="right")
        self.entry.pack(side="left", fill="x", expand=True, padx=4, pady=4)
        self.entry.bind("<Return>", self.submit)

        if not image:      # متنی که از ویندوز گرفته شده؛ قبل از ارسال می‌شه کم/زیاد و ویرایشش کرد (Q6)
            box = tk.Frame(body, background=pc["src_bg"])
            box.pack(fill="x")
            self.src_box = box
            head = tk.Frame(box, background=pc["src_bg"])
            head.pack(fill="x")
            self.count_lbl = tk.Label(head, text="" if text else fa_text('No text was captured from the screen'),
                                      background=pc["src_bg"], foreground=pc["dim"], anchor="e", padx=8)
            if text:
                self.reset_btn = ttk.Button(head, text="Reset", width=6, command=self.sel_reset)
                self.reset_btn.pack(side="left", padx=4, pady=1)
            self.count_lbl.pack(side="right", fill="x", expand=True)
            if text:
                self.build_source_editor(box, text)

        self.menu = tk.Frame(body, background=pc["bg"])
        self.note_lbl = tk.Label(self.menu, text=note or (fa_text('Image is ready. Which question?') if image else fa_text('Which question?')),
                                 wraplength=380, background=pc["bg"], foreground=pc["fg"])
        self.note_lbl.pack(fill="x", pady=4)
        for q in questions:
            if q.get("image_only") and not image:
                continue
            ttk.Button(self.menu, text=str(q.get("name") or q.get("text")),
                       command=lambda q=q: self.ask_question(q)).pack(fill="x", padx=8, pady=2)
        if on_region:
            ttk.Button(self.menu, text=fa_text('Select part of the screen'), command=on_region).pack(fill="x", padx=8, pady=(8, 2))
        if on_fill:
            ttk.Button(self.menu, text=fa_text('Fill form'), command=on_fill).pack(fill="x", padx=8, pady=2)
        fam = ui_font_family(self)
        self.card = tk.Frame(body, background=pc["card_border"], padx=1, pady=1)        # 10.8: کارت پاسخ
        self.view = tk.Text(self.card, wrap="word", relief="flat", padx=12, pady=8, font=(fam, 10), state="disabled",
                            background=pc["card"], foreground=pc["card_fg"], insertbackground=pc["card_fg"],
                            selectbackground=pc["accent"], selectforeground=pc["accent_fg"], spacing1=1, spacing3=2,
                            bd=0, highlightthickness=0)
        self.view.pack(fill="both", expand=True)
        self.typing_lbl = tk.Label(body, text="", anchor="w", padx=10, background=pc["bg"], foreground=pc["dim"],
                                   font=(fam, 9))
        v = self.view
        v.tag_configure("rtl", justify="right")
        v.tag_configure("head", font=(fam, 12, "bold"), foreground=pc["accent"], spacing1=6)
        v.tag_configure("bold", font=(fam, 10, "bold"))
        v.tag_configure("ital", font=(fam, 10, "italic"))
        v.tag_configure("code", font=("Consolas", 10), background=pc["code_bg"])
        v.tag_configure("link", foreground=pc["accent"], underline=True)
        v.tag_configure("quote", foreground=pc["dim"], lmargin1=14, lmargin2=14)
        v.tag_configure("li", lmargin1=8, lmargin2=22)
        v.tag_configure("hr", foreground=pc["dim"])
        v.tag_configure("ask", foreground=pc["ask"], font=(fam, 10, "bold"))
        rtl_bind(v, self.render)
        self.menu.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda e: self.close())

        w, h = size if isinstance(size, list) and len(size) == 2 else PANEL_SIZE
        px, py = self.winfo_pointerxy()
        x, y = place_panel(px, py, w, h, work_area(self, px, py))
        self.geometry(f"{int(w)}x{int(h)}+{x}+{y}")
        self.deiconify()
        self.lift()
        self.round_corners()
        self.after(50, self.entry.focus_force)
        self._jobs = [self.after(100, self.watch_outside), self.after(1000, self.countdown)]

    # --- متن گرفته‌شده (Q6) ---
    def build_source_editor(self, box, text):
        bg = self.pc["src_bg"]
        row = tk.Frame(box, background=bg)
        row.pack(fill="x", padx=6, pady=1)
        self.unit_idx = 0
        self.unit_btn = ttk.Button(row, text="Unit: " + SEL_UNITS[0][1], width=15, command=self.unit_cycle)
        self.unit_btn.pack(side="right")
        for edge, label in (("start", fa_text('Start')), ("end", fa_text('End'))):
            grp = tk.Frame(row, background=bg)
            grp.pack(side="left", padx=(0, 10))
            tk.Label(grp, text=label, background=bg, foreground=self.pc["dim"]).pack(side="left", padx=(0, 3))
            for delta, caption in ((-1, "\u2212"), (1, "+")):
                b = ttk.Button(grp, text=caption, width=3, command=lambda e=edge, d=delta: self.sel_step(e, d))
                b.pack(side="left", padx=1)
                self._btns[(edge, delta)] = b
        lines = sum(1 + len(s) // 50 for s in text.splitlines())
        self.src = tk.Text(box, wrap="word", relief="flat", padx=8, pady=4, height=max(2, min(6, lines)),
                           background=self.pc["field"], foreground=self.pc["fg"], insertbackground=self.pc["fg"],
                           font=(ui_font_family(self), 10), undo=True)
        bar_y = ttk.Scrollbar(box, command=self.src.yview)
        self.src.configure(yscrollcommand=bar_y.set)
        self.src.tag_configure("rtl", justify="right")
        bar_y.pack(side="right", fill="y")
        self.src.pack(side="left", fill="x", expand=True)
        self.src.bind("<<Modified>>", self.src_modified)
        self.src_set(text.strip())

    def src_set(self, text):
        self._setting = True
        try:
            self.src.delete("1.0", "end")
            self.src.insert("1.0", text, ("rtl",) if is_rtl(text) else ())
            self.src.edit_modified(False)
            self.src.edit_reset()
        finally:
            self._setting = False
        self.src_info()

    def src_modified(self, _e=None):
        """ویرایش دستی: متن فعلی می‌شه پایه (دیگه نمی‌شه بیشتر از اون زیادش کرد؛ Reset از اصلِ گرفته‌شده برمی‌گرده)."""
        if self._setting or not self.src.edit_modified():
            return
        self.src.edit_modified(False)
        self.touched = True
        self.full = self.src.get("1.0", "end-1c")
        self.sel, self._span_cache = (0, len(self.full)), {}
        self.src_info()

    def sel_spans_cached(self, unit):
        if unit not in self._span_cache:
            self._span_cache[unit] = sel_spans(self.full, unit)
        return self._span_cache[unit]

    def cur_unit(self):
        """واحد فعلی (word | sent | para)."""
        return SEL_UNITS[getattr(self, "unit_idx", 0) % len(SEL_UNITS)][0]

    def unit_cycle(self):
        """چرخش واحد کم/زیاد کردن: word → sentence → paragraph (بدون لیست بازشونده، چون پنل بدون قاب و topmost است)."""
        self.unit_idx = (getattr(self, "unit_idx", 0) + 1) % len(SEL_UNITS)
        self.unit_btn.config(text="Unit: " + SEL_UNITS[self.unit_idx][1])
        self.src_info()

    def sel_step(self, edge, delta):
        if self.src is None or self.turns:
            return
        unit = self.cur_unit()
        self.sel = sel_adjust(self.full, *self.sel, unit, edge, delta, self.sel_spans_cached(unit))
        self.touched = True
        self.src_set(sel_text(self.full, *self.sel))

    def sel_reset(self):
        if self.src is None or self.turns:
            return
        self.full, self._span_cache = self.orig, {}
        self.sel, self.touched = (0, len(self.orig)), True
        self.src_set(self.orig.strip())

    def src_info(self):
        """شمارنده‌ی کاراکتر/سقف و فعال/غیرفعال شدن دکمه‌ها."""
        n = len(self.src.get("1.0", "end-1c").strip())
        over = n > AI_TEXT_MAX
        self.count_lbl.config(text=fa_text('Selected text ({0}/{1} characters)').format(n, AI_TEXT_MAX) + (fa_text('  — over the limit; the end will be cut') if over else ""),
                              foreground=self.pc["err"] if over else self.pc["dim"])
        a, b = sel_norm(self.full, *self.sel)
        unit = self.cur_unit()
        for (edge, delta), btn in self._btns.items():
            can = sel_adjust(self.full, a, b, unit, edge, delta, self.sel_spans_cached(unit)) != (a, b)
            btn.state(["!disabled"] if can else ["disabled"])

    def commit_source(self):
        """قبل اولین ارسال: متن نهایی کادر (بعد از کم/زیاد و ویرایش، با سقف طول) می‌شه source؛
        همون هم به AI میره هم به تاریخچه."""
        if self.src is None or self.turns:
            return
        self.source, _cut = ai_text_limit(self.src.get("1.0", "end-1c").strip())
        self.touched = False

    # --- 10.8: گوشه‌ی گرد و نشانگر تایپ ---
    def round_corners(self):
        """ویندوز 11: گوشه‌ی گرد DWM (با Effects=Off یا خطا بی‌صدا رد می‌شود)."""
        if not IS_WIN or getattr(self.master, "settings", {}).get("effects") == "off":
            return
        try:
            import ctypes
            self.update_idletasks()
            hwnd = int(self.wm_frame(), 16)
            v = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 33, ctypes.byref(v), ctypes.sizeof(v))
        except Exception:
            pass

    def typing_start(self):
        """نشانگر «AI is typing» زیر کارت تا پایان پاسخ (اسپینر fx_spin برنامه؛ Effects=Off = نشانه‌ی ثابت)."""
        self.typing_stop()
        self.typing_lbl.pack(side="bottom", fill="x", after=self.foot)
        if self._master_fx:
            try:
                self._typing_stop = self._master_fx(self._typing_set, "AI is typing")
                return
            except Exception:
                self._typing_stop = None
        self.typing_lbl.config(text="\u2026 AI is typing")

    def _typing_set(self, s):
        try:
            if self.winfo_exists():
                self.typing_lbl.config(text=s)
        except tk.TclError:
            pass

    def typing_stop(self):
        stop, self._typing_stop = self._typing_stop, None
        if stop:
            stop()
        try:
            self.typing_lbl.pack_forget()
        except (tk.TclError, AttributeError):
            pass

    # --- پنجره ---
    def drag_start(self, e):
        self._drag = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())

    def drag_move(self, e):
        if self._drag:
            self.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def resize(self, w, h, save=False):
        w, h = max(300, int(w)), max(220, int(h))
        self.geometry(f"{w}x{h}")
        if save and self.on_size:
            self.on_size([w, h])

    def toggle_pin(self):
        self.pinned = not self.pinned
        self.pin_btn.config(text="Pinned" if self.pinned else "Pin")

    def pointer_inside(self):
        px, py = self.winfo_pointerxy()
        return (0 <= px - self.winfo_rootx() < self.winfo_width()
                and 0 <= py - self.winfo_rooty() < self.winfo_height())

    def watch_outside(self):
        """کلیک بیرون = بستن. با وضعیت دکمه‌ها کار می‌کنه چون پنجره‌ی بدون قاب همیشه فوکوس نمی‌گیره."""
        if IS_WIN:
            import ctypes
            down = any(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000 for vk in (1, 2, 4))
            if down and not self._down and not self.pinned and not self.pointer_inside():
                return self.close()
            self._down = down
        self._jobs[0] = self.after(60, self.watch_outside)

    def countdown(self):
        if self.busy or self.pinned or self.touched or self.entry.get().strip() or self.pointer_inside():
            self.left = PANEL_CLOSE_S
            self.title_lbl.config(text="AI …" if self.busy else "AI")
        else:
            self.left -= 1
            self.title_lbl.config(text=f"AI  ({self.left})")
            if self.left <= 0:
                return self.close()
        self._jobs[1] = self.after(1000, self.countdown)

    def close(self):
        self.typing_stop()
        if self.cancel:
            self.cancel.set()
        for job in self._jobs + [self._render_job]:
            if job:
                self.after_cancel(job)
        self.destroy()

    # --- گفتگو ---
    profile_id = None       # 9C.10: پروفایل اختصاصی سؤال؛ ادامه‌ی گفتگو هم با همونه

    def ask_question(self, q):
        self.commit_source()
        question = str(q.get("text") or "")
        if "()" in question and not (self.source or self.image):
            return self.note_lbl.config(text=fa_text('No text found. Select part of the screen or type your question in the box below.'))
        if not self.turns:
            self.profile_id = q.get("profile")
        self.ask(self.first_prompt(question), str(q.get("name") or question))

    def first_prompt(self, question):
        if self.source or self.image:
            return build_prompt(question, self.source, self.image)
        return question

    def submit(self, _e=None):
        typed = self.entry.get().strip()
        if not typed or self.busy:
            return
        self.commit_source()
        self.entry.delete(0, "end")
        first = not self.turns
        if first:
            self.profile_id = None
        self.ask(self.first_prompt(typed) if first else typed, typed)

    def ask(self, prompt, shown):
        if self.busy:
            return
        turn = {"role": "user", "text": prompt, "shown": shown}
        if self.image and not self.turns:
            turn["image"] = self.image
        self.turns.append(turn)
        self.busy, self.answer, self.error, self.cancel = True, "", "", threading.Event()
        self.typing_start()
        self.show_view()
        self.send([{k: t[k] for k in ("role", "text", "image") if k in t} for t in self.turns],
                  self.on_delta, self.on_done, self.cancel)

    def on_delta(self, delta):
        if not self.winfo_exists():
            return
        self.answer += delta
        if not self._render_job:
            self._render_job = self.after(100, self.render)

    def on_done(self, ok, res):
        if not self.winfo_exists():
            return
        self.busy, self.left = False, PANEL_CLOSE_S
        self.typing_stop()
        if ok:
            self.turns.append({"role": "assistant", "text": res})
            if self.on_record:
                self.on_record(self)
        else:
            self.turns.pop()               # سؤال بی‌جواب توی گفتگوی بعدی فرستاده نشه
            self.error = str(res)
        self.answer = ""
        self.render()

    def show_view(self):
        if self.src_box is not None:
            self.src_box.pack_forget()       # متن فرستاده شده؛ دیگه قابل تغییر نیست
        self.menu.pack_forget()
        self.card.pack(fill="both", expand=True, padx=6, pady=(6, 4))
        self.render()

    def render(self):
        self._render_job = None
        v = self.view
        v.config(state="normal")
        v.delete("1.0", "end")
        for t in self.turns:
            if t["role"] == "user":
                rtl_insert(v, t["shown"], ("ask",))
            elif has_rtl(t["text"]):
                rtl_insert(v, t["text"])
            else:
                for part, tags in md_segments(t["text"]):
                    v.insert("end", part, tags)
        if has_rtl(self.answer):
            rtl_insert(v, self.answer)
        elif self.answer:
            for part, tags in md_segments(self.answer):
                v.insert("end", part, tags)
        if self.error:
            rtl_insert(v, self.error)
        v.config(state="disabled")
        v.see("end")

    def copy_answer(self):
        text = self.answer or next((t["text"] for t in reversed(self.turns) if t["role"] == "assistant"), "")
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)


def held_mods(event=None):
    """(ctrl, alt, shift) که همین الان پایینن. ویندوز: GetAsyncKeyState (مطمئن‌تر از بیت‌های event.state)."""
    if IS_WIN:
        import ctypes
        f = ctypes.windll.user32.GetAsyncKeyState
        return tuple(bool(f(vk) & 0x8000) for vk in (0x11, 0x12, 0x10))
    s = getattr(event, "state", 0)
    return bool(s & 0x4), bool(s & 0x8), bool(s & 0x1)


