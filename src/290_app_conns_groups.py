    # ---------- 7.10 / 7.11: اتصال‌های زنده و لاگ هسته ----------
    CONN_COLS = (("host", "Host", 230), ("port", "Port", 55), ("net", "Net", 45), ("proc", "Process", 150), ("rule", "Rule", 190),
                 ("chain", "Outbound", 170), ("up", "Upload", 80), ("down", "Download", 80), ("time", "Duration", 80))

    def build_live_page(self, page):
        nb = self.live_nb = ttk.Notebook(page)
        nb.pack(fill="both", expand=True, pady=4)
        cp, lp = ttk.Frame(nb), ttk.Frame(nb)
        nb.add(cp, text=" Connections ")
        nb.add(lp, text=" Log ")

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
        ttk.Entry(g, textvariable=self.conn_q, width=22).pack(side="left", padx=4)
        ttk.Button(bar.add_group(), text="Close selected", command=lambda: self.conn_close(False)).pack(side="left")
        ttk.Button(bar.add_group(), text="Close all", command=lambda: self.conn_close(True)).pack(side="left")
        self.conn_count_lbl = ttk.Label(bar.add_group(), text="")      # نام جدا از self.conn_lbl (نشانگر اتصال، 250/362)
        self.conn_count_lbl.pack(side="left")
        box = ttk.Frame(cp)
        box.pack(fill="both", expand=True)
        tv = self.conn_tree = ttk.Treeview(box, columns=[c[0] for c in self.CONN_COLS], show="headings", selectmode="extended")
        for cid, title, width in self.CONN_COLS:
            tv.heading(cid, text=title)
            tv.column(cid, width=width, minwidth=40, stretch=False)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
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
        ttk.Entry(g, textvariable=self.clog_q, width=22).pack(side="left", padx=4)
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
        """هر ثانیه، فقط وقتی زیرتب Connections دیده می‌شه."""
        try:
            visible = (self.current_tab() == "tunnel" and self.tun_nb.index("current") == 2
                       and self.live_nb.index("current") == 0)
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
            if tv.exists(cid):
                tv.item(cid, values=row)
            else:
                tv.insert("", "end", iid=cid, values=row)
        gone = set(tv.get_children()) - set(keep)
        if gone:
            tv.delete(*gone)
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
        dlg.title("Auto groups (fastest)")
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
        bf = ttk.Frame(frm)
        bf.grid(row=7, column=0, columnspan=3, sticky="e", pady=(10, 0))
        for text, cmd in (("New", lambda: fill()), ("Use table selection", use_selected), ("Primary = selection", set_primary), ("Save", save),
                          ("Set as default", as_default), ("Delete", delete), ("Close", dlg.destroy)):
            ttk.Button(bf, text=text, command=cmd).pack(side="left", padx=3)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        reload()
        fill()
        self._center(dlg, 640)

    # ---------- 7.9: زیرتب Subscriptions ----------
    SUB_COLS = (("name", "Name", 150), ("host", "Server", 170), ("count", "Accounts", 70), ("healthy", "Healthy", 70),
                ("got", "Link access", 110),
                ("last", "Last update", 120), ("via", "Via", 110), ("usage", "Used / Total (GB)", 120),
                ("expire", "Expires", 90), ("auto", "Auto (min)", 75), ("status", "Status", 220))

    def build_subs_page(self, page):
        bar = WrapBar(page)
        bar.pack(fill="x", pady=4)
        for text, cmd in (("Add", lambda: self.sub_dialog(None)), ("Edit", self.sub_edit), ("Delete", self.sub_delete),
                          ("Update selected", lambda: self.sub_update(False)), ("Update all", lambda: self.sub_update(True))):
            ttk.Button(bar.add_group(), text=text, command=cmd).pack(side="left")
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        tv = self.sub_tree = ttk.Treeview(box, columns=[c[0] for c in self.SUB_COLS], show="headings", selectmode="extended")
        for cid, title, width in self.SUB_COLS:
            tv.heading(cid, text=title)
            tv.column(cid, width=width, minwidth=40, stretch=False)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        tv.bind("<Double-1>", lambda e: self.sub_edit())
        tv.bind("<Delete>", lambda e: self.sub_delete())
        tv.bind("<Button-3>", self.sub_context)

    def sub_account_ids(self):
        """id همه‌ی اکانت‌های اشتراک‌های انتخاب‌شده."""
        sids = set(self.sub_tree.selection())
        with self.tstore.lock:
            return [a["id"] for a in self.tstore.accounts if a.get("sub_id") in sids]

    def sub_context(self, e):
        tv = self.sub_tree
        row = tv.identify_row(e.y)
        if not row:
            return None
        if row not in tv.selection():
            tv.selection_set(row)
        tv.focus_set()
        tv.focus(row)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Update selected", command=lambda: self.sub_update(False))
        m.add_separator()
        for label, cmd in (("TCP ping", lambda: self.acc_test("tcp", self.sub_account_ids())),
                           ("Test delay", lambda: self.acc_test("real", self.sub_account_ids())),
                           ("Full test", lambda: self.acc_full_test(self.sub_account_ids()))):
            m.add_command(label=label, command=cmd)
        m.add_separator()
        m.add_command(label="Edit", command=self.sub_edit)
        m.add_command(label="Delete", command=self.sub_delete)
        m.tk_popup(e.x_root, e.y_root)
        return "break"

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
                got = "" if got is None else got or fa_text("Direct link")
                via = s["via"]
                via = names.get(via[8:], "(missing)") if via.startswith("account:") else via
                usage = f"{s['used'] / 1e9:.1f} / {s['total'] / 1e9:.1f}" if s["total"] else ""
                status = "Updating..." if s["id"] in self._sub_busy else s["last_error"] or ("" if s["enabled"] else "auto off")
                mine = [a for a in self.tstore.accounts if a["sub_id"] == s["id"]]
                # سالم = دیلی/پینگ موفق (مثل نقشه)؛ "-" = هنوز هیچ‌کدام تست نشده
                healthy = (sum(1 for a in mine if (a.get("delay_ms") or 0) > 0)
                           if any(a.get("last_test") for a in mine) else "-")
                rows.append((s["id"], (s["name"], urllib.parse.urlsplit(s["url"]).hostname or "",
                                       len(mine), healthy, got, when(s["last_update"], "%m-%d %H:%M"), via, usage,
                                       when(s["expire"], "%Y-%m-%d"), s["interval_min"] or "", status)))
        if rows == self._sub_sig:
            return
        self._sub_sig = rows
        tv = self.sub_tree
        sel = set(tv.selection())
        tv.delete(*tv.get_children())
        for iid, values in rows:
            tv.insert("", "end", iid=iid, values=values)
        tv.selection_set([i for i, _v in rows if i in sel])
        self.subs_hint_update(len(rows))                    # Y9

    def sub_edit(self):
        sel = self.sub_tree.selection()
        sub = self.tstore.get_sub(sel[0]) if sel else None
        if sub:
            self.sub_dialog(sub)

    def sub_dialog(self, sub):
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
        labels = (("name", "Name"), ("url", "URL"), ("interval_min", "Auto update (minutes, 0 = off)"),
                  ("filter", "Include filter (regex)"), ("exclude", "Exclude filter (regex)"), ("ua", "User-Agent (optional)"),
                  ("mode", "Update mode"), ("via", "Use proxy for update"))
        for r, (k, lab) in enumerate(labels):
            ttk.Label(frm, text=lab).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
            if k in ("mode", "via"):
                box = ttk.Combobox(frm, textvariable=v[k], state="readonly", width=44)
                box.grid(row=r, column=1, sticky="w", pady=3)
                if k == "mode":                                          # UI3-9
                    self.i18n_combo(box, v[k], ("replace", "merge"))
                else:
                    fixed = ("direct", "default account")
                    box.configure(values=[ui_word(n) if n in fixed else n for n in vias])
                    self.i18n_combo(box, v[k], fixed, static=False)
            else:
                EditEntry(frm, v[k], width=46).grid(row=r, column=1, sticky="ew", pady=3)
        ttk.Checkbutton(frm, text="Enable auto update", variable=enabled).grid(row=len(labels), column=1, sticky="w")

        def ok():
            out = {k: v[k].get().strip() for k in ("name", "url", "filter", "exclude", "ua", "mode")}
            out["mode"] = ui_canon(out["mode"])
            if not out["url"].lower().startswith(("http://", "https://")):
                messagebox.showerror("Subscription", fa_text('The address must start with http:// or https://.'), parent=dlg)
                return
            try:
                out["interval_min"] = max(0, int(v["interval_min"].get() or 0))
                re.compile(out["filter"])
                re.compile(out["exclude"])
            except (ValueError, re.error):
                messagebox.showerror("Subscription", fa_text('Invalid interval or regex.'), parent=dlg)
                return
            out.update(via=vias[ui_canon(v["via"].get())], enabled=enabled.get(), name=out["name"] or "Subscription")
            new = None
            with self.tstore.lock:
                if sub:
                    sub.update(out)
                else:
                    new = self.tstore.add_sub(out.pop("name"), out.pop("url"), **out)
            self.tstore.save()
            dlg.destroy()
            self.subs_refresh()
            if new:                                       # اشتراک تازه: بدون پرسش آپدیت + دیلی + لوکیشن
                self.tun_status.config(text=fa_text('Downloading...'))
                self.sub_update_async(new["id"], self.sub_added_done)
                self.subs_refresh()
        bf = ttk.Frame(frm)
        bf.grid(row=len(labels) + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.bind("<Return>", lambda e: ok())
        self._center(dlg, 560)

    def sub_delete(self):
        ids = list(self.sub_tree.selection())
        if not ids:
            return
        ans = messagebox.askyesnocancel("Delete", fa_text('{0} subscriptions will be deleted. Delete their accounts too?\n(No = accounts stay)').format(len(ids)), parent=self)
        if ans is None:
            return
        for sid in ids:
            self.tstore.remove_sub(sid, remove_accounts=ans)
        self.tstore.save()
        self.subs_refresh()

    def sub_update(self, everything):
        ids = self.sub_tree.get_children() if everything else self.sub_tree.selection()

        def done(s, stats, err):
            self.tun_status.config(text=f"{s['name']}: " + (err if err else f"+{stats[0]} ~{stats[1]} -{stats[2]}"))
            self.subs_refresh()
        for sid in ids:
            self.sub_update_async(sid, done)
        self.subs_refresh()

    def acc_add_sub(self):
        url = (self.ask_text("Subscription", fa_text('Subscription address (URL):')) or "").strip()
        if not url:
            return
        if not url.lower().startswith(("http://", "https://")):
            messagebox.showerror("Subscription", fa_text('The address must start with http:// or https://.'), parent=self)
            return
        sub = next((s for s in self.tstore.data["subs"] if s["url"] == url), None)
        if not sub:                                       # بدون پرسش اسم: از هاست آدرس (قابل ویرایش در زیرتب Subscriptions)
            name = urllib.parse.urlsplit(url).hostname or "Subscription"
            sub = self.tstore.add_sub(name, url)
            self.tstore.save()
        self.tun_status.config(text=fa_text('Downloading...'))
        self.sub_update_async(sub["id"], self.sub_added_done)

    def sub_added_done(self, s, stats, err):
        """بعد از اضافه‌کردن اشتراک: نتیجه‌ی آپدیت را نشان بده و تست خودکار (دیلی + لوکیشن) را شروع کن."""
        self.acc_done(f"{s['name']}: " + (err if err else f"+{stats[0]} ~{stats[1]} -{stats[2]}"), save=False)
        self.subs_refresh()
        if not err:
            self.sub_probe(s["id"])

    def sub_probe(self, sid):
        """Real delay و بعد Info (کشور/لوکیشن از IP خروجی خود اکانت) برای اکانت‌های همین اشتراک؛ بدون پرسش و بدون کلید.
        اگر تست دیگری در جریان باشد صبر می‌کند (حدود 2 دقیقه)؛ Info فقط برای اکانت‌های سالم؛ Cancel زنجیره را قطع می‌کند."""
        st = {"wait": 0}

        def fin_cb():                                    # Y4: Connect منتظر پایان این زنجیره است (یک‌بار)
            fn = (getattr(self, "_sub_probe_cb", None) or {}).pop(sid, None)
            if fn:
                fn()

        def ids(ok_only=False):
            with self.tstore.lock:
                return [a["id"] for a in self.tstore.accounts
                        if a.get("sub_id") == sid and (not ok_only or (a.get("delay_ms") or 0) > 0)]

        def when_free(fn):
            if self._test_busy or getattr(self, "_ft", None):
                st["wait"] += 1
                if st["wait"] <= 240:
                    self.after(500, lambda: when_free(fn))
                else:
                    fin_cb()
                return
            st["wait"] = 0
            fn()

        def finish():
            with self.tstore.lock:
                mine = [a for a in self.tstore.accounts if a.get("sub_id") == sid]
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

