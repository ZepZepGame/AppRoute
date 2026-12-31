class App(tk.Tk):
    def __init__(self):
        super().__init__()
        install_edit_support(self)
        rtl_native_install(self)                   # تایپ فارسی در همه‌ی کادرهای متنی (180b)
        menu_fg_install()                          # منوها با کلیک بیرون بسته شوند (Mini)
        self.title("AppRoute")

        self.items = []       # dict: id, name, target, start_in, process, cooldown_h,
                              #       cooldown_until, run_start, run_manual
        self.settings = dict(DEFAULT_SETTINGS)
        self.procs = {}       # id -> Popen (فقط اونایی که با خود این برنامه Start شدن)
        self.fw_cov = {}      # id -> مجموعه‌ی مسیر exe‌هایی که قانون فایروال دارن
        self.grace = {}       # id -> زمانی که تا اون موقع بعد از Start حتما Running حساب می‌شه
        self.pids = {}        # id -> [pid] پروسه‌های پیدا شده از روی مسیر/اسم
        self.first_ct = {}    # id -> قدیمی‌ترین زمان ساخت پروسه
        self.owned = {}       # id -> {pid: create_time} درخت پروسه‌ی اجراهای خود این مدیر
        self.launch = {}      # id -> (زمان Start, مجموعه‌ی PIDهای هم‌exe که قبل از Start بودن)
        self.proc_info = {}
        self.states = {}      # id -> running / cooldown / soon / idle
        self._save_job = None
        self._mjobs = {}
        self._bak_done = False
        self._dirty = False
        self._beep = False
        self._dnd = None
        self._editor_done = None
        self._flash = None
        self._photos = collections.OrderedDict()      # 9B: کش PhotoImage
        self._row_img, self._pulse, self.grid_view, self.icons = {}, {}, None, None
        self._auto_due, self._auto_count, self._auto_fired = {}, {}, {}   # 9C.2
        self._end_reason, self.hist = {}, None                            # 9C.5
        self._last_rc, self._ignore = {}, {}      # Z1: کد خروج آخرین پروسه‌ی ردیابی‌شده؛ PIDهای «دستی بسته‌شده» {id: {pid: create_time}}
        self._counts = {"running": 0, "cooldown": 0, "soon": 0, "idle": 0}
        self._px_btn = None
        self.jobs = {}        # id -> handle ‏Job Object (همه‌ی فرزندان برنامه، حتی بعد از بسته شدن لانچر)
        self.watch = {}       # id -> نتیجه‌ی آخرین Start که هنوز تایید نشده (برای پیام خطای شفاف)
        self.miss = {}        # id -> چند تیک پشت‌سرهم پروسه دیده نشده (جلوگیری از پرش به Idle)
        self._app_cache = {}   # id -> (کلید، لیست appNames برنامه برای قانون‌های تونل)
        self.admin = is_admin()
        self.drop_ok = False
        self.scanner = None
        if IS_WIN:
            try:
                self.scanner = ProcScanner()
            except Exception:
                self.scanner = None
        self.jobtr = None
        if IS_WIN:
            try:
                self.jobtr = JobTracker()
                self.jobtr.watch(lambda *a: self._bgq.put((self.job_new_process, a)))
            except Exception:
                self.jobtr = None

        self.load()
        self.init_tunnel()
        self.o_top = tk.BooleanVar(value=bool(self.settings["topmost"]))
        self.o_beep = tk.BooleanVar(value=bool(self.settings["beep"]))
        self.o_autocd = tk.BooleanVar(value=bool(self.settings["auto_cooldown"]))
        try:
            self.geometry(fit_geometry(self.settings["geometry"], *self.screen_rect()))
        except tk.TclError:
            self.geometry(DEFAULT_SETTINGS["geometry"])
        self.minsize(700, 400)
        self.attributes("-topmost", self.o_top.get())
        if self.settings.get("start_in_mini"):     # مستقیم Mini: پنجره‌ی کامل حتی یک لحظه دیده نشود (mini_startup در 245)
            self.withdraw()

        splash = self.brand_window()           # 10.9
        self.build_ui()
        if splash:
            self.after(600, splash.destroy)
        self.rescan()
        self.refresh_tree()
        self.hist = HistStore(os.path.join(SM_DIR, "stats.db"))
        self._seen = {i["id"]: (i.get("run_start", 0), i.get("cooldown_until", 0)) for i in self.items}
        for it in self.items:
            cfg = auto_cfg(it)
            if cfg["start_with_manager"]:
                self._auto_due[it["id"]] = (time.time() + max(3, cfg["start_delay_s"]), "startup")
        self.tray = None
        if IS_WIN:
            self.tray = TrayIcon(lambda cmd: self._bgq.put((self.tray_command, (cmd,))),
                                 log=lambda m: self._bgq.put((self.log, (m,))))
        self.tick()
        if IS_WIN:
            self.after(200, self.install_drop)
        self.protocol("WM_DELETE_WINDOW", self.on_window_close)
        self.after(400, self.mini_startup)         # M5.4: --mini / آخرین حالت Mini
        self._min_ready = False                    # W6: Minimize ویندوز = Mini؛ تا بعد از راه‌اندازی (Start minimized) فعال نمی‌شود
        self.after(3000, lambda: setattr(self, "_min_ready", True))
        self.bind("<Unmap>", self.on_minimize, add="+")
        try:
            self.hk_init()                         # 9C.9: Hotkeyها + IPC
        except Exception as e:
            self.log(f"hotkeys init failed: {type(e).__name__}: {e}")
        try:
            self.lock_init()                       # 9C.11: قفل اختیاری
        except Exception as e:
            self.locked = False
            self.log(f"lock init failed: {type(e).__name__}: {e}")
        try:
            self.wizard_init()                     # 9C.12: ویزارد نصب تازه
        except Exception as e:
            self.log(f"wizard init failed: {type(e).__name__}: {e}")
        try:
            self.upd_init()                        # 9C.13: آپدیت/گزارش (بی‌صدا تا آدرس داده نشود)
        except Exception as e:
            self.log(f"update init failed: {type(e).__name__}: {e}")
        self.after(1500, self.layoutfix_apply)     # LF3: فقط اگر روشن باشد
        try:
            self.after(4000, self.auto_connect_startup)     # AC1 + Y7: اتصال خودکار یا چک اولیه‌ی یک‌پنجره‌ای
        except Exception as e:
            self.log(f"quick check init failed: {type(e).__name__}: {e}")

    # ---------- 9C.1: سینی ----------
    def on_window_close(self):
        if getattr(self, "_mini_back", False):      # MB11: صفحه‌ی کامل موقت (از Mini) با بستن به Mini برمی‌گردد
            self._mini_back = False
            self.mini_enter()
            return
        tray_ok = bool(self.tray and self.tray.ok)
        to_tray = bool(self.settings.get("close_to_tray"))
        if tray_ok and not to_tray and self.settings.get("close_ask"):
            to_tray = self.close_choice()
            if to_tray is None:
                return
        if to_tray and tray_ok:
            self.withdraw()
        else:
            self.on_close()

    def close_choice(self):
        """N5: -> True = کنار ساعت، False = خروج، None = انصراف (بستن همین پنجره‌ی سؤال)."""
        if getattr(self, "_close_dlg", False):
            return None
        self._close_dlg = True
        dlg = tk.Toplevel(self)
        dlg.title("Close AppRoute")
        dlg.transient(self)
        dlg.resizable(False, False)
        ans, forget = [None], tk.BooleanVar(value=False)

        def pick(value):
            ans[0] = value
            dlg.destroy()
        ttk.Label(dlg, wraplength=360, text=fa_text('Close AppRoute? In the tray the tunnel stays on.')).pack(padx=16, pady=(14, 8))
        ttk.Checkbutton(dlg, text="Remember my choice", variable=forget).pack(padx=16)
        ttk.Label(dlg, style="Dim.TLabel", wraplength=360,
                  text=fa_text('Change it later in Settings > General.')).pack(padx=16, pady=(2, 0))
        row = ttk.Frame(dlg)
        row.pack(padx=16, pady=12)
        first = ttk.Button(row, text="Minimize to tray", command=lambda: pick(True))
        first.pack(side="left", padx=4)
        ttk.Button(row, text="Exit", command=lambda: pick(False)).pack(side="left", padx=4)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        try:
            self._center(dlg)
            self._modal(dlg, first)
        finally:
            self._close_dlg = False
        if ans[0] is not None and forget.get():
            self.settings["close_ask"] = False
            self.settings["close_to_tray"] = ans[0]
            if hasattr(self, "o_tray"):
                self.o_tray["close_ask"].set(False)
                self.o_tray["close_to_tray"].set(ans[0])
            self.save()
        return ans[0]

    def tray_show(self):
        if not self.lock_gate():                 # 9C.11: قفل است و رمز درست زده نشد
            return
        if self.mini_active():                   # M5.4: از Mini به پنجره‌ی کامل برگرد (نه همزمان)
            self.mini_exit(force_full=True)
            return
        self.deiconify()
        self.lift()
        try:
            self.focus_force()
        except tk.TclError:
            pass

    def tray_notify(self, setting, title, text):
        tray = getattr(self, "tray", None)
        if tray and tray.ok and self.settings.get(setting):
            tray.notify(title, mask_secret(text))

    def tray_refresh(self):
        tray = getattr(self, "tray", None)
        if not tray:
            return
        programs = [(i["id"], i["name"], self.states.get(i["id"], "idle")) for i in self.items]
        running = sum(1 for p in programs if p[2] == "running")
        cooling = sum(1 for p in programs if p[2] in ("cooldown", "soon"))
        try:                                                  # Y11: Presets در سینی (فقط وقتی برنامه‌ای در لیست هست)
            presets = ([self.PRESET_DIRECT, self.PRESET_DEFAULT] + self.preset_names()) if self.items else []
        except Exception:
            presets = []
        tray.menu = tray_menu_model(programs, self.state() in ("normal", "zoomed"), not self.o_aihooks.get(),
                                    bool(self.settings.get("autostart")), bool(self.settings.get("lockdown")),
                                    self.mini_active(), presets, get_lang())
        tray.set_tip(f"AppRoute [{os.path.basename(APP_DIR)}] - Running {running} | Cooldown {cooling}")

    def tray_command(self, cmd):
        verb, _, iid = cmd.partition(":")
        if self.locked and verb not in ("show", "toggle", "restore", "exit"):      # 9C.11
            return
        if verb == "toggle" and self.state() in ("normal", "zoomed"):
            self.withdraw()
        elif verb in ("toggle", "show"):
            self.tray_show()
        elif verb == "start":
            if self.states.get(iid) != "idle":
                self.tray_show()
            self.start(iid)
        elif verb == "kill":
            self.kill(iid)
        elif verb == "mini":
            self.mini_toggle()
        elif verb == "lang":                      # iid = کد زبان
            self.lang_menu_pick(iid)
            self.tray_refresh()
        elif verb == "preset":                    # Y11: iid = نام پروفایل (ممکن است «:» داشته باشد؛ partition فقط از اولین «:»)
            if self.preset_map(iid) is not None:
                self.preset_apply(iid)
            else:
                self.flash(fa_text('Preset "{0}" was not found').format(iid), 6)
        elif verb == "ai":
            self.o_aihooks.set(not self.o_aihooks.get())
            self.ai_hooks_toggle()
        elif verb == "autostart":
            self.tray_show()
            self.o_autostart.set(not self.settings.get("autostart"))
            self.apply_autostart()
        elif verb == "restore":
            self.tray_show()
            self.lockdown_turn_off()
        elif verb == "exit":
            if not self.lock_gate():             # 9C.11: خروج از سینی هم رمز می‌خواهد
                return
            self.tray_show()
            self.on_close()
            return
        self.update_rows()

    # ---------- 9C.2: اجرای خودکار ----------
    def auto_on_exit(self, it):
        cfg = auto_cfg(it)
        if not cfg["restart_on_crash"]:
            return
        iid, now = it["id"], time.time()
        if now - self._seen.get(iid, (now, 0))[0] > 600:     # نشست پایدار بود؛ شمارنده از نو
            self._auto_count.pop(iid, None)
        n = self._auto_count.get(iid, 0)
        if n >= cfg["restart_max"]:
            self.log(f"auto: {it['name']!r} restart limit reached ({n})")
            return
        self._auto_count[iid] = n + 1
        self._auto_due[iid] = (now + max(2, cfg["restart_delay_s"]), "restart")

    def auto_tick(self):
        now = time.time()
        for it in self.items:
            key = schedule_key(auto_cfg(it), now)
            if key and self._auto_fired.get(it["id"]) != key:
                self._auto_fired[it["id"]] = key
                self._auto_due[it["id"]] = (now, "schedule")
        due = next((k for k, v in self._auto_due.items() if v[0] <= now), None)
        if due is None:
            return
        reason = self._auto_due.pop(due)[1]          # هر تیک یکی
        it = self.get(due)
        if it and self.states.get(due) != "running":
            self.log(f"auto: start {it['name']!r} ({reason})")
            self.start(due, auto=True)

    def auto_dialog(self):
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        it = self.selected()
        if not it:
            return
        cfg = auto_cfg(it)
        dlg = tk.Toplevel(self)
        dlg.title(f"Auto run - {it['name']}")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        flags, fields = {}, {}
        for key, label in (("start_with_manager", "Start when the manager starts"),
                           ("start_after_cooldown", "Start when the cooldown ends"),
                           ("restart_on_crash", "Restart when it closes by itself")):
            flags[key] = tk.BooleanVar(value=bool(cfg[key]))
            ttk.Checkbutton(frm, text=label, variable=flags[key]).pack(anchor="w")
        for key, label in (("start_delay_s", "Start delay (s)"), ("restart_max", "Max restarts"),
                           ("restart_delay_s", "Restart delay (s)"), ("schedule", "Daily at (HH:MM)")):
            row = ttk.Frame(frm)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=18).pack(side="left")
            fields[key] = tk.StringVar(value=str(cfg[key]))
            ttk.Entry(row, textvariable=fields[key], width=8).pack(side="left")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=4)
        days = []
        for i, name in enumerate(DAY_NAMES):
            days.append(tk.BooleanVar(value=not cfg["days"] or i in cfg["days"]))
            ttk.Checkbutton(row, text=name, variable=days[i]).pack(side="left")
        ttk.Label(frm, text=fa_text('Auto run does not happen during a cooldown.')).pack(anchor="w")

        def save():
            when = parse_hhmm(fields["schedule"].get())
            try:
                nums = {k: max(0, min(86400, int(fields[k].get())))
                        for k in ("start_delay_s", "restart_max", "restart_delay_s")}
            except ValueError:
                nums = None
            if when is None or nums is None:
                messagebox.showerror("Auto run", fa_text('Invalid number or time.'), parent=dlg)
                return
            picked = [i for i, v in enumerate(days) if v.get()]
            if when and not picked:
                messagebox.showerror("Auto run", fa_text('Select at least one day.'), parent=dlg)
                return
            it["auto"] = {**{k: bool(v.get()) for k, v in flags.items()}, **nums, "schedule": when,
                          "days": [] if len(picked) == 7 else picked}
            self._auto_due.pop(it["id"], None)
            self._auto_count.pop(it["id"], None)
            self.save()
            self.log(f"auto: settings saved for {it['name']!r}")
            dlg.destroy()
        bar = ttk.Frame(frm)
        bar.pack(fill="x", pady=(8, 0))
        ttk.Button(bar, text="Save", command=save).pack(side="right")
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        self._center(dlg)
        self._modal(dlg)

    def adv_dialog(self):
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        it = self.selected()
        if not it:
            return
        cfg = adv_cfg(it)
        dlg = tk.Toplevel(self)
        dlg.title(f"Advanced - {it['name']}")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        combos = {}
        for key, label, opts in (("run_as", "Run as", ADV_RUN_AS), ("window", "Window", ADV_WINDOW),
                                 ("priority", "Priority", ADV_PRIORITY)):
            row = ttk.Frame(frm)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=14).pack(side="left")
            var = tk.StringVar(value=next(lb for lb, m in opts if m == cfg[key]))
            ttk.Combobox(row, textvariable=var, values=[lb for lb, _m in opts], state="readonly",
                         width=32).pack(side="left")
            combos[key] = (var, opts)
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Start delay (s)", width=14).pack(side="left")
        v_delay = tk.StringVar(value=str(cfg["delay_s"]))
        EditEntry(row, v_delay, width=8).pack(side="left")
        ttk.Label(frm, text=fa_text('Environment (KEY=VALUE, one per line):')).pack(anchor="w", pady=(8, 0))
        txt = tk.Text(frm, width=56, height=6, wrap="none")
        txt.insert("1.0", cfg["env"])
        txt.pack(fill="x")

        def txt_ctrl(e):                     # Ctrl+A/C/V/X/Z/Y با هر چینش کیبورد (فارسی هم)
            k = EditEntry.VK.get(e.keycode) if IS_WIN else (e.keysym or "").lower()
            ev = {"c": "<<Copy>>", "v": "<<Paste>>", "x": "<<Cut>>", "z": "<<Undo>>", "y": "<<Redo>>"}.get(k)
            if k == "a":
                txt.tag_add("sel", "1.0", "end-1c")
            elif ev:
                txt.event_generate(ev)
            else:
                return None
            return "break"
        txt.configure(undo=True)
        txt.bind("<Control-KeyPress>", txt_ctrl)
        tmenu = tk.Menu(txt, tearoff=0)
        for lbl, ev in (("Cut", "<<Cut>>"), ("Copy", "<<Copy>>"), ("Paste", "<<Paste>>")):
            tmenu.add_command(label=lbl, command=lambda ev=ev: txt.event_generate(ev))
        tmenu.add_command(label="Select All", command=lambda: txt.tag_add("sel", "1.0", "end-1c"))
        txt.bind("<Button-3>", lambda e: (txt.focus_set(), tmenu.tk_popup(e.x_root, e.y_root)))
        ttk.Label(frm, foreground="#666666", wraplength=480, justify="left", text=(
            fa_text('Normal user: runs with the explorer token (no admin); only for a direct exe Target (not .lnk).\nAdministrator: if the manager is already Admin it is like Same; otherwise UAC asks (env is not applied).\nAn env value may be a password: it is not logged; only the number of variables is recorded.'))).pack(anchor="w", pady=(6, 0))

        def save():
            env_text = txt.get("1.0", "end").strip()
            parsed = parse_env_text(env_text)
            try:
                delay = max(0, min(3600, int(v_delay.get() or 0)))
            except ValueError:
                delay = None
            if parsed is None or delay is None:
                messagebox.showerror("Advanced", fa_text('Invalid env or Start delay (each line must be KEY=VALUE).'), parent=dlg)
                return
            new = {key: next(m for lb, m in opts if lb == var.get()) for key, (var, opts) in combos.items()}
            new.update(env=env_text, delay_s=delay)
            if adv_is_default({**ADV_DEFAULTS, **new}):
                it.pop("adv", None)
            else:
                it["adv"] = new
            self.save()
            self.log(f"adv: saved for {it['name']!r} run_as={new['run_as']} window={new['window']} "
                     f"priority={new['priority']} delay={delay}s env_vars={len(parsed)}")
            dlg.destroy()
        bar = ttk.Frame(frm)
        bar.pack(fill="x", pady=(8, 0))
        ttk.Button(bar, text="Save", command=save).pack(side="right")
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        self._center(dlg)
        self._modal(dlg)

    # ---------- 9C.5: آمار ----------
    def hist_observe(self):
        if not self.hist:
            return
        now = time.time()
        for it in self.items:
            iid = it["id"]
            cur = (it.get("run_start", 0), it.get("cooldown_until", 0))
            old = self._seen.get(iid, (0, 0))
            if cur == old:
                continue
            self._seen[iid] = cur
            if old[0] and cur[0] != old[0]:
                self.hist.session(iid, it["name"], old[0], now, self._end_reason.pop(iid, "exit"))
            if cur[1] != old[1]:
                self.hist.cooldown(iid, it["name"], cur[1], now)

    def stats_dialog(self):
        win = tk.Toplevel(self)
        win.title("Statistics")
        win.geometry("760x500")
        top = ttk.Frame(win, padding=6)
        top.pack(fill="x")
        rng = ttk.Combobox(top, values=("Today", "7 days", "30 days"), state="readonly", width=10)
        rng.set("7 days")
        rng.pack(side="left")
        flt = tk.StringVar()
        ttk.Label(top, text="  Filter:").pack(side="left")
        ttk.Entry(top, textvariable=flt, width=20).pack(side="left")
        cols = ("name", "count", "total", "avg", "max", "cooldowns")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=9)
        for c, title in zip(cols, ("Program", "Sessions", "Total", "Average", "Longest", "Cooldowns")):
            tree.heading(c, text=title)
            tree.column(c, width=200 if c == "name" else 95, anchor="w" if c == "name" else "center")
        tree.pack(fill="both", expand=True, padx=6)
        chart = tk.Canvas(win, height=170, bg="#ffffff", highlightthickness=0)
        chart.pack(fill="x", padx=6, pady=6)

        def data():
            lt = time.localtime()
            back = {"Today": 0, "7 days": 6, "30 days": 29}[rng.get()]
            since = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - back, 0, 0, 0, 0, 0, -1))
            q = flt.get().strip().casefold()
            ses, cds = self.hist.rows(since)
            return since, [r for r in ses if q in r[1].casefold()], [r for r in cds if q in r[1].casefold()]

        def draw(*_):
            since, ses, cds = data()
            apps, days = hist_summary(ses, cds, since)
            tree.delete(*tree.get_children())
            for r in sorted(apps.values(), key=lambda r: -r["total"]):
                avg = r["total"] / r["count"] if r["count"] else 0
                tree.insert("", "end", values=(r["name"], r["count"], fmt(r["total"]), fmt(avg), fmt(r["max"]),
                                               r["cooldowns"]))
            chart.delete("all")
            if not days:
                chart.create_text(12, 20, anchor="w", text=fa_text('No data recorded.'))
                return
            width = max(chart.winfo_width(), 700)
            step, peak = width / len(days), max(days.values())
            for i, key in enumerate(sorted(days)):
                h = 120 * days[key] / peak
                x = i * step
                chart.create_rectangle(x + 2, 145 - h, x + step - 2, 145, fill="#1a73e8", width=0)
                if len(days) <= 10:
                    chart.create_text(x + step / 2, 158, text=key)
                    chart.create_text(x + step / 2, 135 - h, text=f"{days[key] / 3600:.1f}h")

        def export():
            path = filedialog.asksaveasfilename(parent=win, defaultextension=".csv", initialfile="sessions.csv",
                                                filetypes=[("CSV", "*.csv")])
            if not path:
                return
            import csv
            try:
                with open(path, "w", encoding="utf-8-sig", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(("program", "start", "end", "seconds", "reason"))
                    for _app, name, start, stop, reason in data()[1]:
                        if name[:1] in "=+-@":
                            name = "'" + name
                        w.writerow((name, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start)),
                                    time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stop)),
                                    int(stop - start), reason))
            except OSError as e:
                messagebox.showerror("Export", str(e), parent=win)
        ttk.Button(top, text="Export CSV", command=export).pack(side="right")
        ttk.Button(top, text="Refresh", command=draw).pack(side="right", padx=4)
        rng.bind("<<ComboboxSelected>>", draw)
        flt.trace_add("write", draw)
        win.update_idletasks()
        draw()

    # ---------- 9C.9: پالت دستورها ----------
    def palette_commands(self):
        out = []
        for it in self.items:
            running = self.states.get(it["id"]) == "running"
            fn = self.kill if running else self.start
            out.append((f"{'Kill' if running else 'Start'}: {it['name']}", lambda f=fn, i=it["id"]: f(i)))
        out += [(f"Tab: {title}", lambda k=key: self.select_tab(k)) for key, title in self.TABS]
        out += [("Statistics", self.stats_dialog), ("Backup & Restore", self.bk_dialog), ("Lock options", self.lock_dialog),
                ("Find program", self.find_program),
                ("Core settings", self.core_dialog), ("Restore internet", self.lockdown_turn_off),
                ("Help", self.show_help), ("Exit", self.on_close)]
        return out

    def palette(self):
        cmds = self.palette_commands()
        dlg = tk.Toplevel(self)
        dlg.title("Command palette")
        dlg.transient(self)
        q = tk.StringVar()
        entry = ttk.Entry(dlg, textvariable=q, width=50)
        entry.pack(fill="x", padx=8, pady=8)
        box = tk.Listbox(dlg, height=12, activestyle="none", exportselection=False)
        box.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        shown = []

        def fill(*_):
            scored = [(fuzzy_score(q.get(), label), n) for n, (label, _f) in enumerate(cmds)]
            shown[:] = [n for s, n in sorted(x for x in scored if x[0] is not None)]
            box.delete(0, "end")
            for n in shown:
                box.insert("end", cmds[n][0])
            if shown:
                box.selection_set(0)

        def move(step):
            if shown:
                cur = box.curselection()
                i = max(0, min(len(shown) - 1, (cur[0] if cur else 0) + step))
                box.selection_clear(0, "end")
                box.selection_set(i)
                box.see(i)
            return "break"

        def run(*_):
            cur = box.curselection()
            if cur:
                action = cmds[shown[cur[0]]][1]
                dlg.destroy()
                self.after(50, action)
        q.trace_add("write", fill)
        entry.bind("<Down>", lambda e: move(1))
        entry.bind("<Up>", lambda e: move(-1))
        entry.bind("<Return>", run)
        box.bind("<Double-Button-1>", run)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        fill()
        self._center(dlg)
        entry.focus_force()

    def screen_rect(self):
        """مستطیل صفحه‌ی مجازی (همه‌ی مانیتورها): (x, y, w, h)"""
        if IS_WIN:
            try:
                import ctypes
                g = ctypes.windll.user32.GetSystemMetrics
                w, h = g(78), g(79)
                if w > 0 and h > 0:
                    return g(76), g(77), w, h
            except Exception:
                pass
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

