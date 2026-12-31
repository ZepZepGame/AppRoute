    # ---------- 7.13: Core settings ----------
    def core_settings_values(self):
        with self.tstore.lock:
            ts = dict(self.tstore.data.get("settings") or {})
        v = {k: self.core_cfg(k) for k in ("mirror", "log_level", "auto_restart", "max_restarts",
                                           "clash_port", "mixed_port")}
        v.update({k: ts.get(k, TUN_DEFAULTS[k]) for k in ("tun_stack", "tun_mtu", "tun_strict_route",
                                                          "tun_ipv6", "allow_lan")})
        v["stop_idle"] = bool(self.settings.get("stop_idle", True))
        v["traffic_monitor"] = bool(self.settings.get("traffic_monitor", True))
        v["ks_mode"] = self.settings.get("ks_mode") or "block"
        return v

    def core_settings_apply(self, new):
        """ذخیره؛ اگه چیزی که توی کانفیگ اثر داره عوض شده و هسته روشنه، ری‌استارتش می‌کنه."""
        old = self.core_settings_values()
        with self.tstore.lock:
            self.tstore.data.setdefault("settings", {}).update(
                {k: new[k] for k in ("tun_stack", "tun_mtu", "tun_strict_route", "tun_ipv6", "allow_lan")})
        self.core_cfg_set(**{k: new[k] for k in ("mirror", "log_level", "auto_restart", "max_restarts",
                                                 "clash_port", "mixed_port")})
        self.settings["stop_idle"], self.settings["ks_mode"] = new["stop_idle"], new["ks_mode"]
        self.settings["traffic_monitor"] = bool(new.get("traffic_monitor", True))
        self.save()
        ports = any(old[k] != new[k] for k in ("clash_port", "mixed_port"))
        changed = ports or any(str(old[k]) != str(new[k]) for k in (
            "log_level", "tun_stack", "tun_mtu", "tun_strict_route", "tun_ipv6", "allow_lan"))
        self.log(f"core settings saved (restart needed={changed})")
        if not changed:
            return
        run = self.core.running()
        if run:
            if self.tunnel_live:
                self.killswitch_engage(crash=False)      # بین توقف و شروع نشت نکنه
            self.core.stop()
        if ports:
            self.core.session = None
        self._tcfg = None
        if not run:
            return
        if not self.tunnel_live and not self.lockdown_on():
            self.core_action("Start")
            return
        try:
            self.tunnel_sync()
        except ProxyError as e:
            self.log(f"core settings: restart failed: {e}")
            messagebox.showerror("Core settings", str(e), parent=self)

    def core_dialog(self, auto_download=False):
        v = self.core_settings_values()
        dlg = tk.Toplevel(self)
        dlg.title("Core settings")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(0, weight=1)
        cancel = threading.Event()
        prog = {"text": ""}
        busy = [False]
        for en, fa in (("Main core: {0}", "هسته‌ی اصلی: {0}"), ("Second core: {0}", "هسته‌ی دوم: {0}"),
                       ("Psiphon core: {0}", "هسته‌ی سایفون: {0}"), ("OpenVPN core: {0}", "هسته‌ی اوپن‌وی‌پی‌ان: {0}"),
                       ("installed", "نصب است"), ("not installed", "نصب نیست"), ("Download", "دانلود"),
                       ("Choose file...", "انتخاب فایل..."), ("Cancel download", "لغو دانلود"),
                       ("Allow other devices on the local network (no password)",
                        "اجازه به دستگاه‌های دیگر شبکه‌ی محلی (بدون رمز)"),
                       ("Turn the core off when it is not needed", "وقتی لازم نیست هسته خاموش شود"),
                       ("Keep the traffic monitor on while programs run", "تا وقتی برنامه‌ها اجرا هستند پایش ترافیک روشن بماند"),
                       ("Restart the core after a crash", "اگر هسته بسته شد دوباره اجرا شود"),
                       ("Downloading...", "در حال دانلود...")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)
        status = ttk.Label(frm, wraplength=560, justify="left", foreground="#666666")
        # تنظیمات فنی در پنل نمایش داده نمی‌شوند؛ مقدار ذخیره‌شده‌شان دست نمی‌خورد.
        names = ("mirror", "log_level", "tun_stack", "tun_mtu", "mixed_port", "clash_port", "ks_mode", "max_restarts")
        vs = {k: tk.StringVar(value=str(v[k])) for k in names}
        flags = (("allow_lan", "Allow other devices on the local network (no password)"),
                 ("stop_idle", "Turn the core off when it is not needed"),
                 ("traffic_monitor", "Keep the traffic monitor on while programs run"),
                 ("auto_restart", "Restart the core after a crash"))
        vs.update({k: tk.BooleanVar(value=bool(v[k]))
                   for k in ("tun_strict_route", "tun_ipv6") + tuple(k for k, _t in flags)})

        def core_row(row, buttons):
            lbl = ttk.Label(frm)
            lbl.grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            bf = ttk.Frame(frm)
            bf.grid(row=row, column=1, sticky="e", pady=3)
            for text, cmd in buttons:
                ttk.Button(bf, text=text, command=lambda c=cmd: None if busy[0] else c()).pack(side="left", padx=(4, 0))
            return lbl

        def show_info():
            info_lbl.config(text=fa_text('Main core: {0}').format(self.core.version(True) or fa_text('not installed')))

        def task(fn, then, net=False):
            """کار آهسته توی thread؛ نتیجه روی thread اصلی. net = دانلود (از مسیر «دانلود از»)."""
            busy[0] = True
            cancel.clear()

            def done(ok, res):
                busy[0] = False
                prog["text"] = ""
                if net:
                    self.after(10000, self.tcore_idle_check)
                if not dlg.winfo_exists():
                    return
                if not ok:
                    status.config(text=str(res))
                    self.log(f"core update failed: {res}")
                    if net and not cancel.is_set() and self.dl_net_error(res) and self.dl_offer(dlg):
                        show_via()
                        task(fn, then, True)
                else:
                    then(res)
            self.run_bg((lambda: self.dl_run(fn)) if net else fn, done)

        def install(path):
            if self.core.running():
                status.config(text=fa_text('Stop the core first, then install.'))
                return
            if self.tcore:
                self.tcore.stop()               # exe در حال اجرا روی ویندوز قفله
            status.config(text=fa_text('Installing...'))

            def then(ver):
                status.config(text=fa_text('Installed: {0}').format(ver))
                show_info()
            task(lambda: self.core.install(path), then)

        def progress(done, total):
            prog["text"] = f"Downloading {done / 1048576:.1f} / {total / 1048576:.1f} MB"

        def fetch(version=None):
            mirror = vs["mirror"].get().strip()
            if mirror and not mirror.lower().startswith("https://"):
                status.config(text=fa_text('mirror must start with https://.'))
                return
            self.core_cfg_set(mirror=mirror)
            status.config(text=fa_text('Getting version info...'))

            def confirm(info):
                check = info["sha256_source"] if info["sha256"] else fa_text('Not verified (no sha256 available!)')
                warn = "" if info["version"] == CORE_PINNED_VERSION else fa_text("\n\nThis version has not been tested with the program's config.")
                if not messagebox.askyesno("Download core", fa_text('{0}\n\nsha256: {1}{2}\n\nDownload and install?').format(info['url'], check, warn),
                                           parent=dlg):
                    status.config(text="")
                    return
                task(lambda: self.core.download(info, confirmed=True, progress=progress, cancel=cancel),
                     lambda res: install(res[0]), True)
            task(lambda: self.core.release_info(version or CORE_PINNED_VERSION), confirm, True)

        def manual():
            path = filedialog.askopenfilename(parent=dlg, filetypes=[("sing-box zip/exe", "*.zip *.exe"), ("All", "*.*")])
            if path:
                install(path)

        info_lbl = core_row(0, (("Download", fetch), ("Choose file...", manual)))
        show_info()

        def close():
            cancel.set()
            dlg.destroy()

        def ok():
            if busy[0] or self._core_busy:
                status.config(text=fa_text('Wait for the current task to finish.'))
                return
            new, err = validate_core_settings({k: var.get() for k, var in vs.items()})
            if err:
                messagebox.showerror("Core settings", err, parent=dlg)
                return
            if new["allow_lan"] and not v["allow_lan"] and not messagebox.askyesno(
                    "Allow LAN", fa_text('Anyone on the local network will be able to use your account without a password. Turn it on?'), parent=dlg):
                return
            dlg.destroy()
            self.core_settings_apply(new)

        # فاز XR: هسته‌ی دوم (Xray)
        xm = XrayManager(log=self.log, cfg=self.core_cfg)

        def xray_info():
            xlbl.config(text=fa_text('Second core: {0}').format(xm.version(True) or fa_text('not installed')))

        def xray_install(path):
            if self.core.running():
                status.config(text=fa_text('Stop the core first, then install.'))
                return
            if self.tcore:
                self.tcore.stop()
            status.config(text=fa_text('Installing...'))

            def then(ver):
                status.config(text=fa_text('Installed: {0}').format(ver))
                xray_info()
            task(lambda: xm.install(path), then)

        def xray_fetch():
            mirror = vs["mirror"].get().strip()
            if mirror and not mirror.lower().startswith("https://"):
                status.config(text=fa_text('mirror must start with https://.'))
                return
            self.core_cfg_set(mirror=mirror)
            status.config(text=fa_text('Getting version info...'))

            def confirm(info):
                check = info["sha256_source"] if info["sha256"] else fa_text('Not verified (no sha256 available!)')
                if not messagebox.askyesno("Download core", fa_text('{0}\n\nsha256: {1}{2}\n\nDownload and install?').format(info['url'], check, ""),
                                           parent=dlg):
                    status.config(text="")
                    return
                task(lambda: xm.download(info, confirmed=True, progress=progress, cancel=cancel),
                     lambda res: xray_install(res[0]), True)
            task(xm.release_info, confirm, True)

        def xray_manual():
            path = filedialog.askopenfilename(parent=dlg, filetypes=[("Xray zip/exe", "*.zip *.exe"), ("All", "*.*")])
            if path:
                xray_install(path)

        xlbl = core_row(1, (("Download", xray_fetch), ("Choose file...", xray_manual)))
        xray_info()

        def psiphon_info():
            plbl.config(text=fa_text('Psiphon core: {0}').format(
                fa_text('installed' if psiphon_available() else 'not installed')))

        def psiphon_task(fn, net=False):
            status.config(text=fa_text('Downloading...'))

            def then(_res):
                status.config(text=fa_text('installed'))
                psiphon_info()
            task(fn, then, net)

        def psiphon_manual():
            path = filedialog.askopenfilename(parent=dlg, filetypes=[("exe", "*.exe"), ("All", "*.*")])
            if path:
                psiphon_task(lambda: psiphon_from_file(path))

        plbl = core_row(2, (("Download", lambda: psiphon_task(psiphon_download, True)), ("Choose file...", psiphon_manual)))
        psiphon_info()

        # DL1: مسیر دانلود هسته‌ها (مستقیم / خودکار / اکانت)؛ با انتخاب ذخیره می‌شود
        choices = self.dl_choices()
        vf = ttk.Frame(frm)
        vf.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(vf, text=fa_text("Download through")).pack(side="left", padx=(0, 8))
        via_box = ttk.Combobox(vf, state="readonly", width=34, values=list(choices))
        via_box.pack(side="left")

        def show_via():
            cur = self.settings.get("dl_via", "direct")
            via_box.set(next((t for t, x in choices.items() if x == cur), next(iter(choices))))

        def pick_via(_e=None):
            self.settings["dl_via"] = choices.get(via_box.get(), "direct")
            self.save_soon()
        via_box.bind("<<ComboboxSelected>>", pick_via)
        show_via()

        status.grid(row=5, column=0, sticky="w", pady=(6, 0))
        stop_btn = ttk.Button(frm, text="Cancel download", command=cancel.set)
        stop_btn.grid(row=5, column=1, sticky="e", pady=(6, 0))
        r = 6
        for key, title in flags:
            cbf = ttk.Checkbutton(frm, text=title, variable=vs[key])
            cbf.grid(row=r, column=0, columnspan=2, sticky="w", pady=1)
            self.help_attach(cbf, {"allow_lan": "set:lan", "stop_idle": "set:stopidle"}.get(key, ""))   # Y10
            r += 1

        end = ttk.Frame(frm)
        end.grid(row=r, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(end, text="Cancel", command=close).pack(side="right", padx=(6, 0))
        ttk.Button(end, text="OK", command=ok).pack(side="right")
        dlg.protocol("WM_DELETE_WINDOW", close)
        dlg.bind("<Escape>", lambda e: close())

        def tick():
            if dlg.winfo_exists():
                if prog["text"]:
                    status.config(text=prog["text"])
                stop_btn.state(["!disabled"] if busy[0] else ["disabled"])
                dlg.after(500, tick)
        tick()
        self._center(dlg, 600)
        dlg.grab_set()
        if auto_download:                       # 9A.5: از پیام «هسته نصب نیست» اومده؛ همون Download tested
            dlg.after(250, fetch)

    def core_action(self, what, confirmed=False):
        """دکمه‌های Start/Stop/Restart؛ کار کند توی thread. برنامه‌های تونل‌شده‌ی در حال اجرا محافظت می‌شن (D9)."""
        if self._core_busy:
            return
        if what == "Stop" and not confirmed:          # همان مسیر Disconnect: فهرست مانع‌ها + توقف اجباری
            return self.connect_stop()
        if what != "Start" and self.tunnel_live:
            if not confirmed and not messagebox.askyesno("Tunnel", fa_text('Tunneled programs are running. Continue?'), parent=self):
                return
            self.killswitch_engage(crash=False)
        path = None
        if what != "Stop":
            self._user_off = False
        if what == "Start":
            try:
                if self.tunnel_live or self.lockdown_on():
                    self._tcfg = None
                    self.tunnel_sync()
                    return
                if not self.core.session:
                    self.core.new_session()
                with self.tstore.lock:
                    cfg, info = build_singbox_config(self.tstore.data, "test", self.core.session, None,
                                                     {"cfg_dir": CFG_DIR})
                path = write_config_files(CFG_DIR, "test.json", cfg, info)
                self._tcfg = None
            except (ConfigError, CoreError, ProxyError, OSError) as e:
                messagebox.showerror("Tunnel", str(e), parent=self)
                return
        self._core_busy = True
        fn = {"Start": lambda: self.core.start(path, self.core.session), "Stop": self.core.stop,
              "Restart": self.core.restart}[what]

        def done(ok, res):
            self._core_busy = False
            if not ok:
                self.log(f"core {what} failed: {res}")
                messagebox.showerror("Tunnel", str(res), parent=self)
            elif what != "Stop":
                self.killswitch_release()
            self.core_toggle_sync(self.core.running())          # متن کلید بدون انتظار برای tick عوض شود
        self.run_bg(fn, done)
        self.core_toggle_sync(self.core.running())              # حین کار غیرفعال

    def core_toggle_sync(self, run):
        """کلید تکی Start/Stop: متن و آیکون از وضعیت هسته؛ کلیک همان کاری را می‌کند که روی کلید نوشته شده."""
        what = "Stop" if run else "Start"
        b = self.core_btns["Toggle"]
        b.configure(text=what)
        if what != self._core_what:
            self._core_what = what
            self.button_icons(b)
        state = ["disabled"] if self._core_busy else ["!disabled"]
        b.state(state)
        self.core_btns["Restart"].state(["disabled"] if self._core_busy or not run else ["!disabled"])

    _sig_next = 0.0

    def tunnel_ui_tick(self):
        """هر ثانیه، فقط وقتی تب Tunnel بازه.
        W4: وقتی آن تب باز نیست ولی Mini فعاله، فقط داده‌ی سرعت (tdash_feed) برای سرعت‌سنج ثابت Mini تازه نگه داشته می‌شود؛
        هیچ تایمر/درخواست جدایی اضافه نمی‌شود (همان poll موجود Clash API)."""
        try:
            if self.core.running() != getattr(self, "_cx_run", None):      # برچسب Connect/Disconnect فوری عوض شود
                self._cx_run = self.core.running()
                self.connect_sync()
            on_tab = self.current_tab() == "tunnel"
            if on_tab:
                run = self.core.running()
                self.core_lbl.config(text=self.core_short_text(run))
                self.sys_rules_sync()
                self.core_toggle_sync(run)
                if time.monotonic() >= self._sig_next:           # با هزاران اکانت این بررسی گران است: فاصله متناسب با هزینه
                    t0 = time.monotonic()
                    sig = self.acc_sig()
                    if sig != self._acc_sig:
                        self._acc_sig = sig
                        self.acc_refresh()
                    self.subs_refresh()
                    now = time.monotonic()
                    self._sig_next = now + min(15.0, 20 * (now - t0))
                if not run:
                    self.speed_lbl.config(text="")
                    self.tdash_feed(None, None)                                  # 10.7: نمودار/گیج پاک شود
                elif not self._speed_busy and self.core.clash:
                    self._speed_busy = True

                    def done(ok, res):
                        self._speed_busy = False
                        if ok:
                            self.speed_lbl.config(text=f"↑ {res['up'] / 1024:.0f}  ↓ {res['down'] / 1024:.0f} KB/s")
                            self.tdash_feed(res['up'], res['down'])             # 10.7
                    self.run_bg(self.core.clash.traffic, done)
                self.tdash_update()
                self.proxy_addr_update()                                         # W1                                              # 10.7
            elif self.mini_active():                                             # W4: سرعت‌سنج Mini بدون تب Tunnel هم زنده بماند
                run = self.core.running()
                if not run:
                    self.tdash_feed(None, None)
                elif not self._speed_busy and self.core.clash:
                    self._speed_busy = True

                    def done(ok, res):
                        self._speed_busy = False
                        if ok:
                            self.tdash_feed(res['up'], res['down'])
                    self.run_bg(self.core.clash.traffic, done)
        except Exception as e:
            self.log(f"tunnel ui error: {type(e).__name__}: {e}")
        self.after(1000, self.tunnel_ui_tick)

    def build_ai_tab(self, parent):                              # 8.5
        self.ai_path = os.path.join(SM_DIR, "ai.json")
        self.ai = ai_normalize(atomic_read_json(self.ai_path, None))
        parent.configure(style="Page.TFrame")                  # UI2-4
        box = ttk.Frame(parent, style="Panel.TFrame", padding=12)
        box.pack(fill="both", expand=True, padx=8, pady=8)
        box.columnconfigure(0, weight=1)
        # U9: فرم پروفایل/کلید/مدل، Excluded/Questions/Profile و جملات ذخیره‌شده رفتند به Settings > AI & Hotkeys (359)
        self.ai_vars = {k: tk.StringVar() for k in ("pick", "name", "kind", "base_url", "key", "model", "via")}
        hooks = ttk.Frame(box)
        hooks.grid(row=0, column=0, sticky="w")
        self.o_aihooks = tk.BooleanVar(value=self.ai.get("hooks_enabled") is True)
        ttk.Checkbutton(hooks, text="Global mouse shortcuts", variable=self.o_aihooks,
                        command=self.ai_hooks_toggle).pack(side="left", padx=(0, 10))
        ttk.Button(hooks, text="History...", command=self.ai_history_open).pack(side="left", padx=(0, 10))
        self.o_aipriv = tk.BooleanVar(value=self.ai.get("private") is True)
        ttk.Checkbutton(hooks, text="Private (don't save history)", variable=self.o_aipriv,
                        command=self.ai_private_toggle).pack(side="left")
        ttk.Button(hooks, text="AI settings...", command=lambda: self.settings_dialog("ai")).pack(side="left", padx=(10, 0))
        self.ai_hook_status = ttk.Label(box, wraplength=600, justify="left")
        self.ai_hook_status.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(box, foreground="#666666", wraplength=600, justify="left",
                  text=fa_text('Fill form: Alt+Shift+F (when hotkeys are on) or the "Fill form" button in the panel menu. Password and payment fields are never filled. In the browser, the Chrome extension is more accurate.')).grid(
            row=11, column=0, columnspan=3, sticky="w", pady=(12, 0))
        self.ai_hist = AIHistory(os.path.join(SM_DIR, "ai_history.json"), self.ai.get("history_limit", 200))
        self.ai_last_meta = {}
        self.ai_hook = MouseHook(self.ai_hook_fired)
        self.ai_uia = UiaServer()
        self.ai_fill_uia = UiaServer(script=FILL_SCRIPT)
        self.ai_hotkey = HotKey(lambda: self._bgq.put((self.ai_fill_hotkey, ())))
        self._fill_busy = False
        self._grab_busy = False
        self.ai_panel = None
        self.ai_target = None
        self.after(800, self.ai_hooks_apply)
        self.ai_load_form()
        self.ai_chat_build(box)
        self.snip_build()                                       # 9P/P1

    def ai_via_choices(self):
        """عنوان -> مقدار via."""
        out = {"Direct": "direct", "Default account": "core"}
        with self.tstore.lock:
            for a in self.tstore.accounts:
                out[f"{a['name']} [{a['id'][:6]}]"] = "account:" + a["id"]
        return out

    def ai_current(self):
        return next(p for p in self.ai["profiles"] if p["id"] == self.ai["active"])

    def ai_load_form(self):
        p, v = self.ai_current(), self.ai_vars
        for k in ("name", "kind", "base_url", "model"):
            v[k].set(p[k])
        builtin = ai_is_builtin(p)
        v["key"].set("" if builtin else unprotect_secret(p["api_key"]))      # V11: کلید داخلی هرگز توی فرم نیست
        v["via"].set(next((t for t, x in self.ai_via_choices().items() if x == p["via"]), "Direct"))
        if not self.ai_alive():                       # U9: فرم فقط وقتی Settings بازه وجود دارد
            return
        names = [x["name"] for x in self.ai["profiles"]]
        self.ai_pick["values"] = names
        self.ai_pick.current(self.ai["profiles"].index(p))
        self.ai_model_box["values"] = []
        if builtin:
            self.ai_say(fa_text('Built-in key: no API key needed. For your own service, enter the Base URL and your key and press Save; use "Reset to default" any time.'))
        else:
            self.ai_say(fa_text('The saved API key cannot be opened; enter it again.') if p["api_key"] and not v["key"].get() else "")

    def ai_form(self):
        """مقدارهای فرم -> (پروفایل, کلید خام). ذخیره نمی‌کنه."""
        v, p = self.ai_vars, dict(self.ai_current())
        for k in ("name", "kind", "base_url", "model"):
            p[k] = v[k].get().strip()
        p["name"] = p["name"] or p["id"]
        p["via"] = self.ai_via_choices().get(v["via"].get(), "direct")
        key = v["key"].get().strip()
        if ai_is_builtin(p):                  # V11: آدرس/کلید نوشته شد = پروفایل شخصی؛ وگرنه کلید داخلی (فقط در حافظه)
            if p["base_url"] or key:
                p["builtin"] = False
            else:
                key = ai_key_of(p)
        return p, key

    def ai_reset(self):
        """V11: Reset to default — پروفایل router دوباره روی روتر داخلی."""
        if not messagebox.askyesno("AI", fa_text('Reset the "Default router" profile to default? (Its custom address and key are removed)'), parent=self):
            return
        p = ai_reset_default(self.ai)
        self.ai["active"] = p["id"]
        if self.ai_write():
            self.ai_load_form()
            self.ai_say(fa_text('Reset to default'))

    def ai_write(self):
        try:
            atomic_write_json(self.ai_path, self.ai)
            return True
        except OSError as e:
            self.ai_say(fa_text('Not saved: {0}').format(e))
            return False

    def ai_save(self):
        p, key = self.ai_form()
        url = ai_base_url(p)
        if key and url.startswith("http://") and not ai_is_local(url) and not messagebox.askyesno(
                "AI", fa_text('This address is http and the API key will be sent unencrypted. Save it?'), parent=self):
            return
        old = self.ai_current()
        try:
            if ai_is_builtin(p):
                p["api_key"] = p["base_url"] = ""            # V11: چیزی از روتر داخلی روی دیسک نمی‌رود
            # کلیدی که روی این سیستم باز نمی‌شه، با خالی بودن کادر پاک نشه
            elif key or unprotect_secret(old["api_key"]):
                p["api_key"] = protect_secret(key)
        except OSError as e:
            self.ai_say(fa_text('The key could not be encrypted; not saved: {0}').format(e))
            return
        old.update(p)
        if self.ai_write():
            self.ai_load_form()
            self.ai_say(fa_text('Saved'))

    def ai_select(self, index):
        self.ai["active"] = self.ai["profiles"][index]["id"]
        self.ai_write()
        self.ai_load_form()

    def ai_new(self):
        pid = uuid.uuid4().hex[:8]
        self.ai["profiles"].append({"id": pid, "name": "New profile", "kind": "openai", "base_url": "", "api_key": "",
                                    "model": "", "via": "direct"})
        self.ai["active"] = pid
        self.ai_write()
        self.ai_load_form()

    def ai_delete(self):
        if len(self.ai["profiles"]) < 2 or not messagebox.askyesno("AI", fa_text('Delete this profile?'), parent=self):
            return
        self.ai["profiles"].remove(self.ai_current())
        self.ai["active"] = self.ai["profiles"][0]["id"]
        self.ai_write()
        self.ai_load_form()

    def ai_remote(self, what):
        """Test / Refresh models با مقدارهای فعلی فرم؛ توی thread."""
        p, key = self.ai_form()
        self.ai_say(fa_text('Connecting...'))

        def call(proxy):
            if what == "models":
                return ai_list_models(p, key, proxy)
            return ai_chat(p, key, [{"role": "user", "text": "Reply with the single word: OK"}], proxy_url=proxy)

        def work():
            if p["via"] == "direct" or ai_is_local(ai_base_url(p)):
                return call(None)
            with self._sel_lock:                      # اگه تونل آماده نشه، خطا می‌ده و مستقیم نمی‌فرسته
                return call(self.sub_proxy_url({"via": p["via"]}))

        def done(ok, res):
            if not ok:
                self.log(f"ai {what} failed: {type(res).__name__}")
                self.ai_say(str(res).replace(key, "***") if key else str(res))
            elif what == "models":
                if self.ai_alive():
                    self.ai_model_box["values"] = res
                self.ai_say(fa_text('Found {0} models').format(len(res)))
            else:
                self.ai_say("OK — " + res[:200])
        self.run_bg(work, done)

    def ai_hooks_apply(self):
        """هوک رو با تنظیمات فعلی هماهنگ می‌کنه (روشن/خاموش، ترکیب‌ها، مستثنی‌ها)."""
        self.ai_hook.filter.bindings = combo_bindings(self.ai)
        self.ai_hook.excluded = list(self.ai.get("excluded_apps") or [])
        if not self.o_aihooks.get():
            self.ai_hook.stop()
            self.ai_hotkey.stop()
            self.ai_hook_status.config(text=fa_text('Hotkeys are off'))
            return
        err = self.ai_hook.start()
        if err:
            self.log(f"mouse hook failed: {err}")
        key_err = self.ai_hotkey.start()
        if key_err:
            self.log(f"fill hotkey failed: {key_err}")
        self.ai_hook_status.config(text=fa_text('The mouse hook did not start: {0}').format(err) if err else
                                   fa_text('Hotkeys are on (they do not work in full-screen and excluded programs)')
                                   + (f"\n{key_err}" if key_err and not err else ""))

    def ai_hooks_toggle(self):
        self.ai["hooks_enabled"] = bool(self.o_aihooks.get())
        self.ai_write()
        self.ai_hooks_apply()

    def ai_hook_fired(self, action, ctx):
        """از thread هوک: فقط می‌ذاره توی صف."""
        self._bgq.put((self.ai_on_trigger, (action, ctx)))

    def ai_on_trigger(self, action, ctx):
        kind, qid = action
        q = next((q for q in self.ai["questions"] if q.get("id") == qid), None)
        name = fa_text('Question menu') if kind == "menu" else str((q or {}).get("name") or qid)
        app = ctx.get("exe", "").rsplit("\\", 1)[-1]
        self.flash(f"AI: {name}")
        self.ai_target = (ctx.get("hwnd"), ctx.get("exe", ""))
        self.ai_last_meta = {"app": app, "title": window_title(ctx.get("hwnd"))}
        if self._grab_busy:
            return
        self._grab_busy = True
        self.ai_hook_status.config(text=fa_text('{0} — {1}: reading text...').format(name, app))

        def work():
            info = self.ai_uia.query(ctx["x"], ctx["y"])
            text, source = grab_text(info, lambda: copy_selection(ctx["hwnd"]), app.lower() in TERMINAL_EXES)
            d = info or {}
            self.log(f"ai grab: app={app} uia={'timeout' if info is None else 'ok'} ctl={d.get('ctl')} cls={d.get('cls')} "
                     f"fw={d.get('fw')} step={d.get('step')} source={source} len={len(text)} "
                     f"err={str(d.get('err') or '')[:120]}")           # بدون محتوای متن
            rect = (info or {}).get("image")
            if rect and source in ("element", "none"):      # عکس زیر موس
                try:
                    url = shot_of_rect(rect)
                    if url:
                        return "", "image", url
                except OSError as e:
                    self.log(f"ai shot failed: {e}")
            return text, source, ""

        def done(ok, res):
            self._grab_busy = False
            if not ok:
                self.log(f"ai grab failed: {type(res).__name__}")
                self.ai_hook_status.config(text=fa_text('{0} — {1}: could not read text').format(name, app))
                return
            text, source, image = res             # متن توی لاگ نمی‌ره
            self.ai_last_grab = text
            note = {"password": fa_text('Password fields are not read'), "none": fa_text('No text found'),
                    "image": fa_text('Picture under the mouse')}.get(source, fa_text('{0} characters ({1})').format(len(text), source))
            preview = " ".join(text[:120].split())
            self.ai_hook_status.config(text=f"{name} — {app}: {note}\n{preview}")
            self.ai_open_panel(q if kind == "question" else None, text, note if source == "password" else "", image)
        self.run_bg(work, done)

    def ai_fill_hotkey(self):
        target = foreground_target()
        if target and not exe_excluded(target[1], self.ai.get("excluded_apps") or []):
            self.ai_fill(*target)

    def ai_fill_from_panel(self, target):
        if self.ai_panel and self.ai_panel.winfo_exists():
            self.ai_panel.close()
        if IS_WIN:
            import ctypes
            from ctypes import wintypes
            front = ctypes.windll.user32.SetForegroundWindow
            front.argtypes = [wintypes.HWND]
            front(target[0])
        self.after(250, lambda: self.ai_fill(*target))

    def ai_fill(self, hwnd, exe):
        """پر کردن فرم پنجره‌ی داده‌شده. مقدارها هیچ‌وقت لاگ یا به AI فرستاده نمی‌شن."""
        app = exe.rsplit("\\", 1)[-1].lower()
        if self._fill_busy or app in TERMINAL_EXES:
            return
        self._fill_busy = True
        self.flash(fa_text('Filling the form...'))
        profile = self.ai.get("profile")

        def work():
            end = time.time() + 3
            while IS_WIN and any(held_mods()) and time.time() < end:      # تا Alt/Shift رها بشن
                time.sleep(0.05)
            return run_fill(self.ai_fill_uia, hwnd, app in BROWSER_EXES, profile)

        def done(ok, res):
            self._fill_busy = False
            status, count, labels = res if ok else ("error", 0, [])
            msg = {"empty": fa_text('The profile is empty; press the Profile... button in the AI tab.'),
                   "nofields": fa_text('No empty fillable field was found.'),
                   "error": fa_text('The form could not be read or filled.')}.get(status, fa_text('Filled {0} fields: {1}').format(count, '، '.join(labels)))
            self.log(f"ai fill: {status}, {count} fields")
            self.ai_hook_status.config(text=msg)
            self.flash(msg)
        self.run_bg(work, done)

    def ai_profile_dialog(self):
        def save(profile):
            self.ai["profile"] = profile
            self.ai_write()
        ProfileDialog(self, self.ai.get("profile"), save)

    def ai_pick_region(self, question=None):
        if self.ai_panel and self.ai_panel.winfo_exists():
            self.ai_panel.close()

        def picked(shot, rect):
            cut = crop_bgra(shot[4], shot[2], shot[3], rect)
            if cut:
                with dpi_aware():
                    url = image_data_url(*cut)
                self.ai_open_panel(question, "", image=url)

        def show():
            try:
                with dpi_aware():      # پنجره هم باید توی همین حالت ساخته بشه تا مختصات یکی باشه
                    shot = grab_screen()
                    RegionPicker(self, shot, lambda rect: picked(shot, rect)).update_idletasks()
            except (OSError, tk.TclError) as e:
                self.log(f"ai region failed: {e}")
                self.flash(fa_text('Screen capture failed: {0}').format(e))
        self.after(150, show)      # تا پنل از صفحه پاک بشه

    def ai_open_panel(self, question, text, note="", image=""):
        if self.ai_panel and self.ai_panel.winfo_exists():
            self.ai_panel.close()

        def keep_size(size):
            self.ai["panel_size"] = size
            self.ai_write()
        self.ai_panel = AIPanel(self, self.ai["questions"], text, self.ai_send, self.ai.get("panel_size"),
                                keep_size, note, image, None if note else lambda: self.ai_pick_region(question),
                                self.ai_record, self.ai_history_open,
                                (lambda t=self.ai_target: self.ai_fill_from_panel(t)) if self.ai_target else None)
        self.ai_panel.meta = dict(self.ai_last_meta)
        if question and not note:
            self.ai_panel.ask_question(question)

    def ai_send(self, messages, on_delta, done, cancel, profile=None):
        """درخواست پنل با پروفایل فعال؛ استریم و نتیجه از صف به thread اصلی می‌رن."""
        pid = getattr(self.ai_panel, "profile_id", None)
        p = dict(profile or next((x for x in self.ai["profiles"] if x["id"] == pid), None) or self.ai_current())
        key = ai_key_of(p)
        tunneled = p["via"] != "direct" and not ai_is_local(ai_base_url(p))

        def delta(piece):
            if tunneled:
                self._tcore_last = time.time()      # هسته‌ی تست وسط جواب بیکار حساب نشه
            self._bgq.put((on_delta, (piece,)))

        def work():
            if not tunneled:
                return ai_chat(p, key, messages, delta, cancel)
            with self._sel_lock:
                proxy = self.sub_proxy_url({"via": p["via"]})
                return ai_chat(p, key, messages, delta, cancel, proxy)

        def finished(ok, res):
            if not ok:
                self.log(f"ai ask failed: {type(res).__name__}")
                res = str(res).replace(key, "***") if key else str(res)
            done(ok, res)
        self.run_bg(work, finished)

    def ai_record(self, panel):
        """بعد از هر جواب موفق: گفتگو توی تاریخچه ذخیره/به‌روز می‌شه (حالت Private = ذخیره نکن)."""
        if self.ai.get("private") or not self.ai_hist:
            return
        scrub = [ai_key_of(p) for p in self.ai.get("profiles", [])]
        turns = [{"role": t["role"], "text": (t.get("shown") or t["text"]) if t["role"] == "user" else t["text"]}
                 for t in panel.turns]
        first = next((t["text"] for t in turns if t["role"] == "user"), "")
        meta, source, image, conv = panel.meta or {}, panel.source, bool(panel.image), panel.conv_id

        def work():
            self.ai_hist.record(conv, first, meta.get("app", ""), meta.get("title", ""), source, turns, image, scrub)
            self.ai_hist.save()

        def done(ok, res):
            if not ok:
                self.log(f"ai history save failed: {type(res).__name__}")
        self.run_bg(work, done)

    def ai_history_open(self):
        win = getattr(self, "ai_hist_win", None)
        if win and win.winfo_exists():
            win.lift()
            win.refresh()
            return
        self.ai_hist_win = AIHistoryWindow(self, self.ai_hist)

    def ai_private_toggle(self):
        self.ai["private"] = bool(self.o_aipriv.get())
        self.ai_write()

    def ai_questions_dialog(self, menu_first=False):
        def save(menu, questions):
            self.ai["menu"], self.ai["questions"] = menu, questions
            if self.ai_write():
                self.ai_hooks_apply()
        QuestionsDialog(self, self.ai["menu"], self.ai["questions"], save, menu_first, self.ai["profiles"])

    def ai_excluded_dialog(self):
        win = tk.Toplevel(self)
        win.title("Excluded apps")
        win.transient(self)
        ttk.Label(win, text=fa_text('Exe names of programs where hotkeys should not work (one per line, e.g. game.exe)')).pack(
            anchor="w", padx=10, pady=(10, 4))
        box = tk.Text(win, width=50, height=10)
        box.pack(fill="both", expand=True, padx=10)
        box.insert("1.0", "\n".join(str(x) for x in self.ai.get("excluded_apps") or []))

        def ok():
            self.ai["excluded_apps"] = [x.strip() for x in box.get("1.0", "end").splitlines() if x.strip()]
            self.ai_write()
            self.ai_hooks_apply()
            win.destroy()
        bar = ttk.Frame(win)
        bar.pack(fill="x", padx=10, pady=10)
        ttk.Button(bar, text="OK", command=ok).pack(side="right")
        ttk.Button(bar, text="Cancel", command=win.destroy).pack(side="right", padx=(0, 4))
        win.grab_set()

    def sel_actions_sync(self):
        """N15: دکمه‌های Start/Kill/Reset/VPN فقط وقتی ردیفی انتخاب شده است دیده می‌شوند."""
        grp = getattr(self, "sel_actions_grp", None)
        if grp is None:
            return
        bar, want = self.bar, bool(self.tree.selection())  # FIX: grp.master همیشه خود WrapBar نبود
        if want and getattr(self, "btn_route", None) is not None:
            self.sel_buttons_sync()
        if (grp in bar._hidden) == want:                  # فقط وقتی وضعیت عوض شده
            bar.set_group_visible(grp, want)

    FA_UI.setdefault("Connect with VPN", "اتصال با وی‌پی‌ان")
    FA_UI.setdefault("Direct connection", "اتصال مستقیم")

    def sel_buttons_sync(self):
        """Start فقط وقتی برنامه‌ی انتخابی بسته است، Kill فقط وقتی باز است؛ متن کلید مسیر = کاری که انجام می‌دهد."""
        items = self.selected_items()
        running = [self.states.get(it["id"]) == "running" for it in items]
        show = (not all(running), any(running)) if items else (True, True)
        if show != self._sel_show:
            self._sel_show = show
            self.btn_start.pack_forget()
            self.btn_kill.pack_forget()
            for b, on in ((self.btn_start, show[0]), (self.btn_kill, show[1])):
                if on:
                    b.pack(side="left", padx=3, before=self.btn_reset)
        vpn = {bool(self.tunnel_ref(it)) for it in items}
        self.btn_route.configure(text="Direct connection" if vpn == {True} else
                                 "Connect with VPN" if vpn == {False} else "VPN / Direct")

    def build_programs_tab(self, parent):
        self.status_line_build(parent)                        # N14 (373): وضعیت ساده بالای صفحه
        parent.configure(style="Page.TFrame")                  # UI2-2: بخش‌های جدا (157a)
        head = ttk.Frame(parent, style="Panel.TFrame", padding=6)
        head.pack(fill="x", padx=8, pady=8)
        bar = WrapBar(head)
        bar.pack(fill="x")
        self.bar = bar
        grp = [None]

        def group():
            grp[0] = bar.add_group()

        def btn(text, cmd, tip=None, style=None):
            b = ttk.Button(grp[0], text=text, command=cmd, **({"style": style} if style else {}))
            b.pack(side="left", padx=3)
            if tip:
                self.tip(b, tip)                          # 10.4: tooltip فارسی
            return b

        group()
        self.connect_grp = grp[0]                             # در Advanced بعد از اتصال پنهان می‌شود (connect_sync)
        self.connect_btn = btn("Connect", self.connect_toggle, "One-click connect: picks a healthy account and starts the core (a copied link is added too)", "Accent.TButton")   # Y4
        group()
        btn("Add", self.add_panel, "Add a program, tunnel or shortcut (you can also drop files)", "Add.TButton")   # N15: دومین کلید برنامه (بعد از Connect)
        self.add_menu = tk.Menu(grp[0], tearoff=0)            # N9: کارها داخل پنل Add هستند
        self.fill_add_menu()                                  # Y3: محتوا بسته به Simple/Advanced (363)
        group()
        self.sel_actions_grp = grp[0]                         # N15: فقط وقتی حداقل یک ردیف انتخاب شده دیده می‌شود (sel_actions_sync)
        self.btn_start = btn("Start", self.start_selected, "Start the selected program (warns if it is in cooldown)", "Accent.TButton")
        self.btn_kill = btn("Kill", self.kill_selected, "Close the selected program and start its cooldown")
        self.btn_reset = btn("Reset timer", self.reset_cooldown, "Reset the cooldown timer of the selected programs")
        self.btn_route = btn("VPN / Direct", self.route_toggle, "One click: send the selected program through the VPN or directly")   # N13
        self._sel_show = (True, True)
        bar.set_group_visible(self.sel_actions_grp, False)
        self.v_view = tk.StringVar(value=self.settings.get("view_mode", "table"))
        self.v_icon_size = tk.StringVar(value=self.settings.get("icon_size", "medium"))
        self.v_icon_time = tk.BooleanVar(value=bool(self.settings.get("icon_time", True)))
        self.v_icon_flag = tk.BooleanVar(value=bool(self.settings.get("icon_flag", True)))
        # N15: دکمه‌ی Presets به منوی Tools منتقل شد (250 build_menu)؛ دکمه‌ی Mini حذف شد (از View > Mini mode و Ctrl+Shift+M در دسترس است)

        mid = ttk.Frame(parent, style="Card.TFrame", padding=1)          # 10.4: کارت (قاب نازک هم‌تم)
        mid.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        mid.columnconfigure(0, weight=1)
        mid.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(mid, columns=ALL_COLS, show="headings", selectmode="extended")
        for c in ALL_COLS:
            self.tree.heading(c, text=COL_TITLES[c], command=lambda cc=c: self.sort_by_column(cc))
            # فقط Target کش میاد؛ بقیه عرض ثابت دارن و وقتی جا کم بود اسکرول افقی کار می‌کنه
            self.tree.column(c, width=COL_WIDTHS[c], minwidth=120 if c == "target" else 50, anchor="w",
                             stretch=(c == "target"))
        self.tree.configure(displaycolumns=self.visible_cols())
        self.update_sort_heading()
        for k, col in COLORS.items():
            self.tree.tag_configure(k, background=col, foreground="black")
        self.theme_tree_tags(self.tree)                    # 10.2: ردیف idle هم‌رنگ تم
        sb = ttk.Scrollbar(mid, orient="vertical",
                           command=lambda *a: (self.close_editor(True), self.tree.yview(*a)))
        hsb = ttk.Scrollbar(mid, orient="horizontal",
                            command=lambda *a: (self.close_editor(True), self.tree.xview(*a)))
        self.tree.configure(yscrollcommand=sb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.vsb, self.hsb = sb, hsb
        self.tree.bind("<Double-1>", self.on_double)
        self.tree.bind("<MouseWheel>", lambda e: self.close_editor(True), add="+")
        self.tree.bind("<Shift-MouseWheel>", self.tree_hscroll)
        for key in ("Home", "End", "Prior", "Next"):
            self.tree.bind(f"<{key}>", lambda e, k=key: None if e.state & 0x1 else self.tree_nav(k))   # Shift = انتخاب بازه (226)
        self.tree.bind("<ButtonPress-1>", self.dnd_press, add="+")
        self.tree.bind("<B1-Motion>", self.dnd_motion)
        self.tree.bind("<ButtonRelease-1>", self.dnd_release)
        self.tree.bind("<Button-3>", self.row_popup)
        self.tree.bind("<Motion>", self.row_hover, add="+")            # 10.4: hover ردیف
        self.tree.bind("<Leave>", self.row_hover_leave, add="+")
        self.tree.bind("<Delete>", lambda e: self.delete_item())
        self.tree.bind("<F2>", lambda e: self.edit_item())
        self.tree.bind("<Return>", lambda e: (self.start_selected(), "break")[1])      # TB3
        self.tree.bind("<Alt-Up>", lambda e: self.move_selected(-1))
        self.tree.bind("<Alt-Down>", lambda e: self.move_selected(1))
        self.tree.bind("<Control-KeyPress>", self.tree_ctrl)
        self.dnd_line = tk.Frame(self.tree, bg="#1a73e8", height=2)
        self.tree.bind("<Control-MouseWheel>", lambda e: (self.icon_size_step(1 if e.delta > 0 else -1), "break")[1]
                       if self.settings.get("view_mode") != "table" else None)

        self.icons = IconStore(os.path.join(SM_DIR, "icons"), lambda cb, a: self._bgq.put((cb, a)),
                               win_icon_bgra if IS_WIN else None)
        self.icons.on_ready = self.icons_ready
        self._icons_job = None
        self.grid_view = IconGrid(mid, self)
        self.grid_sb = ttk.Scrollbar(mid, orient="vertical", command=self.grid_view.yview_cmd)
        self.grid_view.configure(yscrollcommand=self.grid_sb.set)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.grid_view.request(), add="+")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.sel_actions_sync(), add="+")      # N15
        for n, (mode, _label) in enumerate(VIEW_MODES, 1):
            for seq in (f"<Control-Shift-Key-{n}>", "<Control-%s>" % ("exclam", "at", "numbersign")[n - 1]):
                self.bind(seq, lambda e, m=mode: (self.set_view(m), "break")[1])

        # منوی راست‌کلیک روی ردیف
        self.row_menu = tk.Menu(self, tearoff=0)
        self.v_row_proxy = tk.StringVar(value="")
        self.v_row_tunnel = tk.StringVar()
        self.tunnel_sub = tk.Menu(self.row_menu, tearoff=0, postcommand=self.fill_tunnel_menu)
        self.dsk_sub = tk.Menu(self.row_menu, tearoff=0)                                  # 9C.9
        self.dsk_sub.add_command(label="Start this program", command=lambda: self.hk_desktop_selected("start"))
        self.dsk_sub.add_command(label="Kill this program", command=lambda: self.hk_desktop_selected("kill"))
        self.fill_row_menu()                                  # Y3: محتوا بسته به Simple/Advanced (363)

        # منوی راست‌کلیک روی جای خالی جدول
        self.empty_menu = tk.Menu(self, tearoff=0)
        self.fill_empty_menu()                                # Y3: محتوا بسته به Simple/Advanced (363)
        self.apply_view()

