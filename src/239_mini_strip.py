MINI_TR_SORTS = (("active", "Active now"), ("speed", "Current speed"), ("today", "Today's usage"),
                 ("total", "Total usage"), ("name", "Name"), ("fixed", "Fixed order"))


def mini_tr_order(rows, mode):
    """ترتیب برنامه‌های نوار Mini در تب Traffic (تابع خالص): ردیف‌های traffic_rows -> کلیدها."""
    def used(r):
        return (r["sd"] + r["su"] >= 1 or r["conns"] or r["session"] or r["today"]
                or r["status"] in ("Guarded", "Blocked", "Direct") or (mode == "total" and r["total"]))

    def rank(r):
        speed, name = r["sd"] + r["su"], r["name"].lower()
        if mode == "speed":
            return (-speed, -r["session"], name)
        if mode == "today":
            return (-r["today"], -r["session"], name)
        if mode == "total":
            return (-r["total"], name)
        if mode == "name":
            return (name,)
        return (speed < 1, not r["conns"], -r["session"], -r["today"], name)      # active
    return [r["key"] for r in sorted((r for r in rows if used(r)), key=rank)]


# ---------- M6.2/M6.3: نوار چیپ/کاشی متنی برای تب Tunnel و Traffic در Mini ----------
class MiniStrip(MiniTiles):
    """ردیف (یا ستون) آیتم‌های هم‌اندازه: آیکون اختیاری + حداکثر دو خط متن.
    items_fn() -> [{"key", "lines": [str, ...], "fg", "border", "width", "fill", "img", "sig"}]؛
    sig باید با تغییر ظاهر آیتم عوض شود (فقط آیتم‌های تغییرکرده دوباره رسم می‌شوند).
    کلیک چپ = on_click(key, event)، کلیک راست = on_menu(key, event)، tip_fn(key) = متن tooltip.
    مختصات/رویدادها را از MiniTiles می‌گیرد (چرخ موس، tooltip، حالت عمودی)."""

    dock = False                    # N3: چیپ‌ها بزرگ‌نمایی ندارند
    pan = False                     # True: درگ = اسکرول لیست (تب Traffic)، نه جابه‌جایی

    def __init__(self, master, app, theme, edge, dpi, items_fn, span, on_click, on_menu, tip_fn=None):
        super().__init__(master, app, theme, edge, dpi)
        self.items_fn, self.on_click, self.on_menu_fn, self.tip_fn = items_fn, on_click, on_menu, tip_fn
        self.span = max(60, int(round(span * dpi / 96.0)))
        self.font = (ui_font_family(), 8)
        self.cur, self.tagn, self._press = {}, {}, None
        self._sdrag, self.order_name = None, None      # درگ: اگر order_name ست شود (tunnel / traffic) جابه‌جایی چیپ‌ها ممکن است

    def tag_of(self, key):
        """نام تگ امن (کلیدها مسیر فایل با فاصله‌اند و تگ Tk نمی‌شوند)."""
        return "k%d" % self.tagn.setdefault(key, len(self.tagn))

    # ---------- رسم ----------
    def redraw(self):
        items = self.items_fn()
        self.ids = [i["key"] for i in items]
        self.cur = {i["key"]: i for i in items}
        width, height = self.winfo_width(), self.winfo_height()
        cross, length = (width, height) if self.vertical else (height, width)
        total = len(items) * self.span
        self.offset = max(0, min(self.offset, total - length))
        first = self.offset // self.span
        last = first + length // self.span + 2
        shown = set()
        for n in range(first, min(last, len(items))):
            it = items[n]
            key = it["key"]
            shown.add(key)
            along = n * self.span - self.offset
            x, y = (0, along) if self.vertical else (along, 0)
            sig = (x, y, cross, it.get("sig"))
            if self.sigs.get(key) == sig:
                continue
            tag = self.tag_of(key)
            self.delete(tag)
            self.draw_item(it, x, y, cross, tag)
            self.sigs[key] = sig
        for key in [k for k in self.sigs if k not in shown]:
            self.delete(self.tag_of(key))
            del self.sigs[key]

    def draw_item(self, it, x, y, cross, tag):
        w, h = (cross, self.span) if self.vertical else (self.span, cross)
        th = self.theme
        self.create_rectangle(x + 2, y + 2, x + w - 2, y + h - 2, outline=it.get("border") or th["line"],
                              width=it.get("width", 1), fill=it.get("fill") or th["bg"], tags=tag)
        tx = x + 8
        if it.get("img") is not None:
            self.create_image(x + 20, y + h // 2, image=it["img"], tags=tag)
            tx = x + 38
        lines = it.get("lines") or []
        room = max(4, (x + w - 6 - tx) // 6)                   # حدود 6px برای هر نویسه‌ی 8pt
        top = y + (h - 14 * len(lines)) // 2 + 7
        for n, line in enumerate(lines):
            line = str(line)
            txt = line if len(line) <= room else line[:max(1, room - 1)] + "\u2026"
            fill = (it.get("fg") or th["fg"]) if n == 0 else th["dim"]
            self.create_text(tx, top + n * 14, text=txt, anchor="w", font=self.font, fill=fill, tags=tag)

    # ---------- رویدادها ----------
    def at(self, e):
        along = e.y if self.vertical else e.x
        n = int((along + self.offset) // self.span)
        return self.ids[n] if along >= 0 and 0 <= n < len(self.ids) else None

    def on_wheel(self, e):
        self.hide_tip()
        self.offset += -self.span // 2 if e.delta > 0 else self.span // 2
        self.redraw()
        return "break"

    def on_press(self, e):
        self.hide_tip()
        self._press = self.at(e)
        self.app._mini_wd = None
        if self._press is None:
            self.app.mini_wd_press(e)               # U32: جای خالی = درگ خود پنجره‌ی Mini
        self._sdrag = ({"key": self._press, "x": e.x, "y": e.y, "on": False, "off": self.offset}
                       if self._press is not None and (self.order_name or self.pan) else None)

    def on_mid_press(self, e):
        """دکمه‌ی وسط + کشیدن = جابه‌جایی چیپ (در تب Traffic درگ چپ همان اسکرول می‌ماند)."""
        self.hide_tip()
        self.app._mini_wd = None
        self._press, key = None, self.at(e)
        self._sdrag = ({"key": key, "x": e.x, "y": e.y, "on": False, "off": self.offset, "mid": True}
                       if key is not None and self.order_name else None)

    def on_drag(self, e):
        if self.app.mini_wd_motion(e):              # U32: درگ پنجره، نه جابه‌جایی چیپ
            return None
        d = self._sdrag
        if not d:
            return None
        if not d["on"]:
            if abs(e.x - d["x"]) + abs(e.y - d["y"]) < 8:
                return None
            d["on"], self._press = True, None            # درگ کلیک حساب نمی‌شود
            self.configure(cursor="fleur")
            self.hide_tip()
        if self.pan and not d.get("mid"):                # لیست همراه موس کشیده می‌شود (redraw حد را نگه می‌دارد)
            self.offset = d["off"] - ((e.y - d["y"]) if self.vertical else (e.x - d["x"]))
            self.redraw()
            return None
        self.drag_scroll(e)
        self.drag_ghost(e, d["key"])
        self.drag_mark(self.slot_at(e))
        return None

    def slot_at(self, e):
        cnt = len(self.ids)
        if not cnt:
            return 0
        pos = (e.y if self.vertical else e.x) + self.offset
        n = int(pos // self.span)
        frac = (pos - n * self.span) / self.span
        return max(0, min(cnt, n + (1 if frac >= 0.5 else 0)))

    def drag_mark(self, slot):
        along = slot * self.span - self.offset
        self.delete("dropmark")
        if self.vertical:
            self.create_rectangle(0, along - 1, self.winfo_width(), along + 2, fill=self.theme["accent"], outline="", tags="dropmark")
        else:
            self.create_rectangle(along - 1, 0, along + 2, self.winfo_height(), fill=self.theme["accent"], outline="", tags="dropmark")

    def drag_ghost(self, e, key):
        self.delete("ghost")
        it = self.cur.get(key)
        if not it:
            return
        t = self.create_text(e.x + 12, e.y, text=str((it.get("lines") or [""])[0]), anchor="w", font=self.font,
                             fill=self.theme["accent"], tags="ghost")
        bb = self.bbox(t)
        if bb:
            r = self.create_rectangle(bb[0] - 4, bb[1] - 2, bb[2] + 4, bb[3] + 2, fill=self.theme["bg"],
                                      outline=self.theme["accent"], tags="ghost")
            self.tag_raise(t, r)

    def drag_scroll(self, e):
        along = e.y if self.vertical else e.x
        length = self.winfo_height() if self.vertical else self.winfo_width()
        move = max(6, self.span // 8)
        if along < 20 and self.offset > 0:
            self.offset -= move
            self.redraw()
        elif along > length - 20:
            self.offset += move
            self.redraw()

    def on_release(self, e):
        if self.app.mini_wd_release(e):             # U32: رها شدن درگ پنجره
            self._press = self._sdrag = None
            return
        d, self._sdrag = self._sdrag, None
        key, self._press = self._press, None
        self.configure(cursor="")
        self.drag_clear()
        if d and d["on"]:
            if self.pan and not d.get("mid"):
                return
            self.app.mini_reorder(self.order_name, d["key"], self.slot_at(e))
            return
        if key is not None and key == self.at(e):
            self.on_click(key, e)

    def on_double(self, e):
        return None

    def on_menu(self, e):
        self.hide_tip()
        key = self.at(e)
        if key is not None:
            self.on_menu_fn(key, e)
        else:
            self.app.mini_wd_menu(e)                 # N1: جای خالی = منوی خود Mini

    def show_tip(self, iid, x, y):
        self._tip_job = None
        text = self.tip_fn(iid) if self.tip_fn else ""
        if text:
            self.popup_text(text, x, y)
            self._tip_iid = iid
