# ---------------------------------------------------------------------------
# TL1: همه‌ی جدول‌ها (ttk.Treeview): ردیف‌ها یکی‌درمیان دو رنگ + خط جداکننده‌ی ستون‌ها.
# Treeview خط ستون ندارد؛ خط‌ها Frame یک‌پیکسلی زیر سربرگ‌اند. ردیفی که تگِ زمینه‌دار دارد (وضعیت، سرگروه) رنگش می‌ماند.
# ---------------------------------------------------------------------------
TABLE_ZTAG = "zr"
TABLE_TAG = "SMTable"
TABLE_PAL = {"zebra": "#eaeff7", "line": "#cfd5e0"}
_TABLES = weakref.WeakSet()


def table_theme(pal):
    """رنگ‌های تم تازه روی همه‌ی جدول‌های باز."""
    TABLE_PAL.update(zebra=pal["zebra"], line=pal["border"])
    for deco in list(_TABLES):
        deco.later()


class TableDeco:
    def __init__(self, tv):
        self.tv, self.lines, self.job, self.sig = tv, [], None, None
        self.row_tag, self.hlines = None, []       # خط افقی بالا و پایین ردیف‌های دارای این تگ

    def later(self):
        if self.job is None:
            try:
                self.job = self.tv.after(30, self.run)       # بعد از رسم خود جدول (اسکرول تازه)
            except (tk.TclError, RuntimeError):
                pass

    def cancel(self):
        if self.job is not None:
            try:
                self.tv.after_cancel(self.job)
            except (tk.TclError, ValueError):
                pass
            self.job = None

    def run(self):
        self.job = None
        try:
            self.stripe()
            self.place_lines()
        except (tk.TclError, ValueError):
            pass

    def _call(self, *args):
        return self.tv.tk.call(self.tv._w, *args)        # مستقیم: متدهای پیچیده‌شده دوباره صدا نشوند

    def _list(self, *args):
        return self.tv.tk.splitlist(self._call(*args))

    def stripe(self):
        self._call("tag", "configure", TABLE_ZTAG, "-background", TABLE_PAL["zebra"])
        solid_tag, want, n = {}, [], 0
        stack = list(reversed(self._list("children", "")))
        while stack:
            iid = stack.pop()
            solid = False
            for t in self._list("item", iid, "-tags"):
                t = str(t)
                if t == TABLE_ZTAG:
                    continue
                if t not in solid_tag:
                    solid_tag[t] = bool(str(self._call("tag", "configure", t, "-background")))
                solid = solid or solid_tag[t]
            if n % 2 and not solid:
                want.append(iid)
            n += 1
            if self.tv.tk.getboolean(str(self._call("item", iid, "-open")) or "0"):
                stack.extend(reversed(self._list("children", iid)))
        self._call("tag", "remove", TABLE_ZTAG)
        if want:
            self._call("tag", "add", TABLE_ZTAG, tuple(want))

    def _head_height(self):
        last = -1
        for y in range(120):
            if str(self._call("identify", "region", 4, y)) == "heading":
                last = y
            elif last >= 0:
                break
        return last + 1

    def _row_edges(self, top, height):
        ys, y = set(), top + 2
        while self.row_tag and y < height:
            iid = str(self._call("identify", "item", 4, y))
            box = self._list("bbox", iid) if iid else ()
            if not box:
                break
            by, bh = int(box[1]), int(box[3])
            if self.row_tag in [str(t) for t in self._list("item", iid, "-tags")]:
                ys.update(v for v in (by, by + bh - 1) if v > top)
            y = max(by + bh + 1, y + 1)
        return sorted(ys)

    def place_lines(self):
        width, height = self.tv.winfo_width(), self.tv.winfo_height()
        if width <= 1:
            return
        show = str(self._call("cget", "-show"))
        cols = [str(c) for c in self._list("cget", "-displaycolumns")]
        if cols == ["#all"]:
            cols = [str(c) for c in self._list("cget", "-columns")]
        if "tree" in show:
            cols = ["#0"] + cols
        widths = [int(self._call("column", c, "-width")) for c in cols]
        top = self._head_height() if "headings" in show else 0
        row = str(self._call("identify", "item", 4, top + 2))
        box = self._list("bbox", row) if row else ()
        # لبه‌ی چپ ردیف (اسکرول افقی را هم دارد)؛ جدول خالی = حساب از روی xview
        x = int(box[0]) if box else 2 - int(round(float(self._list("xview")[0]) * sum(widths)))
        xs, left = [], x
        for w in widths if len(widths) > 1 else []:
            x += w
            if 1 < x < width - 2:
                xs.append(x - 1)
        ys = self._row_edges(top, height)
        hx = max(0, left)
        hw = max(1, min(width, left + sum(widths)) - hx)
        sig = (tuple(xs), top, height, TABLE_PAL["line"], tuple(ys), hx, hw)
        if sig == self.sig:
            return
        self.sig = sig
        while len(self.hlines) < len(ys):
            self.hlines.append(self._make_line())
        for i, line in enumerate(self.hlines):
            if i < len(ys):
                line.configure(background=TABLE_PAL["line"])
                line.place(x=hx, y=ys[i], width=hw, height=1)
            else:
                line.place_forget()
        while len(self.lines) < len(xs):
            self.lines.append(self._make_line())
        for i, line in enumerate(self.lines):
            if i < len(xs):
                line.configure(background=TABLE_PAL["line"])
                line.place(x=xs[i], y=top, width=1, height=max(1, height - top))
            else:
                line.place_forget()

    def _make_line(self):
        """کلیک/چرخ موس روی خط مثل خود جدول. خط زیر بقیه‌ی فرزندها (سرگروه، کادر ادیت) می‌ماند."""
        tv = self.tv
        line = tk.Frame(tv, bd=0, highlightthickness=0, takefocus=0)

        def send(e, seq):
            more = {"delta": e.delta} if seq == "<MouseWheel>" else {}
            tv.event_generate(seq, x=e.x_root - tv.winfo_rootx(), y=e.y_root - tv.winfo_rooty(),
                              rootx=e.x_root, rooty=e.y_root, state=e.state, **more)
            return "break"
        for on, out in (("<ButtonPress-1>", "<ButtonPress-1>"), ("<B1-Motion>", "<B1-Motion>"),
                        ("<ButtonRelease-1>", "<ButtonRelease-1>"), ("<Double-1>", "<Double-1>"),
                        ("<ButtonPress-3>", "<Button-3>"), ("<MouseWheel>", "<MouseWheel>"),
                        ("<Button-4>", "<Button-4>"), ("<Button-5>", "<Button-5>")):
            line.bind(on, lambda e, s=out: send(e, s))
        line.lower()
        return line


