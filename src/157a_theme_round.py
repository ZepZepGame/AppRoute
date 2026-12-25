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
        edge, off = mix(border, pal["fg"], 0.15), mix(bg, surf2, 0.55)
        button = round_element(style, "button", bg, [
            ("", surf2, edge, ""), ("disabled", off, border, ""), ("pressed", pal["press"], acc, ""),
            ("selected", pal["accent_soft"], acc, ""), ("active", pal["hover"], acc, ""), ("focus", surf2, acc, "")], r)
        accent = round_element(style, "button", bg, [
            ("", acc, acc, ""), ("disabled", surf2, border, ""), ("pressed", pal["accent_press"], pal["accent_press"], ""),
            ("active", pal["accent_hover"], pal["accent_hover"], ""), ("focus", acc, pal["fg"], "")], r)
        tab = round_element(style, "tab", bg, [
            ("", surf2, edge, ""), ("selected", bg, edge, acc), ("active", pal["hover"], edge, "")], r, top_only=True)

        label = [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]
        style.layout("TButton", [(button, {"sticky": "nswe", "children": label})])
        style.layout("Accent.TButton", [(accent, {"sticky": "nswe", "children": label})])
        style.layout("TMenubutton", [(button, {"sticky": "nswe", "children": [
            ("Menubutton.indicator", {"side": "right", "sticky": ""}),
            ("Menubutton.padding", {"sticky": "we", "children": [("Menubutton.label", {"side": "left", "sticky": ""})]})]})])
        style.layout("TNotebook.Tab", [(tab, {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.label", {"side": "top", "sticky": ""})]})]})])

        # رنگ پر را تصویر می‌دهد؛ background فقط پشت گوشه‌های شفاف است و باید هم‌رنگ صفحه باشد
        for name in ("TButton", "Accent.TButton", "TMenubutton", "TNotebook.Tab"):
            style.configure(name, background=bg)
            style.map(name, background=[("disabled", bg)])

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
