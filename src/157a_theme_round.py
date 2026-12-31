# ---------- UI1/UI2-1: کلید و تب گوشه‌گرد؛ تصویر 9 تکه برای المان ttk، بدون کتابخانه‌ی خارجی ----------
# المان ttk فقط یک بار ساخته می‌شود؛ نامش از رنگ‌ها و شعاع است، پس با تعویض تم المان تازه انتخاب می‌شود.
ROUND_RADIUS = 6                 # پیکسل در 96 DPI
ROUND_SIZE_EXTRA = 24            # وسط تصویر کاشی می‌شود؛ بزرگ‌تر = تکرار کمتر


def round_coverage(x, y, w, h, r, inset, top_only):
    """سهم پیکسل (x, y) که داخل مستطیل گردِ inset پیکسل داخل‌تر است (0..1، نمونه‌برداری 4x4)."""
    hit = 0
    bottom = h if top_only else h - inset
    r = max(0, r - inset)
    for i in range(4):
        for j in range(4):
            px, py = x + (i + 0.5) / 4, y + (j + 0.5) / 4
            if not (inset <= px <= w - inset and inset <= py <= bottom):
                continue
            cx = min(max(px, inset + r), w - inset - r)
            cy = max(py, inset + r) if top_only else min(max(py, inset + r), bottom - r)
            if (px - cx) ** 2 + (py - cy) ** 2 <= r * r:
                hit += 1
    return hit / 16.0