def _table_event(e):
    deco = getattr(e.widget, "_deco", None)
    if deco is not None:
        deco.later()


def _table_destroy(e):
    deco = getattr(e.widget, "_deco", None)
    if deco is not None:
        deco.cancel()


def table_install():
    """روی خود کلاس ttk.Treeview، تا هر جدول فعلی و آینده بدون تغییر کد خودش همین ظاهر را بگیرد."""
    cls = ttk.Treeview
    if getattr(cls, "_sm_tables", False):
        return
    cls._sm_tables = True
    orig_init = cls.__init__

    def init(self, *a, **k):
        orig_init(self, *a, **k)
        self._deco = TableDeco(self)
        _TABLES.add(self._deco)
        if not self.bind_class(TABLE_TAG):
            for seq in ("<Configure>", "<Map>", "<ButtonRelease-1>", "<B1-Motion>", "<KeyRelease>", "<MouseWheel>",
                        "<Shift-MouseWheel>", "<<TreeviewOpen>>", "<<TreeviewClose>>"):
                self.bind_class(TABLE_TAG, seq, _table_event)
            self.bind_class(TABLE_TAG, "<Destroy>", _table_destroy)
        self.bindtags((TABLE_TAG,) + self.bindtags())      # اول: «break» در bindهای خود جدول جلویش را نمی‌گیرد
        self._deco.later()
    cls.__init__ = init

    def wrap(name):
        orig = getattr(cls, name)

        def method(self, *a, **k):
            result = orig(self, *a, **k)
            deco = getattr(self, "_deco", None)
            read = name in ("item", "column", "configure", "config", "xview") and len(a) < 2 and not k
            if deco is not None and (not read or (name in ("configure", "config") and a and isinstance(a[0], dict))):
                deco.later()
            return result
        setattr(cls, name, method)
    for name in ("insert", "delete", "detach", "move", "reattach", "set_children", "item", "column", "configure",
                 "config", "__setitem__", "xview", "xview_moveto", "xview_scroll"):
        wrap(name)


table_install()
