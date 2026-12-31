# ---------- DS: انتخاب چندتایی با درگ و کادر خط‌چین (مثل ویندوز) ----------
DRAG_SLOP = 5


def drag_range(anchor, current, count):
    """شماره‌ی ردیف‌های بین دو سر درگ؛ شماره‌ی count یعنی فضای خالی زیر آخرین ردیف."""
    lo, hi = sorted((anchor, current))
    return range(lo, min(hi, count - 1) + 1)


def box_cells(x0, y0, x1, y1, cols, cell_w, cell_h, count, pad=3):
    """خانه‌های نمای آیکونی که کادر درگ به آن‌ها می‌خورد."""
    lx, hx = sorted((x0, x1))
    ly, hy = sorted((y0, y1))
    out = []
    for n in range(count):
        row, col = divmod(n, max(1, cols))
        if (lx <= (col + 1) * cell_w - pad and hx >= col * cell_w + pad
                and ly <= (row + 1) * cell_h - pad and hy >= row * cell_h + pad):
            out.append(n)
    return out


def visible_rows(tv, parent=""):
    """ردیف‌های دیده‌شده‌ی Treeview به ترتیب (فرزند ردیف‌های باز هم)."""
    out = []
    for row in tv.get_children(parent):
        out.append(row)
        if tv.tk.getboolean(tv.item(row, "open")):
            out += visible_rows(tv, row)
    return out


