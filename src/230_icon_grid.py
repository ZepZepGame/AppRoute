class IconGrid(tk.Canvas):
    """نمای آیکونی با virtualization؛ فقط خانه‌های تغییرکرده دوباره رسم می‌شن."""

    def __init__(self, master, app):
        super().__init__(master, background=(getattr(app, "_pal", None) or {}).get("surface", "#ffffff"),
                         highlightthickness=0, takefocus=True)
        import tkinter.font as tkfont
        self.app = app
        self.font = tkfont.nametofont("TkDefaultFont")
        self.line_h = self.font.metrics("linespace")
        self.cols, self.cell_w, self.cell_h = 1, 100, 100
        self.ids, self.sigs, self._wrap = [], {}, {}
        self._last_sel, self._job, self._drag, self._tip, self._tip_job, self._tip_iid = None, None, None, None, None, None
        self.yscroll = None
        self._box, self._box_job = None, None                    # DS-3: کادر انتخاب
        self.configure(yscrollincrement=20)
        self.bind("<Configure>", lambda e: self.request())
        self.bind("<ButtonPress-1>", self.on_press)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)
        self.bind("<Double-1>", self.on_double)
        self.bind("<Button-3>", self.on_menu)
        self.bind("<Motion>", self.on_motion)
        self.bind("<Leave>", lambda e: self.hide_tip())
        self.bind("<MouseWheel>", self.on_wheel)
        self.bind("<Button-4>", lambda e: self.scroll(-3))
        self.bind("<Button-5>", lambda e: self.scroll(3))
        self.bind("<KeyPress>", self.on_key)

    def theme_refresh(self):
        """10.9: عوض شدن تم -> زمینه و همه‌ی خانه‌ها دوباره رسم شوند."""
        pal = getattr(self.app, "_pal", None)
        if pal:
            self.configure(background=pal["surface"])
        self.delete("all")
        self.sigs.clear()
        self.request()

    # ---------- چیدمان و رسم ----------
    def request(self):
        if not self._job:
            self._job = self.after_idle(self.redraw)

    def scroll(self, units):
        self.hide_tip()
        total = (self.bbox("extent") or (0, 0, 0, 0))[3]
        if total > self.winfo_height():
            self.yview_scroll(units, "units")
        self.request()
        return "break"

    def yview_cmd(self, *args):
        self.yview(*args)
        self.request()

    def layout(self):
        size = self.app.icon_px()
        self.cell_w = max(size + 28, 104)
        self.cell_h = size + 2 * self.line_h + (self.line_h if self.app.settings.get("icon_time", True) else 0) + 16
        width = max(self.winfo_width(), self.cell_w)
        self.cols = max(1, width // self.cell_w)
        self.ids = list(self.app.tree.get_children())
        rows = (len(self.ids) + self.cols - 1) // self.cols
        total = max(rows * self.cell_h, self.winfo_height())
        if self.coords("extent") != [0.0, 0.0, float(width), float(total)]:
            self.delete("extent")
            self.create_rectangle(0, 0, width, total, outline="", tags="extent")
            self.tag_lower("extent")
            self.configure(scrollregion=(0, 0, width, total))

    def redraw(self):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self.layout()
        allsel = set(self.app.tree.selection())
        sel = self.app.tree.selection()
        sel = sel[0] if sel else None
        if sel != self._last_sel:
            self._last_sel = sel
            if sel:
                self.see(sel)
        top = self.canvasy(0)
        first = max(0, int(top // self.cell_h)) * self.cols
        last = (int((top + max(self.winfo_height(), 1)) // self.cell_h) + 1) * self.cols
        shown = set()
        for n in range(first, min(last, len(self.ids))):
            iid = self.ids[n]
            it = self.app.get(iid)
            if not it:
                continue
            shown.add(iid)
            x, y = (n % self.cols) * self.cell_w, (n // self.cols) * self.cell_h
            img, state, text = self.app.icon_view_state(it, self.app.icon_px())
            sig = (x, y, self.cell_w, self.cell_h, self.app.group_label(it).strip(), state, text, iid in allsel, str(img))
            if self.sigs.get(iid) != sig:
                self.draw_cell(iid, it, sig, img)
        for iid in [i for i in self.sigs if i not in shown]:
            self.delete("c_" + iid)
            del self.sigs[iid]

    def draw_cell(self, iid, it, sig, img):
        x, y, w, h, name, state, text, selected, _ = sig
        tag = "c_" + iid
        self.delete(tag)
        self.sigs[iid] = sig
        pal = getattr(self.app, "_pal", None)
        if pal:                                                  # 10.9: رنگ‌های تم (tint ملایم وضعیت)
            tints = status_tints(pal)
            fill = tints["done"][0] if state == "done" else tints.get(state, (pal["surface"],))[0]
            border, fg, dim, acc = pal["border"], pal["fg"], pal["dim"], pal["accent"]
        else:
            fill = "#4cd964" if state == "done" else COLORS.get(state, "#ffffff")
            border, fg, dim, acc = "#e0e0e0", "black", "#333333", "#1a73e8"
        self.create_rectangle(x + 3, y + 3, x + w - 3, y + h - 3, fill=fill,
                              outline=acc if selected else border, width=3 if selected else 1, tags=tag)
        size = self.app.icon_px()
        self.create_image(x + w // 2, y + 7, image=img, anchor="n", tags=tag)
        key = (name, w)
        if key not in self._wrap:
            if len(self._wrap) > 2000:
                self._wrap.clear()
            self._wrap[key] = wrap_name(name, w - 12, self.font.measure)
        self.create_text(x + w // 2, y + 10 + size, text=self._wrap[key], anchor="n", justify="center",
                         fill=fg, font=self.font, tags=tag)
        if text:
            self.create_text(x + w // 2, y + h - 6, text=text, anchor="s", fill=dim, font=self.font, tags=tag)

    def see(self, iid):
        if iid not in self.ids:
            return
        n = self.ids.index(iid)
        y = (n // self.cols) * self.cell_h
        total = max(((len(self.ids) + self.cols - 1) // self.cols) * self.cell_h, self.winfo_height(), 1)
        top, height = self.canvasy(0), self.winfo_height()
        if y < top:
            self.yview_moveto(y / total)
        elif height > 1 and y + self.cell_h > top + height:
            self.yview_moveto((y + self.cell_h - height) / total)

    # ---------- رویدادها ----------
    def at(self, e):
        x, y = self.canvasx(e.x), self.canvasy(e.y)
        col, row = int(x // self.cell_w), int(y // self.cell_h)
        n = row * self.cols + col
        return self.ids[n] if 0 <= col < self.cols and 0 <= n < len(self.ids) else None

    def select(self, iid):
        tree = self.app.tree
        tree.selection_set(*([iid] if iid else []))
        if iid:
            tree.focus(iid)
        self.redraw()

    def select_many(self, ids, focus=None):
        tree = self.app.tree
        tree.selection_set(*ids)
        if focus:
            tree.focus(focus)
        self.redraw()

    def toggle(self, iid):
        tree = self.app.tree
        tree.selection_toggle(iid)
        self._anchor = iid
        if iid in tree.selection():
            tree.focus(iid)
        self.redraw()

    def on_press(self, e):
        self.focus_set()
        self.hide_tip()
        iid = self.at(e)
        ctrl, shift = bool(e.state & 0x4), bool(e.state & 0x1)
        self.app.close_editor(True)
        self.app.rename_cancel()
        was = bool(iid) and self.app.tree.selection() == (iid,)      # U7: قبل از این کلیک انتخاب بود؟
        self.box_end()
        if not iid:                                       # DS-3: فضای خالی = شروع کادر (Ctrl = افزودن)
            base = set(self.app.tree.selection()) if ctrl else set()
            if not ctrl:
                self.select(None)
            self._drag = None
            self._box = {"x": self.canvasx(e.x), "y": self.canvasy(e.y), "ex": e.x, "ey": e.y,
                         "base": base, "on": False}
            return
        if iid and ctrl:                                  # 9C.4: Ctrl+کلیک = اضافه/حذف از انتخاب
            self.toggle(iid)
            self._drag = None
            return
        anchor = getattr(self, "_anchor", None)
        if iid and shift and anchor in self.ids:          # Shift+کلیک = بازه از نگه‌دارنده
            a, b = sorted((self.ids.index(anchor), self.ids.index(iid)))
            self.select_many(self.ids[a:b + 1], focus=iid)
            self._drag = None
            return
        self.select(iid)
        if iid:
            self._anchor = iid
        self._drag = {"iid": iid, "x": e.x, "y": e.y, "on": False, "was": was} if iid else None

    # ---------- DS-3: کادر انتخاب ----------
    def box_update(self):
        b = self._box
        if not b:
            return
        x, y = self.canvasx(b["ex"]), self.canvasy(b["ey"])
        hits = box_cells(b["x"], b["y"], x, y, self.cols, self.cell_w, self.cell_h, len(self.ids))
        want = b["base"] | {self.ids[n] for n in hits}
        sel = [i for i in self.ids if i in want]
        tree = self.app.tree
        if set(tree.selection()) != set(sel):
            tree.selection_set(*sel)
            now = tree.selection()
            self._last_sel = now[0] if now else None      # وگرنه redraw به اولین انتخاب‌شده اسکرول می‌کند
            if now:
                tree.focus(now[0])
        self.redraw()
        pal = getattr(self.app, "_pal", None) or {}
        self.delete("band")
        self.create_rectangle(b["x"], b["y"], x, y, outline=pal.get("accent", "#1a73e8"), dash=(4, 3), tags="band")

    def box_tick(self):
        self._box_job = None
        b = self._box
        if not b or 0 <= b["ey"] <= self.winfo_height():
            return
        self.scroll(-1 if b["ey"] < 0 else 1)
        self.box_update()
        self._box_job = self.after(60, self.box_tick)

    def box_end(self):
        self._box = None
        if self._box_job:
            self.after_cancel(self._box_job)
            self._box_job = None
        self.delete("band")

    def on_drag(self, e):
        b = self._box
        if b:
            b["ex"], b["ey"] = e.x, e.y
            if not b["on"] and abs(self.canvasx(e.x) - b["x"]) + abs(self.canvasy(e.y) - b["y"]) < DRAG_SLOP:
                return
            b["on"] = True
            self.box_update()
            if not 0 <= e.y <= self.winfo_height() and not self._box_job:
                self._box_job = self.after(60, self.box_tick)
            return
        d = self._drag
        if not d or (not d["on"] and abs(e.x - d["x"]) + abs(e.y - d["y"]) < 8):
            return
        d["on"] = True
        self.configure(cursor="fleur")
        if e.y < 24:
            self.scroll(-1)
        elif e.y > self.winfo_height() - 24:
            self.scroll(1)
        slot = grid_slot(self.canvasx(e.x), self.canvasy(e.y), self.cols, self.cell_w, self.cell_h, len(self.ids))
        row, col = divmod(slot, self.cols)
        if col == 0 and slot and self.canvasx(e.x) > self.cell_w:      # انتهای ردیف قبل
            row, col = row - 1, self.cols
        d["slot"] = slot
        self.delete("drop")
        x = max(1, col * self.cell_w)
        self.create_line(x, row * self.cell_h + 4, x, (row + 1) * self.cell_h - 4, fill="#1a73e8", width=3, tags="drop")

    def on_release(self, _e):
        if self._box:
            self.box_end()
            return
        d, self._drag = self._drag, None
        self.delete("drop")
        self.configure(cursor="")
        if d and not d["on"] and self.at(_e) == d["iid"] and self.on_name(_e) and self.app.group_is_lead(d["iid"]):
            self.app.group_toggle(d["iid"])               # NW2: کلیک روی نام سرگروه = باز/بسته
            return
        if (d and not d["on"] and not _e.state & 0x5 and self.at(_e) == d["iid"]
                and self.app.states.get(d["iid"]) == "running"):
            self.app.activate(d["iid"], quiet=True)       # CF3
            return
        if d and not d["on"] and d.get("was") and self.at(_e) == d["iid"] and self.on_name(_e):
            iid = d["iid"]
            self.app.rename_later(iid, lambda: self.rename(iid))
        if not d or not d["on"] or "slot" not in d or d["iid"] not in self.ids:
            return
        slot, src = d["slot"], self.ids.index(d["iid"])
        if slot > src:
            slot -= 1
        if slot != src:
            self.app.tree.move(d["iid"], "", slot)
            self.app.sync_order()

    # ---------- U7: تغییر نام در نمای آیکون ----------
    def on_name(self, e):
        """کلیک روی نام (زیر آیکون)؟"""
        return self.canvasy(e.y) % self.cell_h >= 10 + self.app.icon_px()

    def rename(self, iid):
        it = self.app.get(iid)
        if not it or iid not in self.ids or not self.winfo_ismapped():
            return
        self.hide_tip()
        n = self.ids.index(iid)
        x = (n % self.cols) * self.cell_w + 6
        y = (n // self.cols) * self.cell_h + 8 + self.app.icon_px() - int(self.canvasy(0))
        self.app.close_editor(True)
        two = "\n" in wrap_name(it.get("name", ""), self.cell_w - 12, self.font.measure)
        h = 2 * self.line_h + 4 if two else self.line_h + 6       # اسم دوخطی: کادر هر دو خط را بپوشاند
        self.app.cell_editor(self, iid, "name", it.get("name", ""), (x, y, self.cell_w - 12, h))

    def on_double(self, e):
        self.app.rename_cancel()
        iid = self.at(e)
        if iid:
            self._drag = None
            self.app.activate(iid)

    def on_menu(self, e):
        self.focus_set()
        self.hide_tip()
        iid = self.at(e)
        if iid:
            if iid not in self.app.tree.selection():
                self.select(iid)
            self.app.row_menu_popup(iid, e.x_root, e.y_root)
        else:
            self.app.empty_menu.tk_popup(e.x_root, e.y_root)

    def on_wheel(self, e):
        step = -1 if e.delta > 0 else 1
        if e.state & 0x4:           # Ctrl+چرخ = اندازه‌ی آیکون
            self.app.icon_size_step(-step)
            return "break"
        return self.scroll(step * 3)

    def on_key(self, e):
        key, alt = e.keysym, bool(e.state & (0x20000 if IS_WIN else 0x8))
        if key == "Return" and self._last_sel:
            self.app.activate(self._last_sel)
        elif key == "Delete":
            self.app.delete_item()
        elif key == "F2":
            self.app.edit_item()
        elif e.state & 0x4:
            code = EditEntry.VK.get(e.keycode) if IS_WIN else key.lower()
            if code == "a" and self.ids:                  # 9C.4: Ctrl+A = همه‌ی آیتم‌های دیده‌شده
                self.select_many(list(self.ids), focus=self.ids[0])
                return "break"
            return self.app.tree_ctrl(e) if code in ("c", "v") else None
        elif alt and key in ("Up", "Down"):
            self.app.move_selected(-1 if key == "Up" else 1)
        elif key in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next") and self.ids:
            page = max(1, self.winfo_height() // self.cell_h) * self.cols
            i = self.ids.index(self._last_sel) if self._last_sel in self.ids else 0
            j = {"Left": i - 1, "Right": i + 1, "Up": i - self.cols, "Down": i + self.cols,
                 "Home": 0, "End": len(self.ids) - 1, "Prior": i - page, "Next": i + page}[key]
            if 0 <= j < len(self.ids) or key in ("Home", "End", "Prior", "Next"):
                self.select(self.ids[max(0, min(len(self.ids) - 1, j))])
        else:
            return None
        return "break"

    # ---------- tooltip ----------
    def on_motion(self, e):
        iid = self.at(e)
        if iid == self._tip_iid:
            return
        self.hide_tip()
        self._tip_iid = iid
        if iid:
            self._tip_job = self.after(600, self.show_tip, iid, e.x_root, e.y_root)

    def show_tip(self, iid, x, y):
        self._tip_job = None
        it = self.app.get(iid)
        if not it or not self.winfo_ismapped():
            return
        tip = self._tip = tk.Toplevel(self)
        tip.overrideredirect(True)
        tip.attributes("-topmost", True)
        pal = getattr(self.app, "_pal", None) or {}
        tk.Label(tip, text=self.app.item_tooltip(it), justify="left", background=pal.get("surface2", "#ffffe1"),
                 foreground=pal.get("fg", "#000000"), relief="solid",
                 borderwidth=1, wraplength=480, padx=6, pady=4).pack()
        tip.geometry(f"+{x + 14}+{y + 18}")

    def hide_tip(self):
        if self._tip_job:
            self.after_cancel(self._tip_job)
            self._tip_job = None
        if self._tip:
            self._tip.destroy()
            self._tip = None
        self._tip_iid = None


