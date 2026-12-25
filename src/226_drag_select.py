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


class DragSelect:
    """کادر درگ برای همه‌ی Treeviewهای selectmode=extended (جدول اصلی و دیالوگ‌ها).
    Treeviewای که tv._row_drag دارد (درگ روی ردیف = جابه‌جایی) فقط از فضای خالی کادر می‌کشد.
    Ctrl = افزودن به انتخاب قبلی؛ Shift = همان رفتار عادی."""

    def __init__(self, app):
        self.app, self.d, self.job, self.edges = app, None, None, []
        app.bind_class("Treeview", "<ButtonPress-1>", self.press, add="+")
        app.bind_class("Treeview", "<B1-Motion>", self.motion, add="+")
        app.bind_class("Treeview", "<ButtonRelease-1>", self.release, add="+")

    def press(self, e):
        self.stop()
        tv = e.widget
        try:
            if str(tv.cget("selectmode")) != "extended" or e.state & 0x1:
                return
            if tv.identify_region(e.x, e.y) in ("heading", "separator"):
                return
            row = tv.identify_row(e.y)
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
            rows = list(tv.get_children())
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
