    # ---------- 9C.7: Failover ----------
    def failover_groups(self):
        """گروه‌های failover با حداقل 2 عضو -> [(ref, نام, pool (primary اول، بقیه بر اساس delay), url تست)]."""
        out = []
        with self.tstore.lock:
            data = self.tstore.data
            delay = {a["id"]: (a.get("delay_ms") or 0) for a in data.get("accounts", [])}
            for g in data.get("groups", []):
                if not (isinstance(g, dict) and g.get("id") and group_mode(g) == "failover"):
                    continue
                pool = group_pool(data, g)
                if len(pool) < 2:
                    continue
                rest = sorted(pool[1:], key=lambda i: (delay.get(i, 0) <= 0, delay.get(i, 0)))
                url = g.get("url") or GROUP_DEFAULTS["url"]
                if not str(url).lower().startswith("https://"):      # Clash delay فقط https
                    url = GROUP_DEFAULTS["url"]
                out.append((group_ref(g), g.get("name") or "Failover", [pool[0]] + rest, url))
        return out

    def failover_name(self, aid):
        a = self.tstore.get_account(aid) if aid else None
        return (a.get("name") or a.get("address") or aid[:6]) if a else (aid or "?")

    def failover_tick(self):
        """از tunnel_tick صدا زده می‌شود؛ خودش با interval کنترل می‌شود. پایش توی thread؛ اعمال نتیجه توی thread اصلی."""
        cfg = failover_cfg(self.settings)
        now = time.time()
        if now - getattr(self, "_fo_last", 0) < cfg["interval"] or getattr(self, "_fo_busy", False):
            return
        self._fo_last = now
        if not self.core.running() or not self.core.clash:
            return
        groups = self.failover_groups()
        if not groups:
            return
        self._fo_busy = True
        clash = self.core.clash
        states = self.__dict__.setdefault("_fo", {})

        def job():
            events = []
            for ref, name, pool, url in groups:
                try:
                    info = clash.request("GET", "/proxies/" + urllib.parse.quote(ref, safe=""), timeout=3)
                except CoreError:
                    continue                       # این گروه توی هسته‌ی فعلی نیست (برنامه‌ای ازش استفاده نمی‌کند)
                if str(info.get("type", "")).lower() != "selector":
                    continue
                cur = str(info.get("now") or "")
                cur = cur[5:] if cur.startswith("acct-") else ""
                t = time.time()
                st = states.get(ref)
                if st is None or st.get("primary") != pool[0]:
                    st = states[ref] = failover_state(pool[0], t)
                if cur in pool and st["active"] != cur:      # هسته ری‌استارت شده (selector به primary برگشته) یا دستی عوض شده
                    st.update(active=cur, since=t, fails=0, back_ok=0, warned=False)

                def probe(aid):
                    try:
                        return clash.delay("acct-" + aid, url, 5000)
                    except CoreError:
                        return 0
                for kind, a, b in failover_step(st, pool, probe, cfg, t):
                    if kind in ("switch", "revert"):
                        try:
                            clash.select(ref, "acct-" + b)
                        except CoreError:
                            st.update(active=a, since=t, back_ok=0)
                            kind = "selectfail"
                    events.append((name, kind, a, b))
            return events

        def done(ok, res):
            self._fo_busy = False
            if not ok:
                self.log(f"failover: error {type(res).__name__}")
                return
            self.failover_events(res)
        self.run_bg(job, done)

    def failover_events(self, events):
        for gname, kind, a, b in events:
            na, nb = self.failover_name(a), self.failover_name(b) if b else ""
            text = {"switch": f"{gname}: {na} → {nb}", "revert": f"{gname}: back to primary {nb}",
                    "down": f"{gname}: {na} not responding (failover is off)",
                    "alldown": f"{gname}: no working account found",
                    "recovered": f"{gname}: {na} is back", "selectfail": f"{gname}: switch to {nb} failed"}.get(kind)
            if not text:
                continue
            self.log(f"failover: {kind} {text}")
            self.tray_notify("notify_tunnel", "Tunnel failover", text)
            if kind in ("switch", "revert", "alldown", "selectfail"):
                self.flash("Failover: " + text, 10)
        if events:
            self.acc_refresh()

    def failover_toggle(self, parent=None):
        on = bool(self.o_failover.get())
        if on and not messagebox.askyesno(
                "Failover", fa_text('When on, if the active account of a Failover group fails several times in a row, programs move to a backup account automatically (no restart) and return once the main account is stable. The exit IP may change. Turn it on?'), parent=parent or self):
            self.o_failover.set(False)
            return
        self.settings["failover_on"] = on
        self.save_soon()
        self.log(f"failover: {'enabled' if on else 'disabled (warn only)'}")

    def failover_dialog(self):
        self.mini_guard()
        cfg = failover_cfg(self.settings)
        dlg = tk.Toplevel(self)
        dlg.title("Failover settings")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        rows = (("failover_m", "Failures before switching (1-20)", cfg["m"]),
                ("failover_interval_s", "Check every (s, 5-600)", cfg["interval"]),
                ("failover_back_n", "Good checks before going back (1-50)", cfg["back_n"]),
                ("failover_dwell_s", "Stay on backup at least (s, ≥30)", cfg["dwell"]))
        vars_ = {}
        for key, label, val in rows:
            row = ttk.Frame(frm)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=36).pack(side="left")
            vars_[key] = tk.StringVar(value=str(val))
            EditEntry(row, vars_[key], width=8).pack(side="left")
        ttk.Label(frm, foreground="#666666", wraplength=420, justify="left", text=(
            fa_text('Every few seconds the active account of each Failover group is tested. After N failures in a row the best backup is chosen. Return to the main account happens only after a minimum time and several good tests in a row (to avoid flapping). With Failover off it only warns.'))).pack(anchor="w", pady=(8, 0))

        def save():
            try:
                new = {k: int(v.get()) for k, v in vars_.items()}
            except ValueError:
                messagebox.showerror("Failover", fa_text('Enter numbers only.'), parent=dlg)
                return
            ok = (1 <= new["failover_m"] <= 20 and 5 <= new["failover_interval_s"] <= 600 and
                  1 <= new["failover_back_n"] <= 50 and 30 <= new["failover_dwell_s"] <= 86400)
            if not ok:
                messagebox.showerror("Failover", fa_text('Numbers are out of range.'), parent=dlg)
                return
            self.settings.update(new)
            self.save_soon()
            dlg.destroy()
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Save", command=save).pack(side="right")
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        self._center(dlg, 480)
        self._modal(dlg)

    def failover_status(self):
        dlg = tk.Toplevel(self)
        dlg.title("Failover status")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        cols = ("group", "primary", "active", "fails", "since")
        tv = ttk.Treeview(frm, columns=cols, show="headings", height=8)
        for c, t, w in (("group", "Group", 150), ("primary", "Primary", 150), ("active", "Active", 150),
                        ("fails", "Fails", 55), ("since", "Since", 120)):
            tv.heading(c, text=t)
            tv.column(c, width=w, anchor="w")
        tv.pack(fill="both", expand=True)
        groups = self.failover_groups()
        states = getattr(self, "_fo", {})
        for ref, name, pool, _url in groups:
            st = states.get(ref)
            tv.insert("", "end", values=(name, self.failover_name(pool[0]),
                                         self.failover_name(st["active"]) if st else "—",
                                         st["fails"] if st else "—",
                                         time.strftime("%H:%M:%S", time.localtime(st["since"])) if st else "—"))
        if not groups:
            ttk.Label(frm, text=fa_text('There is no Failover group. Choose Failover mode in Auto groups.')).pack(anchor="w", pady=6)
        ttk.Button(frm, text="Close", command=dlg.destroy).pack(anchor="e", pady=(8, 0))
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg, 640)

    def failover_revert(self):
        """همه‌ی گروه‌های Failover را دستی به primary برگردان (Revert)."""
        if not self.core.running() or not self.core.clash:
            messagebox.showinfo("Failover", fa_text('The core is off; from the next Start everything is on primary.'), parent=self)
            return
        groups, clash = self.failover_groups(), self.core.clash
        states = self.__dict__.setdefault("_fo", {})

        def job():
            n = 0
            for ref, _name, pool, _url in groups:
                try:
                    clash.select(ref, "acct-" + pool[0])
                except CoreError:
                    continue
                states[ref] = failover_state(pool[0], time.time())
                n += 1
            return n

        def done(ok, res):
            if ok:
                self.log(f"failover: manual revert ({res} groups)")
                self.flash(f"Failover: {res} group(s) back on primary", 6)
                self.acc_refresh()
            else:
                self.log(f"failover: revert error {type(res).__name__}")
        self.run_bg(job, done)

    def failover_box(self, parent, dlg):
        """SZ6: بخش Failover داخل پنجره‌ی گروه‌های خودکار (قبلا زیرمنوی دکمه‌ی Add)."""
        box = ttk.LabelFrame(parent, text="Failover", padding=8)
        self.o_failover = tk.BooleanVar(value=bool(self.settings.get("failover_on")))
        ttk.Checkbutton(box, text="Enabled (switch automatically)", variable=self.o_failover,
                        command=lambda: self.failover_toggle(dlg)).pack(side="left", padx=(0, 10))
        for text, cmd in (("Settings...", self.failover_dialog), ("Status...", self.failover_status),
                          ("Revert all to primary", self.failover_revert)):
            ttk.Button(box, text=text, command=cmd).pack(side="left", padx=3)
        return box

