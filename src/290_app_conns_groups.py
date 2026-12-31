    # ---------- 7.10 / 7.11: اتصال‌های زنده و لاگ هسته ----------
    CONN_COLS = (("host", "Host", 230), ("port", "Port", 55), ("net", "Net", 45), ("proc", "Process", 150), ("rule", "Rule", 190),
                 ("chain", "Outbound", 170), ("up", "Upload", 80), ("down", "Download", 80), ("time", "Duration", 80))

    # ---------- TB1/TB2/TB6: مرتب‌سازی، جستجو و باز/بستن همه در جدول‌ها ----------
    DEFAULT_SETTINGS.setdefault("sub_sort", ["", False])
    DEFAULT_SETTINGS.setdefault("sub_open", [])
    FA_UI.setdefault("Expand / collapse all", "باز و بستن همه")

    @staticmethod
    def tbl_sorted(rows, key, rev):
        """عددی‌ها عددی، متن‌ها الفبایی؛ خالی و «-» همیشه آخر."""
        def norm(v):
            s = str(v).split(" / ")[0].strip()
            if s.endswith(" ms"):
                s = s[:-3]
            try:
                return (0, float(s), "")
            except ValueError:
                return (1, 0.0, s.lower())
        full = [r for r in rows if str(key(r)) not in ("", "-")]
        empty = [r for r in rows if str(key(r)) in ("", "-")]
        return sorted(full, key=lambda r: norm(key(r)), reverse=rev) + empty

    def sub_sort_by(self, col):
        old, rev = self.settings.get("sub_sort") or ["", False]
        self.settings["sub_sort"] = [col, (not rev) if old == col else False]
        self.save_soon()
        self.subs_refresh()

    def sub_toggle_all(self):
        with self.tstore.lock:
            every = {s["id"] for s in self.tstore.data["subs"]}
        opened = set(self.settings.get("sub_open") or [])
        self.settings["sub_open"] = [] if every <= opened else sorted(every)
        self.save_soon()
        self.subs_refresh()

    def conn_sort_by(self, col):
        old, rev = getattr(self, "_conn_sort", ("", False))
        self._conn_sort = (col, (not rev) if old == col else False)
        self.conn_reorder()

    def conn_reorder(self):
        col, rev = getattr(self, "_conn_sort", ("", False))
        if not col:
            return
        tv, raw = self.conn_tree, getattr(self, "_conn_raw", {})
        i = [c[0] for c in self.CONN_COLS].index(col)

        def key(cid):
            if col in ("up", "down", "time"):
                return raw.get(cid, {}).get(col, "")
            return tv.item(cid, "values")[i]
        for pos, cid in enumerate(self.tbl_sorted(list(tv.get_children()), key, rev)):
            tv.move(cid, "", pos)

    # ---------- TB8: عرض و نمایش ستون‌ها (subs / conn / tr) ----------
    DEFAULT_SETTINGS.setdefault("tbl_widths", {})
    DEFAULT_SETTINGS.setdefault("tbl_hidden", {})

    def tbl_columns(self, tv, tid, cols, fixed=(), menu=True):
        ids = [c[0] for c in cols]
        shown = [str(c) for c in tv["displaycolumns"]]
        base = ids if shown == ["#all"] else shown
        self.__dict__.setdefault("_tbl", {})[tid] = (tv, cols, base, tuple(fixed))
        saved = (self.settings.get("tbl_widths") or {}).get(tid) or {}
        for c, w in saved.items():
            if (c in ids or c == "#0") and isinstance(w, int):
                tv.column(c, width=max(30, min(2000, w)))
        self.tbl_apply(tid)
        start = {}

        def widths():
            return {c: int(tv.column(c, "width")) for c in ids + ["#0"]}

        def press(_e):
            start.clear()
            start.update(widths())

        def release(_e):
            changed = {c: w for c, w in widths().items() if start and start.get(c) != w}
            if changed:
                every = dict(self.settings.get("tbl_widths") or {})
                every[tid] = {**(every.get(tid) or {}), **changed}
                self.settings["tbl_widths"] = every
                self.save_soon()
        tv.bind("<ButtonPress-1>", press, add="+")
        tv.bind("<ButtonRelease-1>", release, add="+")
        if menu:
            tv.bind("<Button-3>", lambda e: self.tbl_column_menu(e, tid), add="+")

    def tbl_apply(self, tid):
        tv, _cols, base, fixed = self._tbl[tid]
        hidden = set((self.settings.get("tbl_hidden") or {}).get(tid) or []) - set(fixed)
        tv["displaycolumns"] = [c for c in base if c not in hidden]

    def tbl_column_menu(self, e, tid, first=None):
        """راست‌کلیک روی سربرگ = مخفی/نمایش ستون‌ها؛ first = (عنوان، دستور) بالای منو."""
        tv, cols, base, fixed = self._tbl[tid]
        if tv.identify_region(e.x, e.y) != "heading":
            return
        hidden = set((self.settings.get("tbl_hidden") or {}).get(tid) or [])

        def toggle(c):
            every = dict(self.settings.get("tbl_hidden") or {})
            every[tid] = sorted(hidden ^ {c})
            self.settings["tbl_hidden"] = every
            self.tbl_apply(tid)
            self.save_soon()
        m = tk.Menu(self, tearoff=0)
        if first:
            m.add_command(label=first[0], command=first[1])
            m.add_separator()
        for cid, title, _w in cols:
            if cid in base and cid not in fixed:
                m.add_command(label=("   " if cid in hidden else "✓ ") + title, command=lambda c=cid: toggle(c))
        m.tk_popup(e.x_root, e.y_root)

    def tbl_find(self):
        """Ctrl+F: کادر جستجوی همان تب."""
        tab, box = self.current_tab(), None
        if tab == "programs":
            self.find_program()
            return
        if tab == "traffic":
            box = getattr(self, "tr_q_entry", None)
        elif tab == "tunnel":
            i = self.tun_nb.index(self.tun_nb.select())
            box = getattr(self, {0: "acc_q_entry", 1: "sub_q_entry"}.get(i, ""), None)
        if box is not None:
            box.focus_set()
            box.select_range(0, "end")

    # ---------- RQ7: «اتصال‌ها» و «لاگ اتصال» پنجره‌ی جدا (از منوی بالا) ----------
    FA_UI.setdefault("Connections", "اتصال‌ها")
    FA_UI.setdefault("Connection log", "لاگ اتصال")

    def live_window(self, title, size, entry):
        """پنجره یک بار ساخته و پنهان می‌شود تا ویجت‌ها همیشه موجود باشند؛ بستن = پنهان شدن."""
        w = tk.Toplevel(self)
        w.withdraw()
        w.title(title)
        w.geometry(size)
        w.minsize(560, 320)
        w.protocol("WM_DELETE_WINDOW", w.withdraw)
        w.bind("<Escape>", lambda e: w.withdraw())

        def find(e):
            box = getattr(self, entry, None)
            if e.keycode == 70 and box is not None:      # Ctrl+F، مستقل از زبان کیبورد
                box.focus_set()
                box.select_range(0, "end")
        w.bind("<Control-KeyPress>", find)
        body = ttk.Frame(w, padding=6)
        body.pack(fill="both", expand=True)
        return w, body

    def live_show(self, which):
        w = getattr(self, "conn_win" if which == "conn" else "clog_win", None)
        if w is not None:
            w.deiconify()
            w.lift()
            w.focus_force()

    def build_live_page(self):
        self.conn_win, cp = self.live_window("Connections", "1000x520", "conn_q_entry")
        self.clog_win, lp = self.live_window("Connection log", "900x500", "clog_q_entry")

        bar = WrapBar(cp)
        bar.pack(fill="x", pady=4)
        g = bar.add_group()
        ttk.Label(g, text="Program:").pack(side="left")
        self.conn_app = tk.StringVar(value="All")
        self._conn_apps = {}
        ttk.Combobox(g, textvariable=self.conn_app, state="readonly", width=20,
                     postcommand=lambda: self.conn_fill_apps(g)).pack(side="left", padx=4)
        self._conn_box = g.pack_slaves()[-1]
        self.i18n_combo(self._conn_box, self.conn_app, ("All",), static=False)            # UI3-9
        g = bar.add_group()
        ttk.Label(g, text="Filter:").pack(side="left")
        self.conn_q = tk.StringVar()
        self.conn_q_entry = ttk.Entry(g, textvariable=self.conn_q, width=22)
        self.conn_q_entry.pack(side="left", padx=4)
        ttk.Button(bar.add_group(), text="Close selected", command=lambda: self.conn_close(False)).pack(side="left")
        ttk.Button(bar.add_group(), text="Close all", command=lambda: self.conn_close(True)).pack(side="left")
        self.conn_count_lbl = ttk.Label(bar.add_group(), text="")      # نام جدا از self.conn_lbl (نشانگر اتصال، 250/362)
        self.conn_count_lbl.pack(side="left")
        box = ttk.Frame(cp)
        box.pack(fill="both", expand=True)
        tv = self.conn_tree = ttk.Treeview(box, columns=[c[0] for c in self.CONN_COLS], show="headings", selectmode="extended")
        for cid, title, width in self.CONN_COLS:
            tv.heading(cid, text=title, command=lambda c=cid: self.conn_sort_by(c))
            tv.column(cid, width=width, minwidth=40, stretch=False)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        self.tbl_columns(tv, "conn", self.CONN_COLS, fixed=("host",))          # TB8
        self._conn_busy = False

        bar = WrapBar(lp)
        bar.pack(fill="x", pady=4)
        g = bar.add_group()
        ttk.Label(g, text="Level:").pack(side="left")
        self.clog_level = tk.StringVar(value="all")
        lv = ttk.Combobox(g, textvariable=self.clog_level, state="readonly", width=8, values=("all", "info", "warn", "error"))
        lv.pack(side="left", padx=4)
        self.i18n_combo(lv, self.clog_level, ("all", "info", "warn", "error"))        # UI3-9
        g = bar.add_group()
        ttk.Label(g, text="Search:").pack(side="left")
        self.clog_q = tk.StringVar()
        self.clog_q_entry = ttk.Entry(g, textvariable=self.clog_q, width=22)
        self.clog_q_entry.pack(side="left", padx=4)
        self.clog_pause = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar.add_group(), text="Pause", variable=self.clog_pause,
                        command=lambda: None if self.clog_pause.get() else self.clog_render()).pack(side="left")
        for text, cmd in (("Clear", self.clog_clear), ("Copy", self.clog_copy), ("Save...", self.clog_save)):
            ttk.Button(bar.add_group(), text=text, command=cmd).pack(side="left")
        box = ttk.Frame(lp)
        box.pack(fill="both", expand=True)
        txt = self.clog_text = tk.Text(box, wrap="none", height=10, state="disabled", font=("Consolas", 9))
        vsb = ttk.Scrollbar(box, orient="vertical", command=txt.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=txt.xview)
        txt.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        txt.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        txt.tag_configure("warn", foreground="#9a6b00")
        txt.tag_configure("error", foreground="#b3261e")
        self._clog_new = collections.deque(maxlen=5000)       # thread خوندن هسته اینجا می‌ریزه
        self._clog_all = collections.deque(maxlen=5000)
        self._clog_hooked = False
        lv.bind("<<ComboboxSelected>>", lambda e: self.clog_render())
        self.clog_q.trace_add("write", lambda *a: self.clog_render())
        self.after(700, self.clog_tick)
        self.after(1000, self.conn_log_tick)

    def conn_fill_apps(self, group):
        self._conn_apps = {it["name"]: it["id"] for it in self.items}
        self._conn_box.configure(values=[ui_word("All")] + list(self._conn_apps))

    def conn_log_tick(self):
        """هر ثانیه، فقط وقتی پنجره‌ی Connections باز است."""
        try:
            visible = bool(self.conn_win.winfo_viewable())
            if visible:
                if not self.core.running() or not self.core.clash:
                    self.conn_show([])
                    self.conn_count_lbl.config(text=fa_text('Core is off'))
                elif not self._conn_busy:
                    self._conn_busy = True

                    def done(ok, res):
                        self._conn_busy = False
                        if ok:
                            self.conn_show(res.get("connections") or [])
                        else:
                            self.conn_count_lbl.config(text=str(res)[:60])
                    self.run_bg(self.core.clash.connections, done)
        except Exception as e:
            self.log(f"connections view error: {type(e).__name__}: {e}")
        self.after(1000, self.conn_log_tick)

    def conn_show(self, conns):
        iid = self._conn_apps.get(self.conn_app.get())
        ents, owned = None, set()
        if iid:
            it = self.get(iid)
            ents = self.app_entries(it) if it else []
            for pid in self.owned.get(iid, {}):
                info = self.proc_info.get(pid)
                if info and info[1]:
                    owned.add(os.path.normcase(info[1]))
        q = self.conn_q.get().strip().lower()
        tv = self.conn_tree
        keep = []
        for c in conns:
            meta = c.get("metadata") or {}
            path = str(meta.get("processPath") or "")
            if ents is not None and not (path and (path_match(ents, path) or os.path.normcase(path) in owned)):
                continue
            row = (meta.get("host") or meta.get("destinationIP") or "?", meta.get("destinationPort", ""),
                   meta.get("network", ""), path.replace("/", "\\").rsplit("\\", 1)[-1], c.get("rule") or "",
                   " > ".join(str(t) for t in c.get("chains") or []), fmt_bytes(c.get("upload")),
                   fmt_bytes(c.get("download")), conn_age(c.get("start")))
            if q and q not in " ".join(map(str, row)).lower():
                continue
            cid = str(c.get("id"))
            keep.append(cid)
            try:                                     # TB1: کلید خام برای مرتب‌سازی (زمان: شروع تازه‌تر = کوتاه‌تر)
                self.__dict__.setdefault("_conn_raw", {})[cid] = {
                    "up": c.get("upload") or 0, "down": c.get("download") or 0,
                    "time": -(_conn_start_ts(c.get("start")) or 0)}
            except (TypeError, ValueError):
                pass
            if tv.exists(cid):
                tv.item(cid, values=row)
            else:
                tv.insert("", "end", iid=cid, values=row)
        gone = set(tv.get_children()) - set(keep)
        if gone:
            tv.delete(*gone)
            for cid in gone:
                getattr(self, "_conn_raw", {}).pop(cid, None)
        self.conn_reorder()
        self.conn_count_lbl.config(text=fa_text('{0} connections').format(len(keep)))
        self.conn_empty_hint(not keep)

    FA_UI.setdefault("{0} connections", "{0} اتصال")
    FA_UI.setdefault("No open connections", "اتصال بازی نیست")
    FA_UI.setdefault("Core is off. Connections show here after Start.",
                     "هسته خاموش است. اتصال‌ها بعد از شروع این‌جا دیده می‌شوند.")

    def conn_empty_hint(self, empty):
        """UI3-8: متن راهنما در جدول خالی اتصال‌ها."""
        lbl = getattr(self, "_conn_empty", None)
        if not empty:
            if lbl is not None:
                lbl.place_forget()
            return
        if lbl is None:
            lbl = self._conn_empty = ttk.Label(self.conn_tree, style="Dim.TLabel", justify="center", wraplength=520)
        text = "No open connections" if self.core.running() else "Core is off. Connections show here after Start."
        lbl.configure(text=fa_text(text))
        lbl.place(relx=0.5, rely=0.45, anchor="center")

    def conn_close(self, everything):
        clash = self.core.clash if self.core.running() else None
        ids = list(self.conn_tree.get_children() if everything else self.conn_tree.selection())
        if not clash or not ids:
            return
        filtered = ui_canon(self.conn_app.get()) != "All" or self.conn_q.get().strip()

        def job():
            if everything and not filtered:
                clash.close_all()
            else:
                for cid in ids:
                    clash.close_connection(cid)

        def done(ok, res):
            if not ok:
                self.conn_count_lbl.config(text=str(res)[:60])
        self.run_bg(job, done)

    def clog_match(self, line):
        want, q = ui_canon(self.clog_level.get()), self.clog_q.get().strip().lower()
        if want != "all" and LOG_RANK[log_level_of(line)] < LOG_RANK[want]:
            return False
        return not q or q in line.lower()

    def clog_append(self, lines):
        txt = self.clog_text
        at_end = txt.yview()[1] >= 0.999
        txt.configure(state="normal")
        for line in lines:
            lvl = log_level_of(line)
            txt.insert("end", line + "\n", (lvl,) if lvl in ("warn", "error") else ())
        extra = int(txt.index("end-1c").split(".")[0]) - 5001
        if extra > 0:
            txt.delete("1.0", f"{extra + 1}.0")
        txt.configure(state="disabled")
        if at_end:
            txt.see("end")

    def clog_render(self):
        self.clog_text.configure(state="normal")
        self.clog_text.delete("1.0", "end")
        self.clog_text.configure(state="disabled")
        self.clog_append([x for x in self._clog_all if self.clog_match(x)])
        self.clog_text.see("end")

    def clog_tick(self):
        try:
            if not self._clog_hooked:
                self._clog_new.extend(list(self.core.ring))
                self.core.listeners.append(self._clog_new.append)
                self._clog_hooked = True
            new = []
            while self._clog_new:
                new.append(self._clog_new.popleft())
            if new:
                self._clog_all.extend(new)
                if not self.clog_pause.get():
                    self.clog_append([x for x in new if self.clog_match(x)])
        except Exception as e:
            self.log(f"core log view error: {type(e).__name__}: {e}")
        self.after(500, self.clog_tick)

    def clog_clear(self):
        self._clog_all.clear()
        self.clog_render()

    def clog_copy(self):
        try:
            data = self.clog_text.get("sel.first", "sel.last")
        except tk.TclError:
            data = self.clog_text.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(data)

    def clog_save(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".log", initialfile="core-log.log",
                                            filetypes=(("Log", "*.log"), ("All files", "*.*")))
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.clog_text.get("1.0", "end-1c"))
            except OSError as e:
                messagebox.showerror("Save log", str(e), parent=self)

    # ---------- 7.8: گروه‌های Auto ----------
    def acc_groups(self):
        dlg = tk.Toplevel(self)
        FA_UI.setdefault("Auto groups and Failover", "گروه‌های خودکار و جایگزینی خودکار")
        dlg.title("Auto groups and Failover")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        lb = tk.Listbox(frm, height=10, width=24, exportselection=False)
        lb.grid(row=0, column=0, rowspan=6, sticky="ns", padx=(0, 10))
        picked = [a["id"] for a in self.acc_selected()]
        with self.tstore.lock:
            subs = {s["id"]: s["name"] for s in self.tstore.data["subs"]}
            sources = sorted({subs.get(a.get("sub_id")) or a.get("group") or "" for a in self.tstore.accounts} - {""})
        ALL, MEMBERS = "(all accounts)", "(chosen members)"
        v = {k: tk.StringVar() for k in ("name", "source", "interval_s", "tolerance_ms", "url", "mode")}
        state = {"members": [], "id": None, "primary": ""}
        for r, (k, lab) in enumerate((("name", "Name"), ("source", "Members from"), ("interval_s", "Test every (s, 10-1800)"),
                                      ("tolerance_ms", "Tolerance (ms)"), ("url", "Test URL"))):
            ttk.Label(frm, text=lab).grid(row=r, column=1, sticky="w", pady=3, padx=(0, 8))
            if k == "source":
                ttk.Combobox(frm, textvariable=v[k], state="readonly", width=38,
                             values=[ALL, MEMBERS] + sources).grid(row=r, column=2, sticky="w", pady=3)
            else:
                EditEntry(frm, v[k], width=40).grid(row=r, column=2, sticky="w", pady=3)
        ttk.Label(frm, text="Mode").grid(row=5, column=1, sticky="w", pady=3, padx=(0, 8))      # 9C.7
        mode_box = ttk.Combobox(frm, textvariable=v["mode"], state="readonly", width=38)
        mode_box.grid(row=5, column=2, sticky="w", pady=3)
        self.i18n_combo(mode_box, v["mode"], ("auto", "failover"))                    # UI3-9
        info = ttk.Label(frm, style="Dim.TLabel")                  # UI3-2
        info.grid(row=6, column=1, columnspan=2, sticky="w")

        def groups():
            return self.tstore.data["groups"]

        def fill(g=None):
            g = g or {}
            state["id"], state["members"] = g.get("id"), list(g.get("members") or (picked if not g else []))
            state["primary"] = g.get("primary") or ""
            v["mode"].set(group_mode(g) if g else "auto")
            v["name"].set(g.get("name") or "Auto")
            v["source"].set(MEMBERS if state["members"] else g.get("source") or ALL)
            for k in ("interval_s", "tolerance_ms", "url"):
                v[k].set(str(g.get(k, GROUP_DEFAULTS[k])))
            info.config(text=_info_text())

        def reload():
            lb.delete(0, "end")
            for g in groups():
                lb.insert("end", g.get("name") or "Auto")

        def current():
            return next((g for g in groups() if g.get("id") == state["id"]), None)

        def _info_text():
            p = self.failover_name(state["primary"]) if state["primary"] else "first member"
            return f"Chosen members: {len(state['members'])}  |  Failover primary: {p}"

        def use_selected():
            state["members"] = [a["id"] for a in self.acc_selected()]
            v["source"].set(MEMBERS)
            info.config(text=_info_text())

        def set_primary():                                   # 9C.7: اکانت انتخاب‌شده‌ی جدول = primary
            sel = self.acc_selected()
            if not sel:
                messagebox.showerror("Auto group", fa_text('Select an account in the table first.'), parent=dlg)
                return
            state["primary"] = sel[0]["id"]
            info.config(text=_info_text())

        def save():
            try:
                interval, tol = int(v["interval_s"].get()), int(v["tolerance_ms"].get())
                if not (10 <= interval <= 1800 and 0 <= tol <= 10000):
                    raise ValueError
            except ValueError:
                messagebox.showerror("Auto group", fa_text('Interval must be 10 to 1800 seconds and tolerance 0 to 10000.'), parent=dlg)
                return None
            url, src = v["url"].get().strip(), v["source"].get()
            if not url.lower().startswith(("http://", "https://")):
                messagebox.showerror("Auto group", fa_text('Invalid Test URL.'), parent=dlg)
                return None
            if src == MEMBERS and not state["members"]:
                messagebox.showerror("Auto group", fa_text('First select accounts in the table and press Use table selection.'), parent=dlg)
                return None
            with self.tstore.lock:
                g = current()
                if g is None:
                    g = {"id": uuid.uuid4().hex[:12]}
                    groups().append(g)
                g.update(name=v["name"].get().strip() or "Auto", interval_s=interval, tolerance_ms=tol, url=url,
                         mode="failover" if ui_canon(v["mode"].get()) == "failover" else "auto", primary=state["primary"],
                         members=state["members"] if src == MEMBERS else [], source="" if src in (ALL, MEMBERS) else src)
            state["id"] = g["id"]
            self.tstore.save()
            reload()
            return g

        def delete():
            g = current()
            if not g:
                return
            used = [it["name"] for it in self.items if it.get("tunnel") == group_ref(g)]
            msg = fa_text('Delete group "{0}"?').format(g.get('name')) + (fa_text('\nPrograms: ') + fa_text(', ').join(used[:8]) if used else "")
            if messagebox.askyesno("Auto group", msg, parent=dlg):
                with self.tstore.lock:
                    groups().remove(g)
                    if self.tstore.data.get("default_account") == group_ref(g):
                        self.tstore.data["default_account"] = ""
                self.tstore.save()
                reload()
                fill()

        def as_default():
            g = save()
            if g:
                with self.tstore.lock:
                    self.tstore.data["default_account"] = group_ref(g)
                self.tstore.save()
                info.config(text=fa_text('This group is now the default (from the next Start)'))

        def on_pick(_e=None):
            sel = lb.curselection()
            if sel:
                fill(groups()[sel[0]])
        lb.bind("<<ListboxSelect>>", on_pick)
        self.failover_box(frm, dlg).grid(row=7, column=0, columnspan=3, sticky="ew", pady=(8, 0))     # SZ6
        bf = ttk.Frame(frm)
        bf.grid(row=8, column=0, columnspan=3, sticky="e", pady=(10, 0))
        for text, cmd in (("New", lambda: fill()), ("Use table selection", use_selected), ("Primary = selection", set_primary), ("Save", save),
                          ("Set as default", as_default), ("Delete", delete), ("Close", dlg.destroy)):
            ttk.Button(bf, text=text, command=cmd).pack(side="left", padx=3)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        reload()
        fill()
        self._center(dlg, 640)

    # ---------- 7.9: زیرتب Subscriptions ----------
    SUB_COLS = (("exp", "", 36), ("name", "Name", 150), ("host", "Server", 170), ("count", "Accounts", 70), ("healthy", "Healthy", 70),
                ("got", "Link access", 110),
                ("last", "Last update", 120), ("via", "Via", 110), ("usage", "Used / Total (GB)", 120),
                ("expire", "Expires", 90), ("auto", "Auto (min)", 75), ("status", "Status", 220))

    def build_subs_page(self, page):
        bar = WrapBar(page)
        bar.pack(fill="x", pady=4)
        for text, cmd in (("Add", lambda: self.sub_dialog(None)), ("Edit", self.sub_edit), ("Delete", self.sub_delete),
                          ("Update", self.sub_update_smart)):     # انتخاب‌شده‌ها؛ بدون انتخاب = همه
            ttk.Button(bar.add_group(), text=text, command=cmd).pack(side="left")
        FA_UI.setdefault("Update", "به‌روزرسانی")
        g = bar.add_group()
        ttk.Label(g, text="Search:").pack(side="left")
        self.sub_q = tk.StringVar()
        self.sub_q_entry = ttk.Entry(g, textvariable=self.sub_q, width=18)
        self.sub_q_entry.pack(side="left", padx=4)
        self.sub_q.trace_add("write", lambda *a: self.subs_refresh())
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        tv = self.sub_tree = ttk.Treeview(box, columns=[c[0] for c in self.SUB_COLS], show="headings", selectmode="extended")
        for cid, title, width in self.SUB_COLS:
            if cid == "exp":
                tv.heading(cid, text=title)
            else:
                tv.heading(cid, text=title, command=lambda c=cid: self.sub_sort_by(c))
            tv.column(cid, width=width, minwidth=40, stretch=False)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        tv.column("exp", minwidth=36, anchor="center")
        tv.bind("<ButtonPress-1>", self.sub_click)
        tv.bind("<Double-1>", lambda e: self.sub_click(e) or self.sub_edit())
        tv.bind("<Right>", lambda e: self.sub_toggle(tv.focus(), True))
        tv.bind("<Left>", lambda e: self.sub_toggle(tv.focus(), False))
        tv.bind("<Delete>", lambda e: self.sub_delete())
        tv.bind("<Button-3>", self.sub_context)
        tv.bind("<F5>", lambda e: self.sub_update_smart())                    # TB4
        tv.bind("<Escape>", lambda e: tv.selection_remove(*tv.selection()))
        self.tbl_columns(tv, "subs", self.SUB_COLS, fixed=("exp", "name"))     # TB8

    def sub_click(self, e):
        """کلیک روی ستون + / − = باز و بسته کردن اکانت‌های همان اشتراک."""
        tv = self.sub_tree
        row = tv.identify_row(e.y)
        if not row and not e.state & 0x5 and tv.identify_region(e.x, e.y) == "nothing":
            tv.selection_remove(*tv.selection())      # کلیک روی فضای خالی = بدون انتخاب (Update = همه)
        if e.state & 0x5 or not row or row.startswith("a:") or tv.identify_column(e.x) != "#1":
            return None
        tv.focus_set()
        tv.focus(row)
        self.sub_toggle(row)
        return "break"

    def sub_toggle(self, sid, want=None):
        if not sid or sid.startswith("a:"):
            return "break"
        opened = set(self.settings.get("sub_open") or [])                      # TB6: بین اجراها می‌ماند
        if (sid not in opened) if want is None else want:
            opened.add(sid)
        else:
            opened.discard(sid)
        self.settings["sub_open"] = sorted(opened)
        self.save_soon()
        self.subs_refresh()
        return "break"

    def sub_selected(self):
        """فقط ردیف‌های اشتراک (نه اکانت‌های بازشده)."""
        return [i for i in self.sub_tree.selection() if not i.startswith("a:")]

    def sub_account_ids(self):
        """id اکانت‌های اشتراک‌ها و ردیف‌های اکانتِ انتخاب‌شده."""
        sel = set(self.sub_tree.selection())
        with self.tstore.lock:
            return [a["id"] for a in self.tstore.accounts if a.get("sub_id") in sel or "a:" + a["id"] in sel]

    def sub_context(self, e):
        tv = self.sub_tree
        row = tv.identify_row(e.y)
        if not row:                                   # فضای خالی: فقط باز و بستن همه
            m = tk.Menu(self, tearoff=0)
            m.add_command(label="Expand / collapse all", command=self.sub_toggle_all)
            m.tk_popup(e.x_root, e.y_root)
            return "break"
        if row not in tv.selection():
            tv.selection_set(row)
        tv.focus_set()
        tv.focus(row)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Update selected", command=self.sub_update_smart)
        if self.sub_selected():
            m.add_command(label="Update through another account (⛓)",
                          command=lambda: self.sub_update(False, chain=True))
        m.add_separator()
        for label, cmd in (("Delay test", lambda: self.acc_test("real", self.sub_account_ids())),
                           ("Full test", lambda: self.acc_full_test(self.sub_account_ids()))):
            m.add_command(label=label, command=cmd)
        if self.sub_selected():
            m.add_separator()
            m.add_command(label="Edit", command=self.sub_edit)
            m.add_command(label="Delete", command=self.sub_delete)
            sel = self.sub_selected()
            flags = [bool((self.tstore.get_sub(i) or {}).get("reserve")) for i in sel]
            m.add_separator()
            if not all(flags):
                m.add_command(label="Keep for later (no testing)", command=lambda: self.sub_reserve_set(sel, True))
            if any(flags):
                m.add_command(label="Use now (move into accounts)", command=lambda: self.sub_reserve_set(sel, False))
        m.add_separator()
        m.add_command(label="Expand / collapse all", command=self.sub_toggle_all)
        m.tk_popup(e.x_root, e.y_root)
        return "break"

    FA_UI.setdefault("Update through another account (⛓)", "به‌روزرسانی از پشت حساب دیگر (⛓)")
    FA_UI.setdefault("Keep for later (no testing)", "ذخیره برای بعد (بدون تست)")
    FA_UI.setdefault("Use now (move into accounts)", "استفاده شود (انتقال به حساب‌ها)")
    FA_UI.setdefault("Reserved", "ذخیره")
    FA_UI.setdefault("Saved for later: {0} accounts", "ذخیره شد برای بعد: {0} حساب")
    FA_UI.setdefault("Moved into accounts: {0}", "وارد حساب‌ها شد: {0}")
    FA_UI.setdefault("These are using accounts of this list and will lose them:\n{0}\nContinue?",
                     "این‌ها از حساب‌های این فهرست استفاده می‌کنند و آن‌ها را از دست می‌دهند:\n{0}\nادامه؟")
    FA_UI.setdefault("Default account", "حساب پیش‌فرض")

    def sub_reserve_ok(self, ids):
        """قبل از ذخیره‌کردن: اگر برنامه/زنجیره/پیش‌فرض از این اکانت‌ها استفاده می‌کند، بپرس."""
        with self.tstore.lock:
            data = self.tstore.data
            aids = {a["id"] for a in data["accounts"] if a.get("sub_id") in ids}
            used = [str(it.get("name")) for it in self.items if it.get("tunnel") in aids]
            used += [str(c.get("name")) for c in data.get("chains") or [] if aids & set(c.get("hops") or [])]
            if data.get("default_account") in aids:
                used.append(fa_text("Default account"))
        if not used:
            return True
        msg = fa_text("These are using accounts of this list and will lose them:\n{0}\nContinue?")
        return messagebox.askyesno("Subscription", msg.format(fa_text(", ").join(used[:8])), parent=self)

    def sub_reserve_set(self, ids, on, ask=True):
        ids = [i for i in ids if (s := self.tstore.get_sub(i)) and s["reserve"] != on]
        if not ids or (on and ask and not self.sub_reserve_ok(ids)):
            return
        n = sum(self.tstore.set_reserve(i, on) for i in ids)
        msg = "Saved for later: {0} accounts" if on else "Moved into accounts: {0}"
        self.acc_done(fa_text(msg).format(n))          # ذخیره + تازه‌سازی لیست
        self.subs_refresh()
        if on:
            return
        for sid in ids:                                  # حالا مثل اشتراک تازه: دیلی + لوکیشن
            if any(a.get("sub_id") == sid for a in self.tstore.accounts):
                self.sub_probe(sid)
            else:
                self.sub_update_async(sid, self.sub_added_done)

    FA_UI.setdefault("Healthy", "سالم")
    FA_UI.setdefault("Link access", "وضع")
    FA_UI.setdefault("Direct link", "آزاد")

    def subs_refresh(self):
        def when(t, f):
            try:
                return time.strftime(f, time.localtime(t)) if t else ""
            except (ValueError, OverflowError, OSError):
                return ""
        with self.tstore.lock:
            names = {a["id"]: a["name"] for a in self.tstore.accounts}
            rows = []
            for s in self.tstore.data["subs"]:
                got = s.get("got_via")                       # None = از این نسخه هنوز به‌روز نشده
                got = "" if got is None else "⛓ " + got if got else fa_text("Direct link")
                via = s["via"]
                via = names.get(via[8:], "(missing)") if via.startswith("account:") else via
                usage = f"{s['used'] / 1e9:.1f} / {s['total'] / 1e9:.1f}" if s["total"] else ""
                status = "Updating..." if s["id"] in self._sub_busy else s["last_error"] or ("" if s["enabled"] else "auto off")
                mine = [a for a in self.tstore.accounts if a["sub_id"] == s["id"]]
                held = s["held"] if s["reserve"] else []
                if s["reserve"]:
                    status = " · ".join(x for x in (fa_text("Reserved"), status) if x)
                # سالم = دیلی/پینگ موفق (مثل نقشه)؛ "-" = هنوز هیچ‌کدام تست نشده
                healthy = (sum(1 for a in mine if (a.get("delay_ms") or 0) > 0)
                           if any(a.get("last_test") for a in mine) else "-")
                opened = s["id"] in (self.settings.get("sub_open") or ())
                rows.append((s["id"], ("−" if opened else "+", s["name"], "Psiphon" if s.get("psiphon") else urllib.parse.urlsplit(s["url"]).hostname or "",
                                       len(mine) + len(held), healthy, got, when(s["last_update"], "%m-%d %H:%M"), via, usage,
                                       when(s["expire"], "%Y-%m-%d"), s["interval_min"] or "", status)))
                for a in held if opened else ():      # ذخیره‌ها فقط دیده می‌شوند؛ «a:h:» به هیچ تستی نمی‌خورد
                    rows.append((f"a:h:{s['id']}:{a['id']}", ("", "\u200e      └ " + (a["name"] or a["address"]), a["address"],
                                                             "", "", "", "", "", "", "", "", "")))
                for a in mine if opened else ():
                    ms = a.get("delay_ms") or 0
                    result = f"{ms} ms" if ms > 0 else ("✗" if a.get("last_test") else "")
                    rows.append(("a:" + a["id"], ("", "\u200e      └ " + (a["name"] or a["address"]), a["address"], "",
                                                  "✓" if ms > 0 else "", result, "", "", "", "", "", "")))
        groups = []                                  # هر اشتراک + اکانت‌های بازش زیر خودش
        for row in rows:
            if row[0].startswith("a:"):
                groups[-1].append(row)
            else:
                groups.append([row])
        total = len(groups)
        q = self.sub_q.get().strip().lower()
        if q:
            groups = [g for g in groups if q in f"{g[0][1][1]} {g[0][1][2]}".lower()]
        col, rev = self.settings.get("sub_sort") or ["", False]
        ids = [c[0] for c in self.SUB_COLS]
        if col in ids:
            i = ids.index(col)
            groups = self.tbl_sorted(groups, lambda g: g[0][1][i], rev)
        rows = [r for g in groups for r in g]
        if rows == self._sub_sig:
            return
        self._sub_sig = rows
        if getattr(self, "acc_tree", None) is not None:      # SZ11: سرگروه‌های تب Accounts هم تازه شوند
            status = self.tun_status.cget("text")
            self.acc_refresh()
            self.tun_status.config(text=status)
        tv = self.sub_tree
        sel, cur = set(tv.selection()), tv.focus()
        tv.delete(*tv.get_children())
        for iid, values in rows:
            tv.insert("", "end", iid=iid, values=values)
        tv.selection_set([i for i, _v in rows if i in sel])
        if cur and tv.exists(cur):
            tv.focus(cur)
        self.subs_hint_update(total)                                                                  # Y9

    def sub_edit(self):
        sel = self.sub_selected()
        sub = self.tstore.get_sub(sel[0]) if sel else None
        if sub:
            self.sub_dialog(sub)

    SUB_KINDS = (("link", "Subscription link", "Subscription"), ("opera", "Opera VPN", "Opera"),
                 ("hola", "Hola VPN", "Hola"), ("tor", "Tor", "Tor"), ("psiphon", "Psiphon", "Psiphon"),
                 ("vpngate", "VPN Gate (public servers)", "VPN Gate"))      # SZ2
    FA_UI.setdefault("VPN Gate (public servers)", "وی‌پی‌ان گیت (سرورهای عمومی)")
    FA_UI.setdefault("Bridge line (WebTunnel, optional)", "خط پل (WebTunnel، اختیاری)")
    FA_UI.setdefault("This is not a WebTunnel bridge line (webtunnel address:port FINGERPRINT url=https://...).",
                     "این خط پل WebTunnel نیست (webtunnel نشانی:پورت اثرانگشت url=https://...).")
    for _k, _v in (("Subscription link", "لینک اشتراک"), ("Opera VPN", "وی‌پی‌ان اپرا"), ("Hola VPN", "وی‌پی‌ان هولا"),
                   ("Psiphon", "سایفون"), ("Config file", "فایل تنظیم"), ("Advanced options", "تنظیمات پیشرفته")):
        FA_UI.setdefault(_k, _v)

    def sub_dialog(self, sub):
        """افزودن: اول نوع، بعد فقط فیلدهای همان نوع. ویرایش: نوع ثابت. بقیه زیر «تنظیمات پیشرفته»."""
        dlg = tk.Toplevel(self)
        dlg.title("Subscription")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        cur = sub or TunnelStore._norm_sub({})
        vias = {"direct": "direct", "default account": "core"}
        for a in self.tstore.accounts:
            vias[f"{a['name'] or a['address']}  [{a['id'][:6]}]"] = "account:" + a["id"]
        v = {k: tk.StringVar(value=str(cur[k])) for k in ("name", "url", "interval_min", "filter", "exclude", "ua", "mode")}
        v["via"] = tk.StringVar(value=next((n for n, x in vias.items() if x == cur["via"]), "direct"))
        enabled = tk.BooleanVar(value=cur["enabled"])
        reserve = tk.BooleanVar(value=cur["reserve"])
        path = tk.StringVar()
        bridge = tk.StringVar(value=tor_bridge_load())
        names = {k: d for k, _t, d in self.SUB_KINDS}
        kind = ["psiphon" if sub and sub.get("psiphon") else {"opera://": "opera", "hola://": "hola", TOR_SUB_URL: "tor"}.get(cur["url"], "link")]
        if not sub:
            v["name"].set(names["link"])
        rows = {}

        def row(key, label):
            rows[key] = r = ttk.Frame(frm)
            ttk.Label(r, text=label, width=30).pack(side="left", padx=(0, 10))
            return r
        if not sub:
            kbox = ttk.Combobox(row("kind", "Type"), state="readonly", width=44,
                                values=[fa_text(t) for _k, t, _d in self.SUB_KINDS])
            kbox.current(0)
            kbox.pack(side="left")
        r = row("file", "Config file")
        EditEntry(r, path, width=34).pack(side="left", fill="x", expand=True)

        def browse():
            p = filedialog.askopenfilename(parent=dlg, filetypes=[("Psiphon config", "*.json *.config *.conf *.txt"),
                                                                 ("All", "*.*")])
            if p:
                path.set(p)
        ttk.Button(r, text="Browse...", command=browse).pack(side="left", padx=(6, 0))
        EditEntry(row("bridge", "Bridge line (WebTunnel, optional)"), bridge, width=46).pack(side="left", fill="x", expand=True)
        labels = (("name", "Name"), ("url", "URL"), ("interval_min", "Auto update (minutes, 0 = off)"),
                  ("filter", "Include filter (regex)"), ("exclude", "Exclude filter (regex)"), ("ua", "User-Agent (optional)"),
                  ("mode", "Update mode"), ("via", "Use proxy for update"))
        for k, lab in labels:
            r = row(k, lab)
            if k in ("mode", "via"):
                box = ttk.Combobox(r, textvariable=v[k], state="readonly", width=44)
                box.pack(side="left")
                if k == "mode":                                          # UI3-9
                    self.i18n_combo(box, v[k], ("replace", "merge"))
                else:
                    fixed = ("direct", "default account")
                    box.configure(values=[ui_word(n) if n in fixed else n for n in vias])
                    self.i18n_combo(box, v[k], fixed, static=False)
            else:
                EditEntry(r, v[k], width=46).pack(side="left", fill="x", expand=True)
        ttk.Checkbutton(row("enabled", ""), text="Enable auto update", variable=enabled).pack(side="left")
        ttk.Checkbutton(row("reserve", ""), text="Keep for later (no testing)", variable=reserve).pack(side="left")
        adv = [False]

        def flip():
            adv[0] = not adv[0]
            layout()
        tog = ttk.Button(frm, command=flip)

        def ok():
            k = kind[0]
            name = v["name"].get().strip() or names[k]
            line = bridge.get().strip()
            if k == "tor" and line and not tor_bridge_ok(line):
                messagebox.showwarning("Tor", fa_text(
                    "This is not a WebTunnel bridge line (webtunnel address:port FINGERPRINT url=https://...)."), parent=dlg)
                return
            if not sub and k == "psiphon":
                p = path.get().strip()
                try:
                    with open(p, "rb") as f:
                        psiphon_parse_config(f.read(4000001).decode("utf-8-sig"))
                except (OSError, ValueError):
                    messagebox.showwarning("Psiphon", fa_text(
                        "This is not a Psiphon config file (PropagationChannelId and SponsorId are required)."), parent=dlg)
                    return
                dlg.destroy()
                self.psiphon_add(p, name)
                return
            if not sub and k == "vpngate":               # هشدار و تایید داخل vpngate_get
                dlg.destroy()
                self.vpngate_get()
                return
            if not sub and k in ("opera", "hola", "tor"):
                add = {"opera": self.opera_add, "hola": self.hola_add, "tor": self.tor_add}[k]
                if add(name, dlg):
                    if k == "tor":
                        tor_bridge_save(line)
                    dlg.destroy()
                return
            out = {x: v[x].get().strip() for x in ("name", "url", "filter", "exclude", "ua", "mode")}
            out["mode"] = ui_canon(out["mode"])
            urls = split_sub_links(out["url"])[0]           # چند آدرس با فاصله/ویرگول
            if len(urls) > 1 and sub:
                messagebox.showerror("Subscription", fa_text('This window edits one subscription; enter one address.'), parent=dlg)
                return
            if len(urls) == 1:
                out["url"] = urls[0]
            keep = bool(sub and k != "link")               # سایفون/اپرا/هولا آدرس وب ندارند
            if keep:
                out["url"] = sub["url"]
            if not keep and not out["url"].lower().startswith(("http://", "https://")):
                messagebox.showerror("Subscription", fa_text('The address must start with http:// or https://.'), parent=dlg)
                return
            try:
                out["interval_min"] = max(0, int(v["interval_min"].get() or 0))
                re.compile(out["filter"])
                re.compile(out["exclude"])
            except (ValueError, re.error):
                messagebox.showerror("Subscription", fa_text('Invalid interval or regex.'), parent=dlg)
                return
            out.update(via=vias[ui_canon(v["via"].get())], enabled=enabled.get(), name=name)
            if sub and k == "tor":
                tor_bridge_save(line)
            if not sub and len(urls) <= 1:
                old = next((s for s in self.tstore.data["subs"] if s["url"] == out["url"]), None)
                if old:                                    # همین آدرس قبلا هست: تکراری ساخته نشود
                    dlg.destroy()
                    self.sub_update_async(old["id"], self.sub_added_done)
                    self.subs_refresh()
                    return
                if name == names["link"]:
                    out["name"] = urllib.parse.urlsplit(out["url"]).hostname or name
            new = None
            want = reserve.get()
            if sub and want and not sub["reserve"] and not self.sub_reserve_ok([sub["id"]]):
                return
            with self.tstore.lock:
                if sub:
                    sub.update(out)
                elif len(urls) <= 1:
                    out["reserve"] = want
                    new = self.tstore.add_sub(out.pop("name"), out.pop("url"), **out)
            self.tstore.save()
            dlg.destroy()
            if len(urls) > 1 and not sub:
                name = out.pop("name")
                out.pop("url")
                self.sub_bulk_add(urls, prefix="" if name == "Subscription" else name, reserve=want, **out)
                return
            self.subs_refresh()
            if sub:
                self.sub_reserve_set([sub["id"]], want, ask=False)
            if new:                                       # اشتراک تازه: بدون پرسش آپدیت + دیلی + لوکیشن
                self.tun_status.config(text=fa_text('Downloading...'))
                self.sub_update_async(new["id"], self.sub_added_done)
                self.subs_refresh()
        bf = ttk.Frame(frm)
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")

        def layout():
            for w in [*rows.values(), tog, bf]:
                w.pack_forget()
            k = kind[0]
            show = ([] if sub else ["kind"]) + ([] if k == "vpngate" else ["name"])
            if k == "link":
                show.append("url")
            elif k == "psiphon" and not sub:
                show.append("file")
            elif k == "tor":
                show.append("bridge")
            for key in show:
                rows[key].pack(fill="x", pady=3)
            if sub or k == "link":                       # افزودن اپرا/هولا/سایفون پیشرفته ندارد
                tog.configure(text=("▾ " if adv[0] else "▸ ") + fa_text("Advanced options"))
                tog.pack(anchor="w", pady=(6, 0))
                if adv[0]:
                    for key in ("interval_min", "filter", "exclude", "ua", "mode", "via", "enabled", "reserve"):
                        if key != "ua" or k == "link":
                            rows[key].pack(fill="x", pady=3)
            bf.pack(fill="x", pady=(10, 0))
            dlg.geometry("")
        if not sub:
            def pick(_e=None):
                kind[0] = self.SUB_KINDS[kbox.current()][0]
                if v["name"].get().strip() in ("", *names.values()):
                    v["name"].set(names[kind[0]])
                layout()
            kbox.bind("<<ComboboxSelected>>", pick)
        layout()
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.bind("<Return>", lambda e: ok())
        self._center(dlg)

    def sub_delete(self, ids=None):
        ids = ids or self.sub_selected()
        if not ids:
            return
        ans = messagebox.askyesnocancel("Delete", fa_text('{0} subscriptions will be deleted. Delete their accounts too?\n(No = accounts stay)').format(len(ids)), parent=self)
        if ans is None:
            return
        for sid in ids:
            self.tstore.remove_sub(sid, remove_accounts=ans)
        self.tstore.save()
        self.subs_refresh()

    def sub_update_smart(self):
        """دکمه‌ی Update: اشتراک‌های انتخاب‌شده (ردیف اکانت = اشتراک خودش)؛ بدون انتخاب = همه."""
        sel = self.sub_tree.selection()
        if not sel:
            return self.sub_update(True)
        with self.tstore.lock:
            owner = {"a:" + a["id"]: a.get("sub_id") for a in self.tstore.accounts}
        ids = [i.split(":")[2] if i.startswith("a:h:") else owner.get(i, i) for i in sel]
        self.sub_update(False, ids=list(dict.fromkeys(ids)))

    def sub_update(self, everything, chain=False, ids=None):
        if everything:                               # همه، حتی ردیف‌های پنهان‌شده با جستجو
            with self.tstore.lock:
                ids = [s["id"] for s in self.tstore.data["subs"]]
        elif ids is None:
            ids = self.sub_selected()

        def done(s, stats, err):
            self.subs_refresh()          # اول تازه‌سازی، بعد پیام
            self.tun_status.config(text=f"{s['name']}: " + (err if err else f"+{stats[0]} ~{stats[1]} -{stats[2]}"))
        for sid in ids:
            self.sub_update_async(sid, done, chain=chain)
        self.subs_refresh()

    def acc_add_sub(self):
        self.sub_dialog(None)          # همه‌ی راه‌های «افزودن اشتراک» همین یک پنجره

    SUB_BULK_PARALLEL = 4
    FA_UI.setdefault("Subscriptions: {0} of {1} done, {2} failed", "اشتراک‌ها: {0} از {1} انجام شد، {2} ناموفق")
    FA_UI.setdefault("This window edits one subscription; enter one address.",
                     "این پنجره یک اشتراک را ویرایش می‌کند؛ یک آدرس بنویسید.")

    def sub_bulk_add(self, urls, prefix="", then=None, **kw):
        """چند اشتراک با هم: اضافه، دانلود چندتا چندتا، و آخر سر یک تست مشترک (دیلی + لوکیشن)."""
        with self.tstore.lock:
            have = {s["url"]: s["id"] for s in self.tstore.data["subs"]}
            names = {s["name"] for s in self.tstore.data["subs"]}
            ids = []
            for n, url in enumerate(urls, 1):
                sid = have.get(url)
                if not sid:
                    base = f"{prefix} {n}" if prefix else urllib.parse.urlsplit(url).hostname or "Subscription"
                    name, i = base, 2
                    while name in names:
                        name, i = f"{base} {i}", i + 1
                    names.add(name)
                    sid = have[url] = self.tstore.add_sub(name, url, **kw)["id"]
                ids.append(sid)
        self.tstore.save()
        self.subs_refresh()
        queue = list(ids)
        total = len(queue)
        st = {"run": 0, "done": 0, "fail": 0, "end": False}

        def text():
            return fa_text("Subscriptions: {0} of {1} done, {2} failed").format(st["done"], total, st["fail"])

        def fill():
            while queue and st["run"] < self.SUB_BULK_PARALLEL:
                st["run"] += 1
                if not self.sub_update_async(queue.pop(0), one):     # همین الان در حال آپدیت است
                    st["run"] -= 1
                    st["done"] += 1
            self.tun_status.config(text=text())
            self.subs_refresh()
            if not queue and not st["run"] and not st["end"]:
                st["end"] = True
                key = tuple(ids)
                if then:
                    if getattr(self, "_sub_probe_cb", None) is None:
                        self._sub_probe_cb = {}
                    self._sub_probe_cb[key] = then
                self.sub_probe(key)

        def one(_s, _stats, err):
            st["run"] -= 1
            st["done"] += 1
            st["fail"] += bool(err)
            self.acc_done(text(), save=False)
            fill()
        fill()

    def sub_added_done(self, s, stats, err):
        """بعد از اضافه‌کردن اشتراک: نتیجه‌ی آپدیت را نشان بده و تست خودکار (دیلی + لوکیشن) را شروع کن."""
        self.acc_done(f"{s['name']}: " + (err if err else f"+{stats[0]} ~{stats[1]} -{stats[2]}"), save=False)
        self.subs_refresh()
        if not err and not s.get("reserve") and s.get("url") != TOR_SUB_URL:    # Tor: تست خودکار = 11 پروسه‌ی هم‌زمان
            self.sub_probe(s["id"])

    def sub_probe(self, sid):
        """Real delay و بعد Info (کشور/لوکیشن از IP خروجی خود اکانت) برای اکانت‌های همین اشتراک؛ بدون پرسش و بدون کلید.
        اگر تست دیگری در جریان باشد صبر می‌کند (حدود 30 دقیقه)؛ Info فقط برای اکانت‌های سالم؛ Cancel زنجیره را قطع می‌کند."""
        st = {"wait": 0}
        sids = sid if isinstance(sid, tuple) else (sid,)          # تاپل = افزودن گروهی

        def fin_cb():                                    # Y4: Connect منتظر پایان این زنجیره است (یک‌بار)
            fn = (getattr(self, "_sub_probe_cb", None) or {}).pop(sid, None)
            if fn:
                fn()

        def ids(ok_only=False):
            with self.tstore.lock:
                return [a["id"] for a in self.tstore.accounts
                        if a.get("sub_id") in sids and (not ok_only or (a.get("delay_ms") or 0) > 0)]

        def when_free(fn):
            if self._test_busy or getattr(self, "_ft", None):
                st["wait"] += 1
                if st["wait"] <= 3600:                   # تست صدها اکانت طول می‌کشد (حدود 30 دقیقه)
                    self.after(500, lambda: when_free(fn))
                else:
                    fin_cb()
                return
            st["wait"] = 0
            fn()

        def finish():
            with self.tstore.lock:
                mine = [a for a in self.tstore.accounts if a.get("sub_id") in sids]
                ok = sum(1 for a in mine if (a.get("delay_ms") or 0) > 0)
                dead = sum(1 for a in mine if is_dead(a))
                loc = sum(1 for a in mine if account_geo(a))
            sub = self.tstore.get_sub(sid)
            msg = f"{(sub or {}).get('name') or 'Subscription'}: {len(mine)} accounts · OK {ok} · Dead {dead} · located {loc}"
            self.log(f"sub probe done: {msg}")
            self.tun_status.config(text=msg)
            self.toast(msg)
            fin_cb()

        def do_info():
            if self._test_cancel.is_set():
                self.log("sub probe: cancelled")
                fin_cb()
                return
            good = ids(True)
            if not good:
                finish()
                return
            self.acc_info(good)
            self.after(600, lambda: when_free(finish))

        def do_delay():
            every = ids()
            if not every:
                fin_cb()
                return
            self.log(f"sub probe: {len(every)} accounts (delay + location)")
            self.acc_test("real", every)
            self.after(600, lambda: when_free(do_info))
        self.after(300, lambda: when_free(do_delay))

