# ---------- V4: هوک مرکزی ترجمه (متن همان لحظه‌ی ساخت/configure فارسی می‌شود؛ بدون پیمایش و تایمر) ----------
# نقطه‌های هوک: tk.Misc._options (text/label ویجت‌ها، منوها، متن Canvas)، ttk._format_optdict (تب‌ها، هدر ستون‌ها)،
# Wm.wm_title (عنوان پنجره)، Menu.add (ثبت انگلیسی اصل هر آیتم)، Variable.set (فقط متغیر برچسب/دکمه، با fa_msg)،
# messagebox._show (عنوان/متن با fa_text). در حالت en هیچ کاری نمی‌کنند. انگلیسی اصل هر متن در _I18N_REG می‌ماند تا
# برگشت به en دقیق باشد؛ اگر رکورد نبود از دیکشنری معکوس FA_REV (en_text) استفاده می‌شود.
import weakref

_I18N_REG = {}                 # (مسیر ویجت، گزینه) -> (انگلیسی اصل، متن نمایش‌داده‌شده)
_I18N_SEEN = set()             # برچسب‌های بی‌ترجمه (sm_data\untranslated.txt)
_I18N_VARS = []                # weakref به StringVarهای متصل به برچسب/دکمه (Variable هش‌پذیر نیست)
_FA_CACHE = {}
_RLM = "\u200f"
_RE_LATIN = re.compile(r"[A-Za-z]")
_RE_CORE_FA = re.compile(r"^([^\u0600-\u06ffA-Za-z]*)(.*?)([^\u0600-\u06ffA-Za-z]*)$", re.S)

FA_REV = {}
for _k, _v in FA_UI.items():
    FA_REV.setdefault(_v, _k)


def fa_ui(text, seen=None):
    """ترجمه‌ی برچسب/متن UI در حالت fa: اول fa_text؛ اگر چیزی عوض نشد و متن پویاست (عدد یا « · ») fa_msg.
    متن ترکیبی فارسی+انگلیسی با RLM شروع می‌شود تا جهت بین ویجت‌ها یکسان بماند. در en همان متن."""
    t = str(text)
    if get_lang() != "fa" or not t:
        return t
    hit = _FA_CACHE.get(t)
    if hit is not None:
        return hit
    new = fa_text(t, _I18N_SEEN if seen is None else seen)
    dyn = " · " in t or any(c.isdigit() for c in t)
    if new == t and dyn:
        new = fa_msg(t)
    elif new != t and _RE_FA_LETTER.search(new) and _RE_LATIN.search(new) and not new.startswith(_RLM):
        new = _RLM + new
    if not dyn and len(_FA_CACHE) < 4000:
        _FA_CACHE[t] = new
    return new


def en_text(text):
    """معکوس fa_text/fa_ui: متن فارسی‌شده -> انگلیسی اصل. متن بدون حرف فارسی دست نمی‌خورد."""
    t = str(text)
    if t.startswith(_RLM):
        t = t[1:]
    if not t or not _RE_FA_LETTER.search(t):
        return t
    hit = FA_REV.get(t) or FA_REV.get(t.strip())
    if hit:
        return hit if t == t.strip() else t[:len(t) - len(t.lstrip())] + hit + t[len(t.rstrip()):]
    m = _RE_CORE_FA.match(t)
    if m and m.group(2):
        hit = FA_REV.get(m.group(2))
        if hit:
            return m.group(1) + hit + m.group(3)
    for sep in (" (", ": "):
        if sep in t:
            head, rest = t.split(sep, 1)
            body = rest.rstrip()
            close = ")" if sep == " (" and body.endswith(")") else ""
            inner = body[:-1] if close else rest
            eh, ei = en_text(head), en_text(inner)
            if eh != head or ei != inner:
                return eh + sep + ei + close
    return t


# ---------- UI3-9: مقدارهای ثابت کومبوباکس (All، Off، ...)؛ نمایش ترجمه‌شده، مقایسه با انگلیسی ----------
_UI_WORDS = {}                 # متن نمایشی -> انگلیسی اصل
for _k, _v in (("All", "همه"), ("Health: all", "سلامت: همه"), ("Off", "خاموش"), ("System proxy", "پروکسی سیستم"),
               ("PAC", "پروکسی خودکار"), ("Active now", "فعال در این لحظه"), ("Guarded", "محافظت‌شده"),
               ("Free", "آزاد"), ("Blocked", "مسدود")):
    FA_UI.setdefault(_k, _v)


# مقدارهای ذخیره‌شده‌ی کومبوها (حروف کوچک)؛ متن فارسی‌شان باید یکتا بماند تا ui_canon قاطی نکند
_UI_COMBO_FA = {"all": "همه‌ی سطح‌ها", "info": "اطلاعات و بالاتر", "warn": "هشدار و بالاتر", "error": "فقط خطاها",
                "auto": "خودکار (سریع‌ترین)", "failover": "جایگزینی هنگام قطعی",
                "replace": "جایگزین کردن فهرست", "merge": "ادغام با فهرست قبلی",
                "direct": "مستقیم، بدون پروکسی", "default account": "از اکانت پیش‌فرض"}


