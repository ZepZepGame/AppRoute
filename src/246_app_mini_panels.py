    # ---------- M6.2 / M6.3: تب‌های Programs / Tunnel / Traffic روی نوار Mini ----------
    # منطق تکراری نیست: هر دکمه همان متد موجود را صدا می‌زند (set_row_tunnel، acc_test، core_action، tr_*، ...).
    MINI_TAB_NAMES = (("programs", "Prg"), ("tunnel", "Tun"), ("traffic", "Trf"), ("ai", "AI"))      # Q4: تب AI

    def mini_tab_names(self):
        """MS1: در Simple فقط تب‌هایی که پنجره‌ی اصلی هم نشان می‌دهد (Programs)."""
        return self.MINI_TAB_NAMES if self.ui_advanced() else self.MINI_TAB_NAMES[:1]

    def mini_button(self, parent, text, cmd, fg=None, width=None):
        bar, th = self.mini, self.mini.theme
        vertical = bar.edge in ("left", "right")
        extra = {"width": width} if (width and not vertical) else {}      # X1: عرض ثابت تا عوض شدن متن (ON/OFF، Stop/Full) چیزی را جابه‌جا نکند
        b = RoundLabel(parent, th["bg"], fg or th["fg"], th["hover"], th["line"], th["accent"], text=text,
                       padx=8, pady=6 if vertical else 1, cursor="hand2", font=(ui_font_family(), 9), **extra)
        b.bind("<Button-1>", lambda e: cmd(e), add="+")
        b.pack(side="top" if vertical else "left", fill="x" if vertical else "y", padx=1, pady=1)
        return b

    def mini_toast(self, msg, sec=4, level="notice", key=None, many=None):
        """X1: پیام کوتاه موقت به‌صورت حباب شناور کنار نوار (نه داخل نوار؛ پس هیچ چیدمانی را نمی‌لغزاند).
        Y14: با key (یا level غیر از notice) از notify_gate می‌گذرد؛ flash پیام را قبلاً رد کرده و بدون key صدا می‌زند."""
        if key or level != "notice":
            gated = self.notify_gate(msg, level, key, many)
            if gated is None:
                return
            msg = gated
        text = fa_msg(msg)[:44]
        self._mini_note = (text, time.time() + sec)
        if not self.mini_active():
            return
        self.mini_toast_hide()
        try:
            bar = self.mini
            win = self._mini_toast_win = tk.Toplevel(bar)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            tk.Label(win, text=text, bg="#ffffe1", fg="black", relief="solid", borderwidth=1, padx=8, pady=3,
                     font=(ui_font_family(), 9)).pack()
            win.update_idletasks()
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            bx, by, bw, bh = bar.winfo_rootx(), bar.winfo_rooty(), bar.winfo_width(), bar.winfo_height()
            if bar.edge == "top":
                x, y = bx + (bw - w) // 2, by + bh + 6
            elif bar.edge == "left":
                x, y = bx + bw + 6, by + (bh - h) // 2
            elif bar.edge == "right":
                x, y = bx - w - 6, by + (bh - h) // 2
            else:
                x, y = bx + (bw - w) // 2, by - h - 6
            win.geometry(f"+{max(0, x)}+{max(0, y)}")
            self._mini_toast_job = self.after(int(sec * 1000), self.mini_toast_hide)
        except tk.TclError:
            self._mini_toast_win = None

    def mini_toast_hide(self):
        job = getattr(self, "_mini_toast_job", None)
        win = getattr(self, "_mini_toast_win", None)
        self._mini_toast_job = self._mini_toast_win = None
        try:
            if job:
                self.after_cancel(job)
            if win:
                win.destroy()
        except tk.TclError:
            pass

    def mini_popup(self, menu, e):
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    def mini_set_tab(self, tab):
        if tab not in ("programs", "tunnel", "traffic", "ai") or not self.mini_active():
            return
        cfg = self.mini_conf()
        if cfg["tab"] == tab:
            return
        cfg["tab"] = tab
        try:
            self.select_tab(tab)                          # U27: تب پنجره‌ی کامل هم‌زمان می‌شود (برای وقتی به حالت بزرگ برمی‌گردیم)
        except Exception:
            pass
        self.save_soon()
        self.mini_fill()
        self.mini_tick(restart=True)

    def mini_fill(self):
        """محتوای تب فعال را (دوباره) می‌سازد؛ خطای یک تب = برگشت به Programs، نه کرش."""
        bar = self.mini
        for w in self.mini_content.winfo_children():
            w.destroy()
        self.mini_tiles = self.mini_strip = None
        self._mini_cache, self._mini_n = {}, 0
        cfg = self.mini_conf()
        if cfg["tab"] not in dict(self.mini_tab_names()):      # MS1: تب مخفی‌شده -> Programs
            cfg["tab"] = "programs"
        builders = {"programs": self.mini_tab_programs, "tunnel": self.mini_tab_tunnel,
                    "traffic": self.mini_tab_traffic, "ai": self.mini_tab_ai}
        try:
            builders[cfg["tab"]](self.mini_content)
        except Exception as e:
            self.log(f"mini: tab {cfg['tab']} failed: {type(e).__name__}: {e}")
            for w in self.mini_content.winfo_children():
                w.destroy()
            self.mini_tiles = self.mini_strip = None
            cfg["tab"] = "programs"
            self.mini_tab_programs(self.mini_content)
        self.mini_wd_bind_all()                           # U32: جای خالی نوار/تب = درگ پنجره (ایدمپوتنت)
        for name, lab in getattr(self, "mini_tab_btns", {}).items():
            try:
                lab.configure(fg=bar.theme["accent"] if name == cfg["tab"] else bar.theme["fg"])
            except tk.TclError:
                pass
        self.mini_panel_tick(force=True)

    # ---------- Programs ----------
    def mini_tab_programs(self, parent):
        bar, th = self.mini, self.mini.theme
        vertical = bar.edge in ("left", "right")
        side = "top" if vertical else "left"
        # V2: کمبوباکس فیلتر تگ و تکست‌باکس جستجو از نوار Mini حذف شدند (جستجو/فیلتر در پنجره‌ی کامل مانده)
        self._ms_all_btn = self._ms_sp_btn = None
        if not self.ui_advanced():                        # MS2/MS3: فقط در Simple
            ctl = tk.Frame(parent, bg=th["bg"])
            ctl.pack(side=side, fill="x" if vertical else "y")
            self._ms_all_btn = self.mini_button(ctl, "All" if vertical else "System tunnel", self.mini_all_toggle, width=18)
            self._ms_sp_btn = self.mini_button(ctl, "Prx" if vertical else "System proxy OFF \u25be", self.mini_sysproxy_menu, width=18)
            if not vertical:                              # دو ردیفه تا جای کاشی‌ها کم نشود
                for b in (self._ms_all_btn, self._ms_sp_btn):
                    b.pack_configure(side="top", fill="x", expand=True)
            self.ms_mini_state()
        self.mini_tiles = MiniTiles(parent, self, th, bar.edge, self.winfo_fpixels("1i"))
        self.mini_tiles.pack(side=side, fill="both", expand=True)

    # ---------- Tunnel ----------
    def mini_tab_tunnel(self, parent):
        bar, th = self.mini, self.mini.theme
        vertical = bar.edge in ("left", "right")
        side = "top" if vertical else "left"
        fill = "x" if vertical else "y"
        ctl = tk.Frame(parent, bg=th["bg"])
        ctl.pack(side=side, fill=fill)
        # U1: در نوار افقی دکمه‌ها دو ردیفه (سه ستون) چیده می‌شوند تا System tunnel و System proxy بریده نشوند
        if vertical:
            cols = [ctl, ctl, ctl]
        else:
            cols = [tk.Frame(ctl, bg=th["bg"]) for _ in range(3)]
            for c in cols:
                c.pack(side="left", fill="y")

        def btn(col, text, cmd, width=None):
            b = self.mini_button(cols[col], text, cmd, width=width)
            if not vertical:
                b.pack_configure(side="top", fill="x", expand=True)
            return b
        self._mini_core_btn = btn(0, "Core" if vertical else "Core \u25be", self.mini_core_menu, width=10)
        self._mini_ft_btn = btn(0, "Test" if vertical else "Full test", self.mini_full_test_toggle, width=10)      # V5: Stop هم همینجا
        self._mini_all_btn = btn(1, "All" if vertical else "System tunnel", self.mini_all_toggle, width=18)      # Q4 (P5)
        self._mini_sp_btn = btn(1, "Prx" if vertical else "System proxy OFF \u25be", self.mini_sysproxy_menu, width=18)      # Q4 (P6)
        self._mini_ld_btn = btn(2, "Lock" if vertical else "Lockdown", self.mini_lockdown_toggle, width=15)
        btn(2, "Net" if vertical else "Restore internet", lambda e: self.lockdown_turn_off(), width=15)
        self.mini_strip = MiniStrip(parent, self, th, bar.edge, self.winfo_fpixels("1i"),
                                    lambda: self._mini_cache.get("items", []), 150,
                                    self.mini_chip_click, self.mini_chip_menu, self.mini_tip)
        self.mini_strip.order_name = "tunnel"                 # درگ و دراپ چیپ‌ها (mini_reorder)
        self.mini_strip.pack(side=side, fill="both", expand=True)

    def mini_tip(self, key):
        return self._mini_cache.get("tips", {}).get(key, "")

    def mini_stable(self, name, keys, valid):
        """V12: ترتیب ثابت آیتم‌های Mini. کلید جدید فقط به انتها اضافه می‌شود؛ جای قبلی‌ها با تغییر سرعت/delay/وضعیت عوض نمی‌شود.
        valid = کلیدهایی که هنوز وجود دارند (بقیه از ترتیب پاک می‌شوند)."""
        orders = self.__dict__.setdefault("_mini_order", {})
        if name not in orders:                                 # ترتیب ذخیره‌شده‌ی کاربر (درگ و دراپ)
            saved = (self.settings.get("mini_order") or {}).get(name)
            orders[name] = [k for k in (saved if isinstance(saved, list) else []) if isinstance(k, str)]
        order = orders[name]
        order[:] = [k for k in order if k in valid]
        seen = set(order)
        for k in keys:
            if k not in seen:
                order.append(k)
                seen.add(k)
        return order

    def mini_reorder(self, name, key, slot):
        """درگ و دراپ چیپ‌های Tunnel/Traffic در Mini: key را به جای درج slot می‌برد؛ ترتیب در settings[mini_order] می‌ماند."""
        strip = self.mini_strip
        order = self.__dict__.setdefault("_mini_order", {}).setdefault(name, [])
        shown = list(strip.ids) if strip is not None else []
        if key not in shown:
            return
        src = shown.index(key)
        if slot > src:
            slot -= 1
        if slot == src:
            return
        shown.remove(key)
        shown.insert(slot, key)
        order[:] = shown + [k for k in order if k not in shown]
        self.settings.setdefault("mini_order", {})[name] = list(order[:200])
        if name == "traffic" and self.mini_tr_sort() != "fixed":     # چینش دستی فقط با ترتیب ثابت می‌ماند
            self.settings["mini_tr_sort"] = "fixed"
            try:
                self._mini_sort_btn.configure(text=self.mini_tr_sort_text())
            except (tk.TclError, AttributeError):
                pass
            self.mini_toast("Sort: fixed order")
        self.save_soon()
        self.mini_panel_tick(force=True)

    def mini_build_tunnel(self):
        """چیپ‌ها: Auto اول، بعد اکانت‌ها با delay مرتب (همان ترتیب tunnel_choices)؛ سبز = سالم، قرمز = تست شکست‌خورده."""
        th = self.mini.theme
        data = self.tstore.data
        choices = self.tunnel_choices()
        default = data.get("default_account")
        sel = self.selected()
        sel_ref = (sel or {}).get("tunnel", "")
        items, tips = [], {}
        with self.tstore.lock:
            accs = {a["id"]: a for a in data.get("accounts", []) if isinstance(a, dict) and a.get("id")}
            groups = {group_ref(g): g for g in data.get("groups", []) if isinstance(g, dict) and g.get("id")}
            for _label, ref in choices:
                if ref in ("", "off", "manual"):
                    continue
                if ref in groups:
                    ok = [a["delay_ms"] for a in group_members(data, groups[ref]) if (a.get("delay_ms") or 0) > 0]
                    title = "\u2605 Auto"
                    sub = f"{groups[ref].get('name') or ''} \u00b7 " + (f"best {min(ok)} ms" if ok else "untested")
                    color, tip = "#3ecf6a" if ok else None, f"{title}: {groups[ref].get('name') or ''}"
                else:
                    a = accs.get(ref)
                    if not a:
                        continue
                    d = a.get("delay_ms") or 0
                    cc = (account_geo(a) or {}).get("cc") or "--"
                    title = str(a.get("name") or a.get("address") or "?")
                    sub = f"{cc} \u00b7 {d} ms" if d > 0 else f"{cc} \u00b7 " + ("timeout" if a.get("last_test") else "untested")
                    color = "#3ecf6a" if d > 0 else ("#e25555" if a.get("last_test") else None)
                    tip = f"{title}\n{a.get('protocol', '')}  {sub}"
                active, route = ref == default, ref == sel_ref
                items.append({"key": ref, "lines": [title, sub], "fg": color,
                              "border": th["accent"] if active else None, "width": 2 if active else 1,
                              "fill": th["hover"] if route else None, "sig": (title, sub, color, active, route)})
                tips[ref] = mask_secret(tip + ("\n(default account)" if active else "")
                                        + ("\n(route of the selected program)" if route else ""))
        by = {i["key"]: i for i in items}                                             # V12: ترتیب ثابت (نه بر اساس delay)
        order = self.mini_stable("tunnel", [i["key"] for i in items], set(by))
        items = [by[k] for k in order if k in by]
        self._mini_cache = {"items": items, "tips": tips}

    def mini_full_test_toggle(self, e=None):
        """V5: کلیک = شروع Full test (all)؛ حین اجرا همان دکمه Stop است."""
        if getattr(self, "_ft", None):
            self.acc_full_stop()
            self.mini_toast("Stopping full test ...")
        else:
            self.acc_full_test("all")
            self.mini_toast("Full test started")
        self.mini_ctl_update_safe()

    def mini_ctl_update_safe(self):
        if self.mini_active():
            self.mini_ctl_update()

    def mini_ctl_update(self):
        try:
            vertical = self.mini.edge in ("left", "right")
            ft = getattr(self, "_ft", None)
            self._mini_ft_btn.configure(text=("Stop" if vertical else "Stop test") if ft else ("Test" if vertical else "Full test"),
                                        fg="#e25555" if ft else self.mini.theme["fg"])
        except (tk.TclError, AttributeError):
            pass
        try:
            vertical = self.mini.edge in ("left", "right")
            run = self.core.running()
            self._mini_core_btn.configure(
                text=("Core" if vertical else "Core \u25be") + (" \u25cf" if run and not vertical else ""),
                fg="#3ecf6a" if run else "#e25555")
            ld = bool(self.settings.get("lockdown"))
            self._mini_ld_btn.configure(text=("Lock" if vertical else "Lockdown ") + ("" if vertical else ("ON" if ld else "OFF")),
                                        fg="#e25555" if ld else self.mini.theme["fg"])
            on = bool(self.settings.get("tunnel_all"))                                  # Q4 (P5)
            self._mini_all_btn.configure(text=("All" if vertical else "System tunnel " + ("ON" if on else "OFF")),
                                         fg="#3ecf6a" if on else self.mini.theme["fg"])
            sp = self.sysproxy_mode() != "off"                                          # U1: وضعیت System proxy
            self._mini_sp_btn.configure(text=("Prx" if vertical else "System proxy " + ("ON" if sp else "OFF") + " \u25be"),
                                        fg="#3ecf6a" if sp else self.mini.theme["fg"])
        except (tk.TclError, AttributeError):
            pass

    def mini_core_menu(self, e):
        m = tk.Menu(self.mini, tearoff=0)
        for what in ("Start", "Stop", "Restart"):
            m.add_command(label=what, command=lambda w=what: self.core_action(w))
        self.mini_popup(m, e)

    def mini_lockdown_toggle(self, e=None):
        if self.settings.get("lockdown"):
            self.lockdown_turn_off()
            return
        self.mini_guard()                    # تایید و پیام‌های روشن کردن به پنجره‌ی کامل نیاز دارند
        self.o_ld.set(True)
        self.lockdown_toggle()

    def mini_all_toggle(self, e=None):
        """Q4: System tunnel (P5). روشن‌کردن تایید داره پس از Mini به پنجره‌ی کامل برمی‌گرده؛ خاموش‌کردن مستقیم."""
        if not self.settings.get("tunnel_all"):
            self.mini_guard()
        self.tunnel_all_toggle()
        if self.mini_active():
            self.mini_ctl_update()
            self.ms_mini_state()

    def mini_sysproxy_menu(self, e):
        """Q4: System proxy (P6) Off / System proxy / PAC."""
        m = tk.Menu(self.mini, tearoff=0)
        for label in SYSPROXY_LABELS:
            m.add_radiobutton(label=label, value=ui_word(label), variable=self.v_sysproxy,
                              command=self.mini_sysproxy_set)
        self.mini_popup(m, e)

    def mini_sysproxy_set(self):
        self.sysproxy_selected()
        self.mini_toast("System proxy: " + self.sysproxy_label())
        self.mini_ctl_update_safe()
        self.ms_mini_state()

    def mini_acc_pick(self, ref):
        """اکانتِ چیپ را در جدول مخفی تب Tunnel انتخاب می‌کند تا متدهای acc_* روی همان کار کنند."""
        if str(ref).startswith(GROUP_PREFIX) or not self.acc_tree.exists(ref):
            return False
        self.acc_tree.selection_set(ref)
        return True

    def mini_use_ref(self, ref):
        items = self.selected_items()
        if not items:
            self.mini_toast("Select a program in Prg tab first")
            return
        self.v_row_tunnel.set(ref)
        self.set_row_tunnel()                # همان منطق منوی ردیف (تایید Lockdown، قفل strict، ...)
        self.mini_toast(f"Route set ({len(items)})", key="mini-route")
        self.mini_panel_tick(force=True)

    def mini_chip_click(self, ref, e):
        """کلیک = اعمال روی برنامه‌ی انتخاب‌شده؛ برنامه‌ای انتخاب نیست = تست همان اکانت."""
        if self.selected_items():
            self.mini_use_ref(ref)
        elif self.mini_acc_pick(ref):
            self.acc_test("real", "selected")
            self.mini_toast("Testing...", key="mini-test", many="Testing... (×{n})")
        elif str(ref).startswith(GROUP_PREFIX):
            self.acc_test("real", "all")
            self.mini_toast("Testing all...", key="mini-test", many="Testing... (×{n})")

    def mini_chip_menu(self, ref, e):
        m = tk.Menu(self.mini, tearoff=0)
        m.add_command(label="Use for selected program(s)", command=lambda: self.mini_use_ref(ref))
        m.add_separator()
        if str(ref).startswith(GROUP_PREFIX):
            m.add_command(label="Test all (real delay)", command=lambda: self.acc_test("real", "all"))
            m.add_command(label="Full test (all)", command=lambda: self.acc_full_test("all"))
        else:
            def on_acc(fn):
                def run():
                    if self.mini_acc_pick(ref):
                        fn()
                return run
            m.add_command(label="Delay test", command=on_acc(lambda: self.acc_test("real", "selected")))
            m.add_command(label="Speed test", command=on_acc(lambda: self.acc_speed("selected")))
            m.add_command(label="IP info", command=on_acc(lambda: self.acc_info("selected")))
            m.add_command(label="Full test", command=on_acc(lambda: self.acc_full_test("selected")))
            m.add_separator()
            m.add_command(label="Edit account...", command=on_acc(self.acc_edit))        # MB10
            m.add_command(label="Set as default", command=on_acc(self.acc_set_default))

            def set_loc():
                if self.mini_acc_pick(ref):
                    self.acc_set_location()
            m.add_command(label="Set location...", command=set_loc)
        self.mini_popup(m, e)

    # ---------- AI (Q4) ----------
    def mini_private_text(self):
        vertical = self.mini.edge in ("left", "right")
        on = bool(self.ai.get("private"))
        return ("Prv" if vertical else "Private ") + ("" if vertical else ("ON" if on else "OFF"))

    def mini_private_toggle(self, e=None):
        self.o_aipriv.set(not self.o_aipriv.get())
        self.ai_private_toggle()
        try:
            self._mini_priv_btn.configure(text=self.mini_private_text())
        except (tk.TclError, AttributeError):
            pass
        self.mini_toast("AI history: " + ("off (private)" if self.ai.get("private") else "on"))

    def mini_tab_ai(self, parent):
        """Q4: کنترل تب AI از داخل Mini: پنل شناور، عکس‌برداری ناحیه، تاریخچه (پنجره‌ی کامل)، Private.
        همه همان متدهای تب AI اصلی‌اند (منطق تکراری نیست)."""
        bar, th = self.mini, self.mini.theme
        vertical = bar.edge in ("left", "right")
        if not vertical:                                  # NM2: نوار افقی = چت؛ بقیه‌ی کارها در یک منو
            self._mini_priv_btn = None
            more = self.mini_button(parent, "\u22ef", self.mini_ai_menu)
            more.pack_configure(side="right", padx=(2, 6))
            self.mini_chat_build(parent)
            return
        ctl = tk.Frame(parent, bg=th["bg"])
        ctl.pack(side="top", fill="x")
        self.mini_button(ctl, "Panel", lambda e: self.ai_open_panel(None, ""))
        self.mini_button(ctl, "Shot", lambda e: self.ai_pick_region(None))
        self.mini_button(ctl, "Hist", self.mini_ai_history)
        self._mini_priv_btn = self.mini_button(ctl, self.mini_private_text(), self.mini_private_toggle)

    FA_UI.setdefault("Private", "خصوصی")
    FA_UI.setdefault("New chat", "گفتگوی تازه")
    FA_UI.setdefault("Copy answer", "کپی جواب")

    def mini_ai_menu(self, e):
        m = tk.Menu(self.mini, tearoff=0)
        busy = bool(getattr(self, "_mchat", {}).get("busy"))
        m.add_command(label="New chat", command=self.mini_chat_new, state="disabled" if busy else "normal")
        m.add_command(label="Copy answer", command=self.mini_chat_copy)
        m.add_separator()
        m.add_command(label="Panel", command=lambda: self.ai_open_panel(None, ""))
        m.add_command(label="Region", command=lambda: self.ai_pick_region(None))
        m.add_command(label="History", command=self.mini_ai_history)
        m.add_checkbutton(label="Private", variable=self.o_aipriv, command=self.ai_private_toggle)
        self.mini_popup(m, e)

    def mini_ai_history(self, e=None):
        self.mini_guard()                    # پنجره‌ی تاریخچه پنجره‌ی کامل لازم داره
        self.select_tab("ai")
        self.ai_history_open()

    # ---------- Traffic ----------
    FA_UI.setdefault("Sort", "ترتیب")
    FA_UI.setdefault("Sort: {0}", "ترتیب: {0}")
    FA_UI.setdefault("Active now", "فعال‌های الان")
    FA_UI.setdefault("Current speed", "سرعت لحظه‌ای")
    FA_UI.setdefault("Today's usage", "مصرف امروز")
    FA_UI.setdefault("Total usage", "مصرف کل")
    FA_UI.setdefault("Name", "نام")
    FA_UI.setdefault("Fixed order", "ترتیب ثابت")
    FA_UI.setdefault("Sort: fixed order", "ترتیب: ثابت")

    def mini_tr_sort(self):
        mode = self.settings.get("mini_tr_sort")
        return mode if mode in dict(MINI_TR_SORTS) else "active"

    def mini_tr_sort_text(self):
        if self.mini.edge in ("left", "right"):
            return fa_text("Sort") + " \u25be"
        return fa_text("Sort: {0}").format(fa_text(dict(MINI_TR_SORTS)[self.mini_tr_sort()])) + " \u25be"

    def mini_tr_sort_menu(self, e):
        m = tk.Menu(self.mini, tearoff=0)
        modes = [k for k, _label in MINI_TR_SORTS]
        self._mini_tr_var = tk.IntVar(master=self, value=modes.index(self.mini_tr_sort()))
        for n, (mode, label) in enumerate(MINI_TR_SORTS):
            m.add_radiobutton(label=label, value=n, variable=self._mini_tr_var,
                              command=lambda v=mode: self.mini_tr_set_sort(v))
        self.mini_popup(m, e)

    def mini_tr_set_sort(self, mode):
        self.settings["mini_tr_sort"] = mode
        self.save_soon()
        try:
            self._mini_sort_btn.configure(text=self.mini_tr_sort_text())
        except (tk.TclError, AttributeError):
            pass
        if self.mini_strip is not None:
            self.mini_strip.offset = 0               # ترتیب تازه از اول لیست دیده شود
        self.mini_panel_tick(force=True)

    def mini_tab_traffic(self, parent):
        bar, th = self.mini, self.mini.theme
        vertical = bar.edge in ("left", "right")
        side = "top" if vertical else "left"
        self._mini_sort_btn = self.mini_button(parent, self.mini_tr_sort_text(), self.mini_tr_sort_menu)
        self.mini_strip = MiniStrip(parent, self, th, bar.edge, self.winfo_fpixels("1i"),
                                    lambda: self._mini_cache.get("items", []), 130,
                                    self.mini_tr_click, self.mini_tr_click, self.mini_tip)
        self.mini_strip.pan = True                   # درگ چپ = اسکرول لیست
        self.mini_strip.order_name = "traffic"       # دکمه‌ی وسط + کشیدن = جابه‌جایی (mini_reorder)
        self.mini_strip.pack(side=side, fill="both", expand=True)

    def mini_app_icon(self, key, name, size=24):
        """-> (PhotoImage size px, آیکون واقعی پیدا شد؟)؛ تا آماده شدن آیکون، حرف اول رنگی."""
        data = None
        if key != UNKNOWN_APP:
            try:
                data = self.icons.get("", key, size)
            except Exception:
                data = None
        cache = self.__dict__.setdefault("_mini_imgs", {})
        ck = (key, bool(data), size)
        img = cache.get(ck)
        if img is None:
            if len(cache) > 300:
                cache.clear()
            bgra = data or fallback_bgra(size, name)
            img = cache[ck] = tk.PhotoImage(master=self, data=base64.b64encode(rgba_png(size, size, bgra)))
        return img, bool(data)

    def mini_build_traffic(self):
        """برنامه‌های تب Traffic به ترتیبی که کاربر انتخاب کرده (از همان traffic_rows؛ داده‌ی دیتابیس را traffic_tick تازه می‌کند)."""
        try:
            rows, _today = self.traffic_rows()
        except Exception as e:
            self.log(f"mini: traffic rows failed: {type(e).__name__}")
            rows = []
        colors = {"Guarded": "#1a7f37", "Blocked": "#b42318", "Direct": "#9a6700"}
        rowmap = {r["key"]: r for r in rows}
        mode = self.mini_tr_sort()
        if mode == "fixed":
            act = [r for r in rows if r["sd"] + r["su"] >= 1 or r["conns"] or r["status"] in colors]
            act.sort(key=lambda r: (r["sd"] + r["su"], r["session"], r["today"]), reverse=True)      # فقط برای ترتیب ورود اولیه
            order = self.mini_stable("traffic", [r["key"] for r in act], set(rowmap))                # V12: ترتیب/جای ثابت
            if len(order) > 40:
                hot = {r["key"] for r in act}
                for k in [k for k in order if k not in hot][:len(order) - 40]:
                    order.remove(k)
        else:
            order = mini_tr_order(rows, mode)
        items, tips = [], {}
        for r in [rowmap[k] for k in order[:40] if k in rowmap]:
            sp = (f"\u2193{fmt_bytes(r['sd'])}/s \u2191{fmt_bytes(r['su'])}/s" if r["sd"] + r["su"] >= 1
                  else f"total {fmt_bytes(r['total'])}" if mode == "total"
                  else f"today {fmt_bytes(r['today'])}")
            img, has = self.mini_app_icon(r["key"], r["name"])
            hot = r["status"] in colors
            items.append({"key": r["key"], "lines": [r["name"], sp], "img": img, "border": colors.get(r["status"]),
                          "width": 2 if hot else 1, "sig": (r["name"], sp, r["status"], has)})
            tips[r["key"]] = mask_secret(f"{r['name']}\n{r['status']}: {r['route']}\nSession {fmt_bytes(r['session'])}"
                                         f" | Today {fmt_bytes(r['today'])} | Total {fmt_bytes(r['total'])}"
                                         + (f"\n{r['path']}" if r["path"] else ""))
        self._mini_cache = {"items": items, "tips": tips}

    def mini_tr_click(self, key, e):
        """کلیک/راست‌کلیک روی برنامه = منوی Restrict to VPN / Release / Set Direct / Block (کد N3/N4 تب Traffic)."""
        if key == UNKNOWN_APP:
            self.mini_toast("System/unknown traffic can't be restricted")
            return
        m, sub = tk.Menu(self.mini, tearoff=0), tk.Menu(self.mini, tearoff=0)
        self.add_tunnel_entries(sub, lambda ref: (lambda: self.mini_tr_do("restrict", key, ref)), None, skip=("", "off"))
        m.add_cascade(label="Restrict to VPN", menu=sub)
        m.add_command(label="Release (free)", command=lambda: self.mini_tr_do("release", key))
        m.add_command(label="Set Direct (explicit)...", command=lambda: self.mini_tr_do("direct", key))
        m.add_separator()
        m.add_command(label="Block internet", command=lambda: self.mini_tr_do("block", key))
        m.add_separator()
        m.add_command(label="Open location", command=lambda: self.tr_open(key))
        self.mini_popup(m, e)

    def mini_tr_do(self, action, key, ref=None):
        self._tr_pick = [key]                # tr_keys() همین کلید را برمی‌گرداند (بدون انتخاب در جدول)
        try:
            if action == "restrict":
                self.tr_restrict_to([key], ref)
            elif action == "release":
                self.tr_release()
            elif action == "direct":
                self.tr_direct()
            else:
                self.tr_block(action == "block")
        finally:
            self._tr_pick = None
        self.mini_panel_tick(force=True)

    # ---------- تیک مشترک ----------
    def mini_panel_tick(self, force=False):
        """از mini_tick (همان تایمر 1 ثانیه‌ای، بدون تایمر جدا) صدا زده می‌شود؛ فقط ردیف‌های تغییرکرده دوباره رسم می‌شوند."""
        tab = self.mini_conf()["tab"]
        if tab == "programs":
            self.ms_mini_state()                  # MS2/MS3: هماهنگ با پنجره‌ی اصلی
            if self.mini_tiles is not None:
                self.mini_tiles.redraw()
            return
        if self.mini_strip is None:
            return
        self._mini_n += 1
        every = 3 if tab == "tunnel" else 2
        dragging = self.mini_strip.pan and self.mini_strip._sdrag is not None     # حین کشیدن، ترتیب زیر موس عوض نشود
        if "items" not in self._mini_cache or (not dragging and (force or self._mini_n % every == 0)):
            (self.mini_build_tunnel if tab == "tunnel" else self.mini_build_traffic)()
        if tab == "tunnel":
            self.mini_ctl_update()
        self.mini_strip.redraw()