class DragSelect:
    """کادر درگ برای همه‌ی Treeviewهای selectmode=extended (جدول اصلی و دیالوگ‌ها).
    Treeviewای که tv._row_drag دارد (درگ روی ردیف = جابه‌جایی) فقط از فضای خالی کادر می‌کشد.
    Ctrl = افزودن به انتخاب قبلی؛ Shift = همان رفتار عادی."""

    def __init__(self, app):
        self.app, self.d, self.job, self.edges = app, None, None, []
        app.bind_class("Treeview", "<ButtonPress-1>", self.press, add="+")
        app.bind_class("Treeview", "<B1-Motion>", self.motion, add="+")
        app.bind_class("Treeview", "<ButtonRelease-1>", self.release, add="+")
        self.anchors = {}                                  # کلیدهای انتخاب ویندوز
        app.bind_class("Treeview", "<Shift-ButtonPress-1>", self.shift_click)
        app.bind_class("Treeview", "<Control-ButtonPress-1>", self.ctrl_click)
        for key in ("Up", "Down", "Home", "End", "Prior", "Next"):
            app.bind_class("Treeview", f"<Shift-{key}>", lambda e, k=key: self.shift_key(e, k))
        app.bind_class("Treeview", "<Control-KeyPress>", self.ctrl_key)

    def anchor_of(self, tv):
        """نقطه‌ی شروع بازه: آخرین کلیک؛ اگر دیگر انتخاب نیست، ردیف فوکوس یا اولین انتخاب."""
        sel = tv.selection()
        for row in (self.anchors.get(str(tv)), tv.focus()):
            if row and row in sel:
                return row
        return sel[0] if sel else ""

    def extend(self, tv, row, add=False):
        rows = visible_rows(tv)
        anchor = self.anchor_of(tv)
        if anchor not in rows:
            anchor = row
        a, b = sorted((rows.index(anchor), rows.index(row)))
        self.anchors[str(tv)] = anchor
        tv.selection_set(rows[a:b + 1]) if not add else tv.selection_add(rows[a:b + 1])
        tv.focus(row)
        tv.see(row)

    def shift_click(self, e):
        tv = e.widget
        row = tv.identify_row(e.y)
        if not row or tv.identify_region(e.x, e.y) not in ("cell", "tree"):
            return None
        tv.focus_set()
        if str(tv.cget("selectmode")) == "extended":
            self.extend(tv, row, bool(e.state & 0x4))     # Ctrl+Shift = افزودن بازه
        else:
            tv.selection_set([row])
        return "break"

    def ctrl_click(self, e):
        tv = e.widget
        if e.state & 0x1:
            return self.shift_click(e)
        row = tv.identify_row(e.y)
        if not row or tv.identify_region(e.x, e.y) not in ("cell", "tree"):
            return self.press(e)                          # Ctrl+کادر از فضای خالی
        tv.focus_set()
        if str(tv.cget("selectmode")) == "extended":
            tv.selection_toggle([row])
        else:
            tv.selection_set([row])
        tv.focus(row)
        self.anchors[str(tv)] = row
        return "break"

    def shift_key(self, e, key):
        tv = e.widget
        rows = visible_rows(tv)
        if not rows or str(tv.cget("selectmode")) != "extended":
            return None
        cur = tv.focus()
        i = rows.index(cur) if cur in rows else 0
        page = max(1, int(tv.cget("height")), tv.winfo_height() // 28)
        j = {"Up": i - 1, "Down": i + 1, "Home": 0, "End": len(rows) - 1, "Prior": i - page, "Next": i + page}[key]
        self.extend(tv, rows[max(0, min(len(rows) - 1, j))])
        return "break"

    def ctrl_key(self, e):
        """Ctrl+A همه؛ Ctrl+C سطرهای انتخاب‌شده (با کیبورد فارسی هم: روی ویندوز keycode)."""
        tv = e.widget
        key = {65: "a", 67: "c"}.get(e.keycode) if IS_WIN else (e.keysym or "").lower()
        if key == "a" and str(tv.cget("selectmode")) == "extended":
            tv.selection_set(visible_rows(tv))
            return "break"
        if key == "c" and tv.selection():
            tv.clipboard_clear()
            tv.clipboard_append("\n".join("\t".join(str(v) for v in tv.item(r, "values")) for r in tv.selection()))
            return "break"
        return None

    def press(self, e):
        self.stop()
        tv = e.widget
        try:
            if str(tv.cget("selectmode")) != "extended" or e.state & 0x1:
                return
            if tv.identify_region(e.x, e.y) in ("heading", "separator"):
                return
            row = tv.identify_row(e.y)
            if row:
                self.anchors[str(tv)] = row
            if row and getattr(tv, "_row_drag", False):
                return
            bb = tv.bbox(row) if row else None
            self.d = {"tv": tv, "x": e.x, "y": e.y, "px": e.x, "py": e.y, "anchor": row,
                      "off": e.y - bb[1] if bb else 0,
                      "base": set(tv.selection()) if e.state & 0x4 else set(), "on": False}
        except (tk.TclError, AttributeError):
            self.d = None

    def motion(self, e):
        d = self.d
        if not d or d["tv"] is not e.widget:
            return None
        if not d["on"]:
            if abs(e.x - d["x"]) + abs(e.y - d["y"]) < DRAG_SLOP:
                return None
            d["on"] = True
        d["px"], d["py"] = e.x, e.y
        self.update()
        return "break"

    def release(self, _e=None):
        on = bool(self.d and self.d["on"])
        self.stop()
        return "break" if on else None

    def stop(self):
        self.d = None
        if self.job:
            try:
                self.app.after_cancel(self.job)
            except (tk.TclError, ValueError):
                pass
            self.job = None
        for edge in self.edges:
            try:
                edge.destroy()
            except tk.TclError:
                pass
        self.edges = []

    @staticmethod
    def head_height(tv):
        if "headings" not in str(tv.cget("show")):
            return 0
        for y in range(2, 80, 2):
            if tv.identify_region(4, y) != "heading":
                return y
        return 24

    def update(self):
        d = self.d
        if not d:
            return
        try:
            tv = d["tv"]
            rows = visible_rows(tv)
            top, h, y = self.head_height(tv), tv.winfo_height(), d["py"]
            row = tv.identify_row(min(max(y, top + 1), h - 2))
            cur = rows.index(row) if row in rows else len(rows)
            anchor = rows.index(d["anchor"]) if d["anchor"] in rows else len(rows)
            want = d["base"] | {rows[i] for i in drag_range(anchor, cur, len(rows))}
            sel = [r for r in rows if r in want]
            if set(tv.selection()) != set(sel):
                tv.selection_set(sel)
            ay = d["y"]
            if anchor < len(rows):
                bb = tv.bbox(d["anchor"])
                if bb:
                    ay = bb[1] + d["off"]
                else:                                   # ردیف شروع از دید خارج شده
                    first = tv.identify_row(top + 1)
                    ay = top if first in rows and anchor < rows.index(first) else h
            self.draw(tv, d["x"], ay, d["px"], y, top)
            if (y < top or y > h - 8) and not self.job:
                self.job = self.app.after(60, self.tick)
        except (tk.TclError, ValueError):
            self.stop()

    def tick(self):
        """اسکرول خودکار تا وقتی موس بیرون از بدنه‌ی جدول نگه داشته شده."""
        self.job = None
        d = self.d
        if not d:
            return
        try:
            tv, y = d["tv"], d["py"]
            if y < self.head_height(tv):
                tv.yview_scroll(-1, "units")
            elif y > tv.winfo_height() - 8:
                tv.yview_scroll(1, "units")
            else:
                return
        except tk.TclError:
            self.stop()
            return
        self.update()

    def draw(self, tv, x0, y0, x1, y1, top):
        w, h = tv.winfo_width(), tv.winfo_height()
        lx, hx = sorted((max(0, min(w - 1, x0)), max(0, min(w - 1, x1))))
        ly, hy = sorted((max(top, min(h - 1, y0)), max(top, min(h - 1, y1))))
        pal = getattr(self.app, "_pal", None) or {}
        line, bg = pal.get("accent", "#1a6fd1"), pal.get("surface", "#ffffff")
        if not self.edges:
            self.edges = [tk.Canvas(tv, highlightthickness=0, bd=0, width=1, height=1) for _ in range(4)]
        bw, bh = hx - lx + 1, hy - ly + 1
        for edge, (x, y, ew, eh) in zip(self.edges, ((lx, ly, bw, 1), (lx, hy, bw, 1), (lx, ly, 1, bh), (hx, ly, 1, bh))):
            edge.configure(background=bg)
            edge.delete("all")
            edge.create_line(0, 0, ew if ew > 1 else 0, eh if eh > 1 else 0, fill=line, dash=(4, 3))
            edge.place(x=x, y=y, width=ew, height=eh)
