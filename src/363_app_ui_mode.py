    # ---------- Y3: حالت Simple / Advanced ----------
    # Simple فقط «دیده شدن» بخش‌ها را کم می‌کند؛ منطق و تنظیمات ذخیره‌شده (Lockdown/Guard/Also proxy/Routing/...) دست‌نخورده
    # و فعال می‌مانند و با تغییر حالت چیزی خاموش یا پاک نمی‌شود (R5). تب‌ها فقط hide می‌شوند (ویجت‌هایشان زنده می‌مانند).
    # settings[ui_mode]: نصب تازه = simple، نصب/json قدیمی = advanced (250 load).
    def ui_advanced(self):
        return self.settings.get("ui_mode") != "simple"

    def ui_tabs_apply(self):
        """در Simple فقط تب Programs دیده می‌شود؛ در Advanced همه‌ی تب‌ها سر جای قبلی‌شان برمی‌گردند."""
        nb, adv = getattr(self, "nb", None), self.ui_advanced()
        if nb is None:
            return
        if not adv:
            self.settings["tab"] = "programs"
            try:
                nb.select(self.tab_frames["programs"])           # اول تب Programs انتخاب شود، بعد بقیه پنهان
            except (tk.TclError, KeyError):
                pass
        for key, _title in self.TABS:
            fr = self.tab_frames.get(key)
            if key == "programs" or fr is None:
                continue
            try:
                hidden = str(nb.tab(fr, "state")) == "hidden"
                if adv and hidden:
                    nb.add(fr)
                elif not adv and not hidden:
                    nb.hide(fr)
            except tk.TclError as e:
                self.log(f"ui tabs: {key}: {type(e).__name__}")
        self.ms_sync()

    def ms_sync(self):
        """MS2/MS3: فقط در Simple «تونل کل سیستم» و «پروکسی سیستم» در نوار تب Programs (همان متغیرهای تب Tunnel)."""
        bar, grp = getattr(self, "bar", None), getattr(self, "_ms_grp", None)
        v_all, v_sp = getattr(self, "v_tunnel_all", None), getattr(self, "v_sysproxy", None)
        if bar is None or v_all is None or v_sp is None:
            return
        if grp is None:
            if self.ui_advanced():
                return
            grp = self._ms_grp = bar.add_group()
            sw = ttk.Checkbutton(grp, text="System tunnel", variable=v_all, style="Switch.TCheckbutton",
                                 command=lambda: (self.tunnel_all_toggle(), self.tunnel_all_button_sync()))
            sw.pack(side="left", padx=2)
            self.help_attach(sw, "set:tunnel_all")
            ttk.Label(grp, text="System proxy:").pack(side="left", padx=(8, 2))
            box = ttk.Combobox(grp, textvariable=v_sp, state="readonly", width=12, values=SYSPROXY_LABELS)
            box.pack(side="left", padx=2)
            self.i18n_combo(box, v_sp, SYSPROXY_LABELS)
            self.help_attach(box, "set:sysproxy")
            box.bind("<<ComboboxSelected>>", lambda e: self.sysproxy_selected())
        bar.set_group_visible(grp, not self.ui_advanced())

    def ms_mini_state(self):
        """MS2/MS3: متن و رنگ دو کلید Simple در نوار Mini."""
        a, p = getattr(self, "_ms_all_btn", None), getattr(self, "_ms_sp_btn", None)
        if a is None or p is None:
            return
        try:
            vertical = self.mini.edge in ("left", "right")
            on = bool(self.settings.get("tunnel_all"))
            a.configure(text="All" if vertical else "System tunnel " + ("ON" if on else "OFF"),
                        fg="#3ecf6a" if on else self.mini.theme["fg"])
            sp = self.sysproxy_mode() != "off"
            p.configure(text="Prx" if vertical else "System proxy " + ("ON" if sp else "OFF") + " \u25be",
                        fg="#3ecf6a" if sp else self.mini.theme["fg"])
        except (tk.TclError, AttributeError):
            pass

    def ui_mode_set(self, mode):
        mode = "simple" if mode == "simple" else "advanced"
        self.o_ui.set(mode)
        self.o_ui_adv.set(mode == "advanced")
        if self.settings.get("ui_mode") == mode:
            return
        self.settings["ui_mode"] = mode
        self.save()
        self.log(f"ui mode: {mode}")
        self.ui_apply()
        self.flash("Advanced mode is on." if mode == "advanced" else
                   "Simple mode: turn on Advanced for more options (View > Advanced mode).", 5)

    def ui_mode_toggle(self):
        self.ui_mode_set("advanced" if self.o_ui_adv.get() else "simple")

    def ui_apply(self):
        """تعویض زنده‌ی حالت (بدون ری‌استارت): تب‌ها، منوها، منوهای راست‌کلیک، و پنجره‌ی Settings اگر بازه."""
        self.ui_tabs_apply()
        if self.mini_active():
            self.mini_build()                                  # MS1: نوار Mini هم زنده عوض شود
        self.connect_sync()                                   # نمایش کلید اتصال به حالت بستگی دارد
        for fn in (self.fill_add_menu, self.fill_row_menu, self.fill_empty_menu):
            try:
                fn()
            except tk.TclError as e:
                self.log(f"ui menu: {fn.__name__}: {type(e).__name__}")
        try:
            self.build_menu()                                    # مثل lang_set: منو دوباره ساخته می‌شود
        except tk.TclError:
            pass
        try:
            self.lang_sync()
        except Exception as e:
            self.log(f"ui lang sync: {type(e).__name__}")
        win = getattr(self, "_set_win", None)
        try:
            if win is not None and win.winfo_exists():           # پنجره‌ی Settings با تب‌های حالت تازه دوباره ساخته شود
                tab = self.settings_cur()
                self.settings_close()
                self.after(80, lambda: self.settings_dialog(tab))
        except tk.TclError:
            pass

    def settings_tabs(self):
        """تب‌های پنجره‌ی Settings: در Simple فقط General و Backup & Updates."""
        if self.ui_advanced():
            return self.SETTINGS_TABS
        return tuple(t for t in self.SETTINGS_TABS if t[0] in ("general", "backup"))

    # ---------- منوهای تب Programs (محتوا بسته به حالت) ----------
    @staticmethod
    def menu_clear(m):
        try:
            m.delete(0, "end")
        except tk.TclError:
            pass

    def fill_add_menu(self):
        m = self.add_menu
        self.menu_clear(m)
        m.add_command(label="Program / shortcut file...", command=self.add_files_dialog)
        m.add_command(label="Add shortcut...", command=self.special_dialog)      # U5
        m.add_command(label="Add from clipboard (Ctrl+V)", command=self.add_from_clipboard)

    for _k, _v in {
            "Advanced mode is on.": "حالت Advanced روشن شد.",
            "Simple mode: turn on Advanced for more options (View > Advanced mode).":
                "حالت Simple: برای گزینه‌های بیشتر Advanced را روشن کن (View > Advanced mode).",
            "Nothing found. Click here to clear the filter/search.": "چیزی پیدا نشد. برای پاک کردن فیلتر/جستجو اینجا را بزن.",
            "Drop a file or shortcut here, or click here to add a program (+ Add).":
                "فایل یا میان‌بر را اینجا بیندازید، یا اینجا را بزنید تا برنامه اضافه شود (+ Add).",
            "No accounts yet. Copy a subscription or vless/vmess/... link and click here to add it.":
                "هنوز اکانتی نیست. لینک اشتراک یا vless/vmess/... را کپی کن و اینجا را بزن تا اضافه شود.",
            "Nothing found. Click here to clear the search/group.": "چیزی پیدا نشد. برای پاک کردن جستجو/گروه اینجا را بزن.",
            "No subscriptions yet. Click here and enter the subscription URL.":
                "هنوز اشتراکی نیست. اینجا را بزن و آدرس اشتراک (URL) را بده."}.items():
        FA_UI.setdefault(_k, _v)

    FA_UI.setdefault("Timers", "زمان‌ها")
    FA_UI.setdefault("More", "بیشتر")
    FA_UI.setdefault("Advanced tools", "ابزارهای پیشرفته")
    FA_UI.setdefault("No cooldown", "بدون کول‌داون")
    FA_UI.setdefault("Connect automatically when the program opens", "اتصال خودکار هنگام باز شدن برنامه")
    FA_UI.setdefault("Clash proxy type or plugin is not supported", "نوع یا افزونه‌ی این سرور پشتیبانی نمی‌شود")
    FA_UI.setdefault("Clash transport is not supported", "روش انتقال این سرور پشتیبانی نمی‌شود")
    FA_UI.setdefault("PyYAML is not installed; Clash subscriptions cannot be read", "کتابخانه‌ی لازم نصب نیست؛ اشتراک این قالب خوانده نمی‌شود")
    FA_UI.setdefault("The Clash file is not valid YAML", "فایل اشتراک سالم نیست")

    def fill_row_menu(self):
        """B3: منوی کوتاه؛ کارهای روزمره بالا، بقیه در زیرمنوهای هم‌خانواده (هیچ دستوری حذف نشده)."""
        adv, m = self.ui_advanced(), self.row_menu
        self.menu_clear(m)
        for sub in getattr(self, "_row_subs", []):
            sub.destroy()
        self._row_subs = []

        def pic(name):                                   # B6: آیکون کنار آیتم منو (198)
            return {"image": img_asset(self, name), "compound": "left"}

        def group(title, rows, **icon):
            sub = tk.Menu(m, tearoff=0)
            self._row_subs.append(sub)
            for lbl, cmd in rows:
                if lbl is None:
                    sub.add_separator()
                else:
                    sub.add_command(label=lbl, command=cmd)
            m.add_cascade(label=title, menu=sub, **icon)
            return sub

        m.add_command(label="Start", command=self.start_selected)          # خاکستری شدن: row_menu_popup (MN3)
        m.add_command(label="Kill", command=self.kill_selected)
        m.add_command(label="Restart", command=self.restart_selected)
        m.add_separator()
        m.add_command(label="VPN / Direct", command=self.route_toggle, **pic("direct16"))   # N13 (373)
        m.add_cascade(label="Tunnel", menu=self.tunnel_sub, **pic("vpn16"))
        for _k, _v in (("Folders", "پوشه‌ها"), ("Network tools", "ابزار شبکه"),
                       ("Move to main screen", "آوردن به مانیتور اصلی"),
                       ("Always open on main screen", "همیشه روی مانیتور اصلی باز شود")):
            FA_UI.setdefault(_k, _v)
        net = group("Network tools", [])
        if adv:                                                                     # قانون‌های آماده برای همین برنامه (374)
            quick = self.quick_menu(net, self.selected_items)
            self._row_subs.append(quick)
            net.add_cascade(label="Ready rules for this program", menu=quick)
        net.add_command(label="This app's IP", command=self.ip_check_selected)      # Y12 (369)
        m.add_separator()
        group("Folders", [("Open program folder", lambda: self.open_folders(self.program_folder)),
                          ("Open data folder", lambda: self.open_folders(self.data_folder))])
        claude = tk.Menu(m, tearoff=0)          # CF2 (386): زیرمنوی فقط-Claude؛ cfs_menu_sync آن را در منو می‌گذارد
        claude.add_command(label="Claude file access...", command=self.cfs_dialog)
        claude.add_command(label="Claude extensions and MCP...", command=self.cfx_dialog)
        modes = tk.Menu(claude, tearoff=0)
        modes.configure(postcommand=lambda: self.cfx_fill_modes(modes))      # فهرست تازه‌ی حالت‌ها (CF5)
        claude.add_cascade(label="Claude modes", menu=modes)
        claude.add_command(label="Copy these settings to other accounts...", command=self.cfc_copy)    # CF6 (386)
        self._row_subs.append(claude)
        self._cfs_sub, self._cfs_index = claude, None
        timers = group("Timers", [("Reset timers", self.reset_cooldown),
                         ("Mark as closed / Start cooldown now", self.mark_closed_selected),
                         ("Set running time...", lambda: self.ask_timer("run")),
                         ("Set cooldown left...", lambda: self.ask_timer("cd"))], **pic("wait16"))
        self.v_row_nocd = tk.BooleanVar(value=False)                       # CD1: تیک در row_menu_popup تنظیم می‌شود
        timers.add_checkbutton(label="No cooldown", variable=self.v_row_nocd, command=self.toggle_no_cooldown)
        more = group("More", [("Duplicate", self.duplicate_item), ("Tags...", self.edit_tags),
                       ("Bulk edit...", self.bulk_dialog), ("Auto run...", self.auto_dialog), (None, None),
                       ("Copy name", lambda: self.copy_field("name")),
                       ("Copy target", lambda: self.copy_field("target")), (None, None),
                       ("Move to main screen", self.main_screen_selected)])
        self.v_main_screen = tk.BooleanVar(value=bool(self.settings.get("open_on_primary")))
        more.add_checkbutton(label="Always open on main screen", variable=self.v_main_screen,
                             command=self.main_screen_toggle)
        dsk = tk.Menu(more, tearoff=0)                                        # MN4
        dsk.add_command(label="Start this program", command=lambda: self.hk_desktop_selected("start"))
        dsk.add_command(label="Kill this program", command=lambda: self.hk_desktop_selected("kill"))
        more.add_cascade(label="Create desktop shortcut", menu=dsk)
        if adv:
            tools = tk.Menu(more, tearoff=0)                                   # MN2
            for lbl, cmd in (("Edit special...", self.edit_special), ("Verify tunnel", self.verify_tunnel),
                             ("Advanced...", self.adv_dialog)):
                tools.add_command(label=lbl, command=cmd)
            more.add_cascade(label="Advanced tools", menu=tools)
        m.add_separator()
        m.add_command(label="Edit...", command=self.edit_item)
        m.add_command(label="Delete", command=self.delete_item)

    def fill_empty_menu(self):
        m = self.empty_menu
        self.menu_clear(m)
        m.add_command(label="Add program / shortcut file...", command=self.add_files_dialog)
        m.add_command(label="Add shortcut...", command=self.special_dialog)      # U5
        m.add_command(label="Add from clipboard (Ctrl+V)", command=self.add_from_clipboard)
        m.add_separator()
        m.add_command(label="Kill all running", command=self.kill_all)
        m.add_command(label="Reset all timers", command=self.reset_all)

    # ---------- Y9: متن راهنمای جدول Programs وقتی ردیفی نیست ----------
    def empty_hint_update(self):
        """متن کم‌رنگ وسط جدول وقتی هیچ ردیفی دیده نمی‌شود؛ با اولین ردیف می‌رود. لیست خالی = کلیک می‌شود Add؛
        فیلتر/جستجو بدون نتیجه = کلیک فیلتر را پاک می‌کند. همه‌چیز فقط نمایش است (انتخاب/درگ‌دراپ فایل عوض نمی‌شود)."""
        tree = getattr(self, "tree", None)
        if tree is None:
            return
        try:
            lbl = getattr(self, "_empty_lbl", None)
            if tree.get_children():
                if lbl is not None:
                    lbl.place_forget()
                return
            if lbl is None or not lbl.winfo_exists():
                lbl = tk.Label(tree, justify="center", wraplength=420, cursor="hand2", bd=0, padx=12, pady=8)
                lbl.bind("<Button-1>", lambda e: self.empty_hint_click())
                self._empty_lbl = lbl
                if getattr(self, "drop_ok", False):
                    try:
                        self.drop.hook()                           # ویجت تازه هم دراپ فایل بگیرد
                    except Exception:
                        pass
            if self.items:
                text = "Nothing found. Click here to clear the filter/search."
            else:
                text = "Drop a file or shortcut here, or click here to add a program (+ Add)."
            bg, fg = "#ffffff", "#888888"
            pal = getattr(self, "_pal", None)
            if pal:
                try:
                    bg = pal["surface"]
                    fg = mix(pal["surface"], pal["fg"], 0.55)
                except (KeyError, TypeError, ValueError):
                    pass
            lbl.configure(text=text, background=bg, foreground=fg)
            lbl.place(relx=0.5, rely=0.42, anchor="center")
            lbl.lift()
        except tk.TclError:
            self._empty_lbl = None

    def empty_hint_click(self):
        if self.items:
            self.search_q = ""
            self.set_tag_filter("")
        else:
            self.add_files_dialog()

    def acc_hint_update(self, total, shown):
        """Y9: متن راهنمای کم‌رنگ وسط جدول اکانت‌ها (total = کل اکانت‌ها، shown = مانده بعد از جستجو/گروه).
        خالی = کلیک لینک کپی‌شده را import می‌کند؛ بدون نتیجه = کلیک جستجو/گروه را پاک می‌کند."""
        tv = getattr(self, "acc_tree", None)
        if tv is None:
            return
        try:
            lbl = getattr(self, "_acc_empty_lbl", None)
            if shown:
                if lbl is not None:
                    lbl.place_forget()
                return
            if lbl is None or not lbl.winfo_exists():
                lbl = tk.Label(tv, justify="center", wraplength=420, cursor="hand2", bd=0, padx=12, pady=8)
                lbl.bind("<Button-1>", lambda e: self.acc_hint_click())
                self._acc_empty_lbl = lbl
            text = ("No accounts yet. Copy a subscription or vless/vmess/... link and click here to add it."
                    if not total else "Nothing found. Click here to clear the search/group.")
            bg, fg = "#ffffff", "#888888"
            pal = getattr(self, "_pal", None)
            if pal:
                try:
                    bg = pal["surface"]
                    fg = mix(pal["surface"], pal["fg"], 0.55)
                except (KeyError, TypeError, ValueError):
                    pass
            lbl.configure(text=text, background=bg, foreground=fg)
            lbl.place(relx=0.5, rely=0.35, anchor="center")
            lbl.lift()
        except tk.TclError:
            self._acc_empty_lbl = None

    def acc_hint_click(self):
        if self.tstore.accounts:
            self.acc_q.set("")
            self.acc_refresh()
        else:
            self.acc_paste()

    def subs_hint_update(self, n):
        """Y9: متن راهنمای کم‌رنگ وسط جدول Subscriptions وقتی اشتراکی نیست (کلیک = همان acc_add_sub)."""
        tv = getattr(self, "sub_tree", None)
        if tv is None:
            return
        try:
            lbl = getattr(self, "_sub_empty_lbl", None)
            if n:
                if lbl is not None:
                    lbl.place_forget()
                return
            if lbl is None or not lbl.winfo_exists():
                lbl = tk.Label(tv, justify="center", wraplength=420, cursor="hand2", bd=0, padx=12, pady=8)
                lbl.bind("<Button-1>", lambda e: self.acc_add_sub())
                self._sub_empty_lbl = lbl
            bg, fg = "#ffffff", "#888888"
            pal = getattr(self, "_pal", None)
            if pal:
                try:
                    bg = pal["surface"]
                    fg = mix(pal["surface"], pal["fg"], 0.55)
                except (KeyError, TypeError, ValueError):
                    pass
            lbl.configure(text="No subscriptions yet. Click here and enter the subscription URL.", background=bg, foreground=fg)
            lbl.place(relx=0.5, rely=0.35, anchor="center")
            lbl.lift()
        except tk.TclError:
            self._sub_empty_lbl = None
