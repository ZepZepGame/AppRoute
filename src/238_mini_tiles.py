# ---------- M6.1: کاشی آیکون برنامه‌ها روی نوار Mini ----------
def mini_tile_pos(n, lines, tile, offset, vertical, step=0):
    """جای کاشی n-ام (x, y)؛ lines = تعداد ردیف (افقی) یا ستون (عمودی). تابع خالص.
    step = گام در امتداد نوار (پیش‌فرض = tile؛ با نمایش نام پهن‌تر است)."""
    step = step or tile
    along, across = (n // lines) * step - offset, (n % lines) * tile
    return (across, along) if vertical else (along, across)


def mini_tile_hit(x, y, count, lines, tile, offset, vertical, step=0):
    """نقطه -> شماره‌ی کاشی یا None (تابع خالص)."""
    step = step or tile
    along, across = (y, x) if vertical else (x, y)
    line = int(across // tile)
    if not 0 <= line < lines or along + offset < 0:
        return None
    n = int((along + offset) // step) * lines + line
    return n if 0 <= n < count else None


import math

DOCK_KEY = "#010203"          # رنگ شفاف پنجره‌ی هاور


def dock_layout(count, mouse, base, max_scale, radius):
    """N3: تابع خالص. count کاشی به عرض base از 0؛ mouse = مختصات موس در امتداد نوار.
    خروجی [(مرکز, اندازه)]؛ نقطه‌ی زیر موس ثابت می‌ماند و بقیه برایش جا باز می‌کنند."""
    sizes = []
    for i in range(count):
        d = abs((i + 0.5) * base - mouse) / float(radius)
        k = math.cos(d * math.pi / 2) ** 2 if d < 1 else 0.0
        sizes.append(base * (1 + (max_scale - 1) * k))
    shift = 0.0
    for i, size in enumerate(sizes):
        part = min(1.0, max(0.0, (mouse - i * base) / float(base)))
        shift += (size - base) * part
    out, start = [], -shift
    for size in sizes:
        out.append((start + size / 2.0, size))
        start += size
    return out


MINI_ASK_SEC = 4.0                              # عمر پنجره‌ی «باز شود؟»


class MiniTiles(tk.Canvas):
    """فقط کاشی‌های دیده‌شده رسم می‌شوند. ترتیب/فیلتر/انتخاب همان Treeview تب Programs است."""

    dock = True                     # MiniStrip (چیپ‌ها) افکت Dock ندارد
    _dock_win = None

    def __init__(self, master, app, theme, edge, dpi=96):
        super().__init__(master, width=1, height=1, bg=theme["bg"], highlightthickness=0)
        self.app, self.theme, self.edge = app, theme, edge
        self.vertical = edge in ("left", "right")
        self.tile = max(24, int(round(MINI_TILE * dpi / 96.0)))
        self.offset, self.lines, self.ids, self.sigs = 0, 1, [], {}
        self.pad, self.cpad = 0, 0        # W3: وسط‌چین کردن کاشی‌ها (امتداد نوار / عرض نوار)
        self.step = self.tile
        self._drag, self._tip, self._tip_job, self._tip_iid = None, None, None, None
        self.dock_depth = 0
        self._dock_hold = False
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<MouseWheel>", self.on_wheel)
        self.bind("<ButtonPress-1>", self.on_press)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)
        self.bind("<ButtonPress-2>", self.on_mid_press)     # دکمه‌ی وسط + کشیدن = جابه‌جایی
        self.bind("<B2-Motion>", self.on_drag)
        self.bind("<ButtonRelease-2>", self.on_release)
        self.bind("<Double-1>", self.on_double)
        self.bind("<Button-3>", self.on_menu)
        self.bind("<Motion>", self.on_motion)
        self.bind("<Leave>", lambda e: (self.hide_tip(), self._dock_hold or self.dock_hide()))
        self.bind("<Destroy>", lambda e: (self.ask_close(), self.hide_tip(), self.dock_hide()))

    # ---------- رسم ----------
    def redraw(self):
        self.ids = list(self.app.tree.get_children())
        width, height = self.winfo_width(), self.winfo_height()
        cross, length = (width, height) if self.vertical else (height, width)
        self.lines = max(1, cross // self.tile)
        step = self.tile                   # W3: نام/متن کنار آیکون کلا حذف شد (مشخصات فقط با tooltip نیم‌ثانیه‌ای)؛ اندازه‌ی کاشی همیشه ثابت
        if step != self.step:
            self.step, self.sigs = step, {}
            self.delete("all")
        total = ((len(self.ids) + self.lines - 1) // self.lines) * self.step
        self.offset = max(0, min(self.offset, total - length))
        pad = max(0, (length - total) // 2)                      # W3: آیکون‌ها وسط نوار، نه چسبیده به لبه
        used = min(len(self.ids), self.lines) * self.tile
        cpad = max(0, (cross - used) // 2)
        if pad != self.pad or cpad != self.cpad:
            self.pad, self.cpad, self.sigs = pad, cpad, {}
            self.delete("all")
        first = (self.offset // self.step) * self.lines
        last = first + (length // self.step + 2) * self.lines
        selected, shown = set(self.app.tree.selection()), set()
        for n in range(first, min(last, len(self.ids))):
            iid = self.ids[n]
            it = self.app.get(iid)
            if not it:
                continue
            shown.add(iid)
            x, y = mini_tile_pos(n, self.lines, self.tile, self.offset - self.pad, self.vertical, self.step)
            if self.vertical:
                x += self.cpad
            else:
                y += self.cpad
            img = self.app.icon_view_state(it, self.tile - 6)[0]
            state = self.app.states.get(iid)
            frac = self.app.cooldown_fraction(it) if state in ("cooldown", "soon") else 0.0
            cdb = (int(round(frac * 40)), state == "soon") if frac > 0 else None     # Q2: نوار کول‌دان (باکت‌بندی تا رسم مدام نشه)
            running = state == "running"
            launching = self.app.is_launching(iid)     # UX4: خط‌چین زیر آیکون = در حال اجرا
            sig = (x, y, str(img), iid in selected, running, cdb, launching)
            if self.sigs.get(iid) == sig:
                continue
            tag = "c_" + iid
            self.delete(tag)
            if iid in selected:                        # W7: قاب واضح دور برنامه‌ی انتخاب‌شده (مثل نوار ویندوز)
                self.create_rectangle(x + 1, y + 1, x + self.tile - 1, y + self.tile - 1,
                                      fill=self.theme["hover"], outline=self.theme["accent"], width=2, tags=tag)
            self.create_image(x + self.tile // 2, y + self.tile // 2, image=img, tags=tag)
            if cdb:                                    # Q2: اسلایدبار کول‌دان کف کاشی (قرمز، زرد زیر 2 دقیقه)
                bx0, bx1, by1 = x + 3, x + self.tile - 3, y + self.tile - 2
                self.create_rectangle(bx0, by1 - 4, bx1, by1, fill="#3a3a3a", outline="", tags=tag)
                fill_x = bx0 + max(2, int((bx1 - bx0) * frac))
                self.create_rectangle(bx0, by1 - 4, fill_x, by1, fill="#e0b000" if cdb[1] else "#d64545", outline="", tags=tag)
            if running:                                # W7: خط زیر آیکون = در حال اجرا (مثل نوار وظیفه)
                self.create_rectangle(x + self.tile // 4, y + self.tile - 5, x + self.tile - self.tile // 4,
                                      y + self.tile - 2, fill=self.theme["accent"], outline="", tags=tag)
            elif launching:
                self.create_line(x + 4, y + self.tile - 3, x + self.tile - 4, y + self.tile - 3,
                                 fill=self.theme["accent"], width=3, dash=(4, 3), tags=tag)
            self.sigs[iid] = sig
        for iid in [i for i in self.sigs if i not in shown]:
            self.delete("c_" + iid)
            del self.sigs[iid]

    # ---------- رویدادها ----------
    def at(self, e):
        ex, ey = (e.x - self.cpad, e.y) if self.vertical else (e.x, e.y - self.cpad)
        n = mini_tile_hit(ex, ey, len(self.ids), self.lines, self.tile, self.offset - self.pad, self.vertical, self.step)
        return None if n is None else self.ids[n]

    def on_wheel(self, e):
        self.hide_tip()
        self.dock_hide()
        self.offset += -self.step if e.delta > 0 else self.step
        self.redraw()
        return "break"

    def on_press(self, e):
        self.hide_tip()
        self.ask_close()
        self._dock_hold = False
        self.dock_hide()                            # N3: با کلیک/درگ آیکون‌ها ثابت
        iid = self.at(e)
        self._drag = None
        self.app._mini_wd = None                    # U32: وضعیت قدیمی درگ پنجره نماند (در صورت کلیک روی کاشی مسیر قبلی)
        if not iid or not self.app.tree.exists(iid):
            self.app.mini_wd_press(e)               # U32: جای خالی = درگ خود پنجره‌ی Mini (چسبیدن به نزدیک‌ترین لبه)
            return
        ctrl = bool(e.state & 0x4)              # درگ = انتخاب (Ctrl = افزودن)؛ Shift+درگ = جابه‌جایی
        self._drag = {"iid": iid, "x": e.x, "y": e.y, "on": False, "move": bool(e.state & 0x1), "ctrl": ctrl,
                      "base": set(self.app.tree.selection()) if ctrl else set()}

    def on_mid_press(self, e):
        self.hide_tip()
        self.ask_close()
        self._dock_hold = False
        self.dock_hide()
        self.app._mini_wd = None
        iid = self.at(e)
        self._drag = ({"iid": iid, "x": e.x, "y": e.y, "on": False, "move": True, "ctrl": False, "base": set(),
                       "mid": True} if iid and self.app.tree.exists(iid) else None)

    def on_drag(self, e):
        if self.app.mini_wd_motion(e):              # U32: درگ پنجره، نه جابه‌جایی کاشی
            return
        d = self._drag
        if not d:
            return
        if not d["on"]:
            if abs(e.x - d["x"]) + abs(e.y - d["y"]) < 8:
                return
            d["on"] = True
            if d["move"]:
                self.configure(cursor="fleur")
            self.hide_tip()
        self.drag_scroll(e)
        if not d["move"]:
            self.drag_pick(e, d)
            return
        self.drag_ghost(e, d["iid"])                # نشانه‌ی آیکن هم‌پای موس + خط جای درج (مثل درگ جدول اصلی)
        self.drag_mark(self.slot_at(e))

    def drag_pick(self, e, d):
        """انتخاب همه‌ی کاشی‌ها از کاشی شروع تا کاشی زیر موس (بیرون از نوار = نزدیک‌ترین کاشی)."""
        if d["iid"] not in self.ids:
            return
        ex, ey = (e.x - self.cpad, e.y) if self.vertical else (e.x, e.y - self.cpad)
        along, across = (ey, ex) if self.vertical else (ex, ey)
        line = min(max(int(across // self.tile), 0), self.lines - 1)
        col = max(0, int((along + self.offset - self.pad) // self.step))
        cur = min(len(self.ids) - 1, col * self.lines + line)
        want = d["base"] | {self.ids[i] for i in drag_range(self.ids.index(d["iid"]), cur, len(self.ids))}
        sel = [i for i in self.ids if i in want]
        if set(self.app.tree.selection()) != set(sel):
            self.app.tree.selection_set(sel)
            self.app.tree.focus(self.ids[cur])
        self.redraw()

    # ---------- درگ و دراپ: همان جابه‌جایی جدول Programs (tree.move + sync_order) ----------
    def slot_at(self, e):
        """جای درج 0..n: نیمه‌ی اول کاشی = قبل آن، نیمه‌ی دوم = بعد آن (بیرون از کاشی‌ها = انتها)."""
        cnt = len(self.ids)
        if not cnt:
            return 0
        ex, ey = (e.x - self.cpad, e.y) if self.vertical else (e.x, e.y - self.cpad)
        along, across = (ey, ex) if self.vertical else (ex, ey)
        line = min(max(int(across // self.tile), 0), self.lines - 1)
        pos = along + self.offset - self.pad
        col = int(pos // self.step)
        frac = (pos - col * self.step) / self.step
        return max(0, min(cnt, col * self.lines + line + (1 if frac >= 0.5 else 0)))

    def drag_mark(self, slot):
        x, y = mini_tile_pos(slot, self.lines, self.tile, self.offset - self.pad, self.vertical, self.step)
        if self.vertical:
            x += self.cpad
        else:
            y += self.cpad
        self.delete("dropmark")
        if self.vertical:
            self.create_rectangle(x, y - 1, x + self.tile, y + 2, fill=self.theme["accent"], outline="", tags="dropmark")
        else:
            self.create_rectangle(x - 1, y, x + 2, y + self.tile, fill=self.theme["accent"], outline="", tags="dropmark")

    def drag_ghost(self, e, iid):
        self.delete("ghost")
        it = self.app.get(iid)
        if it:
            self.create_image(e.x, e.y, image=self.app.icon_view_state(it, self.tile - 6)[0], tags="ghost")

    def drag_clear(self):
        self.delete("dropmark")
        self.delete("ghost")

    def drag_scroll(self, e):
        """درگ نزدیک انتهای نوار = اسکرول خودکار."""
        along = e.y if self.vertical else e.x
        length = self.winfo_height() if self.vertical else self.winfo_width()
        edge, move = max(14, self.tile // 3), max(4, self.step // 6)
        if along < edge and self.offset > 0:
            self.offset -= move
            self.redraw()
        elif along > length - edge:
            self.offset += move
            self.redraw()

    def on_release(self, e):
        if self.app.mini_wd_release(e):             # U32: رها شدن درگ پنجره
            return
        d, self._drag = self._drag, None
        self.configure(cursor="")
        self.drag_clear()
        if not d or d["iid"] not in self.ids:
            self.redraw()
            return
        if d["on"]:
            if d["move"]:                       # Shift+درگ = جابه‌جایی (ترتیب Custom جدید)؛ انتخاب‌شده‌ها با هم
                chosen = set(self.app.tree.selection())
                group = [i for i in self.ids if i in chosen] if d["iid"] in chosen else [d["iid"]]
                slot = self.slot_at(e)
                pos = slot - sum(1 for i in self.ids[:slot] if i in group)
                order = [i for i in self.ids if i not in group]
                order[pos:pos] = group
                if order != self.ids:
                    for n, iid in enumerate(order):
                        self.app.tree.move(iid, "", n)
                    self.app.sync_order()
            self.redraw()
            return
        if d.get("mid"):                        # کلیک وسط بدون کشیدن: کاری نمی‌کند
            self.redraw()
            return
        if d["ctrl"]:                           # Ctrl+کلیک = چندانتخابی
            self.app.tree.selection_toggle(d["iid"])
            self.redraw()
            return
        self.select(d["iid"])                   # Q1/Q3: تک‌کلیک سلکت می‌کند؛ اگر کلیک دوم نیامد، پنجره‌ی «باز شود؟»
        if self.app.states.get(d["iid"]) == "running":
            self.app.activate(d["iid"], quiet=True)     # CF3: برنامه‌ی باز با تک‌کلیک بالا می‌آید
        else:
            self._ask_job = self.after(520, self.ask_open, d["iid"], e.x_root, e.y_root)     # 520 = کمی بیشتر از فاصله‌ی دابل‌کلیک Tk

    def on_double(self, e):
        self.ask_close()                        # دابل‌کلیک = اجرای مستقیم، بدون پرسش
        iid = self.at(e)                        # Q1: فقط دابل‌کلیک اجرا می‌کنه
        if iid:
            self.run(iid, e)

    # ---------- پنجره‌ی کوچک «باز شود؟» بعد از تک‌کلیک ----------
    def ask_close(self):
        job, self._ask_job = getattr(self, "_ask_job", None), None
        win, self._ask_win = getattr(self, "_ask_win", None), None
        try:
            if job:
                self.after_cancel(job)
            if win is not None:
                win.destroy()
        except tk.TclError:
            pass

    def ask_open(self, iid, x, y):
        self._ask_job = None
        it = self.app.get(iid)
        if not it or self.app.states.get(iid) == "running":
            return
        self.ask_close()
        self.hide_tip()
        self._tip_iid = iid                     # tooltip روی پنجره نیفتد
        win = self._ask_win = tk.Toplevel(self)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        box = ttk.Frame(win, padding=10, relief="solid", borderwidth=1)
        box.pack()
        # گوشه‌ی بالا: ضربدر با حلقه‌ای که تا بسته شدن خودکار پر می‌شود
        pal = getattr(self.app, "_pal", None) or {}
        fg, ring, track = pal.get("fg", "#222222"), "#e8b339", pal.get("border", "#888888")
        d = max(24, int(self.winfo_fpixels("1i") / 96 * 26))
        top = ttk.Frame(box)
        top.pack(fill="x")
        x_btn = tk.Canvas(top, width=d, height=d, highlightthickness=0, borderwidth=0, cursor="hand2",
                          background=ttk.Style().lookup("TFrame", "background") or pal.get("bg", "#f0f0f0"))
        x_btn.pack(side="right", anchor="n")
        m, c, k = 3, d / 2, d * 0.16
        x_btn.create_oval(m, m, d - m, d - m, outline=track, width=2)
        arc = x_btn.create_arc(m, m, d - m, d - m, start=90, extent=0, style="arc", outline=ring, width=3)
        for sx in (-1, 1):
            x_btn.create_line(c - k * sx, c - k, c + k * sx, c + k, fill=fg, width=2)
        x_btn.bind("<Button-1>", lambda ev: self.ask_close())
        ttk.Label(top, text=fa_text('Open "{0}"?').format(it["name"]), wraplength=260).pack(side="left", padx=(0, 10))

        def yes():
            self.ask_close()
            self.app.activate(iid)
        ttk.Button(box, text="Open", command=yes).pack(pady=(8, 0))
        win.bind("<Escape>", lambda ev: self.ask_close())
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()      # رو به داخل صفحه
        tx = x - w - 14 if self.edge == "right" else x + 14
        ty = y - h - 14 if self.edge == "bottom" else y + 18
        d = self.dock_depth                                     # آیکون بزرگ‌شده‌ی هاور روی پنجره نیفتد
        tx += {"left": d, "right": -d}.get(self.edge, 0)
        ty += {"top": d, "bottom": -d}.get(self.edge, 0)
        win.geometry(f"+{int(tx)}+{int(ty)}")
        start = time.monotonic()

        def tick():                             # بی‌جواب = بسته می‌شود؛ حلقه زمان را نشان می‌دهد
            if getattr(self, "_ask_win", None) is not win:
                return
            part = (time.monotonic() - start) / MINI_ASK_SEC
            if part >= 1:
                self.ask_close()
                return
            x_btn.itemconfigure(arc, extent=-359.9 * part)
            self._ask_job = self.after(40, tick)
        tick()

    def select(self, iid):
        self.app.tree.selection_set(iid)
        self.app.tree.focus(iid)
        self.redraw()                            # W3: هیچ متنی روی کلیک نوشته نمی‌شود (فقط tooltip)

    def run(self, iid, e):
        it = self.app.get(iid)
        if not it:
            return
        self.app.activate(iid)                   # کول‌داون فقط نمایشی است و جلوی اجرا را نمی‌گیرد

    def on_menu(self, e):
        """M6.1: همان منوی کامل راست‌کلیک جدول (Start/Kill/Tunnel/Restrict/Tags/Bulk edit/...)؛
        دستورهایی که پنجره‌ی کامل لازم دارند (Edit، Tags، Bulk edit، Advanced، Auto run، Delete، Undo/Redo)
        خودشان با app.mini_guard() اول به پنجره‌ی کامل برمی‌گردند (کد مشترک، بدون ساخت منوی جدا)."""
        self.hide_tip()
        self.ask_close()
        iid = self.at(e)
        if not iid:
            self.dock_hide()
            self.app.mini_wd_menu(e)                 # N1: جای خالی = منوی خود Mini
            return
        if iid not in self.app.tree.selection():
            self.select(iid)
        if self.dock:
            self.dock_show(e, iid)
        self._dock_hold = True                      # U2: تا منو باز است آیکون بزرگ بماند
        try:
            self.app.row_menu_popup(iid, e.x_root, e.y_root)
        finally:
            self.after(100, self.dock_release)

    def dock_release(self):
        """بعد از بسته شدن منو: اگر موس بیرون نوار است آیکون‌ها کوچک شوند."""
        self._dock_hold = False
        x, y = self.winfo_pointerx() - self.winfo_rootx(), self.winfo_pointery() - self.winfo_rooty()
        if not (0 <= x < self.winfo_width() and 0 <= y < self.winfo_height()):
            self.dock_hide()

    # ---------- tooltip ----------
    def on_motion(self, e):
        iid = self.at(e)
        if self.dock and not self._dock_hold:
            if iid and not e.state & 0x100:         # دکمه‌ی چپ پایین نباشد
                self.dock_show(e, iid)
            else:
                self.dock_hide()
        if iid == self._tip_iid:
            return
        self.hide_tip()
        self._tip_iid = iid
        if iid:
            self._tip_job = self.after(500, self.show_tip, iid, e.x_root, e.y_root)

    def show_tip(self, iid, x, y):
        self._tip_job = None
        it = self.app.get(iid)
        if it:
            self.popup_text(self.app.item_tooltip(it), x, y)
            self._tip_iid = iid

    def popup_text(self, text, x, y):
        self.hide_tip()
        tip = self._tip = tk.Toplevel(self)
        tip.overrideredirect(True)
        tip.attributes("-topmost", True)
        tk.Label(tip, text=text, justify="left", background="#ffffe1", foreground="black", relief="solid",
                 borderwidth=1, wraplength=420, padx=6, pady=4).pack()
        tip.update_idletasks()
        w, h = tip.winfo_reqwidth(), tip.winfo_reqheight()       # رو به داخل صفحه
        tx = x - w - 14 if self.edge == "right" else x + 14
        ty = y - h - 14 if self.edge == "bottom" else y + 18
        if self.dock_depth:                         # N3: tooltip روی آیکون بزرگ‌شده نیفتد
            d = self.dock_depth
            tx += {"left": d, "right": -d}.get(self.edge, 0)
            ty += {"top": d, "bottom": -d}.get(self.edge, 0)
        tip.geometry(f"+{tx}+{ty}")

    def hide_tip(self):
        try:
            if self._tip_job:
                self.after_cancel(self._tip_job)
            if self._tip:
                self._tip.destroy()
        except tk.TclError:
            pass
        self._tip_job, self._tip, self._tip_iid = None, None, None

    # ---------- N3: هاور مثل Dock (پنجره‌ی شفاف و click-through؛ نوار و Reserve تغییر نمی‌کنند) ----------
    def dock_window(self):
        if self._dock_win is None:
            win = tk.Toplevel(self)
            try:
                win.withdraw()
                win.overrideredirect(True)
                win.attributes("-topmost", True)
                win.attributes("-transparentcolor", DOCK_KEY)
                cv = tk.Canvas(win, bg=DOCK_KEY, highlightthickness=0)
                cv.pack(fill="both", expand=True)
                win.deiconify()
                if not mini_win_noactivate(win, True):      # بدون click-through کلیک‌ها را می‌خورد
                    raise OSError("no click-through")
                self._dock_win = (win, cv)
            except (tk.TclError, OSError):
                win.destroy()
                self.dock = False
        return self._dock_win

    def dock_show(self, e, iid):
        fx = self.app.fx_level()
        if fx == "off" or iid not in self.ids or not self.dock_window():
            self.dock_hide()
            return
        win, cv = self._dock_win
        tile, edge, vert = self.tile, self.edge, self.vertical
        scale = 1.3 if fx == "reduced" else 1.6
        radius = tile * (0.6 if fx == "reduced" else 2.2)
        line = self.ids.index(iid) % self.lines
        ids = self.ids[line::self.lines]                     # فقط همان ردیف/ستون
        start = self.pad - self.offset
        along = (e.y if vert else e.x) - start
        lay = dock_layout(len(ids), along, tile, scale, radius)
        grow = int(tile * (scale - 1)) + 4
        room = 170 if vert else 28                           # جای حباب اسم
        depth, side = grow + room, tile * 2
        rx, ry = self.winfo_rootx(), self.winfo_rooty()
        w, h = self.winfo_width(), self.winfo_height()
        ox, oy = (depth if edge == "right" else 0), (depth if edge == "bottom" else 0)
        if vert:
            ox, oy, ww, wh = ox, side, w + depth, h + side * 2
        else:
            ox, oy, ww, wh = side, oy, w + side * 2, h + depth
        cv.delete("all")
        cross = line * tile + self.cpad                      # شروع ردیف در عرض نوار
        touched = [(c, s) for c, s in lay if abs(s - tile) > 0.5 or abs(c - along) < radius + tile]
        if touched:                                          # آیکون‌های ثابت زیرین پوشانده شوند
            a0 = min(c - s / 2 for c, s in touched) + start
            a1 = max(c + s / 2 for c, s in touched) + start
            box = (ox + cross, oy + a0, ox + cross + tile, oy + a1) if vert else \
                  (ox + a0, oy + cross, ox + a1, oy + cross + tile)
            cv.create_rectangle(*box, fill=self.theme["bg"], outline="")
        label = None
        for n, (c, s) in enumerate(lay):
            if abs(s - tile) <= 0.5 and abs(c - along) >= radius + tile:
                continue
            it = self.app.get(ids[n])
            if not it:
                continue
            size = max(8, (int(round(s)) - 6) // 4 * 4 + 2)  # پله‌های 4px تا کش آیکون کوچک بماند
            base = cross + 3 if edge in ("top", "left") else cross + tile - 3 - size
            x, y = (base, c + start - size / 2) if vert else (c + start - size / 2, base)
            cx, cy = ox + x + size / 2, oy + y + size / 2
            img = self.app.icon_view_state(it, size)[0]
            cv.create_image(cx, cy, image=img)
            if ids[n] == iid:
                label = (str(it.get("name") or ""), cx, cy, size)
        if label:
            name, cx, cy, size = label
            gap = size / 2 + 4
            x, y, anchor = {"bottom": (cx, cy - gap, "s"), "top": (cx, cy + gap, "n"),
                            "left": (cx + gap, cy, "w"), "right": (cx - gap, cy, "e")}[edge]
            t = cv.create_text(x, y, text=name[:28], anchor=anchor, fill="black", font=(ui_font_family(), 9))
            bb = cv.bbox(t)
            if bb:
                r = cv.create_rectangle(bb[0] - 5, bb[1] - 2, bb[2] + 5, bb[3] + 2, fill="#ffffe1", outline="#888888")
                cv.tag_raise(t, r)
        win.geometry(f"{ww}x{wh}{rx - ox:+d}{ry - oy:+d}")
        self.dock_depth = grow + 20
        win.deiconify()
        win.lift()

    def dock_hide(self):
        self.dock_depth = 0
        if self._dock_win:
            try:
                self._dock_win[0].withdraw()
            except tk.TclError:
                pass


