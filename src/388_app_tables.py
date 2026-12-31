    # ---------- TB: امکانات جدول‌ها (مرتب‌سازی، Ctrl+F، Enter/F5، باز/بسته، ستون‌ها، مقصدها) ----------
    FA_UI.setdefault("Expand / collapse all", "باز/بستن همه")
    _NUM_RE = re.compile(r"^\s*([\d.]+)\s*(B|KB|MB|GB|ms)?(\s*/.*)?$")

    def tables_init(self):
        """یک بار بعد از ساخت تب‌ها (after_idle از 250)."""
        sub, conn, tr = self.sub_tree, self.conn_tree, self.tr_tree
        self._sub_open = set(self.settings.get("sub_open") or [])
        self._sub_hidden, self._tr_open_apps = [], set()
        # مرتب‌سازی
        for tv, key, cols in ((sub, "sub", self.SUB_COLS), (conn, "conn", self.CONN_COLS)):
            for cid, _t, _w in cols:
                if cid != "exp":
                    tv.heading(cid, command=lambda k=key, c=cid: self.table_sort_by(k, c))
        # پیچیدن تابع‌های تازه‌سازی
        refresh, toggle, update, show, redraw = (self.subs_refresh, self.sub_toggle, self.sub_update,
                                                 self.conn_show, self.traffic_redraw)

        def subs_refresh():
            self.subs_unhide()
            refresh()
            self.subs_arrange()

        def sub_toggle(sid, want=None):
            res = toggle(sid, want)
            self.sub_open_save()
            return res

        def sub_update(everything):
            self.subs_unhide()                      # «Update all» ردیف‌های فیلترشده را هم ببیند
            update(everything)
            self.subs_arrange()

        def conn_show(conns):
            show(conns)
            self.conn_arrange()

        def traffic_redraw():
            sel, cur = tr.selection(), tr.focus()
            redraw()
            self.traffic_children(sel, cur)
        self.subs_refresh, self.sub_toggle, self.sub_update = subs_refresh, sub_toggle, sub_update
        self.conn_show, self.traffic_redraw = conn_show, traffic_redraw
        # جستجوی اشتراک‌ها + باز/بستن همه
        box = sub.master
        bar = ttk.Frame(box.master)
        bar.pack(fill="x", pady=(0, 4), before=box)
        ttk.Label(bar, text="Search:").pack(side="left")
        self.sub_q = tk.StringVar()
        ttk.Entry(bar, textvariable=self.sub_q, width=22).pack(side="left", padx=4)
        ttk.Button(bar, text="Expand / collapse all", command=self.sub_toggle_all).pack(side="left", padx=4)
        self.sub_q.trace_add("write", lambda *_: self.subs_refresh())
        # کلیدها
        self.tree.bind("<Return>", lambda e: (self.start_selected(), "break")[1])
        sub.bind("<F5>", lambda e: self.sub_update(False))
        self.bind("<Control-f>", lambda e: self.table_find())
        self.bind_all("<Control-KeyPress>", self.table_find_key, add="+")        # کیبورد فارسی
        tr.bind("<ButtonPress-1>", self.traffic_click, add="+")
        tr.bind("<Right>", lambda e: self.traffic_toggle(tr.focus(), True))
        tr.bind("<Left>", lambda e: self.traffic_toggle(tr.focus(), False))
        # ستون‌ها
        self.cols_setup(sub, "sub", self.SUB_COLS, self.sub_context)
        self.cols_setup(conn, "conn", self.CONN_COLS, None)
        self.cols_setup(tr, "tr", self.TR_COLS, self.tr_popup)
        self._sub_sig = None
        self.subs_refresh()

    # ----- مرتب‌سازی -----
    def table_key(self, text):
        text = str(text)
        m = self._NUM_RE.match(text)
        if m:
            try:
                return 0, float(m.group(1)) * {"KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}.get(m.group(2), 1), ""
            except ValueError:
                pass
        if re.match(r"^(\d+:)?\d+:\d\d$", text):
            sec = 0
            for part in text.split(":"):
                sec = sec * 60 + int(part)
            return 0, sec, ""
        return 1, 0, text.strip().casefold()

    def table_sort_by(self, key, col):
        old, rev = self.settings.get(key + "_sort") or ["", False]
        self.settings[key + "_sort"] = [col, (not rev) if old == col else False]
        self.save_soon()
        if key == "sub":
            self._sub_sig = None
            self.subs_refresh()
        else:
            self.conn_arrange()

    def table_sorted(self, tv, key, ids):
        col, rev = self.settings.get(key + "_sort") or ["", False]
        if col not in tv["columns"]:
            return ids
        return sorted(ids, key=lambda i: self.table_key(tv.set(i, col)), reverse=bool(rev))

    def conn_arrange(self):
        tv = self.conn_tree
        for pos, iid in enumerate(self.table_sorted(tv, "conn", list(tv.get_children()))):
            tv.move(iid, "", pos)

    # ----- اشتراک‌ها -----
    def subs_unhide(self):
        tv = self.sub_tree
        for iid in self._sub_hidden:
            if tv.exists(iid):
                tv.move(iid, "", "end")
        self._sub_hidden = []

    def subs_arrange(self):
        """مرتب‌سازی و فیلتر؛ اکانت‌های باز همیشه زیر اشتراک خودشان می‌مانند."""
        self.subs_unhide()
        tv, blocks = self.sub_tree, {}
        head = None
        for iid in tv.get_children():
            if iid.startswith("a:"):
                blocks.setdefault(head, []).append(iid)
            else:
                head = iid
                blocks.setdefault(head, [])
        # ردیف‌های برگشته از فیلتر ته جدول‌اند: اکانت‌ها را دوباره زیر صاحبشان بگذار
        with self.tstore.lock:
            owner = {"a:" + a["id"]: a["sub_id"] for a in self.tstore.accounts}
        kids = {}
        for iid in tv.get_children():
            if iid.startswith("a:"):
                kids.setdefault(owner.get(iid), []).append(iid)
        q = self.sub_q.get().strip().casefold()
        pos = 0
        for sid in self.table_sorted(tv, "sub", [i for i in blocks if i]):
            rows = [sid] + kids.get(sid, [])
            text = " ".join(str(v) for r in rows for v in tv.item(r, "values"))
            if q and q not in text.casefold():
                tv.detach(*rows)
                self._sub_hidden += rows
                continue
            for r in rows:
                tv.move(r, "", pos)
                pos += 1

    def sub_toggle_all(self):
        with self.tstore.lock:
            every = {s["id"] for s in self.tstore.data["subs"]}
        self._sub_open = set() if every <= self._sub_open else every
        self.sub_open_save()
        self.subs_refresh()

    def sub_open_save(self):
        self.settings["sub_open"] = sorted(self._sub_open)
        self.save_soon()

    # ----- Ctrl+F -----
    def table_find(self):
        if self.current_tab() == "programs":
            self.find_program()
            return "break"
        names = {str(v) for v in (getattr(self, n, None) for n in ("acc_q", "sub_q", "conn_q", "clog_q", "tr_q")) if v}
        todo = [self]
        while todo:
            w = todo.pop()
            todo += w.winfo_children()
            if isinstance(w, (tk.Entry, ttk.Entry)) and str(w.cget("textvariable")) in names and w.winfo_viewable():
                w.focus_set()
                w.selection_range(0, "end")
                return "break"
        return None

    def table_find_key(self, e):
        if IS_WIN and e.keycode == 70 and (e.keysym or "").lower() != "f" and not e.state & 0x20000:
            if str(e.widget.winfo_toplevel()) == str(self):
                self.table_find()

    # ----- ستون‌ها: عرض ذخیره‌شده + مخفی‌کردن از راست‌کلیک سربرگ -----
    def cols_setup(self, tv, key, cols, menu_else):
        shown = list(tv["displaycolumns"])
        base = list(tv["columns"]) if shown == ["#all"] else shown
        for cid, width in (self.settings.get(key + "_widths") or {}).items():
            if cid in base and cid != "exp":
                tv.column(cid, width=int(width))

        def apply():
            hidden = self.settings.get(key + "_hidden") or []
            tv["displaycolumns"] = [c for c in base if c not in hidden]

        def toggle(c):
            self.settings[key + "_hidden"] = sorted(set(self.settings.get(key + "_hidden") or []) ^ {c})
            apply()
            self.save_soon()

        def right(e):
            if tv.identify_region(e.x, e.y) != "heading":
                return menu_else(e) if menu_else else None
            m = tk.Menu(self, tearoff=0)
            if key == "tr":                                     # «What is this column?» مثل قبل
                dc, n = list(tv["displaycolumns"]), tv.identify_column(e.x)[1:]
                cid = dc[int(n) - 1] if n.isdigit() and 0 < int(n) <= len(dc) else None
                if cid and f"tcol:{cid}" in self.HELP_TIPS:
                    m.add_command(label="What is this column?", command=lambda c=cid: self.help_tr_column(c))
                    m.add_separator()
            hidden = self.settings.get(key + "_hidden") or []
            for cid, title, _w in cols:
                if cid in base and cid not in ("exp", "name", "host", "path"):
                    m.add_command(label=("   " if cid in hidden else "✓ ") + tv.heading(cid, "text"),
                                  command=lambda c=cid: toggle(c))
            m.tk_popup(e.x_root, e.y_root)
            return "break"

        def store(_e=None):
            widths = {c: int(tv.column(c, "width")) for c in base}
            if widths != self.settings.get(key + "_widths"):
                self.settings[key + "_widths"] = widths
                self.save_soon()
        apply()
        tv.bind("<Button-3>", right)
        tv.bind("<ButtonRelease-1>", store, add="+")

    # ----- ترافیک: + / − و مقصدهای هر برنامه (فقط همین نشست، فقط حافظه) -----
    def traffic_out_label(self, out):
        if out == "direct":
            return fa_text("Direct")
        ref = out[5:] if out.startswith("acct-") else out
        return self.tunnel_label({"tunnel": ref}) or out

    def traffic_children(self, sel, cur):
        tv = self.tr_tree
        hosts = self.traffic.counter.hosts_snapshot()
        for iid in [i for i in tv.get_children() if not i.startswith("h:")]:
            key = self._tr_map.get(iid)
            mine = sorted(((h, v) for (app, h), v in hosts.items() if app == key), key=lambda x: -(x[1][0] + x[1][1]))
            name = tv.item(iid, "text").strip()
            opened = iid in self._tr_open_apps
            tv.item(iid, text=((" −  " if opened else " +  ") if mine else "     ") + name)
            if not (opened and mine):
                continue
            at = tv.index(iid) + 1
            for n, (host, (up, down, out)) in enumerate(mine[:100]):
                cells = {"path": host, "route": self.traffic_out_label(out), "session": fmt_bytes(up + down)}
                tv.insert("", at + n, iid=f"h:{iid}:{host}", text="          └ " + host,
                          values=tuple(cells.get(c, "") for c, _t, _w in self.TR_COLS))
        keep = [i for i in sel if tv.exists(i)]
        if set(keep) != set(tv.selection()):
            tv.selection_set(keep)
        if cur and tv.exists(cur):
            tv.focus(cur)

    def traffic_toggle(self, iid, want=None):
        if iid and not iid.startswith("h:"):
            if (iid not in self._tr_open_apps) if want is None else want:
                self._tr_open_apps.add(iid)
            else:
                self._tr_open_apps.discard(iid)
            self.traffic_redraw()
        return "break"

    def traffic_click(self, e):
        tv = self.tr_tree
        iid = tv.identify_row(e.y)
        if (e.state & 0x5 or not iid or iid.startswith("h:") or tv.identify_column(e.x) != "#0"
                or not tv.item(iid, "text").lstrip().startswith(("+", "−"))):
            return None
        bb = tv.bbox(iid, "#0")
        import tkinter.font as tkfont
        font = tkfont.nametofont("TkDefaultFont")
        # جای خالی تورفتگی + آیکون + علامت؛ کلیک روی خود نام = فقط انتخاب
        if not bb or e.x - bb[0] > 20 + 16 + font.measure(" +  ") + 8:
            return None
        tv.focus_set()
        tv.focus(iid)
        self.traffic_toggle(iid)
        return "break"

