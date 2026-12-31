    # ---------- 9B: نماها ----------
    def fill_layout_menu(self, menu):
        for n, (mode, label) in enumerate(VIEW_MODES, 1):
            menu.add_radiobutton(label=label, value=mode, variable=self.v_view, accelerator=f"Ctrl+Shift+{n}",
                                 command=lambda: self.set_view(self.v_view.get()))
        menu.add_separator()
        for key in ICON_PX:
            menu.add_radiobutton(label=f"{key.title()} icons", value=key, variable=self.v_icon_size,
                                 command=lambda: self.set_icon_size(self.v_icon_size.get()))
        menu.add_checkbutton(label="Show time under icons", variable=self.v_icon_time,
                             command=lambda: self.set_icon_time(self.v_icon_time.get()))
        menu.add_checkbutton(label="Show country flag on tunneled icons", variable=self.v_icon_flag,
                             command=lambda: self.set_icon_flag(self.v_icon_flag.get()))
        if not hasattr(self, "v_group"):                                   # NW2
            self.v_group = tk.BooleanVar(value=bool(self.settings.get("group_apps")))
        menu.add_separator()
        menu.add_checkbutton(label="Group the same program in one row", variable=self.v_group,
                             command=lambda: self.set_grouping(self.v_group.get()))

    def icon_px(self):
        table = self.settings.get("view_mode") == "icontable"
        return (TABLE_ICON_PX if table else ICON_PX)[self.settings.get("icon_size", "medium")]

    def set_view(self, mode):
        if mode not in dict(VIEW_MODES):
            return
        self.close_editor(True)
        self.settings["view_mode"] = mode
        self.v_view.set(mode)
        self.apply_view()
        self.save_soon()

    def set_icon_size(self, size):
        if size not in ICON_PX:
            return
        self.settings["icon_size"] = size
        self.v_icon_size.set(size)
        self.apply_view()
        self.save_soon()

    def icon_size_step(self, delta):
        keys = list(ICON_PX)
        i = keys.index(self.settings.get("icon_size", "medium"))
        j = max(0, min(len(keys) - 1, i + delta))
        if i != j:
            self.set_icon_size(keys[j])

    def set_icon_flag(self, on):
        self.settings["icon_flag"] = bool(on)
        self.view_refresh()
        self.save_soon()

    def set_icon_time(self, on):
        self.settings["icon_time"] = bool(on)
        self.view_refresh()
        self.save_soon()

    def apply_view(self):
        """سوییچ نما؛ ترتیب، انتخاب و جای اسکرول حفظ می‌شن."""
        mode = self.settings.get("view_mode", "table")
        grid = self.grid_view
        was_grid = bool(grid.winfo_manager())
        kids = self.tree.get_children()
        if was_grid:
            top = grid.canvasy(0) // grid.cell_h * grid.cols / max(1, len(kids))
        else:
            top = self.tree.yview()[0]
        self._row_img.clear()
        for iid in kids:
            self.tree.item(iid, image="")
        if mode == "icons":
            for w in (self.tree, self.vsb, self.hsb):
                w.grid_remove()
            grid.grid(row=0, column=0, sticky="nsew")
            self.grid_sb.grid(row=0, column=1, sticky="ns")
            grid.sigs.clear()
            grid.delete("all")
            grid._last_sel = None
            self.update_idletasks()
            grid.layout()
            total = float(grid.coords("extent")[3])
            grid.yview_moveto(top * ((len(kids) + grid.cols - 1) // grid.cols) * grid.cell_h / total)
            grid.redraw()
            grid.focus_set()
            return
        grid.hide_tip()
        grid.grid_remove()
        self.grid_sb.grid_remove()
        for w in (self.tree, self.vsb, self.hsb):
            w.grid()
        if mode == "icontable":
            px = self.icon_px()
            ttk.Style(self).configure("Icon.Treeview", rowheight=px + 8)
            self.tree.configure(style="Icon.Treeview", show="tree headings")
            self.tree.column("#0", width=px + 28, minwidth=px + 28, stretch=False)
        else:
            self.tree.configure(style="Treeview", show="headings")
        self.update_row_icons()
        self.update_idletasks()
        self.tree.yview_moveto(top)

    def photo(self, it, size, step, state, tunnel, flag=""):
        data = self.icons.get(it.get("icon"), it.get("target"), size)
        kind = 2 if data else 0
        if not data:                                          # تا آماده شدن این اندازه، همان آیکون با تغییر اندازه (نه حرف جایگزین)
            data = self.icons.stand_in(it.get("icon"), it.get("target"), size)
            kind = 1 if data else 0
        key = (it.get("icon") or "", it.get("target") or "", None if data else it.get("name"),
               size, step, state, tunnel, kind, flag)
        img = self._photos.get(key)
        if img is None:
            bgra = compose_icon(data or fallback_bgra(size, it.get("name", "")), size, step, state, tunnel, flag)
            img = tk.PhotoImage(master=self, data=base64.b64encode(rgba_png(size, size, bgra)))
            self._photos[key] = img
            while len(self._photos) > max(600, 2 * len(self.items)):
                self._photos.popitem(last=False)
        else:
            self._photos.move_to_end(key)
        return img

    def flag_cc(self, it):
        """کد کشور اکانتی که برنامه از آن تونل می‌شود ("" = نامعلوم/Manual). Auto = اکانتِ با بهترین delay در گروه."""
        ref = self.tunnel_ref(it)
        if not ref or ref == "manual":
            return ""
        data = self.tstore.data
        acc = None
        if str(ref).startswith(GROUP_PREFIX):
            g = find_group(data, ref)
            ok = [a for a in (group_members(data, g) if g else []) if (a.get("delay_ms") or 0) > 0]
            acc = min(ok, key=lambda a: a["delay_ms"]) if ok else None
        else:
            acc = next((a for a in data.get("accounts", []) if a.get("id") == ref), None)
        geo = account_geo(acc) if acc else None
        return (geo or {}).get("cc", "")

    def icon_view_state(self, it, size):
        """-> (PhotoImage, وضعیت نمایشی, متن زمان)"""
        now = time.time()
        iid = it["id"]
        state = self.states.get(iid, "idle")
        if self._pulse.get(iid, 0) > now and state != "running" and int(now) % 2 == 0:
            state = "done"
        step = cooldown_step(self.cooldown_fraction(it)) if state in ("cooldown", "soon") else 0
        ref = self.tunnel_ref(it)
        flag = self.flag_cc(it) if (ref and self.settings.get("icon_flag", True)) else ""
        img = self.photo(it, size, step, state, bool(ref), flag)
        text = ""
        if self.settings.get("icon_time", True):
            if state == "running" and it.get("run_start"):
                text = fmt(now - it["run_start"])
            elif state in ("cooldown", "soon"):
                text = fmt(self.cooldown_left(it))
        return img, state, text

    def item_tooltip(self, it):
        state = self.states.get(it["id"], "idle")
        lines = [it.get("name", ""), LABELS.get(state, state), "Target: " + it.get("target", "")]
        if it.get("start_in"):
            lines.append("Start in: " + it["start_in"])
        if it.get("notes"):
            lines.append("Notes: " + it["notes"])
        lines.append("Cooldown length: " + fmt(self.cd_sec(it)))
        if self.cfs_is_claude(it):                              # CF3 (386)
            lines.append(fa_text("File access") + ": " + self.cfs_state(it))
        if state == "running" and it.get("run_start"):
            lines.append("Running for: " + fmt(time.time() - it["run_start"]))
        if self.cooldown_left(it) > 0:
            lines.append("Cooldown left: " + fmt(self.cooldown_left(it)))
        if self.tunnel_ref(it):
            lines.append("Tunnel: " + self.tunnel_label(it))
            if str(self.tunnel_ref(it)).startswith(CHAIN_PREFIX):     # CH9
                c = find_chain(self.tstore.data, self.tunnel_ref(it))
                n, why = self.chain_break(c) if c else (0, "")
                if n:
                    lines.append("\u26d4 " + fa_text("Blocked at hop {0}: {1}").format(n, fa_text(why)))
            if self.proxy_also(it):                                  # U28
                lines.append("Also proxy: 127.0.0.1:%s" % (self.inst_port(it) or "?"))
        elif not it.get("tunnel") and it.get("proxy") != "off" and self.settings.get("default_is_account"):     # Y1: Default بدون اکانت پیش‌فرض بی‌صدا «آزاد» نمی‌ماند
            lines.append("No default account -> direct")
        return mask_secret("\n".join(lines))

    def update_row_icons(self):
        if self.settings.get("view_mode") != "icontable":
            return
        size = self.icon_px()
        for it in self.items:
            iid = it["id"]
            if self.tree.exists(iid):
                img = self.icon_view_state(it, size)[0]
                if self._row_img.get(iid) != str(img):
                    self._row_img[iid] = str(img)
                    self.tree.item(iid, image=img)

    def view_refresh(self):
        if not self.grid_view:
            return
        if self.settings.get("view_mode") == "icons":
            self.grid_view.redraw()
        else:
            self.update_row_icons()

    def icons_ready(self):
        if not self._icons_job:      # چند آیکون پشت‌سرهم = یک بار رسم
            self._icons_job = self.after(100, self._icons_redraw)

    def _icons_redraw(self):
        self._icons_job = None
        self.view_refresh()

    def install_drop(self):
        try:
            self.drop = DropHook(self, self.on_drop)
            self.drop.hook()
            self.drop_ok = True
        except Exception:
            self.drop_ok = False
        if IS_WIN:      # WR1: تغییر اندازه با کادر خط‌چین
            try:
                self.resize_hook = ResizeHook(self)
                self.resize_hook.hook()
            except Exception:
                self.resize_hook = None

    def apply_options(self):
        self.settings["topmost"] = bool(self.o_top.get())
        self.settings["beep"] = bool(self.o_beep.get())
        self.settings["auto_cooldown"] = bool(self.o_autocd.get())
        self.attributes("-topmost", self.o_top.get())
        self.save_soon()

    # ---------- selection ----------
    def edit_tags(self):
        """9C.4: تگ‌های برنامه‌ی انتخاب‌شده (با ویرگول جدا می‌شوند)."""
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        items = self.selected_items()
        if not items:
            return
        many = len(items) > 1     # گروهی: تگ‌ها اضافه می‌شوند، چیزی پاک نمی‌شود
        prompt = fa_text('Tags to add to {0} programs:').format(len(items)) if many else fa_text('Tags (separate with commas):')
        text = self.ask_text("Tags", prompt, "" if many else ", ".join(items[0].get("tags", [])))
        if text is None:
            return
        for it in items:
            tags = {}
            old = it.get("tags", []) if many else []
            for t in old + re.split(r"[,،]", text):
                if t.strip():
                    tags.setdefault(t.strip().casefold(), t.strip())
            it["tags"] = list(tags.values())
        self.save()
        self.log(f"tags: {len(items)} program(s) updated")
        if getattr(self, "tag_filter", ""):
            self.apply_tag_filter()
            self.grid_view.request()

    def bulk_dialog(self):
        """9C.4: ویرایش گروهی (Cooldown / Run as / Local direct / Icon) روی برنامه‌های انتخاب‌شده."""
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        items = self.selected_items()
        if not items:
            self.flash(fa_text('First select a row (or several rows with Ctrl/Shift)'))
            return
        KEEP = "(keep)"
        dlg = tk.Toplevel(self)
        dlg.title(f"Bulk edit - {len(items)} program(s)")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, justify="left", foreground="#666666", wraplength=480,
                  text=fa_text('Only fields you change from (keep) are applied to all selected programs.')).pack(anchor="w")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(8, 2))
        ttk.Label(row, text="Cooldown (h)", width=16).pack(side="left")
        v_cd = tk.StringVar(value=KEEP)
        EditEntry(row, v_cd, width=12).pack(side="left")
        ttk.Label(row, text=fa_text('Hours; default = default duration'), foreground="#666666").pack(side="left", padx=6)
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Run as", width=16).pack(side="left")
        v_run = tk.StringVar(value=KEEP)
        ttk.Combobox(row, textvariable=v_run, state="readonly", width=30,
                     values=[KEEP] + [lb for lb, _m in ADV_RUN_AS]).pack(side="left")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Local direct", width=16).pack(side="left")
        v_loc = tk.StringVar(value=KEEP)
        ttk.Combobox(row, textvariable=v_loc, state="readonly", width=30,
                     values=[KEEP, "On (local/LAN direct)", "Off (local goes to tunnel)"]).pack(side="left")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Icon", width=16).pack(side="left")
        v_icon = tk.StringVar(value=KEEP)
        EditEntry(row, v_icon, width=38).pack(side="left")
        ttk.Label(frm, justify="left", foreground="#666666", wraplength=480,
                  text=fa_text('Icon: exe/ico path; auto = automatic icon.')).pack(anchor="w")

        def ok(_=None):
            ch = {}
            cd = v_cd.get().strip()
            if cd and cd != KEEP:
                if cd.casefold() in ("default", "auto"):
                    ch["cooldown_h"] = None
                else:
                    try:
                        h = float(cd.replace(",", "."))
                    except ValueError:
                        h = 0
                    if not 0 < h <= 24 * 30:
                        messagebox.showerror("Bulk edit", fa_text('Invalid cooldown (hours, e.g. 2 or 1.5).'), parent=dlg)
                        return
                    ch["cooldown_h"] = h
            if v_run.get() != KEEP:
                ch["run_as"] = next(m for lb, m in ADV_RUN_AS if lb == v_run.get())
            if v_loc.get() != KEEP:
                ch["local_direct"] = v_loc.get().startswith("On")
            ic = v_icon.get().strip()
            if ic and ic != KEEP:
                ch["icon"] = "" if ic.casefold() == "auto" else ic
            if not ch:
                dlg.destroy()
                return
            if ch.get("run_as") == "normal" and any(str(i.get("target", "")).lower().endswith((".lnk", ".url"))
                                                       for i in items):
                if not messagebox.askyesno("Bulk edit", fa_text('Normal user does not work for .lnk/.url; continue?'),
                                           parent=dlg):
                    return
            n = bulk_apply(items, ch)
            dlg.destroy()
            self.save()
            self.log(f"bulk edit: {n}/{len(items)} program(s) changed ({', '.join(sorted(ch))})")
            self.flash(fa_text('Bulk edit: {0} programs changed').format(n))
            self.update_rows()
            if "local_direct" in ch and self.tunnel_live and self.core.running():
                try:
                    self.tunnel_sync()
                except (ProxyError, CoreError, OSError) as e:
                    self.log(f"bulk edit: tunnel_sync failed: {e}")
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Apply", command=ok).pack(side="right")
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 540)
        self._modal(dlg)

    def find_program(self):
        """جستجو در نام/Target/Start in/Notes/تگ؛ تکرار همان عبارت = مورد بعدی."""
        q = self.ask_text("Find program", fa_text('Name, path or part of the description:'), getattr(self, "_find_q", ""))
        if not q or not q.strip():
            return
        self._find_q = q
        q = q.strip().casefold()
        hits = [i["id"] for i in self.items
                if any(q in str(i.get(k) or "").casefold() for k in ("name", "target", "start_in", "notes"))
                or any(q in t.casefold() for t in i.get("tags", []))]
        if not hits:
            messagebox.showinfo("Find program", fa_text('Nothing found.'), parent=self)
            return
        sel = self.tree.selection()
        cur = sel[0] if sel else None
        if getattr(self, "tag_filter", "") and any(h not in self.tree.get_children() for h in hits):
            self.set_tag_filter("")                  # نتیجه ممکن است مخفی باشد → فیلتر برداشته می‌شود
        iid = hits[(hits.index(cur) + 1) % len(hits)] if cur in hits else hits[0]
        self.select_tab("programs")
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)

    def get(self, iid):
        return next((i for i in self.items if i["id"] == iid), None)

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            return None
        cur = self.tree.focus()
        return self.get(cur if cur in sel else sel[0])

    def selected_items(self):
        """9C.4: چندانتخابی در همه‌ی نماها (مدل مشترک = انتخاب Treeview)."""
        return [i for i in map(self.get, self.tree.selection()) if i]

    # ---------- پنجره‌های کمکی ----------
    def _center(self, dlg, w=None):
        dlg.update_idletasks()
        w = w or dlg.winfo_reqwidth()
        h = dlg.winfo_reqheight()
        x, y = self.dialog_spot(w, h)                  # WP2: پنجره‌ی اصلی پنهان (Mini) = وسط صفحه
        dlg.geometry(f"{w}x{h}+{x}+{y}")

    def _modal(self, dlg, focus=None):
        try:
            dlg.wait_visibility()
            dlg.grab_set()
        except tk.TclError:
            pass
        if focus is not None:
            focus.focus_force()
            try:
                focus.select_range(0, "end")
            except Exception:
                pass
        self.wait_window(dlg)

    def ask_text(self, title, prompt, initial=""):
        """یه پنجره‌ی کوچیک برای گرفتن یه متن (با کپی/پیست درست در هر زبان). None = کنسل."""
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=prompt, justify="left").pack(anchor="w", pady=(0, 8))
        var = tk.StringVar(value=initial)
        e = EditEntry(frm, var, width=40)
        e.pack(fill="x")
        res = {"v": None}

        def ok(_=None):
            res["v"] = var.get()
            dlg.destroy()

        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 460)
        self._modal(dlg, e)
        return res["v"]

    def ask_timer(self, kind):
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        it = self.selected()
        if not it:
            return
        now = time.time()
        if kind == "run":
            init = fmt(now - it["run_start"]) if self.states.get(it["id"]) == "running" and it["run_start"] else ""
            title = "Running for"
        else:
            left = self.cooldown_left(it)
            init = fmt(left) if left > 0 else ""
            title = "Cooldown left"
        txt = self.ask_text(title, fa_text('Example: 90 (minutes) · 1:30 (hours:minutes) · 1:30:00 · 1h30m · 45s\nEmpty = clear'), init)
        if txt is not None:
            self.commit_cell(it["id"], "elapsed" if kind == "run" else "cooldown", txt)

    # ---------- Add / Edit ----------
    def add_item(self):
        self.open_editor(None)

    def edit_item(self):
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        it = self.selected()
        if it:
            self.open_editor(it)
        else:
            self.flash(fa_text('First select a row'))

    def open_editor(self, it=None):
        new = it is None
        dlg = tk.Toplevel(self)
        dlg.title("Add shortcut" if new else f"Edit  -  {it['name']}")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)

        now = time.time()
        run0 = cd0 = ""
        if it:
            if self.states.get(it["id"]) == "running" and it["run_start"]:
                run0 = fmt(now - it["run_start"])
            if self.cooldown_left(it) > 0:
                cd0 = fmt(self.cooldown_left(it))
        h0 = it.get("cooldown_h") if it else None
        v = {"name": tk.StringVar(value=it["name"] if it else ""),
             "target": tk.StringVar(value=it["target"] if it else ""),
             "start_in": tk.StringVar(value=it["start_in"] if it else ""),
             "process": tk.StringVar(value=it.get("process", "") if it else ""),
             "notes": tk.StringVar(value=it.get("notes", "") if it else ""),
             "hotkey": tk.StringVar(value=it.get("hotkey", "") if it else ""),
             "cdh": tk.StringVar(value=("%g" % h0) if h0 else ""),
             "run": tk.StringVar(value=run0), "cd": tk.StringVar(value=cd0)}
        mode0 = it.get("proxy", "") if it else ""
        v_proxy = tk.StringVar(value=next(l for l, m in PROXY_MODES if m == mode0))
        v_local = tk.BooleanVar(value=it.get("local_direct", True) if it else True)
        v_strict = tk.BooleanVar(value=it.get("strict", False) if it else False)
        v_also = tk.BooleanVar(value=it.get("also_proxy", False) if it else False)      # U28
        v_extra = tk.StringVar(value=it.get("direct_extra", "") if it else "")
        choices = self.tunnel_choices()
        cur_t = it.get("tunnel", "") if it else ""
        v_tun = tk.StringVar(value=next((l for l, m in choices if m == cur_t), choices[0][0]))

        def browse(key, kind):
            if kind == "file":
                pth = filedialog.askopenfilename(parent=dlg)
                if pth:
                    v[key].set(os.path.normpath(pth))
                    if not v["start_in"].get():
                        v["start_in"].set(os.path.dirname(os.path.normpath(pth)))
            else:
                pth = filedialog.askdirectory(parent=dlg)
                if pth:
                    v[key].set(os.path.normpath(pth))

        v_icon = tk.StringVar(value=it.get("icon", "") if it else "")
        gray = "#666666"
        ents = {}
        r = 0

        def hint(text):
            nonlocal r
            ttk.Label(frm, foreground=gray, wraplength=560, justify="left", text=text).grid(
                row=r, column=1, columnspan=2, sticky="w", pady=(0, 4))
            r += 1

        for key, lbl, br in [("name", "Name", None), ("target", "Target", "file"),
                             ("start_in", "Start in", "dir"), ("process", "Process", None),
                             ("notes", "Notes", None), ("hotkey", "Hotkey", None)]:
            ttk.Label(frm, text=lbl).grid(row=r, column=0, sticky="w", padx=(0, 8), pady=4)
            e = EditEntry(frm, v[key])
            e.grid(row=r, column=1, sticky="ew", pady=4)
            ents[key] = e
            if br:
                ttk.Button(frm, text="...", width=3,
                           command=lambda k=key, b=br: browse(k, b)).grid(row=r, column=2, padx=(6, 0))
            r += 1
            if key == "target":
                hint(fa_text('Optional: in Target you can write {proxy_url} / {proxy} / {proxy_host} / {proxy_port}; when a proxy is active for this program they are replaced with real values.'))
            elif key == "hotkey":
                hint(fa_text('Global hotkey (optional), e.g. Ctrl+Alt+F1: press once = Start; if running = Kill. Empty = none.'))
            elif key == "process":
                hint(fa_text('Process (optional): exe name or full path, separate several with commas. Empty = automatic from Target. Needed to detect and Kill programs opened through a launcher/Store.'))

        ttk.Label(frm, text="Icon").grid(row=r, column=0, sticky="w", padx=(0, 8), pady=4)
        EditEntry(frm, v_icon).grid(row=r, column=1, sticky="ew", pady=4)
        ib = ttk.Frame(frm)
        ib.grid(row=r, column=2, padx=(6, 0))
        preview = ttk.Label(ib)

        def pick_icon():
            pth = filedialog.askopenfilename(parent=dlg, filetypes=[("Icons & programs", "*.ico *.exe *.dll *.lnk"),
                                                                    ("All files", "*.*")])
            if pth:
                v_icon.set(os.path.normpath(pth))

        def show_preview():
            if not preview.winfo_exists():
                return
            data = self.icons.get(v_icon.get().strip(), v["target"].get().strip(), 32)
            bgra = data or fallback_bgra(32, v["name"].get())
            img = tk.PhotoImage(master=dlg, data=base64.b64encode(rgba_png(32, 32, bgra)))
            preview.configure(image=img)
            preview.image = img
            dlg.after(700, show_preview)

        ttk.Button(ib, text="...", width=3, command=pick_icon).pack(side="left")
        ttk.Button(ib, text="Reset", width=6, command=lambda: v_icon.set("")).pack(side="left", padx=3)
        preview.pack(side="left")
        show_preview()
        r += 1
        hint(fa_text('Empty = automatic from Target. You can give an ico/exe/dll file (for dll/exe: path,number).'))

        ttk.Separator(frm, orient="horizontal").grid(row=r, column=0, columnspan=3, sticky="ew", pady=8)
        r += 1
        ttk.Label(frm, text="Tunnel account").grid(row=r, column=0, sticky="w", padx=(0, 8), pady=4)
        cb_tun = ttk.Combobox(frm, textvariable=v_tun, values=[l for l, _ in choices], state="readonly", width=40)
        cb_tun.grid(row=r, column=1, sticky="w", pady=4)
        self.help_attach(cb_tun, "col:tunnel")                                                    # Y10
        r += 1
        cb_iso, v_iso = None, None                            # پروفایل جدای مرورگر؛ در بخش اصلی دیالوگ
        if it and self.iso_exe(it):
            for en, fa in (("Separate browser profile for this tunnel account (sign in again)",
                            "پروفایل جدای مرورگر برای این اکانت تونل (ورود دوباره)"),
                           ("This shortcut will use its own copy of the browser profile and you will have to sign in again in it. Close the browser before the next Start. Turn on?",
                            "این شورتکات نسخه‌ی جدای خودش از پروفایل مرورگر را می‌گیرد و باید دوباره در آن وارد حساب شوید. پیش از اجرای بعدی مرورگر را ببندید. روشن شود؟")):
                FA_UI.setdefault(en, fa)
                FA_REV.setdefault(FA_UI[en], en)
            sp0 = it.get("special")
            v_iso = tk.BooleanVar(value=bool((sp0.get("opts") or {}).get("isolated", True)) if isinstance(sp0, dict) else False)

            def iso_warn():
                if v_iso.get() and not messagebox.askokcancel(
                        "Edit", fa_text('This shortcut will use its own copy of the browser profile and you will have to sign in again in it. Close the browser before the next Start. Turn on?'),
                        icon="warning", parent=dlg):
                    v_iso.set(False)
            cb_iso = ttk.Checkbutton(frm, variable=v_iso, command=iso_warn,
                                     text="Separate browser profile for this tunnel account (sign in again)")
            cb_iso.grid(row=r, column=1, columnspan=2, sticky="w", pady=2)
            r += 1
        quick_picked, quick_changes, quick_row = {}, {}, None          # قانون‌های آماده (374): با OK اعمال می‌شوند
        if self.ui_advanced():
            quick_row = ttk.Menubutton(frm, text="Ready rules for this program")

            def quick_pick(title, preset, on):
                quick_picked[title] = on
                quick_changes[title] = (preset, on)
            quick_row["menu"] = self.quick_menu(quick_row, lambda: [it] if it else [], quick_pick, quick_picked)
            quick_row.grid(row=r, column=1, sticky="w", pady=4)
            r += 1
        adv_ui = self.ui_advanced()                           # Y3: در Simple این سه مورد نمایش داده نمی‌شوند (مقدار ذخیره‌شده دست‌خورده می‌ماند)
        if adv_ui:
            cb_strict = ttk.Checkbutton(frm, variable=v_strict, text=fa_text('Tunnel only: never allow direct internet'))
            cb_strict.grid(row=r, column=1, columnspan=2, sticky="w", pady=2)
            self.help_attach(cb_strict, "guard")                                                  # Y10
            r += 1
            cb_also = ttk.Checkbutton(frm, variable=v_also, text="Also use proxy")
            cb_also.grid(row=r, column=1, columnspan=2, sticky="w", pady=2)
            self.help_attach(cb_also, "set:alsoproxy")                                            # Y10
            r += 1
        (hint if adv_ui else (lambda _t: None))(fa_text("Besides the tunnel, this program also gets a local proxy (127.0.0.1 with its own port that goes only to this program's account): ordinary programs through HTTP_PROXY / HTTPS_PROXY / ALL_PROXY, Chromium browsers (Chrome, Edge, Brave, ...) through --proxy-server. The tunnel rule stays, so a program that ignores the proxy still goes through the tunnel. Local traffic stays direct per Local direct. Programs like Telegram / Firefox read the proxy from their own settings. Applies on the next Start (turning it on/off restarts the core once). Needs a tunnel account."))
        ttk.Checkbutton(frm, variable=v_local, text="Local / LAN traffic stays direct (e.g. local MCP servers)").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=2)
        r += 1
        ttk.Label(frm, text="Extra direct").grid(row=r, column=0, sticky="w", padx=(0, 8), pady=4)
        EditEntry(frm, v_extra).grid(row=r, column=1, sticky="ew", pady=4)
        r += 1
        hint(fa_text('Built-in tunnel only: IP / CIDR / domain / :port to connect directly, separated by commas.'))
        v_nocd = tk.BooleanVar(value=bool(it and it.get("no_cooldown")))           # CD1
        ttk.Checkbutton(frm, variable=v_nocd, text="No cooldown").grid(row=r, column=1, columnspan=2, sticky="w", pady=2)
        r += 1
        for key, lbl, w in [("cdh", "Cooldown length (h)", 16), ("run", "Running for", 16),
                            ("cd", "Cooldown left", 16)]:
            ttk.Label(frm, text=lbl).grid(row=r, column=0, sticky="w", padx=(0, 8), pady=4)
            e = EditEntry(frm, v[key], width=w)
            e.grid(row=r, column=1, sticky="w", pady=4)
            ents[key] = e
            r += 1
        hint(fa_text('Time examples: 90 (minutes) · 1:30 (hours:minutes) · 1:30:00 · 1h30m · 45s  |  Empty Cooldown length = 5 hours  |  Empty Running for / Cooldown left = clear'))

        def ok(_=None):
            t = v["cdh"].get().strip().translate(_DIGITS).replace(",", ".").replace("٫", ".")
            cdh = None
            if t:
                try:
                    cdh = float(t)
                    if cdh <= 0:
                        raise ValueError
                except ValueError:
                    messagebox.showerror("Edit", fa_text('Invalid cooldown length (must be a positive number of hours).'),
                                         parent=dlg)
                    return
            timers = {}
            for key, init in (("run", run0), ("cd", cd0)):
                txt = v[key].get().strip()
                if txt == init:
                    continue
                secs = parse_duration(txt) if txt else 0
                if secs is None:
                    messagebox.showerror("Edit", fa_text('Invalid time (e.g. 1:30:00 or 90 or 1h30m)'), parent=dlg)
                    return
                timers[key] = (bool(txt), secs)

            hk_txt = v["hotkey"].get().strip()
            if hk_txt:
                hk_p = parse_hotkey(hk_txt)
                if hk_p is None:
                    messagebox.showerror("Edit", fa_text('Invalid hotkey (e.g. Ctrl+Alt+F1; at least one of Ctrl/Alt/Win).'), parent=dlg)
                    return
                hk_txt = format_hotkey(*hk_p)
                clash = next((o["name"] for o in self.items if o is not it and str(o.get("hotkey") or "").strip()
                              and parse_hotkey(o["hotkey"]) == hk_p), None)
                if clash:
                    messagebox.showerror("Edit", fa_text('This hotkey is already assigned to "{0}".').format(clash), parent=dlg)
                    return
            name = v["name"].get().strip()
            target = v["target"].get().strip()
            start_in = v["start_in"].get().strip()
            if not new and not self.confirm_unguard(it, dict(choices)[v_tun.get()], dict(PROXY_MODES)[v_proxy.get()], dlg):
                return
            if new:
                item = self.new_item(target, start_in, name or None)
            else:
                item = it
                item["name"] = name or item["name"]
                item["target"] = target
                item["start_in"] = start_in
            item["icon"] = v_icon.get().strip()
            item["process"] = v["process"].get().strip()
            item["notes"] = v["notes"].get().strip()
            item["hotkey"] = hk_txt
            item["proxy"] = dict(PROXY_MODES)[v_proxy.get()]
            old_tun = item.get("tunnel", "")
            item["tunnel"] = dict(choices)[v_tun.get()]
            item["local_direct"] = bool(v_local.get())
            item["also_proxy"] = bool(v_also.get())            # U28
            item["direct_extra"] = v_extra.get().strip()
            self.lock_from_editor(item, bool(v_strict.get()))
            if cdh:
                item["cooldown_h"] = cdh
                item.pop("no_cooldown", None)
            else:
                item.pop("cooldown_h", None)
            if "run" in timers:
                has, secs = timers["run"]
                self.set_run(item, secs) if has else self.clear_run(item)
            if "cd" in timers:
                self.set_cooldown(item, timers["cd"][1])
            if v_nocd.get():                                    # CD1: تیک بر مدت کول‌داون مقدم است
                item["no_cooldown"] = True
                item["cooldown_until"] = 0
            else:
                item.pop("no_cooldown", None)
            dlg.destroy()
            if new:
                self.ask_isolate([item])
            elif v_iso is not None and (v_iso.get() or isinstance(item.get("special"), dict)):
                self.set_iso(item, v_iso.get())
            self.save()
            if quick_changes:
                self.quick_set([item], list(quick_changes.values()))
            if (new and not self.iso_exe(item)) or (not new and old_tun != item["tunnel"]):
                self.same_exe_check([item])                     # TT1 (340)
            if new:
                self.refresh_tree(select=item["id"])
            else:
                for col in ("name", "target", "start_in", "notes"):
                    self.tree.set(item["id"], col, item.get(col, ""))
                self.update_rows()

        bf = ttk.Frame(dlg, padding=(12, 0, 12, 12))              # U3: دکمه‌ها ثابت پایین، همیشه دیده می‌شوند
        bf.pack(side="bottom", fill="x", before=frm)
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")

        # U5: فقط نام/مقصد/پوشه/تونل دیده می‌شود؛ بقیه در بخش بازشونده (پیش‌فرض بسته)
        basic = {int(w.grid_info()["row"]) for w in (ents["name"], ents["target"], ents["start_in"], cb_tun, cb_iso, quick_row) if w}
        extra = [w for w in frm.grid_slaves() if int(w.grid_info()["row"]) not in basic]
        for w in extra:
            w.grid_remove()
        shown = [False]

        def more():
            shown[0] = not shown[0]
            for w in extra:
                w.grid() if shown[0] else w.grid_remove()
            more_btn.configure(text="Fewer options \u25b4" if shown[0] else "More options \u25be")
            self.dialog_resize(dlg, frm, bf)
        more_btn = ttk.Button(bf, text="More options \u25be", command=more)
        more_btn.pack(side="left")
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 700)
        self._modal(dlg, ents["target"] if new else ents["name"])

    def lock_from_editor(self, it, want):
        """تیک «فقط تونل»: همون لحظه قفل/باز می‌کنه. اگه قفل نشد، تیک می‌مونه و Start تا رفع مشکل اجرا نمی‌کنه."""
        if not want:
            if self.lock_remove(it):
                it["strict"] = False
            else:
                messagebox.showerror("Tunnel only", fa_text('The lock was not removed; run the manager as Administrator.'))
            return
        it["strict"] = True
        try:
            self.lock_apply(it)
            if self.tunnel_live and self.core.running():
                self.tunnel_sync()
        except ProxyError as e:
            messagebox.showwarning("Tunnel only", fa_text('{0}\n\nThe program is not fully locked yet.').format(e))

    def set_run(self, it, secs):
        """از الان به بعد، برنامه 'secs' ثانیه است که Running حساب بشه."""
        it["run_start"] = time.time() - secs
        it["run_manual"] = True
        it["cooldown_until"] = 0
        self.save_soon()
        self.update_rows()

    def set_cooldown(self, it, secs):
        it["cooldown_until"] = time.time() + secs if secs > 0 else 0
        it["cooldown_total"] = max(0, secs)      # 9B.5: برای نوار کول‌داون
        if secs > 0:
            it["run_start"] = 0
            it["run_manual"] = False
        self.save_soon()
        self.update_rows()

    def clear_run(self, it):
        it["run_start"] = 0
        it["run_manual"] = False
        self.save_soon()
        self.update_rows()

