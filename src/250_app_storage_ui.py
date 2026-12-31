    # ---------- storage ----------
    def load(self):
        data = None
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except OSError:
            data = None
        except ValueError:
            try:   # فایل خراب بود: بک‌آپ بگیر تا با ذخیره‌ی بعدی از بین نره
                shutil.copy2(DATA_FILE, DATA_FILE + ".corrupt")
            except OSError:
                pass
        if isinstance(data, dict):
            items, st = data.get("items", []), data.get("settings", {})
        elif isinstance(data, list):   # فرمت قدیمی
            items, st = data, {}
        else:
            items, st = [], {}
        self._legacy_pf = {}     # کلیدهای قدیمی (نسخه‌های قبل از 2.0) که به تنظیمات تونل مهاجرت می‌کنن
        if isinstance(st, dict):
            self._legacy_pf = {k: st[k] for k in ("pf_udp", "pf_bypass_lan") if isinstance(st.get(k), bool)}
            self.settings.update({k: v for k, v in st.items() if k in DEFAULT_SETTINGS})
        self.settings["group_apps"] = bool(isinstance(st, dict) and st.get("group_apps"))      # NW2: پیش‌فرض خاموش
        self._fresh = data is None        # Y1/Y3: نصب تازه (فایل داده نبود)؛ نصب قدیمی هیچ رفتاری را ناگهان عوض نمی‌کند (R5)
        if not (isinstance(st, dict) and "default_is_account" in st):
            self.settings["default_is_account"] = bool(self._fresh)
        if not (isinstance(st, dict) and "view_icons_default" in st):      # یک‌بار: json قدیمی هم روی نمای آیکون‌ها (Ctrl+Shift+3) برود
            self.settings["view_mode"] = "icons"
        if not (isinstance(st, dict) and "ui_mode" in st):                 # Y3: نصب تازه = simple؛ نصب/json قدیمی = advanced تا هیچ‌چیز گم نشود (R5)
            self.settings["ui_mode"] = "simple" if self._fresh else "advanced"
        if self.settings.get("ui_mode") not in ("simple", "advanced"):
            self.settings["ui_mode"] = "advanced"
        hc = self.settings.get("hidden_cols")
        self.settings["hidden_cols"] = [c for c in hc if c in HIDEABLE] if isinstance(hc, list) else []
        if self.settings.get("proxy_type") not in ("http", "socks5"):
            self.settings["proxy_type"] = "http"
        self.settings["proxy_host"] = str(self.settings.get("proxy_host") or "")
        self.settings["proxy_port"] = str(self.settings.get("proxy_port") or "")
        if self.settings.get("proxy_engine") == "proxifyre":      # مهاجرت: موتور قدیمی ProxiFyre حذف شده -> تونل داخلی
            self.settings["proxy_engine"] = "builtin"
        if self.settings.get("proxy_engine") not in ("builtin", "legacy"):
            self.settings["proxy_engine"] = "builtin"
        if self.settings.get("tab") not in ("programs", "tunnel", "ai"):
            self.settings["tab"] = "programs"
        if self.settings.get("view_mode") not in dict(VIEW_MODES):
            self.settings["view_mode"] = "icons"
        if self.settings.get("icon_size") not in ICON_PX:
            self.settings["icon_size"] = "medium"
        for k in ("proxy_user", "proxy_pass"):
            self.settings[k] = str(self.settings.get(k) or "")
        self.items = []
        for it in items:
            if not isinstance(it, dict):
                continue
            normalize_item(it)
            self.items.append(it)
        base = time.time() - len(self.items)             # M2.1: آیتم قدیمی بدون added → همان ترتیب فعلی
        for n, it in enumerate(self.items):
            if not it.get("added"):
                it["added"] = base + n
        self.undo_log = History()
        self.undo_log.record(self.items)

    def save(self):
        if getattr(self, "undo_log", None):
            self.undo_log.record(self.items)
        if self._save_job:
            self.after_cancel(self._save_job)
            self._save_job = None
        data = {"version": 3, "settings": self.settings, "items": self.items}
        tmp = DATA_FILE + ".tmp"
        try:
            if not self._bak_done and os.path.exists(DATA_FILE):
                shutil.copy2(DATA_FILE, DATA_FILE + ".bak")
                self._bak_done = True
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, DATA_FILE)
        except OSError as e:
            messagebox.showerror(fa_text('Error'), fa_text('Not saved:\n{0}').format(e))
        try:
            self.hk_sync()                     # 9C.9: اگه Hotkeyها عوض شده دوباره ثبت شوند
        except Exception as e:
            self.log(f"hotkey sync failed: {type(e).__name__}: {e}")

    def save_soon(self):
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(500, self.save)

    # ---------- UI ----------
    def build_ui(self):
        style = ttk.Style(self)

        def fixed_map(opt):   # باگ رنگ تگ‌ها در بعضی نسخه‌های Tk
            return [e for e in style.map("Treeview", query_opt=opt)
                    if e[:2] != ("!disabled", "!selected")]
        style.map("Treeview", foreground=fixed_map("foreground"), background=fixed_map("background"))
        style.configure("Treeview", rowheight=24)
        self.theme_init()                                   # 10.2: تم/فونت/افکت (قبل ساخت ویجت‌ها)

        self.build_menu()
        self.build_notebook()
        self.lang_init()                                    # 10.9c: ترجمه‌ی خودکار رابط در حالت fa

    def build_menu(self):
        set_lang(self.settings.get("lang"))          # 9C.12
        ai_localize(getattr(self, "ai", None))         # EN6: default AI questions follow the UI language
        self.settings_vars()                                                            # U3: متغیرهای مشترک تنظیمات (فقط یک بار ساخته می‌شوند)
        mb = tk.Menu(self)
        mo = tk.Menu(mb, tearoff=0)                                                     # U11: Options خلاصه شد
        mo.add_command(label="Settings...", accelerator="Ctrl+,", command=self.settings_dialog)
        mo.add_command(label=tr("menu.wizard"), command=lambda: self.wizard_dialog())
        lm = tk.Menu(mo, tearoff=0)
        self.lang_menu_fill(lm)
        mo.add_cascade(label="Language", menu=lm)
        mo.add_separator()
        mo.add_command(label="Exit", command=self.on_close)
        self.bind("<Control-comma>", lambda e: self.settings_dialog())
        mb.add_cascade(label="Options", menu=mo)
        self.view_menu = tk.Menu(mb, tearoff=0)
        self.col_vars = {}
        cols = tk.Menu(self.view_menu, tearoff=0)            # MN1
        for c in HIDEABLE:
            v = tk.BooleanVar(value=c not in self.settings["hidden_cols"])
            self.col_vars[c] = v
            cols.add_checkbutton(label=COL_TITLES[c], variable=v, command=self.apply_columns)
        self.view_menu.add_cascade(label="Columns", menu=cols)
        arrange = tk.Menu(self.view_menu, tearoff=0)        # 9B.10 + M2.2
        for label in ("Name", "Date added", "Last run", "Status", "Running time", "Cooldown left", "Tag",
                      "Tunnel / Free", "Country", "Target", "Custom"):
            arrange.add_command(label=label + ("  (manual order)" if label == "Custom" else ""),
                                command=lambda k=label: self.arrange_by(k))
        arrange.add_separator()
        self.v_sort_desc = tk.BooleanVar(value=self.settings.get("sort_dir") == "desc")
        arrange.add_checkbutton(label="Descending", variable=self.v_sort_desc, command=self.sort_dir_changed)
        self.view_menu.add_cascade(label="Sort by", menu=arrange)
        self.v_tag = tk.StringVar(value="")                  # 9C.4: فیلتر تگ
        tagm = tk.Menu(self.view_menu, tearoff=0, postcommand=lambda: self.fill_tag_menu(tagm))
        self.view_menu.add_cascade(label="Filter by tag", menu=tagm)
        layout = tk.Menu(self.view_menu, tearoff=0)
        layout.configure(postcommand=lambda: layout.index("end") is None and self.fill_layout_menu(layout))
        self.view_menu.add_cascade(label="Layout", menu=layout)
        self.view_menu.add_separator()                       # M5.4
        self.view_menu.add_command(label="Mini mode", accelerator="Ctrl+Shift+M", command=self.mini_toggle)
        self.view_menu.add_cascade(label="Mini options", menu=self.mini_options_menu(self.view_menu))
        self.bind("<Control-Shift-M>", lambda e: self.mini_toggle())
        self.view_menu.add_separator()                       # Y3: Simple / Advanced
        self.view_menu.add_checkbutton(label="Advanced mode", variable=self.o_ui_adv, command=self.ui_mode_toggle)
        mb.add_cascade(label="View", menu=self.view_menu)
        mt = tk.Menu(mb, tearoff=0)
        adv = self.ui_advanced()                                                         # Y3: در Simple موارد تونل/Lockdown در منو نیست (فقط دیده نمی‌شوند)
        # MN-R3: گروه‌ها: ویرایش | اتصال | پشتیبان و ارسال | بقیه
        mt.add_command(label="Undo  (Ctrl+Z)", command=self.history_step)
        mt.add_command(label="Redo  (Ctrl+Y)", command=lambda: self.history_step(False))
        mt.add_command(label="Find program...", accelerator="Ctrl+F", command=self.find_program)
        self.bind("<Control-f>", lambda e: self.tbl_find())            # TB2 (290)
        mt.add_separator()
        FA_UI.setdefault("Connect at any cost...", "اتصال به هر قیمتی...")
        mt.add_command(label="Connect at any cost...", command=self.force_window)        # FC9
        if adv:
            mt.add_command(label="Diagnose tunnel...", command=self.tunnel_diagnose)        # SZ8: همه‌ی بررسی‌ها در یک دستور
            mt.add_command(label="Connections", command=lambda: self.live_show("conn"))        # RQ7
            mt.add_command(label="Connection log", command=lambda: self.live_show("log"))
            ml = tk.Menu(mt, tearoff=0)                                                  # U11: فقط عمل‌های فوری؛ تنظیم‌ها توی Settings
            ml.add_command(label="Restore internet", command=self.lockdown_turn_off)
            ml.add_command(label="Status...", command=self.lockdown_status)
            ml.add_command(label="Verify lockdown", command=self.lockdown_verify)
            ml.add_command(label="Remove all locks...", command=self.remove_all_locks)
            mt.add_cascade(label="Lockdown", menu=ml)
        mt.add_separator()
        mt.add_command(label="Backup & Restore...", command=self.bk_dialog)
        self.share_fa()                                      # SH4: ارسال/دریافت در حالت ساده هم در دسترس است
        mt.add_command(label="Send to another system...", command=self.share_dialog)
        mt.add_command(label="From shared file (.arshare)...", command=self.share_open)
        mt.add_separator()
        mt.add_command(label="Kill all running", command=self.kill_all)
        mt.add_command(label="Reset all timers", command=self.reset_all)
        mt.add_command(label="Statistics...", command=self.stats_dialog)
        mt.add_command(label="Command palette...", accelerator="Ctrl+K", command=self.palette)
        self.bind("<Control-k>", lambda e: self.palette())
        mt.add_command(label="Restart as administrator", command=self.restart_admin)
        mb.add_cascade(label="Tools", menu=mt)
        na = tk.Menu(mb, tearoff=0)                                                      # 375
        self.yt_menu_fill(na)
        mb.add_cascade(label="No-account access", menu=na)
        mh = tk.Menu(mb, tearoff=0)
        mh.add_command(label="Usage...", command=self.show_help)
        mh.add_command(label="What's new...", command=self.show_changes)                # 11.9
        mh.add_command(label="About...", command=self.show_about)
        mb.add_cascade(label="Help", menu=mh)
        self.menubar_build(mb)                                                          # 10.9: نوار منوی خودساخته (نوار native ویندوز رنگ‌پذیر نیست)

    TABS = (("programs", "Programs"), ("tunnel", "Tunnel"), ("ai", "AI"), ("traffic", "Traffic"))

    def build_notebook(self):
        """سه تب اصلی: Programs (رابط قبلی) | Tunnel | AI.  Ctrl+1/2/3 = تعویض تب."""
        self.nb = ttk.Notebook(self, style="Main.TNotebook")      # U8: ردیف تب بلندتر برای نشانگر اتصال
        self.nb.pack(fill="both", expand=True)
        self.tab_frames = {}
        for key, title in self.TABS:
            fr = ttk.Frame(self.nb)
            self.nb.add(fr, text=f" {title} ")
            self.tab_frames[key] = fr
        self.build_programs_tab(self.tab_frames["programs"])
        self.build_tunnel_tab(self.tab_frames["tunnel"])
        self.build_ai_tab(self.tab_frames["ai"])
        self.build_traffic_tab(self.tab_frames["traffic"])
        self.theme_level_tags()                                 # UI3-1: بعد از ساخته شدن جدول‌ها
        self.button_icons()                                     # UI3-4: آیکون کلیدها
        self.drag_sel = DragSelect(self)                        # DS: کادر انتخاب با درگ (همه‌ی جدول‌ها)
        self.tree._row_drag = True                              # درگ روی ردیف = همان جابه‌جایی قبلی
        self.build_mini_button()                                # U22: دکمه‌ی Mini بالا‌راست ردیف تب‌ها
        keys = [k for k, _ in self.TABS]
        self.ui_tabs_apply()                                    # Y3: در Simple فقط تب Programs دیده می‌شود
        self.select_tab(self.settings.get("tab", "programs"))
        self.nb.bind("<<NotebookTabChanged>>", self.on_tab_changed)
        for i, k in enumerate(keys, 1):
            self.bind(f"<Control-Key-{i}>", lambda e, kk=k: (self.select_tab(kk), "break")[1])

    def build_mini_button(self):
        """U22 (حذف شد با خواسته‌ی کاربر 2026-12-20): دکمه‌ی Mini بالا‌راست ردیف تب‌ها نیست. Mini همچنان از View > Mini mode، Ctrl+Shift+M و Minimize ویندوز (W6) در دسترس است.
        فقط نشانگر اتصال (U27) بالا‌راست ردیف تب‌ها می‌ماند."""
        self._mini_btn_job = None
        self.conn_lbl = ttk.Label(self.nb, text="\u25cb", width=2, anchor="center", cursor="hand2")      # U27: نشانگر اتصال (شکل + رنگ)
        self.conn_lbl.bind("<Button-1>", lambda e: self.conn_click(False))
        self.tip(self.conn_lbl, fa_text('Connection status: ● healthy | ▲ warning | ✖ down | ○ tunnel off — click = details and re-check'))
        self.after(3000, self.conn_tick)
        self.nb.bind("<Configure>", self.mini_btn_later, add="+")
        self.after(200, self.mini_btn_place)

    def mini_btn_later(self, _e=None):
        if self._mini_btn_job:
            self.after_cancel(self._mini_btn_job)
        self._mini_btn_job = self.after(120, self.mini_btn_place)

    def mini_btn_place(self):
        """نشانگر اتصال بالا‌راست ردیف تب‌ها؛ اگر پنجره آنقدر باریک شد که روی تب‌ها می‌افتد پنهان می‌شود."""
        self._mini_btn_job = None
        try:
            w = self.nb.winfo_width()
            right = 0                                              # انتهای آخرین تب (از راست به چپ جستجو)
            for x in range(w - 1, 0, -6):
                if self.nb.tk.call(str(self.nb), "identify", "tab", x, 8) != "":
                    right = x
                    break
            cw = self.conn_lbl.winfo_reqwidth() + 6
            net, cv = 0, getattr(self, "top_cv", None)            # نمودار + گیج سرعت: چسبیده به گوشه‌ی راست
            if cv is not None:
                if w - right - 6 >= cw + self.TOPNET_W + 6:
                    net = self.TOPNET_W + 6
                    cv.place(relx=1.0, x=-4 - cw, y=1, anchor="ne")     # نشانگر اتصال گوشه‌ی راست، گیج سمت چپش
                else:
                    cv.place_forget()
            if w - right - 6 >= cw:
                self.conn_lbl.place(relx=1.0, x=-4, y=0, anchor="ne")
            else:
                self.conn_lbl.place_forget()
            if getattr(self, "status_lbl", None) is not None:      # MN7
                self.status_place(w - right - cw - net - 16, cw + net + 4)
        except tk.TclError:
            pass

    def select_tab(self, key):
        keys = [k for k, _ in self.TABS]
        if key in keys:
            if key != "programs" and not self.ui_advanced():     # Y3
                self.flash(fa_text('Turn on Advanced mode to see this section (View > Advanced mode)'), 4)
                return
            self.nb.select(self.tab_frames[key])

    def current_tab(self):
        try:
            return self.TABS[self.nb.index(self.nb.select())][0]
        except (tk.TclError, IndexError, AttributeError):
            return "programs"

    def on_tab_changed(self, _e=None):
        self.close_editor(True)
        if self.drop_ok:
            try:
                self.drop.hook()                # ویجت‌های تازه‌ساخته‌شده‌ی تب‌ها هم Drop بگیرن (قبلی‌ها رد می‌شن)
            except Exception:
                pass
        tab = self.current_tab()
        if self.settings.get("tab") != tab:
            self.settings["tab"] = tab
            self.save_soon()
            self.tab_sweep(tab)                                 # UI3-7

    # V3: ترتیب پیش‌فرض: Name | Loc | Protocol | Speed | Delay | Ping | بقیه؛ عرض Name کوچک‌تر
    ACC_COLS = (("star", "★", 30), ("name", "Name", 100), ("loc", "Loc", 45), ("status", "Status", 80), ("protocol", "Protocol", 85), ("speed", "Speed", 85),
                ("delay", "Delay", 70), ("ping", "Ping", 60), ("health", "Health", 95), ("apps", "Programs", 150), ("address", "Address", 180),
                ("port", "Port", 60), ("network", "Network", 75), ("tls", "TLS", 65), ("chain", "Chain", 60),
                ("speed_up", "Upload", 70), ("country", "Country/IP", 130), ("isp", "ISP", 150), ("dns", "Exit DNS", 180))

    def build_tunnel_tab(self, parent):
        parent.configure(style="Page.TFrame")                  # UI2-2: نوار دکمه‌ها و جدول+وضعیت در قاب جدا
        head = ttk.Frame(parent, style="Panel.TFrame", padding=6)
        head.pack(fill="x", padx=8, pady=(8, 4))
        top = WrapBar(head)                                     # 7.1: وضعیت هسته
        top.pack(fill="x")
        g_state, g_btns = top.add_group(), top.add_group()
        g_all, g_sp, g_rules = top.add_group(), top.add_group(), top.add_group()   # RQ6: بعد از Restart؛ جا نبود = دانه‌دانه ردیف بعد
        self.core_pick_build(g_state)                           # کومبوی انتخاب هسته + وضعیت
        self.core_lbl = ttk.Label(g_state, text="...")
        self.core_lbl.pack(side="left")
        self._core_what = "Start"                               # کلید تکی: Start وقتی هسته خاموش است، Stop وقتی روشن
        self.core_btns = {"Toggle": ttk.Button(g_btns, text="Start", width=8, style="Big.Accent.TButton",
                                               command=lambda: self.core_action(self._core_what)),
                          "Restart": ttk.Button(g_btns, text="Restart", command=lambda: self.core_action("Restart"))}
        for b in self.core_btns.values():
            b.pack(side="left", padx=2)
        self.v_tunnel_all = tk.BooleanVar(value=bool(self.settings.get("tunnel_all")))
        self.tun_all_btn = ttk.Checkbutton(g_all, text="System tunnel", variable=self.v_tunnel_all, style="Switch.TCheckbutton",
                                           command=lambda: (self.tunnel_all_toggle(), self.tunnel_all_button_sync()))   # P5/ZH8
        self.tun_all_btn.pack(side="left", padx=2)
        self.help_attach(self.tun_all_btn, "set:tunnel_all")                                  # Y10
        self.tunnel_all_button_sync()
        ttk.Label(g_sp, text="System proxy:").pack(side="left", padx=(0, 2))                 # P6
        self.v_sysproxy = tk.StringVar(value=self.sysproxy_label())
        sp_box = ttk.Combobox(g_sp, textvariable=self.v_sysproxy, state="readonly", width=12, values=SYSPROXY_LABELS)
        sp_box.pack(side="left", padx=2)
        self.i18n_combo(sp_box, self.v_sysproxy, SYSPROXY_LABELS)                             # UI3-9
        self.help_attach(sp_box, "set:sysproxy")                                              # Y10
        sp_box.bind("<<ComboboxSelected>>", lambda e: self.sysproxy_selected())
        self.sys_rules_build(g_rules)                                                       # قانون‌های تونل کل سیستم
        self.proxy_addr_build(top)                              # W1: کمبوی آدرس پروکسی محلی
        self.tdash_build(head)                                  # 10.7: داشبورد Protected/delay/نمودار/گیج
        body = ttk.Frame(parent, style="Panel.TFrame", padding=6)
        body.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        self.trep_dock(body)                                     # TP2/TP3: متن و نوار تست در یک خط، پایین تب
        self.tun_status = MsgLabel(self.test_dock, anchor="w", width=1)     # width=1: متن بلند نوار را هل ندهد
        self.tun_status.grid(row=0, column=0, sticky="ew")
        self.trep_click(self.tun_status)
        self.tun_nb = ttk.Notebook(body, style="Sub.TNotebook")     # ZH5
        self.tun_nb.pack(fill="both", expand=True)
        pages = []
        self.chain_fa()                                          # ترجمه‌ی «Chain» باید پیش از ساخت تب ثبت شود
        for title in ("Accounts", "Subscriptions", "Connections/Log", "Map", "Chain"):          # CH4
            pages.append(ttk.Frame(self.tun_nb))
            self.tun_nb.add(pages[-1], text=f" {title} ")
        self._sub_sig = None
        self.build_subs_page(pages[1])
        self.build_live_page()                                   # RQ7: پنجره‌های جدا
        self.build_accounts_page(pages[0])
        self.map_page = pages[3]
        self.acc_map(pages[3])                                  # نقشه تب مجزا (قبلا پنجره‌ی جدید)؛ بعد از acc_tree
        self.chain_tab_build(pages[4])                          # CH4
        self.tun_nb.hide(pages[1])                              # SZ11: کارها در سرگروه‌های تب Accounts است؛ شماره‌ی تب‌ها عوض نمی‌شود
        self.tun_nb.hide(pages[2])                              # RQ7
        sub = self.settings.get("tun_sub")                      # 7.16: زیرتب فعال
        if sub in (3, 4):                                       # select روی تب پنهان آن را برمی‌گرداند
            self.tun_nb.select(pages[sub])
        self.tun_nb.bind("<<NotebookTabChanged>>", self.on_tun_sub_changed)
        self._core_busy = self._speed_busy = False
        self._acc_sig = None
        self.after(500, self.tunnel_ui_tick)

    def on_tun_sub_changed(self, _e=None):
        i = self.tun_nb.index(self.tun_nb.select())
        if i == 4:
            self.chain_refresh()                                # CH4: نام اکانت‌ها تازه شود
        if self.settings.get("tun_sub", 0) != i:
            self.settings["tun_sub"] = i
            self.save_soon()

    ACC_HEALTH_ALL = "Health: all"

    def build_accounts_page(self, page):                        # 7.2: جدول اکانت‌ها
        self.build_acc_toolbar(page)                                # جستجو هم داخل همین نوار است (acc_search_build)
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        ids = [c[0] for c in self.ACC_COLS]
        tv = self.acc_tree = ttk.Treeview(box, columns=ids, show="tree headings", selectmode="extended")     # AG2: درختی مثل Traffic
        tv.heading("#0", text="Name", command=lambda: self.acc_sort_by("name"))
        tv.column("#0", width=240, minwidth=120, stretch=False)
        for cid, title, width in self.ACC_COLS:
            tv.heading(cid, text=title, command=lambda c=cid: self.acc_sort_by(c))
            tv.column(cid, width=width, minwidth=30, stretch=False)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        hsb = ttk.Scrollbar(box, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tv.bind("<<TreeviewSelect>>", self.acc_group_info, add="+")
        tv.bind("<space>", lambda e: self.acc_toggle(tv.focus()) or "break")     # باز/بسته فقط از مسیر خودمان (ذخیره می‌شود)
        tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        for tag, color in (("good", "#1b7f3b"), ("mid", "#9a6b00"), ("bad", "#b3261e"), ("via", "#7b2fbf"), ("held", "#888888")):
            tv.tag_configure(tag, foreground=color)
        tv.bind("<Control-v>", lambda e: self.acc_paste())
        tv.bind("<Button-3>", self.acc_context)
        tv.bind("<Delete>", lambda e: self.acc_delete())
        tv.bind("<Return>", lambda e: self.acc_set_default())
        tv.bind("<F2>", lambda e: self.acc_edit())
        tv.bind("<Right>", lambda e: self.acc_toggle(tv.focus(), True))
        tv.bind("<Left>", lambda e: self.acc_toggle(tv.focus(), False))
        tv.bind("<F5>", lambda e: self.acc_test("real", "selected"))
        tv.bind("<Double-1>", self.acc_dblclick)
        tv.bind("<Control-a>", lambda e: self.acc_select("all"))
        tv.bind("<Control-c>", lambda e: self.acc_copy())
        tv.bind("<Control-KeyPress>", self.acc_ctrl_key)          # کیبورد فارسی / Caps Lock
        tv.bind("<KeyPress>", self.acc_plain_key)                 # RQ9
        tv.bind("<BackSpace>", lambda e: self.acc_delete())
        tv.bind("<Escape>", self.acc_escape)
        widths = self.settings.get("acc_widths") or {}
        if not self.settings.get("acc_namefix"):                  # Name پیش‌تر کش‌می‌آمد و همان عرض پهن ذخیره شده
            widths = {k: v for k, v in widths.items() if k != "#0"}
            self.settings["acc_widths"] = widths
            self.settings["acc_namefix"] = True
            self.save_soon()
        tv._deco.row_tag = "grp"                                   # خط جداکننده‌ی هر اشتراک (157d)
        if isinstance(widths.get("#0"), int):
            tv.column("#0", width=max(120, min(2000, widths["#0"])))
        for cid, _t, _w in self.ACC_COLS:
            if isinstance(widths.get(cid), int) and not (cid == "name" and widths[cid] == 200):      # V3: عرض قدیمی پیش‌فرض Name (200) = دست‌نخورده؛ پیش‌فرض جدید اعمال می‌شود
                tv.column(cid, width=max(30, min(2000, widths[cid])))
        tv.bind("<ButtonRelease-1>", lambda e: self.acc_store_widths())
        tv.bind("<ButtonPress-1>", self.acc_drag_press)                   # انتخاب گروهی و جابه‌جایی با ماوس
        tv.bind("<B1-Motion>", self.acc_drag_motion)
        tv.bind("<ButtonRelease-1>", self.acc_drag_release, add="+")
        tv.bind("<ButtonRelease-1>", self.health_click, add="+")          # Y16: کلیک روی سلول Health = دلیل
        self.acc_apply_columns()
        self.acc_q.trace_add("write", lambda *a: self.acc_refresh())

    def acc_search_build(self, bar):
        ttk.Label(bar, text="Search:").pack(side="left")
        self.acc_q = tk.StringVar()
        self.acc_q_entry = ttk.Entry(bar, textvariable=self.acc_q, width=18)
        self.acc_q_entry.pack(side="left", padx=4)
        self.acc_health = tk.StringVar(value=self.ACC_HEALTH_ALL)                 # Y16: فیلتر سلامت (نمادهای همان ستون Health)
        hb = ttk.Combobox(bar, textvariable=self.acc_health, state="readonly", width=10,
                          values=(self.ACC_HEALTH_ALL, "\u2714", "\u26a0", "\u2716", "\u25cb"))
        hb.pack(side="left", padx=2)
        self.i18n_combo(hb, self.acc_health, (self.ACC_HEALTH_ALL, "\u2714", "\u26a0", "\u2716", "\u25cb"))      # UI3-9
        hb.bind("<<ComboboxSelected>>", lambda e: self.acc_refresh())
        self.help_attach(hb, "col:health")

    def acc_ctrl_key(self, e):
        """RQ9: میانبرهای v2rayN. روی ویندوز keycode = کلید فیزیکی، پس با چیدمان فارسی هم کار می‌کنه."""
        key = chr(e.keycode).lower() if IS_WIN and 65 <= e.keycode <= 90 else e.keysym.lower()
        fn = {"a": lambda: self.acc_select("all"), "c": self.acc_copy, "v": self.acc_paste,
              "d": self.acc_edit, "o": lambda: self.acc_test("tcp", "selected"),
              "r": lambda: self.acc_test("real", "selected"), "t": lambda: self.acc_speed("selected"),
              "e": lambda: self.acc_full_test("selected"), "s": self.qr_from_screen}.get(key)
        if fn:
            fn()
            return "break"

    def acc_plain_key(self, e):
        """RQ9: T/U/D/B = اول/بالا/پایین/آخر (بدون Ctrl و Alt)."""
        if e.state & (0x4 | (0x20000 if IS_WIN else 0x8)):
            return None
        key = chr(e.keycode).lower() if IS_WIN and 65 <= e.keycode <= 90 else e.keysym.lower()
        delta = {"t": -len(self.tstore.accounts), "u": -1, "d": 1, "b": len(self.tstore.accounts)}.get(key)
        if delta:
            self.acc_move(delta)
            return "break"

    def acc_escape(self, _e=None):
        """RQ9: Esc = توقف تست در حال اجرا."""
        if self._test_busy:
            self.acc_test_cancel()
            return "break"

    def acc_store_widths(self):
        widths = {c[0]: int(self.acc_tree.column(c[0], "width")) for c in self.ACC_COLS}
        widths["#0"] = int(self.acc_tree.column("#0", "width"))
        old = self.settings.get("acc_widths") or {c[0]: c[2] for c in self.ACC_COLS}
        if widths != old:
            self.settings["acc_widths"] = widths
            self.save_soon()

    # ---------- 7.14: بک‌آپ تنظیمات تونل ----------
    def backup_export(self):
        if not messagebox.askokcancel("Export", fa_text('The backup file contains passwords, UUIDs and subscription links in readable form (not encrypted). Keep it safe and do not send it to anyone.'), icon="warning", parent=self):
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".json", initialfile="tunnel-backup.json",
                                            filetypes=[("JSON", "*.json")])
        if not path:
            return
        with self.tstore.lock:
            text = tunnel_backup_dump(self.tstore.data, self.settings)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            messagebox.showerror("Export", str(e), parent=self)
            return
        self.log("tunnel: backup exported")
        self.tun_status.config(text=fa_text('Backup saved'))

    def backup_import(self):
        if self.tunnel_live or self._test_busy or self._core_busy:
            messagebox.showwarning("Import", fa_text('First close the tunneled programs and wait for the tests to finish.'), parent=self)
            return
        path = filedialog.askopenfilename(parent=self, filetypes=[("JSON", "*.json"), ("All", "*.*")])
        if not path:
            return
        try:
            if os.path.getsize(path) > 20000000:
                raise ValueError(fa_text('The file is too large'))
            with open(path, "r", encoding="utf-8-sig") as f:
                data, app, notes = tunnel_backup_parse(f.read())
        except (OSError, ValueError) as e:
            messagebox.showerror("Import", str(e), parent=self)
            return
        msg = (fa_text('{0} accounts and {1} subscriptions. All current tunnel settings will be replaced (the current version is kept in tunnel.before_import.json). Continue?').format(len(data['accounts']), len(data['subs'])))
        if not messagebox.askyesno("Import", msg + "".join("\n• " + n for n in notes[:8]), parent=self):
            return
        try:
            with self.tstore.lock:
                atomic_write_json(os.path.join(os.path.dirname(self.tstore.path), "tunnel.before_import.json"),
                                  self.tstore.data, backup=False)
        except OSError as e:
            messagebox.showerror("Import", fa_text('A backup of the current version was not created:\n{0}').format(e), parent=self)
            return
        self.core.stop()
        if self.tcore:
            self.tcore.stop()
        with self.tstore.lock:
            self.tstore.data = data
        self.core.session, self._tcfg, self._tcore_key, self._sub_sig = None, None, None, None
        self.settings.update(app)
        self.save()
        self.acc_done(fa_text('Imported: {0} accounts').format(len(data['accounts'])))
        self.subs_refresh()
        self.log("tunnel: backup imported")

    def acc_apply_columns(self):
        hidden = self.settings.get("acc_hidden") or []
        shown = [c[0] for c in self.ACC_COLS if c[0] not in hidden and c[0] != "name"]     # نام = #0
        self.acc_tree["displaycolumns"] = shown
        # جای خالی جدول را آخرین ستون پر می‌کند؛ Name کش نمی‌آید تا کاربر بتواند عرضش را تنظیم کند
        self.acc_tree.column("#0", stretch=not shown)
        for c in self.ACC_COLS:
            self.acc_tree.column(c[0], stretch=bool(shown) and c[0] == shown[-1])

    def acc_column_menu(self, e):
        """راست‌کلیک روی هدر = مخفی/نمایش ستون‌ها."""
        if self.acc_tree.identify_region(e.x, e.y) != "heading":
            return
        m = tk.Menu(self, tearoff=0)
        hidden = set(self.settings.get("acc_hidden") or [])
        try:                                                                            # Y10: «What is this column?» برای ستون زیر موس
            dc = list(self.acc_tree["displaycolumns"])
            if dc == ["#all"]:
                dc = list(self.acc_tree["columns"])
            n = int(self.acc_tree.identify_column(e.x).lstrip("#") or 0)
            hc = "name" if n == 0 else dc[n - 1] if n <= len(dc) else ""
        except (tk.TclError, ValueError, IndexError):
            hc = ""
        if hc and f"col:{hc}" in self.HELP_TIPS:
            m.add_command(label="What is this column?", command=lambda c=hc: self.help_column(c))
            m.add_separator()

        def toggle(c):
            self.settings["acc_hidden"] = sorted(hidden ^ {c})
            self.acc_apply_columns()
            self.save_soon()
        for cid, title, _w in self.ACC_COLS:
            if cid != "name":
                m.add_command(label=("   " if cid in hidden else "✓ ") + title, command=lambda c=cid: toggle(c))
        m.tk_popup(e.x_root, e.y_root)

    def acc_sort_by(self, col):
        old, rev = self.settings.get("acc_sort") or ["", False]
        self.settings["acc_sort"] = [col, (not rev) if old == col else False]
        self.save_soon()
        self.acc_refresh()

    def acc_status(self, a, delay, tested):
        if not tested:
            return "Chain failed" if self.acc_msg.get(a["id"]) == "Chain failed" else ""
        if delay > 0:
            return "OK (TCP)" if a.get("test_kind") == "tcp" else "OK"
        return self.acc_msg.get(a["id"]) or "Timeout"

    def acc_row(self, a, subs, default, chain_of=None):
        delay, tested = a.get("delay_ms") or 0, bool(a.get("last_test"))
        tag = ("good" if delay < 500 else "mid" if delay < 1500 else "bad") if delay > 0 else ("bad" if tested else "")
        st = self.acc_status(a, delay, tested)
        used = " · Xray" if st and a.get("core_used") == "xray" else ""     # 7.4: کدام هسته
        hcell, _hlvl, hwhy = self.health_cell(a)                    # Y16
        self._health_why[a["id"]] = hwhy
        group = subs.get(a.get("sub_id")) or a.get("group") or ""      # فقط برای فیلتر و جستجو (ستون ندارد)
        hops = (chain_of or {}).get(a["id"])                        # TN1: اکانت حلقه‌ی کدام زنجیره(ها) است
        chain = fa_text("\u26d3 {0}").format(", ".join(hops)) if hops else ""
        proto = "hola" if str(a.get("path")).startswith("hola:") else a["protocol"]     # Hola داخلی همان نوع opera است
        row = {"star": "★" if a["id"] == default else "", "name": a["name"], "protocol": proto,
               "address": a["address"], "port": a["port"], "network": a["network"], "tls": a["tls"],
               "loc": (account_geo(a) or {}).get("cc", "--"),
               "group": group, "chain": chain, "delay": delay if delay > 0 else "",
               "ping": (a.get("ping_ms") or "") if (a.get("ping_ms") or 0) > 0 else "",
               "apps": self.acc_apps_text(a["id"]), "health": hcell,
               "speed": a.get("speed_down") or "", "speed_up": a.get("speed_up") or "", "country": " ".join(filter(None, (a.get("country"), a.get("exit_ip")))),
               "isp": a.get("isp") or "", "dns": a.get("dns_info") or "",
               "status": (st if st.startswith("OK") else fa_text(st)) + used}      # V4: «OK» نشانه‌ی سلامت می‌ماند (در FA_UI «OK» = دکمه‌ی تأیید)
        via = a.get("via_ms") or 0
        if via > 0:                       # جواب از طریق زنجیره: نشان ⛓ و رنگ جدا
            row.update(delay=f"\u26d3 {via}", status=" ".join(filter(None, ("OK \u26d3", self.via_names(a)))))
            tag = "via"
        return row, tag

    _acc_shown = {}

    # ---------- اکانت‌ها زیر اشتراک خودشان (مثل تب اشتراک‌ها) ----------
    DEFAULT_SETTINGS.setdefault("acc_closed", [])      # گروه‌های بسته؛ پیش‌فرض همه باز
    FA_UI.setdefault("Other accounts", "اکانت‌های دیگر")
    _acc_view = []          # همه‌ی اکانت‌های بعد از فیلتر (گروه بسته هم)
    _acc_members = {}       # «g:<sub id>» -> اکانت‌های آن گروه؛ «g:» = اکانت‌های دیگر

    def acc_expand(self, rows):
        """انتخاب -> id اکانت‌ها. سرگروه = همه‌ی گروه، مگر وقتی بعضی ردیف‌های خودش هم انتخاب است."""
        picked, out = set(rows), []
        for i in rows:
            if i.startswith("h:"):               # ذخیره‌ها فقط دیدنی‌اند
                continue
            mine = self._acc_members.get(i)
            if mine is None:
                out.append(i)
            elif not picked.intersection(mine):
                out += mine
        return list(dict.fromkeys(out))

    def acc_header_focus(self):
        sel = self.acc_tree.selection()
        return sel[0] if len(sel) == 1 and sel[0] in self._acc_members else ""

    def acc_reveal(self, ids):
        """قبل از انتخاب از بیرون (نقشه، سریع‌ترین): گروه بسته‌ی این اکانت‌ها باز شود."""
        ids = set(ids)
        closed = set(self.settings.get("acc_closed") or [])
        need = closed & {h[2:] for h, mine in self._acc_members.items() if ids.intersection(mine)}
        if need:
            self.settings["acc_closed"] = sorted(closed - need)
            self.save_soon()
            self.acc_refresh()

    # ---------- SZ10: متن مشخصات سرگروه اشتراک (پایین تب نشان داده می‌شود) ----------
    for _en, _fa in (("{0} accounts", "{0} حساب"), ("OK {0}", "سالم {0}"), ("updated {0}", "به‌روزرسانی {0}"),
                     ("via {0}", "از پشت {0}"), ("used {0} GB", "مصرف {0} گیگابایت"), ("expires {0}", "انقضا {0}"),
                     ("auto every {0} min", "خودکار هر {0} دقیقه"), ("auto off", "خودکار خاموش"), ("Updating...", "در حال به‌روزرسانی...")):
        FA_UI.setdefault(_en, _fa)
    _acc_head_text = {}

    @staticmethod
    def acc_head_text(sign, title, count, healthy, sub=None, via="", busy=False):
        """-> «− نام  (تعداد · سالم · سرور · وضع لینک · آخرین به‌روزرسانی · via · مصرف · انقضا · خودکار · وضعیت)»."""
        def when(t, f):
            try:
                return time.strftime(f, time.localtime(t)) if t else ""
            except (ValueError, OverflowError, OSError):
                return ""
        parts = [fa_text("{0} accounts").format(count), fa_text("OK {0}").format(healthy)]
        if sub:
            host = "Psiphon" if sub.get("psiphon") else urllib.parse.urlsplit(sub.get("url") or "").hostname
            got = sub.get("got_via")
            got = "" if got is None else "⛓ " + got if got else fa_text("Direct link")
            status = fa_text("Updating...") if busy else sub.get("last_error") or ("" if sub.get("enabled", True) else fa_text("auto off"))
            parts += [host, got]
            if when(sub.get("last_update"), "%m-%d %H:%M"):
                parts.append(fa_text("updated {0}").format(when(sub.get("last_update"), "%m-%d %H:%M")))
            if via:
                parts.append(fa_text("via {0}").format(via))
            if sub.get("reserve"):
                parts.append(fa_text("Reserved"))
            if sub.get("total"):
                parts.append(fa_text("used {0} GB").format(f"{(sub.get('used') or 0) / 1e9:.1f} / {sub['total'] / 1e9:.1f}"))
            if when(sub.get("expire"), "%Y-%m-%d"):
                parts.append(fa_text("expires {0}").format(when(sub.get("expire"), "%Y-%m-%d")))
            if sub.get("interval_min"):
                parts.append(fa_text("auto every {0} min").format(sub["interval_min"]))
            parts.append(status)
        return f"{sign} {title}  ({' · '.join(str(p) for p in parts if p)})"

    def acc_refresh(self):
        self._health_why = {}                                       # Y16: سلامت اکانت‌ها (IP واقعی را یک‌بار در شروع می‌گیرد)
        self._health_real = self.health_real()
        self._acc_apps = self.acc_apps_map()                       # W2: ستون Programs
        chain_of = self.chain_membership()                        # TN1: اکانت حلقه‌ی کدام زنجیره است
        with self.tstore.lock:
            subs = {s["id"]: s["name"] for s in self.tstore.data["subs"]}
            sub_info = {s["id"]: dict(s) for s in self.tstore.data["subs"]}       # SZ10
            names = {a["id"]: a.get("name") for a in self.tstore.accounts}
            sub_health = {}
            for a in self.tstore.accounts:
                h = sub_health.setdefault(a.get("sub_id") or "", [0, 0, False])     # [همه، سالم، تست‌شده]
                h[0] += 1
                h[1] += (a.get("delay_ms") or 0) > 0
                h[2] = h[2] or bool(a.get("last_test"))
            default = self.tstore.data.get("default_account")
            rows = [(a["id"], *self.acc_row(a, subs, default, chain_of)) for a in self.tstore.accounts]
            sub_order = [s["id"] for s in self.tstore.data["subs"]]
            owner = {a["id"]: a.get("sub_id") or "" for a in self.tstore.accounts}
            rows = self.chain_rows() + rows                        # CH5
        total = len(rows)
        q = self.acc_q.get().strip().lower()                       # SZ5: جستجو نام اشتراک/گروه را هم پیدا می‌کند
        hs = ui_canon(self.acc_health.get()) if hasattr(self, "acc_health") else self.ACC_HEALTH_ALL
        hs = None if hs == self.ACC_HEALTH_ALL else hs                 # Y16: فیلتر سلامت
        rows = [x for x in rows if (hs is None or str(x[1].get("health") or "").lstrip()[:1] == hs)
                and (not q or q in " ".join(str(v) for v in x[1].values()).lower())]
        col, rev = self.settings.get("acc_sort") or ["", False]
        if col:
            full = [x for x in rows if x[1].get(col) not in ("", None, "--")]

            def sort_key(x):
                v = x[1][col]
                if col == "delay" and str(v).startswith("\u26d3 "):      # پینگ زنجیره هم عددی مرتب شود
                    v = int(str(v)[2:])
                return v if isinstance(v, (int, float)) else str(v).lower()
            full.sort(key=sort_key, reverse=rev)
            rows = full + [x for x in rows if x[1].get(col) in ("", None, "--")]      # خالی‌ها (و «--» نامعلوم) همیشه آخر      # خالی‌ها همیشه آخر
        filtering = bool(q) or hs is not None
        keep = {s for s in sub_order if not filtering or (hs is None and q in str(subs.get(s)).lower())}
        self.acc_tree_show(rows, owner, sub_order, sub_info, sub_health, subs, names, filtering, keep)     # AG2 (391)
        self.acc_hint_update(total, len(rows))              # Y9
        if not self._test_busy:                          # وسط تست، متن پیشرفت نباید بازنویسی بشه
            self.tun_status.config(text=f"{len(rows)} / {total} accounts")
            self.acc_group_info()                        # سرگروه انتخاب است = مشخصات اشتراک

    def acc_paste(self):
        added, skipped, _rep, errs = self.tunnel_import_clipboard()
        self.acc_refresh()
        self.tun_status.config(text=fa_text('Import: +{0}, duplicates {1}, errors {2}').format(added, skipped, len(errs)))
        return "break"