def round_image(root, fill, border, parent, r, top_only=False, line=""):
    """گوشه‌های بیرونی شفاف می‌مانند؛ line = نوار رنگی بالای تب فعال."""
    size = 2 * r + ROUND_SIZE_EXTRA
    img = tk.PhotoImage(master=root, width=size, height=size)
    for y in range(size):
        for x in range(size):
            outer = round_coverage(x, y, size, size, r, 0, top_only)
            if outer < 0.2:
                continue
            inner = round_coverage(x, y, size, size, r, 1, top_only)
            color = mix(border, fill, min(1.0, inner / outer))
            if line and y < max(3, r // 2):
                color = line
            img.put(mix(parent, color, outer), to=(x, y))
    return img


def line_image(root, fill, line, k):
    """ZH4: تب تخت بدون کادر؛ line = خط رنگی زیر تب فعال."""
    size, thick = int(round(16 * k)), max(2, int(round(3 * k)))
    img = tk.PhotoImage(master=root, width=size, height=size)
    img.put(fill, to=(0, 0, size, size))
    if line:
        img.put(line, to=(0, size - thick, size, size))
    return img


def pill_image(root, fill, border, parent, r, gap):
    """ZH5: کپسول زیرتب؛ gap = فاصله‌ی هم‌رنگ صفحه در دو طرف."""
    h = 2 * r + 2
    w = h + ROUND_SIZE_EXTRA
    img = tk.PhotoImage(master=root, width=w + 2 * gap, height=h)
    img.put(parent, to=(0, 0, w + 2 * gap, h))
    for y in range(h):
        for x in range(w):
            outer = round_coverage(x, y, w, h, r, 0, False)
            if outer < 0.2:
                continue
            inner = round_coverage(x, y, w, h, r, 1, False)
            img.put(mix(parent, mix(border, fill, min(1.0, inner / outer)), outer), to=(x + gap, y))
    return img


def flat_tab_element(style, bg, hover, acc, k):
    name = "Flat%08x.tab" % zlib.crc32(repr((bg, hover, acc, k)).encode())
    if name not in style.element_names():
        root = style.master
        images = [line_image(root, bg, "", k), line_image(root, bg, acc, k), line_image(root, hover, "", k)]
        root.__dict__.setdefault("_round_imgs", []).extend(images)
        edge = max(2, int(round(3 * k))) + 1
        style.element_create(name, "image", images[0], ("selected", images[1]), ("active", images[2]),
                             border=edge, width=2 * edge + 2, height=2 * edge + 2, padding=0, sticky="nsew")
    return name


def pill_tab_element(style, bg, states, k):
    name = "Pill%08x.tab" % zlib.crc32(repr((bg, states, k)).encode())
    if name not in style.element_names():
        root = style.master
        r, gap = max(8, int(round(13 * k))), max(2, int(round(3 * k)))
        images = [(state, pill_image(root, fill, border, bg, r, gap)) for state, fill, border in states]
        root.__dict__.setdefault("_round_imgs", []).extend(i for _s, i in images)
        style.element_create(name, "image", images[0][1], *[(s, i) for s, i in images[1:]],
                             border=(r + gap, r), width=2 * (r + gap) + 2, height=2 * r + 2, padding=0, sticky="nsew")
    return name


def round_element(style, kind, parent, states, r, top_only=False):
    """states = [(حالت ttk یا "", fill, border, line)]؛ اولی که جور شود برنده است و "" پیش‌فرض است. -> نام المان."""
    name = "R%s%d_%08x.%s" % (kind, r, zlib.crc32(repr((parent, states)).encode()), kind)
    if name in style.element_names():
        return name
    root = style.master
    keep = root.__dict__.setdefault("_round_imgs", [])          # بدون ارجاع، تصویر پاک می‌شود
    default, spec = None, []
    for state, fill, border, line in states:
        img = round_image(root, fill, border, parent, r, top_only, line)
        keep.append(img)
        if state:
            spec.append(tuple(state.split()) + (img,))
        else:
            default = img
    style.element_create(name, "image", default, *spec, border=r + 2, width=2 * r + 4, height=2 * r + 4,
                         padding=0, sticky="nsew")
    return name


class RoundLabel(ttk.Label):
    """UI1-4: دکمه‌ی گوشه‌گرد با رنگ دلخواه (Mini و سربرگ پنل AI که تم جدا دارند). مثل tk.Label قبلی fg/bg را می‌پذیرد."""

    def __init__(self, parent, bg, fg, hover, line, accent, padx=8, pady=1, **kw):
        root = parent._root()                     # تصویرهای المان باید به ریشه وصل باشند، نه به نواری که نابود می‌شود
        style = ttk.Style(root)
        name = "TLabel"
        try:
            r = max(3, int(round(ROUND_RADIUS * root.winfo_fpixels("1i") / 96.0)))
            element = round_element(style, "button", bg, [
                ("", mix(bg, hover, 0.45), line, ""), ("disabled", bg, line, ""),
                ("pressed", hover, accent, ""), ("active", hover, accent, "")], r)
            name = element.split(".")[0] + ".Round.TLabel"
            style.layout(name, [(element, {"sticky": "nswe", "children": [
                ("Label.padding", {"sticky": "nswe", "children": [("Label.label", {"sticky": "nswe"})]})]})])
            style.configure(name, background=bg)
            style.map(name, background=[("disabled", bg), ("active", bg), ("pressed", bg)])   # clam پشت گوشه‌ها را روشن نکند
        except (tk.TclError, ValueError):
            name = "TLabel"                        # بدون گوشه‌ی گرد، ولی دکمه کار می‌کند
            kw["background"] = bg
        super().__init__(parent, style=name, foreground=fg, anchor="center", padding=(padx, max(1, pady)), **kw)
        self.bind("<Enter>", lambda e: self.state(["active"]), add="+")
        self.bind("<Leave>", lambda e: self.state(["!active", "!pressed"]), add="+")
        self.bind("<ButtonPress-1>", lambda e: self.state(["pressed"]), add="+")
        self.bind("<ButtonRelease-1>", lambda e: self.state(["!pressed"]), add="+")

    def configure(self, cnf=None, **kw):
        if "fg" in kw:
            kw["foreground"] = kw.pop("fg")
        kw.pop("bg", None)                         # رنگ زمینه را تصویر می‌دهد
        return super().configure(cnf, **kw)

    config = configure

    def cget(self, key):
        return super().cget("foreground" if key == "fg" else key)


def switch_image(root, parent, track, edge, knob, on, k):
    """UI3-6: کلید کشویی روشن/خاموش؛ k = مقیاس DPI. دو طرف تصویر شفاف می‌ماند (فاصله تا متن)."""
    w, h, gap = int(round(34 * k)), int(round(18 * k)), max(2, int(round(4 * k)))
    img = tk.PhotoImage(master=root, width=w + 2 * gap, height=h)
    rad = h / 2.0
    cx, cy, cr = (w - rad if on else rad), rad, rad - max(2.0, 3 * k)
    for y in range(h):
        for x in range(w):
            outer = round_coverage(x, y, w, h, rad, 0, False)
            if outer < 0.2:
                continue
            inner = round_coverage(x, y, w, h, rad, 1, False)
            color = mix(edge, track, min(1.0, inner / outer))
            hit = sum(1 for i in range(4) for j in range(4)
                      if (x + (i + 0.5) / 4 - cx) ** 2 + (y + (j + 0.5) / 4 - cy) ** 2 <= cr * cr) / 16.0
            color = mix(color, knob, hit)
            img.put(mix(parent, color, outer), to=(x + gap, y))
    return img


def theme_switch(style, pal):
    """استایل Switch.TCheckbutton (و RSwitch برای راست‌به‌چپ)."""
    bg, fg, dim, acc = pal["bg"], pal["fg"], pal["dim"], pal["accent"]
    name = "Switch_%08x.indicator" % zlib.crc32(repr((bg, fg, dim, acc)).encode())
    if name not in style.element_names():
        root = style.master
        k = max(1.0, root.winfo_fpixels("1i") / 96.0)
        off_track, off_edge = mix(bg, fg, 0.18), mix(bg, fg, 0.45)
        images = [switch_image(root, bg, off_track, off_edge, pal["surface"] if pal.get("mode") == "light" else fg, False, k),
                  switch_image(root, bg, mix(bg, acc, 0.4), mix(bg, fg, 0.25), mix(bg, fg, 0.35), True, k),
                  switch_image(root, bg, mix(bg, fg, 0.08), mix(bg, fg, 0.2), mix(bg, fg, 0.3), False, k),
                  switch_image(root, bg, acc, acc, pal["accent_fg"], True, k)]
        root.__dict__.setdefault("_round_imgs", []).extend(images)
        off, dis_on, dis_off, on = images
        style.element_create(name, "image", off, ("disabled", "selected", dis_on), ("disabled", dis_off),
                             ("selected", on), sticky="")
    for prefix, side in (("Switch", "left"), ("RSwitch", "right")):
        style.layout(prefix + ".TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            (name, {"side": side, "sticky": ""}), ("Checkbutton.label", {"side": side, "sticky": "nswe"})]})])
        style.configure(prefix + ".TCheckbutton", padding=(0, 2))


def theme_round(style, pal):
    """بعد از theme_style صدا زده می‌شود. خطا = همان ظاهر صاف قبلی."""
    try:
        r = max(3, int(round(ROUND_RADIUS * style.master.winfo_fpixels("1i") / 96.0)))
        bg, surf2, border, acc = pal["bg"], pal["surface2"], pal["border"], pal["accent"]
        off = mix(bg, surf2, 0.55)
        quiet = mix(bg, surf2, 0.7)          # ZH6: کار عادی = کم‌رنگ و بدون کادر
        button = round_element(style, "button", bg, [
            ("", quiet, quiet, ""), ("disabled", off, off, ""), ("pressed", pal["press"], acc, ""),
            ("selected", pal["accent_soft"], acc, ""), ("active", pal["hover"], pal["hover"], ""), ("focus", quiet, acc, "")], r)
        hot, down = mix(DANGER_BG, "#ffffff", 0.12), mix(DANGER_BG, "#000000", 0.18)
        danger = round_element(style, "button", bg, [
            ("", DANGER_BG, DANGER_BG, ""), ("disabled", off, off, ""), ("pressed", down, down, ""),
            ("active", hot, hot, ""), ("focus", DANGER_BG, pal["fg"], "")], r)
        accent = round_element(style, "button", bg, [
            ("", acc, acc, ""), ("disabled", surf2, border, ""), ("pressed", pal["accent_press"], pal["accent_press"], ""),
            ("active", pal["accent_hover"], pal["accent_hover"], ""), ("focus", acc, pal["fg"], "")], r)
        add = round_element(style, "button", bg, [        # RQ5
            ("", ADD_BG, ADD_BG, ""), ("disabled", off, off, ""), ("pressed", ADD_DOWN, ADD_DOWN, ""),
            ("active", ADD_HOVER, ADD_HOVER, ""), ("focus", ADD_BG, pal["fg"], "")], r)
        k = max(1.0, style.master.winfo_fpixels("1i") / 96.0)
        tab = flat_tab_element(style, bg, pal["hover"], acc, k)

        label = [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]
        style.layout("TButton", [(button, {"sticky": "nswe", "children": label})])
        style.layout("Accent.TButton", [(accent, {"sticky": "nswe", "children": label})])
        style.layout("Danger.TButton", [(danger, {"sticky": "nswe", "children": label})])
        style.layout("TMenubutton", [(button, {"sticky": "nswe", "children": [
            ("Menubutton.indicator", {"side": "right", "sticky": ""}),
            ("Menubutton.padding", {"sticky": "we", "children": [("Menubutton.label", {"side": "left", "sticky": ""})]})]})])
        style.layout("Add.TButton", [(add, {"sticky": "nswe", "children": label})])
        style.layout("Add.TMenubutton", [(add, {"sticky": "nswe", "children": [
            ("Menubutton.indicator", {"side": "right", "sticky": ""}),
            ("Menubutton.padding", {"sticky": "we", "children": [("Menubutton.label", {"side": "left", "sticky": ""})]})]})])
        style.layout("TNotebook.Tab", [(tab, {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.label", {"side": "top", "sticky": ""})]})]})])

        # رنگ پر را تصویر می‌دهد؛ background فقط پشت گوشه‌های شفاف است و باید هم‌رنگ صفحه باشد
        for name in ("TButton", "Accent.TButton", "Danger.TButton", "Add.TButton", "Add.TMenubutton", "TMenubutton", "TNotebook.Tab"):
            style.configure(name, background=bg)
            style.map(name, background=[("disabled", bg)])

        # ZH5: زیرتب‌های Tunnel کپسولی
        pill = pill_tab_element(style, bg, [("", quiet, quiet), ("selected", pal["accent_soft"], acc),
                                            ("active", pal["hover"], pal["hover"])], k)
        style.layout("Sub.TNotebook.Tab", [(pill, {"sticky": "nswe", "children": [
            ("Notebook.padding", {"sticky": "nswe", "children": [
                ("Notebook.label", {"sticky": ""})]})]})])
        style.configure("Sub.TNotebook", tabmargins=(4, 2, 4, 6))
        style.configure("Sub.TNotebook.Tab", padding=(14, 3), background=bg)
        style.map("Sub.TNotebook.Tab", padding=[("selected", (14, 3))], expand=[("selected", (0, 0, 0, 0))])

        # UI2-2: بخش‌ها = قاب گرد هم‌رنگ صفحه (فرزندها دست نمی‌خورند) روی زمینه‌ی کمی متفاوت
        page = mix(bg, surf2, 0.75)
        panel = round_element(style, "panel", page, [("", bg, border, "")], r + 2)
        style.configure("Page.TFrame", background=page)
        style.layout("Panel.TFrame", [(panel, {"sticky": "nswe"})])
        style.configure("Panel.TFrame", background=page)
        theme_round_fields(style, pal, r)
        theme_switch(style, pal)
    except (tk.TclError, KeyError):
        pass


def round_chevron(style, color):
    """UI2-3: فلش نازک کومبوباکس با زمینه‌ی شفاف. -> نام المان."""
    name = "Chevron_%s.downarrow" % color.lstrip("#")
    if name not in style.element_names():
        root = style.master
        img = tk.PhotoImage(master=root, width=16, height=12)
        for i in range(4):
            for x in (4 + i, 11 - i):
                img.put(color, to=(x, 4 + i, x + 1, 6 + i))
        root.__dict__.setdefault("_round_imgs", []).append(img)
        style.element_create(name, "image", img, sticky="")
    return name


def theme_round_fields(style, pal, r):
    """UI2-3: ورودی/کومبو/Spinbox گرد، اسکرول‌بار باریک‌نما بدون فلش، سرستون جدول صاف."""
    bg, surf2, fg, dim = pal["bg"], pal["surface2"], pal["fg"], pal["dim"]
    fill, acc = pal["field"], pal["accent"]
    edge = mix(pal["border"], fg, 0.15)
    field = round_element(style, "field", bg, [
        ("", fill, edge, ""), ("disabled", bg, pal["border"], ""), ("focus", fill, acc, ""), ("active", fill, acc, "")], r)
    arrow = round_chevron(style, fg)

    def inner(kind):
        return (kind + ".padding", {"expand": "1", "sticky": "nswe",
                                    "children": [(kind + ".textarea", {"sticky": "nswe"})]})
    style.layout("TEntry", [(field, {"sticky": "nswe", "children": [inner("Entry")]})])
    style.layout("TCombobox", [(field, {"sticky": "nswe", "children": [
        (arrow, {"side": "right", "sticky": ""}), inner("Combobox")]})])
    style.layout("TSpinbox", [(field, {"sticky": "nswe", "children": [
        ("null", {"side": "right", "sticky": "", "children": [
            ("Spinbox.uparrow", {"side": "top", "sticky": "e"}), ("Spinbox.downarrow", {"side": "bottom", "sticky": "e"})]}),
        inner("Spinbox")]})])
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(name, background=bg)              # پشت گوشه‌های شفاف
        style.map(name, background=[("disabled", bg), ("active", bg)])

    thumb = round_element(style, "thumb", bg, [
        ("", mix(bg, fg, 0.20), bg, ""), ("pressed", mix(bg, fg, 0.45), bg, ""), ("active", mix(bg, fg, 0.34), bg, "")], r)
    for orient, stick in (("Vertical", "ns"), ("Horizontal", "we")):
        style.layout(orient + ".TScrollbar", [(orient + ".Scrollbar.trough", {"sticky": stick, "children": [
            (thumb, {"expand": "1", "sticky": "nswe"})]})])

    style.configure("Treeview.Heading", bordercolor=surf2, lightcolor=surf2, darkcolor=surf2, foreground=dim,
                    padding=(8, 7))
    style.map("Treeview.Heading", foreground=[("active", fg)])
