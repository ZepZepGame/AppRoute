    # ---------- فاز 15 (Y8): جستجو در Settings + «Reset tab to default» ----------
    # SETTINGS_INDEX: (تب, عنوان LabelFrame همان‌طور که در settings_box ثبت شده, کلمه‌های کلیدی en/fa). جستجو روی
    # عنوان انگلیسی + ترجمه‌ی fa + کلمه‌های کلیدی انجام می‌شود؛ کلیک = رفتن به تب + اسکرول + هایلایت چند ثانیه‌ای کادر.
    SETTINGS_INDEX = (
        ("general", "Interface", "simple advanced mode ui ساده پیشرفته رابط حالت"),
        ("general", "Behavior", "always on top beep cooldown autostart start with windows minimize mini start in mini tray notify close "
                                "همیشه بالا بوق کول‌داون شروع ویندوز مینیمایز سینی نوتیف اعلان بستن"),
        ("general", "Appearance", "theme dark light accent color effects animation font size family "
                                  "تم تیره روشن رنگ انیمیشن فونت اندازه ظاهر"),
        ("general", "Language", "language persian farsi english fa en زبان فارسی انگلیسی"),
        ("general", "Active account delay", "delay ping active account interval دیلی اکانت فعال بازه"),
        ("tunnel", "Core & routing", "core sing-box singbox download mtu port allow lan kill-switch killswitch strict route ipv6 "
                                     "routing dns iran preset diagnose tun stack restart idle monitor "
                                     "هسته پورت مسیریابی قوانین دی‌ان‌اس ایران تشخیص ری‌استارت"),
        ("tunnel", "Lockdown", "lockdown firewall block internet restore unlock exit قفل فایروال بستن اینترنت برگرداندن"),
        ("tunnel", "Account health", "account health unstable threshold delay jitter fail سلامت اکانت ناپایدار آستانه"),
        ("tunnel", "App lock", "password lock pin reset قفل برنامه رمز پسورد"),
        ("ai", "Hotkeys", "hotkey shortcut keyboard global show hide window هات‌کی میانبر کیبورد پنجره"),
        ("ai", "AI profile", "ai profile provider api key model base url openai openrouter lm studio via tunnel "
                             "هوش مصنوعی پروفایل کلید مدل آدرس"),
        ("ai", "AI shortcuts", "mouse shortcuts private history questions excluded apps fill form "
                               "میانبر موس تاریخچه سوال پر کردن فرم خصوصی"),
        ("ai", "Saved phrases", "snippet phrase expander text abbreviation جمله ذخیره‌شده میان‌بر متن"),
        ("backup", "Backup", "backup restore export import zip tunnel بک‌آپ بازگردانی خروجی ورودی"),
        ("general", "When adding a program", "add ask tunnel cooldown question افزودن پرسش تونل کول داون"),
        ("backup", "Updates & reports", "update check version report crash url rollback آپدیت نسخه گزارش خطا برگشت"),
    )
    # کلیدهایی که Reset هر تب برمی‌گرداند. هرگز: اکانت‌ها/اشتراک‌ها، کلید AI، رمز قفل، لیست برنامه‌ها، زبان، حالت Simple/Advanced.
    SETTINGS_RESET = {
        "general": ("ask_tunnel_add", "ask_cooldown_add", "topmost", "beep", "auto_cooldown", "start_in_mini", "mini_on_minimize", "close_to_tray", "close_ask", "notify_cooldown", "notify_exit",
                    "notify_tunnel", "theme", "accent", "effects", "font_scale", "font_family", "active_delay_min"),
        "tunnel": ("lockdown_exit",),
        "ai": ("hk_show_on", "hk_show"),
        "backup": ("update_url", "report_url", "update_check_days", "update_skip", "report_opt_in"),
    }
    SETTINGS_RESET_EXTRA = {"mini_on_minimize": True, "lockdown_exit": "release"}        # پیش‌فرض‌های مؤثر که با DEFAULT_SETTINGS فرق دارند (V10)

    def settings_default(self, key):
        return self.SETTINGS_RESET_EXTRA.get(key, DEFAULT_SETTINGS.get(key))

    def settings_label(self, text):
        try:
            return fa_text(text) if get_lang() == "fa" else text
        except Exception:
            return text

    def settings_reg(self, tab, title, lf):
        """ثبت LabelFrame هر بخش تا جستجو بتواند اسکرول/هایلایتش کند (از settings_box و snip_ui)."""
        try:
            self._set_boxes.append((tab, title, lf))
        except AttributeError:
            pass

    # ---------- جستجو ----------
    def settings_search_build(self, win):
        bar = ttk.Frame(win)
        bar.pack(fill="x", padx=8, pady=(8, 0))
        ttk.Label(bar, text="Search settings").pack(side="left", padx=(0, 8))
        self._set_q = tk.StringVar()
        ent = self._set_ent = ttk.Entry(bar, textvariable=self._set_q)
        ent.pack(side="left", fill="x", expand=True)
        self._set_hits = tk.Listbox(win, height=1, activestyle="dotbox", exportselection=False)
        self._set_hit_rows = []
        self._set_q.trace_add("write", lambda *a: self.settings_search_update())

        def esc(e):
            if self._set_q.get():
                self._set_q.set("")
                return "break"
            return None
        ent.bind("<Escape>", esc)
        ent.bind("<Return>", lambda e: self.settings_search_go(0))
        ent.bind("<Down>", lambda e: (self._set_hits.focus_set(), self._set_hits.selection_set(0), "break")[-1]
                 if self._set_hit_rows else None)
        self._set_hits.bind("<Return>", lambda e: self.settings_search_go())
        self._set_hits.bind("<ButtonRelease-1>", lambda e: self.settings_search_go(self._set_hits.nearest(e.y)))
        self._set_hits.bind("<Escape>", lambda e: (self._set_q.set(""), self._set_ent.focus_set(), "break")[-1])

    def settings_search_update(self):
        try:
            lb = self._set_hits
            q = self._set_q.get().strip().lower()
        except AttributeError:
            return
        rows = []
        if q:
            toks = q.split()
            for tab, title, words in self.SETTINGS_INDEX:
                if tab not in getattr(self, "_set_keys", ()):                     # Simple: فقط تب‌های دیده‌شده
                    continue
                hay = f"{title} {self.settings_label(title)} {words}".lower()
                if all(t in hay for t in toks):
                    rows.append((tab, title))
        self._set_hit_rows = rows
        try:
            lb.delete(0, "end")
            if not q:
                lb.pack_forget()
                return
            names = dict(self.settings_tabs())
            if rows:
                for tab, title in rows:
                    lb.insert("end", f"{self.settings_label(names.get(tab, tab))}  ›  {self.settings_label(title)}")
            else:
                lb.insert("end", self.settings_label("Nothing found"))
            lb.configure(height=min(6, max(1, lb.size())))
            lb.pack(fill="x", padx=8, pady=(2, 0), before=self._set_nb)
        except tk.TclError:
            pass

    def settings_search_go(self, idx=None):
        try:
            if idx is None:
                sel = self._set_hits.curselection()
                idx = sel[0] if sel else 0
        except (AttributeError, tk.TclError):
            return
        if not (0 <= idx < len(self._set_hit_rows)):
            return
        tab, title = self._set_hit_rows[idx]
        self.settings_select(tab)
        self._set_q.set("")                                                           # لیست نتیجه بسته می‌شود
        self.after(60, lambda: self.settings_reveal(tab, title))

    def settings_reveal(self, tab, title):
        """اسکرول تب تا کادر دیده شود + هایلایت چند ثانیه‌ای (رنگ accent روی قاب و عنوان)."""
        lf = next((b for t, n, b in getattr(self, "_set_boxes", []) if t == tab and n == title), None)
        try:
            if lf is None or not lf.winfo_exists():
                return
            self.update_idletasks()
            cv = getattr(self, "_set_canvases", {}).get(tab)
            if cv is not None:
                box = cv.bbox("all")
                total = max(1, (box[3] - box[1]) if box else 1)
                cv.yview_moveto(max(0.0, min(1.0, (lf.winfo_y() - 6) / total)))
            pal = getattr(self, "_pal", None) or {}
            acc = pal.get("accent") or "#d9534f"
            st = ttk.Style(self)
            st.configure("Hit.TLabelframe", bordercolor=acc, lightcolor=acc, darkcolor=acc, borderwidth=2)
            st.configure("Hit.TLabelframe.Label", foreground=acc)
            old = str(lf.cget("style") or "")
            lf.configure(style="Hit.TLabelframe")

            def restore():
                try:
                    if lf.winfo_exists():
                        lf.configure(style=old)
                except tk.TclError:
                    pass
            self.after(2500, restore)
        except tk.TclError:
            pass

    # ---------- Reset تب ----------
    def settings_reset_tab(self):
        tab = self.settings_cur()
        keys = [k for k in self.SETTINGS_RESET.get(tab, ()) if k in DEFAULT_SETTINGS or k in self.SETTINGS_RESET_EXTRA]
        if not keys:
            return
        win = getattr(self, "_set_win", None) or self
        title = dict(self.settings_tabs()).get(tab, tab)
        lines = {
            "general": fa_text('Behaviour (Always on top, Beep, auto cooldown, Minimize button, tray and notifications), theme/color/effects/font and the Active account delay interval return to default. Language, Simple/Advanced mode and Start with Windows do not change.'),
            "tunnel": fa_text('Only the "Lockdown on exit" behaviour returns to default. The app lock (password) and core/routing settings are untouched.'),
            "ai": fa_text('Only the global show/hide window hotkey returns to default. AI profile and key, program hotkeys and saved snippets are untouched.'),
            "backup": fa_text('Update/report addresses are cleared; the update check interval and error report queue option return to default. Backups are untouched.'),
        }.get(tab, "")
        ld_on = tab == "tunnel" and bool(self.settings.get("lockdown"))
        if ld_on:
            lines += (fa_text('\n\n⚠ Lockdown is on now. Reset turns it off and restores listed programs\' internet; "tunnel only" protection is gone until you turn Lockdown on again.'))
        if not messagebox.askyesno("Reset to default", fa_text('Reset "{0}" to default?\n\n{1}').format(self.settings_label(title), lines),
                                   icon="warning", default="no", parent=win):
            return
        if not messagebox.askyesno("Reset to default", fa_text('This cannot be undone. Are you sure?'), icon="warning", default="no", parent=win):
            return
        if ld_on and self.lockdown_turn_off() is False:                               # خاموش نشد (Administrator/خطا): هیچ‌چیز Reset نشود
            self.log("settings: reset tunnel cancelled (lockdown could not be turned off)")
            return
        for k in keys:
            v = self.settings_default(k)
            self.settings[k] = list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v)
        if tab == "general":
            self.o_top.set(bool(self.settings["topmost"]))
            self.o_beep.set(bool(self.settings["beep"]))
            self.o_autocd.set(bool(self.settings["auto_cooldown"]))
            self.apply_options()
            for k, var in self.o_tray.items():
                var.set(bool(self.settings.get(k)))
            theme_normalize(self.settings)
            self.theme_apply()
            self.o_theme.set(str(self.settings.get("theme")))
            self.o_accent.set(str(self.settings.get("accent")))
            self.o_effects.set(str(self.settings.get("effects")))
            self.o_fscale.set(str(self.settings.get("font_scale")))
            self.o_adelay.set(self.active_delay_min())
            self.active_delay_set()
        elif tab == "tunnel":
            self.o_ldx.set("release")
        elif tab == "ai":
            self.hk_sync(force=True)
        elif tab == "backup":
            self.upd_hook_sync()
        self.save()
        self.log(f"settings: reset tab {tab} ({len(keys)} keys)")
        self.settings_close()
        self.after(80, lambda: self.settings_dialog(tab))
