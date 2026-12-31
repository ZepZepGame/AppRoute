    # ---------- TP1-TP3: گزارش تست‌ها و نوار درصد در پایین تب Tunnel ----------
    TREP_KINDS = {"tcp": "TCP ping", "real": "Delay test", "speed": "Speed test", "info": "IP info",
                  "via": "Chain test"}
    TREP_MAX = 2000
    TREP_CLOSE_S = 10

    def trep_dock(self, body):
        """یک ردیف پایین تب: ستون 0 = خط وضعیت (tun_status، 250)، ستون 1 = نوار پیشرفت تست‌ها (260)."""
        for en, fa in (("TCP ping", "پینگ تی‌سی‌پی"), ("Chain test", "تست زنجیره"), ("Test report", "گزارش تست‌ها"),
                       ("{0} · {1} of {2} · OK {3} · Failed {4}", "{0} · {1} از {2} · موفق {3} · ناموفق {4}"),
                       (" · last: {0}: {1}", " · آخرین: {0}: {1}"),
                       ("Time", "زمان"), ("Test", "تست"), ("Result", "نتیجه"), ("Details", "شرح"),
                       ("OK", "موفق"), ("Failed", "ناموفق"), ("Not tested", "تست نشد"),
                       ("No test has run yet", "هنوز تستی اجرا نشده است"),
                       ("Closes in {0} s", "تا {0} ثانیه‌ی دیگر بسته می‌شود")):
            FA_UI.setdefault(en, fa)
        self._trep_rows = collections.deque(maxlen=self.TREP_MAX)
        self._trep_n = 0
        self._trep_dlg = self._trep_job = None
        self.test_dock = ttk.Frame(body)
        self.test_dock.pack(side="bottom", fill="x")
        self.test_dock.columnconfigure(0, weight=1)

    def trep_click(self, *widgets):
        for w in widgets:
            w.configure(cursor="hand2")
            w.bind("<Button-1>", self.trep_show)

    def trep_add(self, kind, name, state, result, detail=""):
        self._trep_rows.append((time.strftime("%H:%M:%S"), kind, name, state, result, detail))
        self._trep_n += 1

    def trep_name(self, aid):
        with self.tstore.lock:
            a = self.tstore.get_account(aid)
            return (a or {}).get("name") or "?"

    def trep_result(self, kind, payload):
        """نتیجه‌ی یک تست (همان payload گیرنده‌های 260/270/380) -> یک ردیف گزارش."""
        if kind == "delay":
            kind, aid, good, val = payload
            name = self.trep_name(aid)
        elif kind == "via":
            aid, relay, good, val = payload
            name = f"{self.trep_name(relay)} → {self.trep_name(aid)}"
        else:
            aid, name, good, val = payload
        if isinstance(val, TestCancelled):
            return
        if isinstance(val, TestAborted):
            self.trep_add(kind, name, "Not tested", "")
        elif not good:
            why = (self.acc_msg.get(aid) if kind in ("tcp", "real") else "") or test_fail_text(val)
            self.trep_add(kind, name, "Failed", "", mask_secret(str(why)))
        elif kind == "speed":
            up = f"  ↑ {val['up']:.1f}" if val.get("up") else ""
            self.trep_add(kind, name, "OK", f"↓ {val['down']:.1f}{up} Mbps")
        elif kind == "info":
            self.trep_add(kind, name, "OK", " · ".join(str(val[k]) for k in ("country", "isp") if val.get(k)))
        else:
            self.trep_add(kind, name, "OK", f"{int(val)} ms")

    def trep_line(self):
        st = getattr(self, "_test_stat", None) or {}
        kind = st.get("kind", "")
        text = fa_text("{0} · {1} of {2} · OK {3} · Failed {4}").format(
            fa_text(self.TREP_KINDS.get(kind, kind)), st.get("done", 0), st.get("n", 0),
            st.get("ok", 0), st.get("bad", 0))
        ft = getattr(self, "_ft", None)
        if ft:                                      # مرحله‌ی تست کامل
            text = f"{ft['i'] + 1}/{ft['n']} · " + text
        if self._trep_rows:
            _t, _k, name, state, result, detail = self._trep_rows[-1]
            text += fa_text(" · last: {0}: {1}").format(name, result or fa_msg(detail) or fa_text(state))
        return text

    def trep_tick(self):
        """فقط درصد کنار نوار؛ متن را هر نتیجه خودش می‌نویسد (بدون پرش)."""
        self._trep_job = None
        if not (self._test_busy or getattr(self, "_ft", None)):
            return
        st = getattr(self, "_test_stat", None) or {}
        total = st.get("n", 0)
        self.test_pct.configure(text=f"{int(100 * st.get('done', 0) / total) if total else 0}%")
        self.ft_pct.configure(text=f"{int(float(self.ft_bar['value']) / 10)}%")
        self._trep_job = self.after(300, self.trep_tick)

    def trep_sync(self):
        """از acc_progress_sync (شروع و پایان هر تست)."""
        if not self._trep_job:
            self.trep_tick()

    def trep_show(self, _e=None):
        """کادر شرح همه‌ی تست‌ها؛ بعد از TREP_CLOSE_S ثانیه خودش بسته می‌شود (کلیک دوباره = از نو)."""
        if self._trep_dlg is not None and self._trep_dlg.winfo_exists():
            self._trep_dlg.destroy()
        dlg = self._trep_dlg = tk.Toplevel(self)
        dlg.title(fa_text("Test report"))
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=8)
        frm.pack(fill="both", expand=True)
        foot = ttk.Label(frm)
        foot.pack(side="bottom", anchor="w", pady=(6, 0))
        cols = (("time", "Time", 70), ("test", "Test", 90), ("name", "Name", 200), ("state", "Result", 80),
                ("value", "Details", 260))
        tv = ttk.Treeview(frm, columns=[c[0] for c in cols], show="headings", height=16)
        rtl = get_lang() == "fa"
        for cid, title, width in cols:
            tv.heading(cid, text=fa_text(title))
            tv.column(cid, width=width, anchor="e" if rtl else "w")
        if rtl:
            tv.configure(displaycolumns=[c[0] for c in cols][::-1])
        vsb = ttk.Scrollbar(frm, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        seen = [-1]
        ends = time.time() + self.TREP_CLOSE_S

        def step():
            if not dlg.winfo_exists():
                return
            left = int(ends - time.time() + 0.999)
            if left <= 0:
                dlg.destroy()
                return
            if seen[0] != self._trep_n:
                seen[0] = self._trep_n
                tv.delete(*tv.get_children())
                for when, kind, name, state, result, detail in reversed(self._trep_rows):   # تازه‌ترین بالا
                    tv.insert("", "end", values=(when, fa_text(self.TREP_KINDS.get(kind, kind)), name,
                                                 fa_text(state), result or fa_msg(detail)))
            note = "" if self._trep_rows else fa_text("No test has run yet") + " · "
            foot.configure(text=note + fa_text("Closes in {0} s").format(left))
            dlg.after(250, step)

        dlg.bind("<Escape>", lambda e: dlg.destroy())
        step()
        self._center(dlg)

    def _trep_hook(fn, kind):
        def run(self, ok, payload):
            fn(self, ok, payload)
            try:
                self.trep_result(kind, payload)
                self.tun_status.config(text=self.trep_line())
            except Exception as e:                  # گزارش هرگز تست را خراب نکند
                self.log(f"test report: {type(e).__name__}")
        return run

    def _trep_progress(fn):
        def acc_progress_sync(self):
            fn(self)
            self.trep_sync()
        return acc_progress_sync

    acc_test_result = _trep_hook(acc_test_result, "delay")
    acc_speed_result = _trep_hook(acc_speed_result, "speed")
    acc_info_result = _trep_hook(acc_info_result, "info")
    via_result = _trep_hook(via_result, "via")
    acc_progress_sync = _trep_progress(acc_progress_sync)
    del _trep_hook, _trep_progress

