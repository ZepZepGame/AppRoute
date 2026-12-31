    # ---------- FC4/FC5/FC12: «اتصال به هر قیمتی» — موتور جستجو (منطق نامزدها در 234؛ پنجره = FC6) ----------
    # نتیجه‌ها هیچ‌جا روی اکانت ثبت نمی‌شوند، تونل زنده دست‌نخورده می‌ماند و زنجیره‌ی temp ذخیره نمی‌شود.
    FORCE_BATCH = 16            # نامزدهای هر دور (برای زنجیره‌ی temp هر دور یک ری‌استارت هسته‌ی تست)
    FORCE_WORKERS = 8

    def force_start(self, text, on_event=None, on_done=None, kinds=None):
        """-> False اگر تست دیگری در جریان است. نشانی نامعتبر = ValueError.
        on_event(dict) و on_done(dict) در thread اصلی صدا زده می‌شوند. لغو: force_cancel()."""
        url, host = force_target(text)
        if self._test_busy:
            return False
        site = bool(url)                    # FC12: بدون سایت = فقط یک راه کارکننده؛ «مستقیم» امتحان نمی‌شود
        if not site:
            url = self.test_cfg("test_url")
        tmo = int(self.test_cfg("test_timeout_ms"))
        accounts, chains = self.force_snapshot()
        self._test_busy = True
        self._test_cancel.clear()
        self._test_stat = {"kind": "force", "n": len(accounts) + len(chains), "done": 0, "ok": 0, "bad": 0}
        self.test_cancel_btn.state(["!disabled"])

        def emit(ok, ev):
            if on_event:
                on_event(ev)

        def note(cand, result, why="", ms=0):
            self._bgq.put((emit, (True, {"cand": cand, "result": result, "why": why, "ms": ms, "host": host})))

        def done(ok, res):
            self._test_busy = False
            self.test_cancel_btn.state(["disabled"])
            self._tcore_last = time.time()
            self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
            if not ok:
                self.log(f"force connect failed: {type(res).__name__}: {mask_secret(str(res))}")
                res = {"found": None, "tried": 0, "reason": "error", "error": mask_secret(str(res))}
            self.log(f"force connect: {res['reason']}, tried {res['tried']}")       # بدون نشانی سایت (R6)
            found = res["found"]
            if found and found["kind"] != "direct":          # FC14: دفعه‌ی بعد اول همین (فقط id اکانت‌ها)
                self.settings["force_last"] = {"hops": list(found["hops"])}
                self.save_soon()
            if on_done:
                on_done(res)

        last = dict(self.settings.get("force_last") or {})
        self.run_bg(lambda: self.force_search(url, site, accounts, chains, tmo, note, kinds, last), done)
        return True

    # --- RQ10: اشتراک‌های بدون حساب (Opera، Hola، VLESS رایگان) ---
    FORCE_SUB_AGE = 6 * 3600

    def force_snapshot(self):
        with self.tstore.lock:
            free = {s["id"] for s in self.tstore.data["subs"] if s["url"] in FORCE_FREE_SUBS}
            accounts = [dict(a, _free=a.get("sub_id") in free) for a in self.tstore.accounts]
            chains = [dict(c) for c in self.tstore.data.get("chains") or []]
        return accounts, chains

    def force_prepare(self, parent, kinds, ready):
        """اشتراک‌های دسته‌های تیک‌خورده را می‌سازد/تازه می‌کند (سرویس عمومی: یک بار هشدار).
        ready(kinds) همیشه صدا زده می‌شود؛ با «نه» دسته‌های عمومی از kinds حذف می‌شوند."""
        kinds = set(kinds)
        bundled = psiphon_bundled_config() if "psiphon" in kinds else ""
        if bundled and not psiphon_available():       # کانفیگ داخل exe است ولی هسته نه
            if messagebox.askyesno("Psiphon", fa_text("The Psiphon core is not downloaded. Download it now?"),
                                   parent=parent):
                def got(ok, res):
                    if not ok:
                        self.log(f"psiphon: core download failed: {mask_secret(str(res))[:200]}")
                    self.force_prepare(parent, kinds if ok else kinds - {"psiphon"}, ready)
                self.run_bg(psiphon_download, got)
                return
            kinds.discard("psiphon")
            bundled = ""
        secret = ""
        if bundled:
            try:
                secret = protect_secret(bundled)
            except OSError:
                self.log("psiphon: the bundled config could not be encrypted")
        public = kinds & {"free", "opera", "hola", "tor", "vpngate"}
        if public and not self.settings.get("force_noacct"):
            if not messagebox.askyesno(fa_text("Connect at any cost"), fa_text(
                    "Free services (public servers, Opera, Hola, Tor) are run by unknown or third parties "
                    "who can see your traffic. Tor here is not anonymity. Do not use them for sensitive things. "
                    "Use them?"), icon="warning", parent=parent):
                return ready(kinds - public)
            self.settings["force_noacct"] = True
            self.save_soon()
        wanted = [(kind, name, url) for kind, name, url in
                  (("opera", "Opera VPN", "opera://"), ("hola", "Hola VPN", "hola://"), ("tor", "Tor", TOR_SUB_URL))
                  if kind in kinds]
        if "free" in kinds:
            wanted += [("free", f"Free servers {n}", url) for n, url in enumerate(FORCE_FREE_SUBS, 1)]
        psiphon_url = PSIPHON_SUB_PREFIX + psiphon_text_hash(bundled) if secret else ""
        if psiphon_url:
            wanted.append(("psiphon", "Psiphon", psiphon_url))
        todo = []
        with self.tstore.lock:
            have = {s["url"]: s for s in self.tstore.data["subs"]}
            for _kind, name, url in wanted:
                sub = have.get(url) or self.tstore.add_sub(name, url)
                if url == psiphon_url:
                    sub["psiphon"] = secret
                stale = url in FORCE_FREE_SUBS and time.time() - sub["last_update"] > self.FORCE_SUB_AGE
                if sub["enabled"] and (not sub["count"] or stale):
                    todo.append(sub["id"])
        self.tstore.save()
        left = [1]

        def one(*_a):
            left[0] -= 1
            if not left[0]:
                self.subs_refresh()
                self.acc_refresh()
                ready(kinds)
        for sid in todo:
            left[0] += 1
            if not self.sub_update_async(sid, one):
                left[0] -= 1
        one()

    FA_UI.setdefault("Free services (public servers, Opera, Hola, Tor) are run by unknown or third parties "
                     "who can see your traffic. Tor here is not anonymity. Do not use them for sensitive things. "
                     "Use them?",
                     "گرداننده‌ی سرویس‌های رایگان (سرورهای عمومی، اپرا، هولا، تور) ناشناس یا شخص ثالث است و "
                     "ترافیک شما را می‌بیند. تور در اینجا ناشناسی نمی‌دهد. برای کار حساس استفاده نکنید. استفاده شوند؟")
    FA_UI.setdefault("Getting free servers...", "در حال گرفتن سرورهای رایگان...")

    # --- FC6: پنجره ---
    def force_window(self):
        for en, fa in (("Connect at any cost", "اتصال به هر قیمتی"), ("Stop", "توقف"),
                       ("A filtered site to test against (empty = only check that the VPN works):",
                        "یک سایت فیلترشده برای سنجش (خالی = فقط کار کردن وی‌پی‌ان سنجیده شود):"),
                       ("Warning: this site opens without VPN, so it cannot show whether a route passes filtering.",
                        "هشدار: این سایت بدون وی‌پی‌ان هم باز می‌شود؛ پس نشان نمی‌دهد یک راه از فیلتر رد می‌شود یا نه."),
                       ("Tried {0} of {1} · {2} s", "امتحان‌شده {0} از {1} · {2} ثانیه"),
                       ("Direct", "مستقیم"), ("Worked", "موفق"), ("Refused", "راه نداد"), ("Failed", "ناموفق"),
                       ("Route found: {0}", "راه پیدا شد: {0}"), ("Cancelled", "لغو شد"),
                       ("What to test:", "چه چیزهایی تست شود:"), ("My accounts", "اکانت‌های من"),
                       ("Saved chains", "زنجیره‌های ذخیره‌شده"), ("Automatic chains", "زنجیره‌های خودکار"),
                       ("Free servers", "سرورهای رایگان"), ("Opera", "اپرا"), ("Hola", "هولا"),
                       ("Psiphon", "سایفون"), ("Tor", "تور"), ("VPN Gate", "وی‌پی‌ان گیت"),
                       ("Add Psiphon config...", "افزودن تنظیم سایفون..."), ("Get VPN Gate list", "گرفتن فهرست وی‌پی‌ان گیت"),
                       ("Select at least one item", "دست‌کم یک مورد را تیک بزنید"),
                       ("Psiphon has no accounts yet; add its config first",
                        "سایفون هنوز اکانتی ندارد؛ اول تنظیمش را اضافه کنید"),
                       ("VPN Gate has no servers yet; get its list first",
                        "وی‌پی‌ان گیت هنوز سروری ندارد؛ اول فهرستش را بگیرید"),
                       ("Tried {0} · {1} s", "امتحان‌شده {0} · {1} ثانیه"),
                       ("Every route was tried, none worked", "همه‌ی راه‌ها امتحان شد و هیچ‌کدام کار نکرد"),
                       ("The test stopped", "تست متوقف شد"), ("Save as account", "ذخیره به عنوان اکانت"),
                       ("{0}% · tried {1} of {2} · {3} s", "{0}٪ · امتحان‌شده {1} از {2} · {3} ثانیه"),
                       ("List 100% · automatic chains: {0} tried · {1} s",
                        "فهرست ۱۰۰٪ · زنجیره‌های خودکار: {0} امتحان‌شده · {1} ثانیه"),
                       ("The Psiphon core is not downloaded. Download it now?",
                        "هسته‌ی سایفون دانلود نشده است. همین حالا دانلود شود؟"),
                       ("Psiphon sent no country list; try again", "سایفون فهرست کشوری نداد؛ دوباره امتحان کنید"),
                       ("Make default", "پیش‌فرض کن"), ("Saved", "ذخیره شد"),
                       ("Reasons:", "علت‌ها:"), ("Refresh subscriptions", "تازه‌سازی اشتراک‌ها"),
                       ("Test accounts", "تست اکانت‌ها"),
                       ("Enter a site address such as example.com",
                                                               "نشانی سایت را وارد کنید، مثل example.com"),
                       ("A test is already running (press Cancel or wait)", "تست دیگری در حال اجراست")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)
        old = getattr(self, "_force_dlg", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        dlg = self._force_dlg = tk.Toplevel(self)
        dlg.title(fa_text("Connect at any cost"))
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="A filtered site to test against (empty = only check that the VPN works):").pack(anchor="w")
        query = tk.StringVar()
        entry = EditEntry(frm, query, width=60)
        entry.pack(fill="x", pady=4)
        picks = ttk.LabelFrame(frm, text=fa_text("What to test:"), padding=6)
        picks.pack(fill="x", pady=(0, 6))
        saved = set(self.settings.get("force_kinds") or FORCE_DEFAULT_KINDS)
        flags, checks = {}, {}
        labels = dict(zip(FORCE_KINDS, ("My accounts", "Saved chains", "Automatic chains", "Free servers",
                                        "Opera", "Hola", "Psiphon", "Tor", "VPN Gate")))
        for n, kind in enumerate(FORCE_KINDS):
            flags[kind] = tk.BooleanVar(dlg, kind in saved)
            checks[kind] = ttk.Checkbutton(picks, variable=flags[kind])
            checks[kind].grid(row=n // 3, column=n % 3, sticky="w", padx=(0, 12))
        extra = ttk.Frame(picks)
        extra.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        has_psiphon = bool(psiphon_bundled_config())
        if not has_psiphon:
            ttk.Button(extra, text=fa_text("Add Psiphon config..."), command=self.psiphon_add).pack(side="left", padx=(0, 6))
        ttk.Button(extra, text=fa_text("Get VPN Gate list"), command=self.vpngate_get).pack(side="left")

        def counts():
            accounts, chains = self.force_snapshot()
            total = collections.Counter(force_kind(a) for a in accounts)
            total["chains"] = len(chains)
            return total

        def recount(_e=None):
            total = counts()
            for kind, box_ in checks.items():
                tail = f" ({total[kind]})" if total[kind] else ""
                box_.config(text=fa_text(labels[kind]) + tail)
        recount()
        dlg.bind("<FocusIn>", recount)
        bar = ttk.Frame(frm)
        bar.pack(fill="x")
        progress = ttk.Progressbar(frm, maximum=100)
        progress.pack(fill="x", pady=6)
        status = ttk.Label(frm, text="")
        status.pack(anchor="w")
        style = ttk.Style()
        box = tk.Frame(frm)
        box.pack(fill="both", expand=True, pady=(4, 0))
        log = tk.Text(box, width=70, height=16, wrap="word", state="disabled", relief="flat",
                      bg=style.lookup("TFrame", "background") or "white",
                      fg=style.lookup("TLabel", "foreground") or "black")
        scroll = ttk.Scrollbar(box, orient="vertical", command=log.yview)
        log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        log.pack(side="left", fill="both", expand=True)
        log.tag_configure("line", justify="right" if get_lang() == "fa" else "left")
        state = {"run": False, "n": 0, "t": 0.0}
        names = {}

        def add(text):
            log.configure(state="normal")
            log.insert("end", text + "\n", "line")
            log.configure(state="disabled")
            log.see("end")

        def route(cand):
            if cand["kind"] == "direct":
                return fa_text("Direct")
            return " -> ".join(names.get(h, "?") for h in cand["hops"])

        def percent():
            return min(100, int(100 * state["main"] / max(1, state["total"])))

        def show():                             # درصد فهرست؛ زنجیره‌های خودکار تعدادشان عملاً بی‌پایان است
            took = int(time.time() - state["t"])
            endless = state["auto"] and state["temp"] and state["main"] >= state["total"]
            if endless:
                if str(progress["mode"]) != "indeterminate":
                    progress.config(mode="indeterminate")
                    progress.start(15)
                status.config(text=fa_text("List 100% · automatic chains: {0} tried · {1} s").format(state["temp"], took))
            else:
                progress["value"] = percent()
                status.config(text=fa_text("{0}% · tried {1} of {2} · {3} s").format(
                    percent(), state["main"], state["total"], took))

        def tick():
            if dlg.winfo_exists() and state["run"] and not state.get("prep"):
                show()
                dlg.after(500, tick)

        def stop_bar(full):
            progress.stop()
            progress.config(mode="determinate", value=100 if full else percent())

        def event(ev):
            if not dlg.winfo_exists():
                return
            state["n"] += 1
            if ev["result"] == "ok":
                state["ms"] = ev["ms"]
            else:
                state["why"][fa_text(ev["why"] or "Failed")] += 1
            state["temp" if ev["cand"]["kind"] == "temp" else "main"] += 1
            show()
            word = {"ok": "Worked", "refused": "Refused"}.get(ev["result"], "Failed")
            extra = f" ({fa_text(ev['why'])})" if ev["why"] else ""
            ms = f"  {ev['ms']} ms" if ev["ms"] else ""
            add(f"{int(time.time() - state['t'])}s  {route(ev['cand'])}: {fa_text(word)}{extra}{ms}")
            if ev["cand"]["kind"] == "direct" and ev["result"] == "ok":
                add(fa_text("Warning: this site opens without VPN, so it cannot show whether a route passes filtering."))

        def finished(res):
            if not dlg.winfo_exists():
                return
            state["run"] = False
            go.state(["!disabled"])
            stop.state(["disabled"])
            stop_bar(res["reason"] == "exhausted")
            recount()
            if res["found"]:
                text = fa_text("Route found: {0}").format(route(res["found"]))
            else:
                text = fa_text({"cancel": "Cancelled",
                                "exhausted": "Every route was tried, none worked"}.get(res["reason"], "The test stopped"))
            status.config(text=text)
            add(text)
            offer(res["found"])
            if not res["found"] and res["reason"] == "exhausted":
                suggest()

        def suggest():                                    # FC8
            if state["why"]:
                add(fa_text("Reasons:") + " " + " · ".join(f"{w} ×{n}" for w, n in state["why"].most_common(4)))
            for text, cmd in (("Refresh subscriptions", lambda: self.sub_update(True)),
                              ("Test accounts", lambda: self.acc_test("real", "all"))):
                ttk.Button(tips, text=fa_text(text), command=cmd).pack(side="left", padx=(0, 4))
            tips.pack(fill="x", pady=(6, 0))

        def offer(cand):                                  # FC13
            if not cand or cand["kind"] == "direct":
                return
            single = cand["kind"] == "account"
            if single and not state["site"] and state["ms"]:      # نتیجه‌ی تست سایت delay اکانت را عوض نمی‌کند
                with self.tstore.lock:
                    a = self.tstore.get_account(cand["hops"][0])
                    if a is not None:
                        a.update(delay_ms=int(state["ms"]), test_kind="real")
                self.tstore.save()
                self.acc_refresh()
            state["cand"] = cand
            keep.config(text=fa_text("Make default" if single else "Save as account"))
            keep.pack(side="left")

        def save_route():
            cand = state["cand"]
            if cand["kind"] == "account":
                self.tstore.set_default(cand["hops"][0])
                self.acc_refresh()
            else:
                if cand["kind"] == "chain":
                    c = next((x for x in self.chain_list() if chain_ref(x) == cand["ref"]), None)
                    err = "" if c else "Chain not found"
                else:
                    c, err = self.tstore.add_chain(route(cand)[:60], cand["hops"])
                if err:
                    status.config(text=fa_text(err))
                    return
                if state["ms"]:
                    c.update(delay_ms=int(state["ms"]), last_test=int(time.time()))
                self.chain_changed()
            keep.pack_forget()
            status.config(text=fa_text("Saved"))

        def idle():
            state["run"] = False
            go.state(["!disabled"])
            stop.state(["disabled"])
            progress.stop()
            progress.config(mode="determinate", value=0)

        def halt():
            if state.get("prep"):                       # RQ10: توقف وسط دانلود اشتراک‌ها
                state["prep"] = None
                idle()
                status.config(text=fa_text("Cancelled"))
            else:
                self.force_cancel()

        def start(_e=None):
            if state["run"]:
                return
            try:
                force_target(query.get())
            except ValueError as e:
                status.config(text=fa_text(str(e)))
                return
            kinds = {k for k, v in flags.items() if v.get()}
            if not kinds - {"auto"}:
                status.config(text=fa_text("Select at least one item"))
                return
            self.settings["force_kinds"] = [k for k in FORCE_KINDS if k in kinds]
            self.save_soon()
            token = state["prep"] = object()
            state["run"] = True
            go.state(["disabled"])
            stop.state(["!disabled"])
            status.config(text=fa_text("Getting the Psiphon country list; this can take a few minutes..."
                                       if "psiphon" in kinds else "Getting free servers..."))
            progress.config(mode="indeterminate")
            progress.start(15)

            def ready(picked):
                if dlg.winfo_exists() and state.get("prep") is token:
                    state["prep"] = None
                    idle()
                    recount()
                    search(picked)
            self.force_prepare(dlg, kinds, ready)

        def search(kinds):
            names.clear()
            names.update(self.chain_names())
            keep.pack_forget()
            tips.pack_forget()
            for child in tips.winfo_children():
                child.destroy()
            total = counts()
            site = bool(query.get().strip())
            accounts, chains = self.force_snapshot()
            main = sum(1 for c in force_candidates(accounts, chains, direct=site, kinds=kinds, max_hops=1) if c)
            state.update(n=0, t=time.time(), ms=0, site=site, why=collections.Counter(), main=0, temp=0,
                         total=main, auto="auto" in kinds)
            try:
                if not self.force_start(query.get(), event, finished, kinds):
                    status.config(text=fa_text("A test is already running (press Cancel or wait)"))
                    return
            except ValueError as e:
                status.config(text=fa_text(str(e)))
                return
            state["run"] = True
            progress.stop()
            progress.config(mode="determinate", value=0)
            log.configure(state="normal")
            log.delete("1.0", "end")
            log.configure(state="disabled")
            for kind, note_ in (("psiphon", "Psiphon sent no country list; try again" if has_psiphon else
                                 "Psiphon has no accounts yet; add its config first"),
                                ("vpngate", "VPN Gate has no servers yet; get its list first")):
                if kind in kinds and not total[kind]:
                    add(fa_text(note_))
            go.state(["disabled"])
            stop.state(["!disabled"])
            tick()

        def close(_e=None):
            if state["run"]:
                self.force_cancel()
            dlg.destroy()

        go = ttk.Button(bar, text="Connect at any cost", command=start, style="Accent.TButton")
        go.pack(side="left")
        stop = ttk.Button(bar, text="Stop", command=halt)
        stop.pack(side="left", padx=6)
        stop.state(["disabled"])
        keep = ttk.Button(bar, command=save_route)
        tips = ttk.Frame(frm)
        entry.bind("<Return>", start)
        dlg.bind("<Escape>", close)
        dlg.protocol("WM_DELETE_WINDOW", close)
        self._center(dlg)
        entry.focus_set()

    def force_mark_via(self, ok, payload):
        """FC11 (thread اصلی): اکانت مرده‌ای که آخر یک زنجیره جواب داد پینگ ⛓ می‌گیرد (همان فیلدهای CH14)."""
        hops, ms = payload
        with self.tstore.lock:
            a = self.tstore.get_account(hops[-1])
            if a is None or not is_dead(a):             # delay_ms و سلامت دست نمی‌خورند
                return
            a.update(via_ms=int(ms), via_relay=hops[-2], via_hops=list(hops[:-1]), via_ts=int(time.time()))
            self.acc_msg.pop(a["id"], None)
        self.tstore.save()
        self.acc_refresh()

    def force_refill(self, url, cand, ref, tags, clash, tmo, note, kinds):
        """RQ10b (thread پس‌زمینه): فهرست Opera/Hola که مستقیم گرفته نشده بود، از پشت اولین راه گرفته و امتحان شود.
        خطا اینجا نتیجه‌ی جستجو (راه پیداشده) را خراب نمی‌کند."""
        cancel = self._test_cancel
        try:
            if not self.settings.get("force_noacct"):
                return
            with self.tstore.lock:
                empty = [s for s in self.tstore.data["subs"]
                         if s["url"] in [f"{k}://" for k in ("opera", "hola") if k in kinds]
                         and s["enabled"] and not s["count"]]
            fresh = []
            for sub in empty:
                if cancel.is_set():
                    return
                with self._sel_lock:
                    clash.select("proxy-select", tags[ref])
                    self._tcore_last = time.time()
                    try:
                        accts = self.opera_sub_accounts(sub, self.tcore.session["mixed_port"])
                    except Exception as e:
                        self.log(f"force connect: {sub['name']!r} list failed: {mask_secret(str(e))[:200]}")
                        continue
                self.tstore.apply_sub_update(sub["id"], accts)
                with self.tstore.lock:
                    fresh += [a["id"] for a in self.tstore.accounts if a["sub_id"] == sub["id"]][:FORCE_BUNDLED_FIRST]
            if not fresh or cancel.is_set():
                return
            self.tstore.save()
            self._bgq.put((self.force_refilled, ()))
            with self.tstore.lock:
                by_id = {a["id"]: a for a in self.tstore.accounts}
            chains = [{"id": f"force-r{n}", "name": "force", "hops": list(cand["hops"]) + [aid]}
                      for n, aid in enumerate(fresh, 1)]
            chains = [c for c in chains if not chain_check(c["hops"], by_id)[0]]
            if not chains:
                return
            tags, _skipped, clash = self.test_core_ready(extra_chains=chains,
                                                        need=[h for c in chains for h in c["hops"]])
            for c in chains:
                if cancel.is_set():
                    return
                tag = tags.get(chain_ref(c))
                if not tag:
                    continue
                with self._sel_lock:
                    clash.select("proxy-select", tag)
                    clash.close_all()
                    self._tcore_last = time.time()
                    result, why = force_probe(proxy_opener(self.tcore.session["mixed_port"]), url,
                                              tmo * len(c["hops"]) / 1000.0)
                note(_force_cand("temp", c["hops"]), result, why)
        except Exception as e:
            self.log(f"force connect: refill failed: {type(e).__name__}: {mask_secret(str(e))[:200]}")

    def force_refilled(self):
        self.subs_refresh()
        self.acc_refresh()

    def force_cancel(self):
        if self._test_busy and self._test_stat.get("kind") == "force":
            self._test_cancel.set()

    def force_search(self, url, site, accounts, chains, tmo, note, kinds=None, last=None):
        """thread پس‌زمینه -> {"found": نامزد|None, "tried": n, "reason": ok|cancel|exhausted|aborted}.
        سقف تعداد و زمان ندارد: همه‌ی نامزدهای دسته‌های تیک‌خورده، تا اولین موفقیت یا «توقف»."""
        tried, failed, serial, broken = 0, set(), 0, 0
        cancel = self._test_cancel
        kinds = set(FORCE_DEFAULT_KINDS if kinds is None else kinds)
        by_id = {a["id"]: a for a in accounts}
        cands = force_candidates(accounts, chains, direct=site, failed=failed, kinds=kinds, last=last)

        def end(reason, found=None):
            return {"found": found, "tried": tried, "reason": reason}

        def limit_ms(cand):                  # Tor و سایفون دیر وصل می‌شوند
            slow = any(force_kind(by_id.get(h) or {}) in ("tor", "psiphon") for h in cand["hops"])
            return 60000 if slow else min(tmo * max(1, len(cand["hops"])), 60000)

        for batch in force_batches(cands, by_id, self.FORCE_BATCH):
            if cancel.is_set():
                return end("cancel")
            if batch[0]["kind"] == "direct":
                tried += 1
                result, why = force_probe(direct_opener(), url, tmo / 1000.0)
                note(batch[0], result, why)      # سایت فقط معیار است: «مستقیم» هرگز جواب جستجو نیست
                continue
            extra, refs = [], []
            for cand in batch:
                if cand["kind"] == "temp":
                    serial += 1
                    extra.append({"id": f"force-{serial}", "name": "force", "hops": cand["hops"]})
                    refs.append(CHAIN_PREFIX + f"force-{serial}")
                else:
                    refs.append(cand["ref"])
            try:
                tags, skipped, clash = self.test_core_ready(extra_chains=extra or None,
                                                            need=[h for c in batch for h in c["hops"]])
                broken = 0
            except Exception as e:           # یک دورِ خراب جستجوی طولانی را تمام نکند؛ سه بار پشت هم = خطا
                broken += 1
                if broken >= 3:
                    raise
                self.log(f"force connect: batch skipped: {type(e).__name__}: {mask_secret(str(e))[:200]}")
                tried += len(batch)
                for cand in batch:
                    note(cand, "fail", "The test stopped")
                continue

            def gone():
                tc = self.tcore
                return tc is None or not tc.running() or tc.clash is not clash

            def delay(item):
                cand, ref = item
                if ref not in tags:
                    raise UnsupportedAccount(str(skipped.get(ref) or "unsupported"))
                try:
                    ms = clash.delay(tags[ref], url, limit_ms(cand))
                    if ms <= 0:
                        raise CoreError("timeout")
                    return ms
                except Exception:
                    if gone():
                        raise TestAborted() from None
                    # سایت جواب نداد؛ خود اکانت هم وصل نمی‌شود؟ فقط آن وقت از حلقه‌ی اول کنار می‌رود (FC2)
                    if cand["kind"] == "account":
                        try:
                            alive = clash.delay(tags[ref], self.test_cfg("test_url"), tmo) > 0
                        except Exception:
                            alive = False
                        if not alive and not gone():
                            failed.add(cand["hops"][0])
                    raise

            results, lock = [], threading.Lock()

            def got(item, good, val):
                with lock:
                    results.append((item[0], item[1], good, val))
            run_parallel(list(zip(batch, refs)), delay, self.FORCE_WORKERS, cancel, got)
            if cancel.is_set():
                return end("cancel")
            if any(isinstance(v, TestAborted) for _c, _r, _g, v in results):
                return end("aborted")
            tried += len(results)
            for cand, _ref, good, val in results:
                if not good:
                    note(cand, "fail", test_fail_text(val))
                elif len(cand["hops"]) > 1:
                    self._bgq.put((self.force_mark_via, (True, (cand["hops"], val))))
            # درخواست واقعی یکی‌یکی (سلکتور proxy-select مشترک است)، سریع‌ترها اول
            for cand, ref, _good, ms in sorted((r for r in results if r[2]), key=lambda r: r[3]):
                if cancel.is_set():
                    return end("cancel")
                with self._sel_lock:
                    clash.select("proxy-select", tags[ref])
                    clash.close_all()               # اتصال باز از مسیر قبلی دوباره استفاده نشود
                    self._tcore_last = time.time()
                    result, why = force_probe(proxy_opener(self.tcore.session["mixed_port"]), url,
                                              min(limit_ms(cand), 30000) / 1000.0)
                note(cand, result, why, ms)
                if result == "ok":
                    self.force_refill(url, cand, ref, tags, clash, tmo, note, kinds)      # RQ10b
                    return end("ok", cand)
        return end("cancel" if cancel.is_set() else "exhausted")

