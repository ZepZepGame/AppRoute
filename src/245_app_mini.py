    # ---------- M5.4: حالت Mini (نمای دوم روی همان داده‌ها؛ کاشی‌ها در M6) ----------
    def mini_conf(self):
        cfg = mini_cfg(self.settings.get("mini"))
        self.settings["mini"] = cfg
        return cfg

    def mini_active(self):
        bar = getattr(self, "mini", None)
        try:
            return bar is not None and bool(bar.winfo_exists())
        except tk.TclError:
            return False

    def mini_startup(self):
        """گزینه‌ی start_in_mini، آرگومان --mini، یا --minimized وقتی آخرین حالت Mini بوده."""
        cfg = self.mini_conf()
        direct = bool(self.settings.get("start_in_mini"))
        if not (direct or "--mini" in sys.argv or (cfg["enabled"] and "--minimized" in sys.argv)):
            return
        if getattr(self, "locked", False):       # قفل است: Mini فقط بعد از باز شدن قفل
            self.after(500, self.mini_startup)
            return
        self.mini_enter()

    def mini_toggle(self):
        if self.mini_active():
            self.mini_exit()
        else:
            self.mini_enter()

    def mini_guard(self):
        """MB5-MB7: دیالوگ‌ها در Mini خودشان دیده می‌شوند (هوک transient در 157b)، پس دیگر به پنجره‌ی کامل برنمی‌گردیم.
        فراخوانی‌های قبلی مانده‌اند و عمدا کاری نمی‌کنند."""

    # ---------- MB10/MB11: کارهای پنجره‌ی کامل از منوی Mini ----------
    for _k, _v in (("Add", "افزودن"), ("Add program...", "افزودن برنامه..."), ("Add account...", "افزودن اکانت..."),
                   ("Paste accounts...", "چسباندن اکانت‌ها..."), ("Add subscription...", "افزودن اشتراک..."),
                   ("Settings...", "تنظیمات..."), ("Routing & DNS...", "مسیردهی و نام دامنه..."),
                   ("Traffic limits...", "محدودیت مصرف..."), ("Diagnose tunnel", "عیب‌یابی تونل"),
                   ("Full pages", "صفحه‌های کامل"), ("Accounts", "اکانت‌ها"), ("Subscriptions", "اشتراک‌ها"),
                   ("Connections/Log", "اتصال‌ها و گزارش"), ("Map", "نقشه"), ("Chain", "زنجیره"),
                   ("Traffic", "ترافیک"), ("Edit account...", "ویرایش اکانت...")):
        FA_UI.setdefault(_k, _v)

    def mini_add_full_menus(self, m):
        add = tk.Menu(m, tearoff=0)
        add.add_command(label="Add program...", command=self.add_panel)
        add.add_command(label="Add account...", command=self.acc_add_manual)
        add.add_command(label="Paste accounts...", command=self.acc_paste_dialog)
        add.add_command(label="Add subscription...", command=self.acc_add_sub)
        m.add_cascade(label="Add", menu=add)
        m.add_command(label="Settings...", command=self.settings_dialog)
        FA_UI.setdefault("Connect at any cost...", "اتصال به هر قیمتی...")
        m.add_command(label="Connect at any cost...", command=self.force_window)     # FC9
        if not self.ui_advanced():
            return
        m.add_command(label="Routing & DNS...", command=self.routing_dialog)
        m.add_command(label="Traffic limits...", command=self.limits_dialog)
        m.add_command(label="Diagnose tunnel", command=self.tunnel_diagnose)
        pages = tk.Menu(m, tearoff=0)
        for n, label in ((0, "Accounts"), (2, "Connections/Log"), (3, "Map"), (4, "Chain")):     # SZ11: 1 پنهان است
            pages.add_command(label=label, command=lambda i=n: self.mini_page("tunnel", i))
        pages.add_command(label="Traffic", command=lambda: self.mini_page("traffic"))
        m.add_cascade(label="Full pages", menu=pages)

    def mini_page(self, tab, sub=None):
        """صفحه‌ای که فقط تب پنجره‌ی کامل است: موقت باز می‌شود و با بستن پنجره به Mini برمی‌گردیم."""
        self.mini_exit(force_full=True, remember=False)
        self._mini_back = True
        self.select_tab(tab)
        if sub is not None:
            self.tun_nb.select(sub)

    def mini_reserve_on(self, cfg):
        """AppBar فقط با عرض کامل و بدون Auto-hide معنی دارد."""
        return bool(cfg["reserve"] and not cfg["autohide"] and cfg["width_mode"] == "full")

    def mini_enter(self):
        if self.mini_active():
            return
        cfg = self.mini_conf()
        try:
            cfg["tab"] = self.current_tab()                # U27: Mini همان تبی را نشان می‌دهد که در پنجره‌ی کامل باز بود
        except Exception:
            pass
        try:
            bar = MiniBar(self, rows=cfg["rows"], width_mode=cfg["width_mode"], reserve=self.mini_reserve_on(cfg),
                          edge=cfg["edge"], light=(self.theme_mode() == "light"))      # V1: تم خودِ برنامه، نه تم ویندوز
            bar.point = mini_monitor_point(cfg["monitor"])
            bar.bind("<Escape>", lambda e: self.mini_close_request())
            self.mini = bar
            self._mini_fs, self._mini_out, self._mini_err, self._mini_txt = False, 0.0, "", ""
            self._mini_net_sig = None          # W4: نمایشگر ترافیک ثابت
            self.mini_build()
            bar.show()
            if not bar.winfo_viewable():
                raise RuntimeError("bar not visible")
        except Exception as e:
            self.log(f"mini: create failed: {type(e).__name__}: {e}")
            self.mini_exit(force_full=True, remember=False)
            messagebox.showerror("Mini mode", fa_text('Could not build the Mini bar; the full window is back (details in the log).'),
                                 parent=self)
            return
        dialogs_detach(self)               # MB1: دیالوگ‌های باز با پنجره‌ی اصلی پنهان نشوند
        self._mini_back = False
        self.withdraw()                    # پنجره‌ی اصلی فقط بعد از دیده شدن Mini پنهان می‌شود
        self.mini_tray_sync()
        tray = getattr(self, "tray", None)
        if tray and tray.ok and not self.settings.get("mini_tray_hint"):      # B5: فقط یک بار
            self.settings["mini_tray_hint"] = True
            tray.notify("AppRoute", fa_text('The program icon is in the tray. If you do not see it, open the arrow next to the clock and drag it onto the taskbar.'))
        cfg["enabled"] = True
        self.save_soon()
        self.log("mini: on")
        self.mini_tick()

    def mini_shutdown(self):
        """فقط توقف تایمر و برداشتن رزرو AppBar (بدون عوض کردن 'آخرین حالت')؛ برای خروج از برنامه."""
        self._mini_wd = None                   # U32: درگ نیمه‌کاره + پیش‌نمایش پاک شوند
        try:
            self.mini_wd_ghost(None)
        except Exception:
            pass
        job = getattr(self, "_mini_job", None)
        if job:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass
            self._mini_job = None
        bar = getattr(self, "mini", None)
        if bar is not None:
            try:
                bar.release()
            except Exception:
                pass

    def mini_exit(self, force_full=False, remember=True):
        bar = getattr(self, "mini", None)
        self.mini_shutdown()
        self.mini = None
        self.mini_tiles = self.mini_strip = None
        if bar is not None:
            try:
                bar.destroy()
            except tk.TclError:
                pass
        cfg = self.mini_conf()
        if cfg.get("tab") in ("programs", "tunnel", "traffic", "ai"):
            try:
                self.select_tab(cfg["tab"])                 # U27: پنجره‌ی کامل همان تبی را باز کند که در Mini بودیم
            except Exception:
                pass
        if remember:
            cfg["enabled"] = False
            self.save_soon()
        if cfg["close_to"] == "tray" and not force_full and self.tray and self.tray.ok:
            self.log("mini: off (to tray)")
        else:
            self.tray_show()
            self.log("mini: off")
        self.mini_tray_sync()

    def mini_tray_sync(self):
        """تیک «Mini mode» منوی سینی را به‌روز می‌کند (سینی نبود/خطا = نادیده)."""
        try:
            self.tray_refresh()
        except Exception:
            pass

    def mini_close_request(self):
        """Esc / ✕ / Expand = برگشت (به پنجره‌ی کامل یا سینی، طبق تنظیم)."""
        if self.mini_active():
            self.mini_exit()

    def mini_vars(self):
        if not hasattr(self, "o_mini"):
            cfg = self.mini_conf()
            self.o_mini = {"rows": tk.IntVar(value=cfg["rows"]), "width_mode": tk.StringVar(value=cfg["width_mode"]),
                           "reserve": tk.BooleanVar(value=cfg["reserve"]),
                           "autohide": tk.BooleanVar(value=cfg["autohide"]),
                           "close_to": tk.StringVar(value=cfg["close_to"]),
                           "monitor": tk.IntVar(value=cfg["monitor"]),
                           "names": tk.BooleanVar(value=cfg["names"]),
                           "edge": tk.StringVar(value=cfg["edge"])}
        return self.o_mini

    def mini_options_menu(self, parent):
        v = self.mini_vars()
        m = tk.Menu(parent, tearoff=0)
        cmd = self.mini_opt_changed
        for label, value in (("Dock: bottom", "bottom"), ("Dock: top", "top"),
                             ("Dock: left", "left"), ("Dock: right", "right")):
            m.add_radiobutton(label=label, value=value, variable=v["edge"], command=cmd)
        m.add_separator()
        m.add_radiobutton(label="1 row", value=1, variable=v["rows"], command=cmd)
        m.add_radiobutton(label="2 rows", value=2, variable=v["rows"], command=cmd)
        m.add_separator()
        m.add_radiobutton(label="Full width", value="full", variable=v["width_mode"], command=cmd)
        m.add_radiobutton(label="Compact (near the clock, no reserve)", value="compact",
                          variable=v["width_mode"], command=cmd)
        m.add_separator()
        m.add_checkbutton(label="Reserve space (windows stop above the bar)", variable=v["reserve"], command=cmd)
        m.add_checkbutton(label="Auto-hide", variable=v["autohide"], command=cmd)
        # W3: نام کنار آیکون در Mini کلا حذف شد (238 MiniTiles)؛ این گزینه دیگر اثری ندارد، از منو برداشته شد (cfg["names"] برای json قدیمی دست‌نخورده می‌ماند)
        m.add_separator()
        mon = tk.Menu(m, tearoff=0, postcommand=lambda: self.mini_fill_monitors(mon))
        m.add_cascade(label="Monitor", menu=mon)
        m.add_separator()
        m.add_radiobutton(label="Esc / X returns to: full window", value="full", variable=v["close_to"], command=cmd)
        m.add_radiobutton(label="Esc / X returns to: tray", value="tray", variable=v["close_to"], command=cmd)
        return m

    def mini_fill_monitors(self, menu):
        """لیست مانیتورها هنگام باز شدن منو (جدا شدن/وصل شدن مانیتور)."""
        menu.delete(0, "end")
        v = self.mini_vars()
        ms = mini_monitors()
        if not ms:
            ms = [(0, 0, self.winfo_screenwidth(), self.winfo_screenheight(), True)]
        for i, (l, t, r, b, primary) in enumerate(ms):
            menu.add_radiobutton(label=f"{i + 1}: {r - l}x{b - t}" + ("  (primary)" if primary else ""),
                                 value=i, variable=v["monitor"], command=self.mini_opt_changed)

    def mini_opt_changed(self):
        v, cfg = self.mini_vars(), self.mini_conf()
        cfg.update(rows=int(v["rows"].get()), width_mode=v["width_mode"].get(), reserve=bool(v["reserve"].get()),
                   autohide=bool(v["autohide"].get()), close_to=v["close_to"].get(), monitor=int(v["monitor"].get()),
                   edge=v["edge"].get(), names=bool(v["names"].get()))
        self.settings["mini"] = cfg = mini_cfg(cfg)
        self.save_soon()
        if not self.mini_active():
            return
        bar = self.mini
        bar.rows, bar.width_mode = cfg["rows"], cfg["width_mode"]
        if not cfg["autohide"]:
            bar.collapsed = False
        bar.release()                                     # AppBar روی مانیتور قبلی برداشته و دوباره ثبت می‌شود
        bar.point = mini_monitor_point(cfg["monitor"])
        if bar.edge != cfg["edge"]:
            bar.edge, self._mini_txt = cfg["edge"], ""
            self.mini_build()                              # چیدمان افقی/عمودی
        bar.set_reserve(self.mini_reserve_on(cfg))        # last_geo را صفر و دوباره می‌چیند
        if self.mini_tiles is not None:
            self.mini_tiles.redraw()                      # نمایش نام‌ها بدون ساخت دوباره‌ی نوار
        self.mini_tick(restart=True)

    def mini_build(self):
        """متن وضعیت + دکمه‌های تب/⋯/Expand/✕ + محتوای تب فعال (M6.1 تا M6.3: mini_fill در 246)."""
        bar = self.mini
        th = bar.theme
        font = (ui_font_family(), 10)
        vertical = bar.edge in ("left", "right")
        side, fill = ("top", "x") if vertical else ("left", "y")
        for w in bar.body.winfo_children():
            w.destroy()

        def button(parent, text, cmd):
            b = RoundLabel(parent, th["bg"], th["fg"], th["hover"], th["line"], th["accent"], text=text,
                           padx=8, pady=6 if vertical else 1, cursor="hand2", font=font)
            b.bind("<Button-1>", lambda e: cmd(e), add="+")
            b.pack(side=side, fill=fill, padx=1, pady=1 if vertical else 4)
            return b
        right = tk.Frame(bar.body, bg=th["bg"])
        right.pack(side="bottom" if vertical else "right", fill=fill)
        self.mini_tab_btns = {}                              # M6: کلیدهای تعویض تب، گوشه‌ی کنار ساعت
        for tab, short in self.mini_tab_names():    # MS1 ؛ W5: نام تب‌ها با زبان عوض می‌شود (نوار بعد از تعویض زبان دوباره ساخته می‌شود)
            label = MINI_TAB_FA.get(short, short) if get_lang() == "fa" else short
            self.mini_tab_btns[tab] = button(right, label, lambda e, t=tab: self.mini_set_tab(t))
        self.mini_lang_btn = button(right, "FA" if get_lang() == "en" else "EN", self.mini_lang_toggle)      # V13: کلید تعویض زبان (نشان می‌دهد به کدام زبان می‌رود)
        button(right, "\u22ef", self.mini_menu)
        button(right, "\u2922", lambda e: self.mini_close_request())      # Expand
        button(right, "\u2715", lambda e: self.mini_close_request())
        # X1: متن وضعیت (اسم | Cooldown | تایمر | Running n) از نوار Mini حذف شد چون با تغییر عرضش بلوک آیکون‌ها را می‌لغزاند.
        # mini_lbl فقط یک ویجت نامرئی (بدون pack) است تا کدهای قدیمی که configure(text=) می‌زنند خطا ندهند؛ مشخصات برنامه فقط با tooltip (MiniTiles.show_tip).
        self.mini_lbl = tk.Label(bar.body, text="", bg=th["bg"], fg=th["fg"], font=font)
        # W4: نمایشگر ترافیک (نمودار ↓/↑ + گیج) روی همه‌ی تب‌ها؛ اندازه‌ی ثابت تا با تغییر رقم‌ها چیزی جابه‌جا نشود
        scale = max(1.0, bar.winfo_fpixels("1i") / 96.0)
        self.mini_net_cv = cv = tk.Canvas(bar.body, width=int((60 if vertical else 196) * scale),
                                          height=int((108 if vertical else 36) * scale), bg=th["bg"], highlightthickness=0, bd=0)
        cv._scale, self._mini_net_sig = scale, None
        cv.bind("<Configure>", lambda e: self.mini_net_draw())
        cv.configure(cursor="hand2")
        # کلیک (نه درگِ نوار) = تست اکانت فعال؛ این bind قبل از mini_wd_release اجرا می‌شود
        cv.bind("<ButtonRelease-1>", lambda e: None if (getattr(self, "_mini_wd", None) or {}).get("on") else self.active_retest(True))
        cv.pack(side=side, fill=fill, padx=0 if vertical else 6)
        # U27: نشانگر اتصال (شکل+رنگ) کنار نمایشگر ترافیک. خود Canvas است (بدون Label زیرین که روی تصویر رسم شود)
        csize = int(round(44 * max(1.0, bar.winfo_fpixels("1i") / 96.0)))      # U8: دو برابر
        self.mini_conn_lbl = tk.Canvas(bar.body, width=csize, height=csize, bg=th["bg"], highlightthickness=0, bd=0, cursor="hand2")
        self.mini_conn_lbl._size = csize
        self.mini_conn_lbl.bind("<Button-1>", lambda e: self.conn_click(True))
        self.mini_conn_lbl.pack(side=side, padx=4, pady=4 if vertical else 0, before=self.mini_net_cv)
        # Y4: دکمه‌ی Connect/Disconnect کنار نشانگر (عرض ثابت تا با عوض شدن متن بلوک آیکون‌ها نلغزد)
        self.mini_connect_btn = RoundLabel(bar.body, th["bg"], th["fg"], th["hover"], th["line"], th["accent"], text="Connect",
                                           padx=6, pady=8 if vertical else 1, font=font, cursor="hand2", width=11)
        self.mini_connect_btn.bind("<Button-1>", lambda e: self.connect_toggle(), add="+")
        self.mini_connect_btn.pack(side=side, fill=fill, padx=2, pady=2 if vertical else 4, before=self.mini_conn_lbl)
        self.connect_sync()
        self.conn_apply()
        self.mini_content = tk.Frame(bar.body, bg=th["bg"])
        self.mini_content.pack(side=side, fill="both", expand=True)
        self.mini_fill()

    def mini_menu(self, event=None):
        """منوی ⋯؛ «Restore internet» همیشه در دسترس است (ایمنی)."""
        m = tk.Menu(self.mini, tearoff=0)
        m.add_command(label="Expand (full window)", command=self.mini_close_request)
        m.add_separator()
        m.add_command(label="Restore internet", command=self.lockdown_turn_off)
        m.add_separator()
        self.mini_add_full_menus(m)                                 # MB10
        pm = tk.Menu(m, tearoff=0)                                  # Y11: Presets
        self.preset_menu_fill(pm)
        m.add_cascade(label="Presets", menu=pm)
        m.add_separator()
        m.add_cascade(label="Mini options", menu=self.mini_options_menu(m))
        self.mini_add_lang_menu(m)
        self.autostart_sync()
        m.add_checkbutton(label="Start with Windows", variable=self.o_autostart, command=self.apply_autostart)
        m.add_separator()
        m.add_command(label="Exit program", command=self.on_close)
        x = event.x_root if event is not None else self.winfo_pointerx()
        y = event.y_root if event is not None else self.winfo_pointery()
        self.mini_popup_hold(m, x, y)

    # ---------- U32: درگ و دراپ خود نوار Mini و چسبیدن به نزدیک‌ترین لبه ----------
    def mini_wd_bind_all(self):
        """روی همه‌ی قاب‌ها و برچسب‌های غیرقابل‌کلیک نوار (جای خالی) درگ پنجره را می‌بندد؛
        دکمه‌ها (cursor=hand2) و Canvasهای کاشی/چیپ (خودشان در جای خالی‌شان صدا می‌زنند) نه. ایدمپوتنت (علامت روی ویجت)."""
        bar = getattr(self, "mini", None)
        if bar is None:
            return
        stack = [bar.body]
        while stack:
            w = stack.pop()
            try:
                stack.extend(w.winfo_children())
                if getattr(w, "_mini_wd_bound", False):
                    continue
                if not (isinstance(w, tk.Frame) or w is getattr(self, "mini_net_cv", None)
                        or (isinstance(w, tk.Label) and not str(w.cget("cursor")))):
                    continue
                w._mini_wd_bound = True
                w.bind("<ButtonPress-1>", self.mini_wd_press, add="+")
                w.bind("<B1-Motion>", self.mini_wd_motion, add="+")
                w.bind("<ButtonRelease-1>", self.mini_wd_release, add="+")
                w.bind("<Button-3>", self.mini_wd_menu, add="+")             # Y13: راست‌کلیک جای خالی = منوی ⋯
            except tk.TclError:
                continue

    def mini_wd_menu(self, e):
        """N1: راست‌کلیک روی جای خالی نوار = منوی خود Mini (Lock / تنظیمات Mini / Restore internet)."""
        if not self.mini_active():
            return
        m = tk.Menu(self.mini, tearoff=0)
        self._mini_lock = tk.BooleanVar(value=not self.mini_conf()["autohide"])
        m.add_checkbutton(label="Lock (always visible)", variable=self._mini_lock, command=self.mini_lock_changed)
        m.add_cascade(label="Mini settings", menu=self.mini_options_menu(m))
        self.mini_add_lang_menu(m)
        m.add_separator()
        self.mini_add_full_menus(m)                      # MB10
        m.add_separator()
        m.add_command(label="Expand (full window)", command=self.mini_close_request)
        m.add_command(label="Restore internet", command=self.lockdown_turn_off)
        self.mini_popup_hold(m, e.x_root, e.y_root)

    def mini_popup_hold(self, menu, x, y):
        """تا منو باز است Auto-hide نوار را نبندد (مثل نوار وظیفه‌ی ویندوز)."""
        self._mini_menu_open = True
        try:
            menu.tk_popup(x, y)
        finally:
            self._mini_menu_open = False
            menu.grab_release()

    def mini_lock_changed(self):
        """قفل = همیشه دیده شود؛ باز = Auto-hide (و Reserve آزاد می‌شود)."""
        self.mini_vars()["autohide"].set(not self._mini_lock.get())
        self.mini_opt_changed()

    def mini_wd_press(self, e):
        """کلیک روی جای خالی نوار Mini = شروع درگ پنجره (تا آستانه‌ی 8px همچنان کلیک معمولی است)."""
        bar = getattr(self, "mini", None)
        self._mini_wd = None
        if bar is None or not self.mini_active() or bar.collapsed:
            return False
        ms = mini_monitors() or [(0, 0, self.winfo_screenwidth(), self.winfo_screenheight(), True)]
        cur = ""
        try:
            cur = str(e.widget.cget("cursor"))
        except (tk.TclError, AttributeError):
            pass
        self._mini_wd = {"x": e.x_root, "y": e.y_root, "on": False, "w": e.widget, "ms": ms, "target": None,
                         "cur": cur, "no_ghost": False}
        return True

    def mini_wd_motion(self, e):
        """True = درگ پنجره فعال است (Canvas نباید رفتار درگ کاشی/چیپ را اجرا کند)."""
        d = getattr(self, "_mini_wd", None)
        if not d:
            return False
        if not self.mini_active():
            self._mini_wd = None
            return False
        if not d["on"]:
            if abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) < 8:
                return True
            d["on"] = True
            try:
                d["w"].configure(cursor="fleur")
            except tk.TclError:
                pass
        tgt = mini_snap_target((e.x_root, e.y_root), d["ms"])
        if tgt != d["target"]:
            d["target"] = tgt
            self.mini_wd_ghost(tgt)
        return True

    def mini_wd_release(self, e):
        """True = کلیک/درگ پنجره بود (Canvas رفتار رها شدن معمولی را رد کند). چسباندن کمی بعد انجام می‌شود
        تا ویجتی که همین رویداد روی آن است در وسط بازسازی نوار نابود نشود."""
        d, self._mini_wd = getattr(self, "_mini_wd", None), None
        if not d:
            return False
        try:
            d["w"].configure(cursor=d["cur"])
        except tk.TclError:
            pass
        self.mini_wd_ghost(None)
        if d["on"]:
            tgt = mini_snap_target((e.x_root, e.y_root), d["ms"])
            if tgt:
                self.after(30, self.mini_dock_to, tgt[0], tgt[1])
        else:                                                     # Y13: دابل‌کلیک جای خالی = پنجره‌ی کامل (Expand)
            now, last = time.monotonic(), getattr(self, "_mini_wd_click", None)
            if last and now - last[0] < 0.45 and abs(e.x_root - last[1]) + abs(e.y_root - last[2]) < 8:
                self._mini_wd_click = None
                self.after(30, self.mini_close_request)
            else:
                self._mini_wd_click = (now, e.x_root, e.y_root)
        return True

    def mini_wd_ghost(self, target):
        """پیش‌نمایش جای چسبیدن حین درگ: مستطیل نیمه‌شفاف accent روی لبه‌ی هدف (موس از آن رد می‌شود)؛ None = حذف.
        خطای پیش‌نمایش فقط یک‌بار لاگ می‌شود و درگ بدون پیش‌نمایش ادامه می‌یابد."""
        win = getattr(self, "_mini_ghost", None)
        if target is None:
            self._mini_ghost = None
            if win is not None:
                try:
                    win.destroy()
                except tk.TclError:
                    pass
            return
        bar, d = getattr(self, "mini", None), getattr(self, "_mini_wd", None)
        if bar is None or not d or d.get("no_ghost"):
            return
        try:
            idx, edge = target
            x, y, w, h = bar.preview_rect(edge, mini_monitor_point(idx, d["ms"]))
            geo = f"{w}x{h}{x:+d}{y:+d}"
            if win is None or not win.winfo_exists():
                win = self._mini_ghost = tk.Toplevel(bar)
                win.withdraw()
                win.overrideredirect(True)
                win.configure(bg=bar.theme["accent"])
                win.attributes("-topmost", True)
                win.attributes("-alpha", 0.35)
                win.geometry(geo)
                mini_win_noactivate(win, True)
                win.deiconify()
                mini_win_noactivate(win, True)
            else:
                win.geometry(geo)
        except Exception as ex:
            d["no_ghost"] = True
            self.log(f"mini: drag preview failed: {type(ex).__name__}: {ex}")
            self.mini_wd_ghost(None)

    def mini_dock_to(self, idx, edge):
        """نوار را به لبه‌ی edge از مانیتور شماره‌ی idx می‌چسباند؛ همان مسیر Mini options > Dock/Monitor
        (ذخیره‌ی تنظیم، AppBar/Overlay، چیدمان افقی/عمودی، تیک منو)؛ منطق تکراری نیست."""
        if not self.mini_active():
            return False
        cfg = self.mini_conf()
        if cfg["edge"] == edge and cfg["monitor"] == idx:
            return False
        v = self.mini_vars()
        v["edge"].set(edge)
        v["monitor"].set(idx)
        self.mini_opt_changed()
        self.log(f"mini: docked by drag -> monitor {idx + 1}, {edge}")
        return True

    def mini_add_lang_menu(self, menu):
        lm = tk.Menu(menu, tearoff=0)
        self.lang_menu_fill(lm)
        menu.add_cascade(label="Language", menu=lm)

    def mini_lang_toggle(self, e=None):
        """V13: Fa <-> En از نوار Mini (همان مسیر منوی Language)."""
        self.lang_menu_pick("en" if get_lang() == "fa" else "fa")

    def mini_fa(self, text):
        """W5: کلمه‌های ثابت متن وضعیت Mini (Running/Cooldown/Idle/Lock...) در حالت fa فارسی می‌شوند؛
        فقط روی متن‌های ساخته‌شده‌ی خود Mini صدا زده می‌شود، نه روی نام برنامه."""
        if get_lang() != "fa" or not text:
            return text
        for en, fa in MINI_FA_WORDS:
            text = re.sub(r"\b" + re.escape(en) + r"\b", fa, text)
        return text

    def on_minimize(self, e=None):
        """W6: کلید Minimize ویندوز = حالت Mini (گزینه‌ی Settings > General: Minimize button opens Mini، پیش‌فرض روشن).
        فقط minimize واقعی (state=iconic) حساب می‌شود؛ withdraw/سینی/شروع مینیمایز با ویندوز دست‌نخورده می‌ماند."""
        if e is not None and getattr(e, "widget", self) is not self:
            return
        if not getattr(self, "_min_ready", False) or self.mini_active() or getattr(self, "locked", False):
            return
        if not self.settings.get("mini_on_minimize", True):
            return
        try:
            if self.state() != "iconic":
                return
        except tk.TclError:
            return
        self.after(50, self.minimize_to_mini)

    def minimize_to_mini(self):
        try:
            if self.state() != "iconic" or self.mini_active():
                return
        except tk.TclError:
            return
        self.log("mini: minimize button -> Mini")
        self.mini_enter()

    def mini_detail(self):
        """Q3: با سلکت یک برنامه در تب Programs، بهجای شمارنده‌های کلی جزئیات همان برنامه (زنده، با tick) نشان داده می‌شه:
        اسم | کول‌دان باقی‌مانده یا Running for یا Idle | تونل. چندانتخابی/بدون انتخاب = "" (متن عادی)."""
        if self.mini_conf()["tab"] != "programs":
            return ""
        sel = [i for i in self.tree.selection() if self.tree.exists(i)]
        if len(sel) != 1:
            return ""
        it = self.get(sel[0])
        if not it:
            return ""
        st = self.states.get(it["id"], "idle")
        name = str(it.get("name") or "")
        cd = fmt(self.cooldown_left(it)) if st in ("cooldown", "soon") else ""
        run = str(self.tree.set(it["id"], "elapsed") or "") if st == "running" else ""
        if self.mini.edge in ("left", "right"):
            head = name if len(name) <= 7 else name[:6] + "\u2026"
            tail = self.mini_fa(f"CD\n{cd}" if cd else (f"Run\n{run}" if run else "Idle"))
            return f"{head}\n\n{tail}"
        part = self.mini_fa(f"Cooldown {cd}" if cd else (f"Running {run}" if run else "Idle"))
        tun = self.tunnel_label(it)
        return f"{name}  |  {part}" + (f"  |  {tun}" if tun else "")

    def mini_text_now(self):
        """بعد از سلکت فوری متن وضعیت را به‌روز می‌کند (نه یک ثانیه بعد)."""
        if self.mini_active():
            txt = self.mini_text()
            if txt != self._mini_txt:
                self._mini_txt = txt
                self.mini_lbl.configure(text=txt)

    def mini_text(self):
        note = getattr(self, "_mini_note", None)
        if note and time.time() < note[1]:                   # پیام کوتاه موقت (mini_toast)
            return note[0]
        try:
            detail = self.mini_detail()
        except Exception as e:                               # خطای جزئیات نباید نوار را بیاندازد
            detail = ""
            self.log(f"mini: detail failed: {type(e).__name__}")
        if detail:
            return detail
        c = self._counts
        if self.mini_active() and self.mini.edge in ("left", "right"):
            txt = f"Run\n{c.get('running', 0)}\n\nCD\n{c.get('cooldown', 0) + c.get('soon', 0)}"
            return self.mini_fa(txt + ("\n\nLock\nON" if self.settings.get("lockdown") else ""))
        txt = f"Running {c.get('running', 0)}  |  Cooldown {c.get('cooldown', 0) + c.get('soon', 0)}"
        return self.mini_fa(txt + ("  |  Lockdown ON" if self.settings.get("lockdown") else ""))

    def mini_net_draw(self):
        """W4: نمایشگر ثابت نوار Mini (مثل داشبورد 357: نمودار ↓/↑ و گیج سرعت کل)؛ داده = self._tdash که tdash_feed پر می‌کند
        (tunnel_ui_tick وقتی Mini فعاله هم تازه‌اش می‌کند). هسته خاموش = خط تیره. بدون تغییر داده دوباره رسم نمی‌شود."""
        cv = getattr(self, "mini_net_cv", None)
        if cv is None or not self.mini_active():
            return
        try:
            th, k = self.mini.theme, cv._scale
            vertical = self.mini.edge in ("left", "right")
            W, H = cv.winfo_width(), cv.winfo_height()
            if W <= 1 or H <= 1:
                W, H = cv.winfo_reqwidth(), cv.winfo_reqheight()
            d = getattr(self, "_tdash", None) if self.core.running() else None
            down, up = (d["down"], d["up"]) if d else (0.0, 0.0)
            downs = tuple(self._tdash_down[-SPARK_SAMPLES:]) if d else ()
            ups = tuple(self._tdash_up[-SPARK_SAMPLES:]) if d else ()
            icon = self.top_app_icon(int(round(20 * k))) if d else None      # برنامه‌ی پرمصرف وسط گیج
            sig = (W, H, bool(d), down, up, downs, ups, str(icon))
            if sig == self._mini_net_sig:
                return
            self._mini_net_sig = sig
            cv.delete("all")

            def px(v):
                return int(round(v * k))

            def speed(v):
                return fmt_speed(v) if d else "--"
            font = (ui_font_family(self), -px(10))
            if vertical:                                 # نمودار بالا، گیج زیرش
                sx0, sx1, sy0, sy1 = px(1), W - px(1), px(2), px(56)
                head = px(26)
                gd = min(px(48), W - px(10))
                gx, gy = (W - gd) / 2, sy1 + px(8)
            else:                                        # نمودار چپ، گیج راست
                gd = px(46)
                gx = W - gd - px(5)
                sh = min(H - px(2), px(52))
                sx0, sx1, sy0 = px(1), int(gx) - px(9), (H - sh) // 2
                sy1, head = sy0 + sh, px(13)
                gy = (H - gd / 2 - px(12)) / 2 + px(1)
            cv.create_rectangle(sx0, sy0, sx1, sy1, outline=th["line"])
            vmax = (d.get("cap") if d else 0.0) or 131072.0
            for series, color in ((ups, th["dim"]), (downs, th["accent"])):
                pts = spark_points(series, sx1 - sx0 - 2, sy1 - sy0 - head, vmax)
                if pts:
                    cv.create_line(*[v + (sx0 + 1 if i % 2 == 0 else sy0 + head) for i, v in enumerate(pts)],
                                   fill=color, width=max(1, px(1.5)))
            cv.create_text(sx0 + px(3), sy0 + px(1), text="\u2193 " + speed(down), fill=th["accent"], font=font, anchor="nw")
            if vertical:
                cv.create_text(sx0 + px(3), sy0 + px(13), text="\u2191 " + speed(up), fill=th["dim"], font=font, anchor="nw")
            else:
                cv.create_text(sx1 - px(3), sy0 + px(1), text="\u2191 " + speed(up), fill=th["dim"], font=font, anchor="ne")
            box, width = (gx, gy, gx + gd, gy + gd), px(5)
            cv.create_line(gauge_points(box, 0, 1), fill=th["line"], width=width)
            room = max(vmax, down + up)                  # دو کمان هیچ‌وقت روی هم نمی‌افتند
            # دانلود: آبی از چپ؛ آپلود: قرمز از سمت مخالف (راست)
            for pts, color in ((gauge_points(box, 0, down / room), th["accent"]), (gauge_points(box, 1 - up / room, 1), "#e5484d")):
                if pts:
                    cv.create_line(pts, fill=color, width=width)
            cv.create_text(gx + gd / 2, gy + gd / 2 + px(3), text=speed(down + up), fill=th["dim"], font=font, anchor="n")
            if icon is not None:
                cv.create_image(gx + gd / 2, gy + gd / 2 - px(8), image=icon)
        except tk.TclError:
            pass

    def mini_hover(self, bar, cfg):
        """Auto-hide: نوار 2px؛ موس روی لبه = باز؛ 0.6 ثانیه بیرون = بسته."""
        if not cfg["autohide"]:
            if bar.collapsed:
                bar.set_collapsed(False)
            return
        if not bar.full_rect:
            return
        if getattr(self, "_mini_menu_open", False) or dialog_open():       # MB2
            self._mini_out = 0.0
            return
        x, y, w, h = bar.full_rect
        px, py = self.winfo_pointerxy()
        now = time.monotonic()
        if bar.collapsed:
            near = {"top": py < y + 3, "bottom": py >= y + h - 3,
                    "left": px < x + 3, "right": px >= x + w - 3}[bar.edge]
            if near and x <= px < x + w + 1 and y <= py < y + h + 1:
                self._mini_out = 0.0
                bar.set_collapsed(False)
        elif x <= px < x + w + 1 and y <= py < y + h + 1:
            self._mini_out = 0.0
        elif self._mini_out == 0.0:
            self._mini_out = now
        elif now - self._mini_out > 0.6:
            self._mini_out = 0.0
            bar.set_collapsed(True)

    def mini_fullscreen(self, bar):
        """برنامه‌ی تمام‌صفحه (بازی/ویدیو) = Mini مخفی و رزرو برداشته؛ بعدش برمی‌گردد."""
        rect, cls, pid = mini_foreground()
        fs = bool(bar.monitor) and pid != os.getpid() and mini_is_fullscreen(rect, bar.monitor, cls)
        if fs and not self._mini_fs:
            self._mini_fs = True
            bar.hide()
            self.log("mini: hidden (fullscreen app)")
        elif not fs and self._mini_fs:
            self._mini_fs = False
            bar.show()
            self.log("mini: shown again")

    def mini_tick(self, restart=False):
        """تایمر فقط وقتی Mini هست: 1 ثانیه (Auto-hide: 200ms)؛ بدون Mini هیچ کاری نمی‌کند."""
        old = getattr(self, "_mini_job", None)
        if old and restart:
            try:
                self.after_cancel(old)
            except tk.TclError:
                pass
        elif old and not restart:
            self._mini_job = None
        if not self.mini_active():
            return
        bar, cfg = self.mini, self.mini_conf()
        try:
            self.mini_fullscreen(bar)
            if bar.winfo_viewable():
                if not (getattr(self, "_mini_wd", None) or {}).get("on"):      # U32: حین درگ پنجره بازچینی/Auto-hide انجام نشود
                    bar.poll()
                    self.mini_hover(bar, cfg)
                txt = self.mini_text()
                if txt != self._mini_txt:
                    self._mini_txt = txt
                    self.mini_lbl.configure(text=txt)
                self.mini_net_draw()                              # W4: نمایشگر ترافیک ثابت
                self.mini_panel_tick()
            self._mini_err = ""
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            if err != self._mini_err:           # یک خطای تکراری فقط یک بار لاگ می‌شود
                self._mini_err = err
                self.log(f"mini: tick error: {err}")
        self._mini_job = self.after(200 if cfg["autohide"] else 1000, self.mini_tick)