def ui_word(english):
    shown = (_UI_COMBO_FA.get(english) or fa_text(english)) if get_lang() == "fa" else english
    _UI_WORDS[shown] = english
    return shown


def ui_canon(shown):
    return _UI_WORDS.get(shown, shown)


def i18n_bind_var(var):
    """متغیر متصل به برچسب/دکمه: از این به بعد set() آن از fa_msg می‌گذرد و مقدار انگلیسی اصل نگه داشته می‌شود."""
    if getattr(var, "_sm_msg", False):
        return
    var._sm_msg = True
    _I18N_VARS.append(weakref.ref(var))
    try:
        cur = var.get()
    except tk.TclError:
        return
    if isinstance(cur, str) and cur:
        var.set(cur)


def i18n_reset_vars():
    """بعد از عوض شدن زبان: مقدار همه‌ی متغیرهای برچسب از روی انگلیسی اصل دوباره ست می‌شود (مرده‌ها پاک می‌شوند)."""
    alive = []
    for ref in _I18N_VARS:
        var = ref()
        if var is None:
            continue
        alive.append(ref)
        orig = getattr(var, "_sm_orig", None)
        if isinstance(orig, str):
            try:
                var.set(orig)
            except tk.TclError:
                pass
    _I18N_VARS[:] = alive


def i18n_prune(app):
    """رکوردهای ویجت‌های از بین‌رفته را پاک می‌کند (فقط وقتی رجیستری بزرگ شد)."""
    for key in list(_I18N_REG):
        path = key[0]
        try:
            app.nametowidget(path)
        except (KeyError, tk.TclError, ValueError):
            _I18N_REG.pop(key, None)


def i18n_install_hooks():
    if getattr(tk.Misc, "_sm_i18n", False):
        return
    tk.Misc._sm_i18n = True
    msg_widgets = (tk.Label, ttk.Label, tk.Button, ttk.Button, tk.Checkbutton, ttk.Checkbutton,
                   tk.Radiobutton, ttk.Radiobutton)

    def fix(widget, d):
        if not isinstance(d, dict) or not ("text" in d or "label" in d or "textvariable" in d):
            return d
        d = dict(d)
        for opt in ("text", "label"):
            v = d.get(opt)
            if isinstance(v, str) and v:
                new = fa_ui(v)
                if new != v:
                    d[opt] = new
                    if opt == "text" and not isinstance(widget, (tk.Menu, tk.Canvas)):
                        _I18N_REG[(str(widget), "text")] = (v, new)
        var = d.get("textvariable")
        if isinstance(var, tk.Variable) and isinstance(widget, msg_widgets):
            i18n_bind_var(var)
        return d

    orig_options = tk.Misc._options

    def _options(self, cnf, kw=None):
        if get_lang() == "fa":
            try:
                cnf, kw = fix(self, cnf), fix(self, kw)
            except Exception:
                pass
        return orig_options(self, cnf, kw)
    tk.Misc._options = _options

    orig_fmt = ttk._format_optdict

    def _fmt(optdict, *a, **k):
        if get_lang() == "fa" and isinstance(optdict, dict):
            t = optdict.get("text")
            if isinstance(t, str) and t:
                new = fa_ui(t)
                if new != t:
                    optdict = dict(optdict, text=new)
        return orig_fmt(optdict, *a, **k)
    ttk._format_optdict = _fmt

    orig_title = tk.Wm.wm_title

    def _wm_title(self, string=None):
        if string is not None and get_lang() == "fa" and isinstance(string, str):
            eng, string = string, fa_ui(string)
            if string != eng:
                _I18N_REG[(str(self), "title")] = (eng, string)
        return orig_title(self, string)
    tk.Wm.wm_title = tk.Wm.title = _wm_title

    orig_add = tk.Menu.add

    def _menu_add(self, itemType, cnf={}, **kw):
        eng = None
        if get_lang() == "fa":
            for d in (cnf, kw):
                if isinstance(d, dict) and isinstance(d.get("label"), str):
                    eng = d["label"]
        r = orig_add(self, itemType, cnf, **kw)
        if eng:
            try:
                idx = self.index("end")
                cur = str(self.entrycget(idx, "label"))
                if cur != eng:
                    _I18N_REG[(str(self), f"m{idx}")] = (eng, cur)
            except tk.TclError:
                pass
        return r
    tk.Menu.add = _menu_add

    orig_set = tk.Variable.set

    def _var_set(self, value):
        if getattr(self, "_sm_msg", False) and isinstance(value, str):
            self._sm_orig = value
            if get_lang() == "fa":
                value = fa_msg(value)
        return orig_set(self, value)
    tk.Variable.set = _var_set

    try:
        import tkinter.messagebox as _mb
        orig_show = _mb._show

        def _show(title=None, message=None, *a, **k):
            if get_lang() == "fa":
                title = fa_text(title) if isinstance(title, str) else title
                message = fa_text(message) if isinstance(message, str) else message
            return orig_show(title, message, *a, **k)
        _mb._show = _show
    except (ImportError, AttributeError):
        pass


i18n_install_hooks()
