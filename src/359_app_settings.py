    # ---------- فاز 12 (U3..U10): پنجره‌ی Settings تب‌بندی‌شده ----------
    # تنظیمات ساده همین‌جا (فوری اعمال می‌شوند، مثل منوهای قبلی)؛ دیالوگ‌های سنگین (Core settings، Routing & DNS، ...) با دکمه باز می‌شوند.
    SETTINGS_TABS = (("general", "General"), ("tunnel", "Tunnel & Network"), ("ai", "AI & Hotkeys"),
                     ("backup", "Backup & Updates"))

    def settings_vars(self):
        """متغیرهای tk تنظیمات؛ فقط یک بار ساخته می‌شوند تا منو/ویزارد/پنجره‌ی Settings همه از یک متغیر بخوانند."""
        if getattr(self, "_set_vars_ok", False):
            return
        self._set_vars_ok = True
        self.o_autostart = tk.BooleanVar(value=bool(self.settings.get("autostart")))
        self.o_tray = {key: tk.BooleanVar(value=bool(self.settings.get(key)))
                       for key in ("close_to_tray", "close_ask", "notify_cooldown", "notify_exit", "notify_tunnel", "notify_info")}
        self.o_ld = tk.BooleanVar(value=bool(self.settings.get("lockdown")))
        self.o_ldx = tk.StringVar(value="keep" if self.settings.get("lockdown_exit") == "keep" else "release")      # V10: پیش‌فرض = اینترنت برگردد
        self.o_adelay = tk.IntVar(value=int(self.settings.get("active_delay_min", 5) or 0))
        self.o_lang = tk.StringVar(value=get_lang())
        self.o_theme = tk.StringVar(value=str(self.settings.get("theme")))
        self.o_accent = tk.StringVar(value=str(self.settings.get("accent")))
        self.o_effects = tk.StringVar(value=str(self.settings.get("effects")))
        self.o_fscale = tk.StringVar(value=str(self.settings.get("font_scale")))
        self.o_ui = tk.StringVar(value="simple" if self.settings.get("ui_mode") == "simple" else "advanced")      # Y3
        self.o_ui_adv = tk.BooleanVar(value=self.settings.get("ui_mode") != "simple")

    def settings_box(self, parent, title):
        lf = ttk.LabelFrame(parent, text=title, padding=10)
        lf.pack(fill="x", pady=(0, 8))
        self.settings_reg(getattr(self, "_set_cur_key", ""), title, lf)                 # Y8: برای جستجو/هایلایت
        return lf

    def settings_hint(self, parent, text):
        lbl = ttk.Label(parent, text=text, style="Dim.TLabel", wraplength=560, justify="left")
        lbl.pack(anchor="w", pady=(4, 0))
        return lbl

    def settings_scroll(self, parent):
        """-> فریم داخلیِ قابل اسکرول (تب‌های بلند در پنجره‌ی کوچک)."""
        outer = ttk.Frame(parent)
        outer.pack(fill="both", expand=True)
        pal = getattr(self, "_pal", None) or {}
        bg = pal.get("bg") or ttk.Style(self).lookup("TFrame", "background") or "#f0f0f0"
        canvas = tk.Canvas(outer, highlightthickness=0, bd=0, background=bg)
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        try:
            self._set_canvases[getattr(self, "_set_cur_key", "")] = canvas                 # Y8: اسکرول تا بخش پیدا‌شده
        except AttributeError:
            pass
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = ttk.Frame(canvas, padding=12)
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))

        def wheel(e):
            try:
                if canvas.winfo_viewable() and inner.winfo_reqheight() > canvas.winfo_height():
                    canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
            except tk.TclError:
                pass
        self._set_win.bind("<MouseWheel>", wheel, add="+")
        return inner

    def settings_dialog(self, tab=None):
        """Options > Settings... (Ctrl+,)."""
        self.mini_guard()
        self.settings_vars()
        self.autostart_sync()
        win = getattr(self, "_set_win", None)
        try:
            if win is not None and win.winfo_exists():
                win.deiconify()
                win.lift()
                win.focus_force()
                if tab:
                    self.settings_select(tab)
                return
        except tk.TclError:
            pass
        win = self._set_win = tk.Toplevel(self)
        win.title("Settings")
        win.transient(self)
        self._set_apply, self._set_keys = [], []
        self._set_boxes, self._set_canvases = [], {}
        self.settings_search_build(win)                                                  # Y8: کادر جستجو بالای تب‌ها
        nb = self._set_nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=12, pady=(8, 4))
        builders = {"general": self.settings_tab_general, "tunnel": self.settings_tab_tunnel,
                    "ai": self.settings_tab_ai, "backup": self.settings_tab_backup}
        for key, title in self.settings_tabs():                        # Y3: در Simple فقط General و Backup & Updates
            page = ttk.Frame(nb)
            nb.add(page, text=f" {title} ")
            self._set_keys.append(key)
            self._set_cur_key = key
            try:
                builders[key](self.settings_scroll(page), win)
            except Exception as e:
                self.log(f"settings tab {key}: {type(e).__name__}: {e}")
                ttk.Label(page, text=f"Error: {e}").pack(padx=10, pady=10)
        self.settings_switches(win)                                  # UI3-6
        self.settings_wheel_guard(win)                               # RQ2
        bar = ttk.Frame(win)
        bar.pack(fill="x", padx=12, pady=(4, 12))
        ttk.Button(bar, text="Close", command=self.settings_close).pack(side="right")
        ttk.Button(bar, text="Reset tab to default...", command=self.settings_reset_tab).pack(side="right", padx=(0, 8))      # Y8
        ttk.Label(bar, style="Dim.TLabel", text=fa_text('Changes apply immediately.')).pack(side="left")
        win.protocol("WM_DELETE_WINDOW", self.settings_close)
        win.bind("<Escape>", lambda e: self.settings_close())
        w = 800
        h = max(420, min(620, self.winfo_screenheight() - 140))
        x, y = max(0, (self.winfo_screenwidth() - w) // 2), max(0, (self.winfo_screenheight() - h) // 3)
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.minsize(600, 380)
        self.settings_select(tab or getattr(self, "_set_last", None) or "general")
        win.focus_force()

    def settings_wheel(self, e):
        """RQ2: چرخ ماوس روی کومبو/اسلایدر فقط صفحه را اسکرول کند؛ "break" جلوی تغییر مقدار را می‌گیرد."""
        try:
            canvas = self._set_canvases.get(self.settings_cur())
            if canvas is not None:
                box = canvas.bbox("all")
                if box and box[3] - box[1] > canvas.winfo_height():
                    canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        except (tk.TclError, AttributeError):
            pass
        return "break"

    def settings_wheel_guard(self, root):
        stack = [root]
        while stack:
            w = stack.pop()
            try:
                stack.extend(w.winfo_children())
                if w.winfo_class() in ("TCombobox", "TSpinbox", "Spinbox", "TScale", "Scale"):
                    w.bind("<MouseWheel>", self.settings_wheel)
            except tk.TclError:
                pass

    def settings_switches(self, root):
        """UI3-6: تیک‌های روشن/خاموش Settings به شکل سوییچ (استایل در 157a)."""
        style = "RSwitch.TCheckbutton" if get_lang() == "fa" else "Switch.TCheckbutton"
        stack = [root]
        while stack:
            w = stack.pop()
            try:
                stack.extend(w.winfo_children())
                if w.winfo_class() == "TCheckbutton":
                    w.configure(style=style)
            except tk.TclError:
                pass

    def settings_select(self, tab):
        try:
            if tab in self._set_keys:
                self._set_nb.select(self._set_keys.index(tab))
        except (tk.TclError, AttributeError):
            pass

    def settings_cur(self):
        try:
            return self._set_keys[self._set_nb.index(self._set_nb.select())]
        except (tk.TclError, IndexError, AttributeError):
            return "general"

    def settings_close(self):
        for fn in list(getattr(self, "_set_apply", [])):
            try:
                fn()
            except Exception as e:
                self.log(f"settings apply: {type(e).__name__}")
        self._set_apply = []
        win = getattr(self, "_set_win", None)
        self._set_last = self.settings_cur()
        self._set_win = None
        try:
            if win is not None:
                win.destroy()
        except tk.TclError:
            pass

    def settings_lang(self, code):
        """زبان عوض می‌شود و پنجره‌ی Settings با زبان تازه دوباره ساخته می‌شود."""
        tab = self.settings_cur()
        self.lang_set(code)
        self.o_lang.set(get_lang())
        self.settings_close()
        self.after(80, lambda: self.settings_dialog(tab))

    # ---------- تب General ----------
    def settings_tab_general(self, f, win):
        lf = self.settings_box(f, "Interface")                                           # Y3
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        self.o_ui.set("simple" if self.settings.get("ui_mode") == "simple" else "advanced")
        for code, name in (("simple", "Simple"), ("advanced", "Advanced")):
            ttk.Radiobutton(row, text=name, value=code, variable=self.o_ui,
                            command=lambda c=code: self.ui_mode_set(c)).pack(side="left", padx=(0, 12))
        self.settings_hint(lf, fa_text('Simple: only programs and everyday tasks. Advanced: all sections (Tunnel, Traffic, AI, Lockdown, Routing & DNS, ...). Switching modes turns off or erases no setting or lock; things are only hidden.'))

        lf = self.settings_box(f, "Behavior")
        for text, var, cmd in (("Always on top", self.o_top, self.apply_options),
                               ("Beep when a cooldown finishes", self.o_beep, self.apply_options),
                               ("Start cooldown when a program closes by itself", self.o_autocd, self.apply_options),
                               ("Start with Windows (minimized)", self.o_autostart, self.apply_autostart)):
            ttk.Checkbutton(lf, text=text, variable=var, command=cmd).pack(anchor="w")
        FA_UI.setdefault("Open directly in Mini when the program starts", "هنگام اجرای برنامه مستقیم در حالت Mini باز شود")
        sm = tk.BooleanVar(value=bool(self.settings.get("start_in_mini", False)))
        ttk.Checkbutton(lf, text="Open directly in Mini when the program starts", variable=sm,
                        command=lambda: (self.settings.__setitem__("start_in_mini", bool(sm.get())), self.save_soon())
                        ).pack(anchor="w")
        self.layoutfix_settings(lf)                                                     # LF1 (390)
        mm = tk.BooleanVar(value=bool(self.settings.get("mini_on_minimize", True)))      # W6
        ttk.Checkbutton(lf, text="Minimize button opens Mini", variable=mm,
                        command=lambda: (self.settings.__setitem__("mini_on_minimize", bool(mm.get())), self.save_soon())
                        ).pack(anchor="w")
        ac = tk.BooleanVar(value=bool(self.settings.get("auto_connect", False)))       # AC1
        ttk.Checkbutton(lf, text="Connect automatically when the program opens", variable=ac,
                        command=lambda: (self.settings.__setitem__("auto_connect", bool(ac.get())), self.save_soon())
                        ).pack(anchor="w")
        for key, label in (("notify_cooldown", "Notify: cooldown finished"),
                           ("notify_exit", "Notify: program closed by itself"), ("notify_tunnel", "Notify: tunnel down"),
                           ("notify_info", "Show info messages (merged)")):
            var = self.o_tray[key]
            ttk.Checkbutton(lf, text=label, variable=var,
                            command=lambda k=key, v=var: (self.settings.__setitem__(k, bool(v.get())), self.save_soon())
                            ).pack(anchor="w")

        self.mapfx_settings(f)                                                          # MP15 (379)

        lf = self.settings_box(f, "When adding a program")
        for key, label in (("ask_tunnel_add", "Ask whether to use the tunnel"), ("ask_cooldown_add", "Ask whether to have a cooldown")):
            av = tk.BooleanVar(value=bool(self.settings.get(key, DEFAULT_SETTINGS[key])))
            ttk.Checkbutton(lf, text=label, variable=av,
                            command=lambda k=key, v=av: (self.settings.__setitem__(k, bool(v.get())), self.save_soon())
                            ).pack(anchor="w")
        self.settings_hint(lf, fa_text('Unchecked: no question; the program uses the default route and the default cooldown.'))

        self.exit_guard_settings(f)                                                     # EG1

        lf = self.settings_box(f, "When closing the window")                                # U6
        cur = ("tray" if self.settings.get("close_to_tray") else "ask" if self.settings.get("close_ask") else "exit")
        close_var = tk.StringVar(value=cur)

        def set_close():
            for key, value in (("close_to_tray", close_var.get() == "tray"), ("close_ask", close_var.get() == "ask")):
                self.settings[key] = value
                self.o_tray[key].set(value)
            self.save_soon()
        for code, name in (("ask", "Ask every time"), ("tray", "Hide to tray"), ("exit", "Exit the program")):
            ttk.Radiobutton(lf, text=name, value=code, variable=close_var, command=set_close).pack(anchor="w")

        lf = self.settings_box(f, "Appearance")
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        ttk.Label(row, text="Theme").pack(side="left", padx=(0, 8))
        for code, name in THEMES:
            ttk.Radiobutton(row, text=name, value=code, variable=self.o_theme,
                            command=lambda c=code: self.theme_set("theme", c)).pack(side="left", padx=4)
        grid = ttk.Frame(lf)
        grid.pack(anchor="w", pady=(6, 0))
        for r, (label, key, var, choices) in enumerate((
                ("Accent color", "accent", self.o_accent, [(a, a.title()) for a in ACCENTS]),
                ("Effects", "effects", self.o_effects, list(EFFECT_LEVELS)),
                ("Font size", "font_scale", self.o_fscale, [(s, f"{s}%") for s in FONT_SCALES]))):
            ttk.Label(grid, text=label).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=2)
            cb = ttk.Combobox(grid, state="readonly", width=16, values=[n for _c, n in choices])
            codes = [str(c) for c, _n in choices]
            cur = str(self.settings.get(key))
            cb.current(codes.index(cur) if cur in codes else 0)
            cb.grid(row=r, column=1, sticky="w", pady=2)
            cb.bind("<<ComboboxSelected>>", lambda e, k=key, b=cb, ch=choices, v=var: (
                v.set(str(ch[b.current()][0])), self.theme_set(k, ch[b.current()][0])))
        ttk.Label(grid, text="Font").grid(row=3, column=0, sticky="w", padx=(0, 10), pady=2)         # V8: انتخاب نام فونت
        try:
            import tkinter.font as tkfont
            fams = sorted({x for x in tkfont.families(self) if x and not x.startswith("@")}, key=str.lower)
        except (tk.TclError, RuntimeError):
            fams = []
        fcb = ttk.Combobox(grid, state="readonly", width=28, values=["Default"] + fams)
        cur = str(self.settings.get("font_family") or "")
        fcb.current(fams.index(cur) + 1 if cur in fams else 0)
        fcb.grid(row=3, column=1, sticky="w", pady=2)
        fcb.bind("<<ComboboxSelected>>", lambda e, b=fcb: self.theme_set("font_family", "" if b.current() <= 0 else b.get()))
        self.settings_hint(lf, fa_text('Font: Default = Vazirmatn (if next to the program) or Segoe UI. If the chosen font lacks Persian letters, Persian text shows blank/boxes. Mini gets the new font after reopening.'))
        self.settings_hint(lf, fa_text('Theme and appearance change immediately. Effects = animations (Off for weak systems).'))

        lf = self.settings_box(f, "Language")
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        self.o_lang.set(get_lang())
        for code, name in LANGS:
            ttk.Radiobutton(row, text=name, value=code, variable=self.o_lang,
                            command=lambda c=code: self.settings_lang(c)).pack(side="left", padx=(0, 12))
        self.settings_hint(lf, fa_text('Changing the language reopens this window. Abbreviations like VPN/DNS/AI are not translated.'))

        if not self.ui_advanced():                                                       # Y3: این بخش مربوط به تونل است
            return
        lf = self.settings_box(f, "Active account delay")
        self.help_attach(lf, "set:adelay")                                               # Y10
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        self.o_adelay.set(self.active_delay_min())
        for label, mins in self.ACTIVE_DELAY_CHOICES:
            ttk.Radiobutton(row, text=label, value=mins, variable=self.o_adelay,
                            command=self.active_delay_set).pack(side="left", padx=(0, 8))
        self.settings_hint(lf, fa_text('Every few minutes the delay of accounts that carry traffic now is tested, so a disconnect is noticed quickly.'))

    # ---------- تب Tunnel & Network ----------
    def settings_tab_tunnel(self, f, win):
        lf = self.settings_box(f, "Core & routing")
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        for text, cmd in (("Core settings...", self.core_dialog), ("Routing & DNS...", self.routing_dialog),
                          ("Diagnose tunnel...", self.tunnel_diagnose)):
            b = ttk.Button(row, text=text, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self.help_attach(b, {"Core settings...": "set:core", "Routing & DNS...": "set:routing"}.get(text, ""))      # Y10
        self.settings_hint(lf, fa_text('Core settings: core download/version, ports, MTU, Allow LAN, kill-switch and auto restart. Routing & DNS: routing rules and DNS (Iran preset, Import/Export). The quick System tunnel and System proxy switches are on the Tunnel tab.'))

        lf = self.settings_box(f, "Lockdown")
        cb = ttk.Checkbutton(lf, text="Lockdown enabled", variable=self.o_ld, command=self.lockdown_toggle)
        cb.pack(anchor="w")
        self.help_attach(cb, "set:lockdown")                                                # Y10
        ttk.Checkbutton(lf, text="Advanced: keep Lockdown when the app exits", variable=self.o_ldx,
                        onvalue="keep", offvalue="release", command=self.lockdown_exit_save).pack(anchor="w", pady=(4, 0))
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(6, 0))
        for text, cmd in (("Status...", self.lockdown_status), ("Verify lockdown", self.lockdown_verify),
                          ("Restore internet", self.lockdown_turn_off), ("Remove all locks...", self.remove_all_locks)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 6))
        self.settings_hint(lf, fa_text('Lockdown: without the manager/core, internet of listed programs stays blocked. Default: closing the program lifts Lockdown and internet returns (without asking). Restore internet and unlock.cmd are always available (also in Tools and the tray).'))

        self.settings_health(f)

        if tor_bundled():
            self.tor_bridge_settings(f)

        lf = self.settings_box(f, "App lock")
        panel = ttk.Frame(lf)
        panel.pack(fill="x")
        self._set_apply.append(self.lock_panel(panel, win))

    def tor_bridge_settings(self, f):
        """TO10/TO11: خط‌های پل Tor (WebTunnel و obfs4، هر پل یک خط). خط پل هرگز لاگ نشود (R6)."""
        for en, fa in (("Saved. Tor uses these bridges the next time it connects: {n}", "ذخیره شد. در اتصال بعدی از این پل‌ها استفاده می‌شود: {n}"),
                       ("Lines left out because they are not valid: {bad}", "خط‌های نادرست کنار گذاشته شدند: {bad}"),
                       ("Only needed when Tor cannot connect directly from here. Paste WebTunnel or obfs4 bridge lines, "
                        "one bridge per line (for example from bridges.torproject.org); they are never written to the log.",
                        "فقط وقتی لازم است که اتصال مستقیم ممکن نباشد. خط‌های پل را بچسبانید؛ هر پل در یک خط. خط پل هرگز در گزارش نوشته نمی‌شود.")):
            FA_UI.setdefault(en, fa)
        lf = self.settings_box(f, "Tor bridge")
        e = tk.Text(lf, width=70, height=5, wrap="none", undo=True)
        e.insert("1.0", tor_bridge_load())
        e.pack(fill="x", expand=True)
        status = ttk.Label(lf, style="Dim.TLabel")
        status.pack(anchor="w", pady=(4, 0))

        def save(_e=None):
            if not e.winfo_exists():
                return
            text = e.get("1.0", "end-1c")
            good, bad = tor_bridge_split(text)
            if good or not bad:                 # فقط خط خراب = پل‌های قبلی پاک نشوند
                tor_bridge_save(text)
            msg = []
            if good:
                msg.append(fa_text("Saved. Tor uses these bridges the next time it connects: {n}").format(n=len(good)))
            elif not bad:
                msg.append(fa_text('Saved. Tor connects directly (no bridge).'))
            if bad:
                msg.append(fa_text("Lines left out because they are not valid: {bad}").format(bad=", ".join(map(str, bad))))
            status.config(text="\n".join(msg))
        e.bind("<FocusOut>", save)
        self._set_apply.append(save)
        self.settings_hint(lf, fa_text(
            "Only needed when Tor cannot connect directly from here. Paste WebTunnel or obfs4 bridge lines, "
            "one bridge per line (for example from bridges.torproject.org); they are never written to the log."))

    def settings_health(self, f):
        """L3: آستانه‌های سلامت اکانت (HEALTH_* در 110)؛ ذخیره با Enter، خروج از کادر یا بستن پنجره."""
        lf = self.settings_box(f, "Account health")
        grid = ttk.Frame(lf)
        grid.pack(anchor="w")
        cur = health_apply(self.tstore.data.get("settings"))
        hv = {}

        def save(_e=None):
            new = health_apply({k: v.get() for k, v in hv.items()})
            for k, v in hv.items():
                v.set(str(new[k]))
            with self.tstore.lock:
                st = self.tstore.data.setdefault("settings", {})
                if all(st.get(k, HEALTH_DEFAULTS[k]) == new[k] for k in new):
                    return
                st.update(new)
            self.tstore.save()
            self.acc_refresh()

        def defaults():
            for k, v in hv.items():
                v.set(str(HEALTH_DEFAULTS[k]))
            save()
        for r, (key, label) in enumerate((("health_fail_pct", "Failed tests limit (%)"),
                                          ("health_jitter_pct", "Delay swing limit (%)"),
                                          ("health_min_samples", "Minimum tests"))):
            ttk.Label(grid, text=label).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=2)
            hv[key] = tk.StringVar(value=str(cur[key]))
            e = ttk.Entry(grid, textvariable=hv[key], width=7)
            e.grid(row=r, column=1, sticky="w", pady=2)
            e.bind("<Return>", save)
            e.bind("<FocusOut>", save)
        ttk.Button(lf, text="Reset to default", command=defaults).pack(anchor="w", pady=(6, 0))
        self.settings_hint(lf, fa_text('An account counts as "unstable" when its failed test percentage or delay jitter reaches these limits (after at least this many tests; the last 12 are kept).'))
        self._set_apply.append(save)

    # ---------- تب AI & Hotkeys ----------
    def settings_tab_ai(self, f, win):
        lf = self.settings_box(f, "Hotkeys")
        panel = ttk.Frame(lf)
        panel.pack(fill="x")
        self.hk_panel(panel, win)

        lf = self.settings_box(f, "AI profile")
        panel = ttk.Frame(lf)
        panel.pack(fill="x")
        self.ai_form_build(panel)

        lf = self.settings_box(f, "AI shortcuts")
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        ttk.Checkbutton(row, text="Global mouse shortcuts", variable=self.o_aihooks,
                        command=self.ai_hooks_toggle).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(row, text="Private (don't save history)", variable=self.o_aipriv,
                        command=self.ai_private_toggle).pack(side="left")
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(6, 0))
        for text, cmd in (("Excluded apps...", self.ai_excluded_dialog), ("Questions...", self.ai_questions_dialog),
                          ("Menu combo...", lambda: self.ai_questions_dialog(True)), ("Profile...", self.ai_profile_dialog),
                          ("History...", self.ai_history_open)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 6))
        self.settings_hint(lf, fa_text('Fill form: Alt+Shift+F (when hotkeys are on) or the "Fill form" button in the panel menu. Password and payment fields are never filled. "Profile..." holds the form data.'))

        self.snip_ui(f)

    def ai_alive(self):
        try:
            return bool(self.ai_pick.winfo_exists())
        except (AttributeError, tk.TclError):
            return False

    def ai_say(self, text):
        """پیام زیر فرم پروفایل AI (اگه پنجره‌ی Settings بسته باشد بی‌صدا رد می‌شود)."""
        try:
            self.ai_status.config(text=text)
        except (AttributeError, tk.TclError):
            pass

    def ai_form_build(self, box):
        """فرم پروفایل AI (قبلا توی تب AI بود)؛ با ai_vars مشترک است و هر بار که Settings باز شود دوباره ساخته می‌شود."""
        box.columnconfigure(1, weight=1)
        v = self.ai_vars

        def row(r, title, widget):
            ttk.Label(box, text=title).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=3)
            widget.grid(row=r, column=1, sticky="ew", pady=3)
            return widget
        self.ai_pick = row(0, "Profile", ttk.Combobox(box, textvariable=v["pick"], state="readonly"))
        row(1, "Name", ttk.Entry(box, textvariable=v["name"]))
        row(2, "Provider", ttk.Combobox(box, textvariable=v["kind"], values=AI_KINDS, state="readonly"))
        row(3, "Base URL", ttk.Entry(box, textvariable=v["base_url"]))
        self.ai_key_entry = row(4, "API key", ttk.Entry(box, textvariable=v["key"], show="•"))
        show = tk.BooleanVar()
        ttk.Checkbutton(box, text="Show", variable=show,
                        command=lambda: self.ai_key_entry.config(show="" if show.get() else "•")).grid(row=4, column=2)
        self.ai_model_box = row(5, fa_text('Model (empty = chosen by the service)'), ttk.Combobox(box, textvariable=v["model"]))
        self.ai_via_box = row(6, "Send via tunnel", ttk.Combobox(
            box, textvariable=v["via"], state="readonly", postcommand=lambda: self.ai_via_box.config(
                values=list(self.ai_via_choices()))))
        btns = ttk.Frame(box)
        btns.grid(row=7, column=0, columnspan=3, sticky="w", pady=8)
        for text, cmd in (("Save", self.ai_save), ("New profile", self.ai_new), ("Delete profile", self.ai_delete),
                          ("Refresh models", lambda: self.ai_remote("models")), ("Test", lambda: self.ai_remote("test")),
                          ("Reset to default", self.ai_reset)):
            ttk.Button(btns, text=text, command=cmd).pack(side="left", padx=(0, 4))
        self.ai_status = ttk.Label(box, wraplength=520, justify="left")
        self.ai_status.grid(row=8, column=0, columnspan=3, sticky="w")
        self.ai_pick.bind("<<ComboboxSelected>>", lambda e: self.ai_select(self.ai_pick.current()))
        self.ai_load_form()

    def snip_ui(self, parent):
        """بخش «جملات ذخیره‌شده» (قبلا پایین تب AI)؛ وضعیت/منطق در snip_build/snip_apply (305)."""
        lf = ttk.LabelFrame(parent, text="Saved phrases", padding=8)
        lf.pack(fill="x", pady=(0, 10))
        self.settings_reg("ai", "Saved phrases", lf)                                      # Y8
        ttk.Checkbutton(lf, text="Enabled", variable=self.o_snip, command=self.snip_toggle).pack(side="left")
        ttk.Button(lf, text="Phrases...", command=self.snip_dialog).pack(side="left", padx=10)
        self.snip_status = ttk.Label(lf, wraplength=360, justify="left", text=self._snip_text)
        self.snip_status.pack(side="left")

    def snip_say(self, text):
        self._snip_text = text
        try:
            self.snip_status.config(text=text)
        except (AttributeError, tk.TclError):
            pass

    # ---------- تب Backup & Updates ----------
    def open_data_folder(self):
        """N7: پوشه‌ی داده‌ها در Explorer."""
        try:
            ensure_dir(DATA_ROOT)
            os.startfile(DATA_ROOT)
        except (OSError, AttributeError) as e:
            self.log(f"open data folder failed: {type(e).__name__}")
            messagebox.showwarning("Open data folder", fa_text('The folder could not be opened.'), parent=self)

    def settings_tab_backup(self, f, win):
        lf = self.settings_box(f, "Backup")
        row = ttk.Frame(lf)
        row.pack(anchor="w")
        for text, cmd in (("Backup & Restore (zip)...", self.bk_dialog), ("Export all tunnel settings...", self.backup_export),
                          ("Import tunnel settings...", self.backup_import), ("Open data folder", self.open_data_folder)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 6))
        self.settings_hint(lf, fa_text('Backup & Restore: full backup (can be encrypted) and restore from daily backups. Export/Import tunnel: only accounts and tunnel settings (readable, unencrypted).'))

        self.storage_ui(f)                                                              # ST10 (387)

        lf = self.settings_box(f, "Updates & reports")
        panel = ttk.Frame(lf)
        panel.pack(fill="x")
        self.upd_panel(panel)
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(8, 0))
        for text, cmd in (("Check for updates", self.upd_check), ("Send error report...", self.upd_report_dialog),
                          ("Roll back to previous version", self.upd_rollback)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 6))
