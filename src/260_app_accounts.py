    # ---------- 7.3: نوار ابزار اکانت‌ها ----------
    def acc_commands(self):
        return (("Edit", self.acc_edit), ("Set as default", self.acc_set_default), ("Duplicate", self.acc_duplicate),
                ("Delete", self.acc_delete),
                ("Move up", lambda: self.acc_move(-1)), ("Move down", lambda: self.acc_move(1)),
                ("Share...", self.acc_share),                                   # SZ4
                ("Show QR code...", self.qr_show),
                ("Full test", lambda: self.acc_full_test("selected")),
                ("Full test (all)", lambda: self.acc_full_test("all")),
                ("Set location...", self.acc_set_location),
                ("Restrict program...", self.acc_restrict_program),
                ("Programs on this account...", self.acc_programs), ("Use for proxy port", self.acc_proxy_use))

    def acc_restrict_program(self):
        """آیتم 1: برنامه(ها) را فقط به اکانت انتخاب‌شده محدود کن (لیست Programs یا هر exe دلخواه؛ بدون direct)."""
        sel = self.acc_selected()
        if not sel:
            self.tun_status.config(text=fa_text('Select an account in the table first.'))
            return "break"
        acc = sel[0]
        dlg = tk.Toplevel(self)
        dlg.title(f"Restrict program to: {acc.get('name') or acc.get('address')}")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, justify="left", text=fa_text('Select the programs that may connect only through this account (never direct; if the account fails their internet stays blocked, local/LAN is free).'), wraplength=420).pack(anchor="w")
        lb = tk.Listbox(frm, selectmode="extended", height=12, width=60, exportselection=False)
        lb.pack(fill="both", expand=True, pady=6)
        entries = [(it["name"], it) for it in self.items]
        extra = []                                            # exeهای انتخاب‌شده با Browse (خارج از لیست)
        for name, it in entries:
            lb.insert("end", name)

        def browse():
            for pth in filedialog.askopenfilenames(parent=dlg, filetypes=(("Programs", "*.exe"), ("All", "*.*"))):
                key = traffic_app_key(os.path.normpath(pth))
                if key not in extra:
                    extra.append(key)
                    lb.insert("end", "[exe] " + key)
                    lb.selection_set("end")

        def apply():
            idx = lb.curselection()
            if not idx:
                dlg.destroy()
                return
            listed = [entries[i][1] for i in idx if i < len(entries)]
            files = [extra[i - len(entries)] for i in idx if i >= len(entries)]
            if not messagebox.askyesno("Restrict program", fa_text('Let {0} programs connect only through "{1}"?').format(len(idx), acc.get('name') or acc['address']), parent=dlg):
                return
            for it in listed:
                if self.confirm_unguard(it, acc["id"], "", dlg):
                    it.update(tunnel=acc["id"], proxy="")
            if files:
                self.guard_set(files, acc["id"])
            self.log(f"restrict: {len(listed)} listed + {len(files)} exe -> account {str(acc['id'])[:6]}")
            self.save_soon()
            if self.core.running():
                try:
                    self.tunnel_sync()
                except Exception as e:
                    self.log(f"restrict: sync failed: {e}")
            self.view_refresh()
            self.tun_status.config(text=fa_text('Restricted: {0} programs -> {1}').format(len(idx), acc.get('name') or acc['address']))
            dlg.destroy()
        bar = ttk.Frame(frm)
        bar.pack(fill="x")
        ttk.Button(bar, text="Browse exe...", command=browse).pack(side="left")
        ttk.Button(bar, text="Restrict", command=apply).pack(side="right")
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        self._center(dlg)
        self._modal(dlg)
        return "break"

    def build_acc_toolbar(self, page):
        tools = self._acc_tools = WrapBar(page)
        tools.fill_gaps = True
        tools.pack(fill="x", pady=4)

        def drop(title, items):
            mb = ttk.Menubutton(tools.add_group(), text=title)
            m = tk.Menu(mb, tearoff=0)
            for label, cmd in items:
                m.add_command(label=label, command=cmd)
            mb["menu"] = m
            mb.pack(side="left")
            return m
        self.ovpn_fa()
        self.share_fa()
        FA_UI.setdefault("Import...", "وارد کردن...")
        FA_UI.setdefault("QR code", "کیوآر")
        drop("Add", (("Manual...", self.acc_add_manual), ("Import...", self.acc_paste_dialog),      # SZ2
                           ("Subscription...", self.acc_add_sub), ("QR code", self.qr_auto))).master.configure(style="Add.TMenubutton")   # RQ5
        mb = ttk.Menubutton(tools.add_group(), text="Test")                     # 7.5
        tm = tk.Menu(mb, tearoff=0)
        FA_UI.setdefault("Delay test", "تست تأخیر")
        FA_UI.setdefault("Speed test", "تست سرعت")
        FA_UI.setdefault("IP info", "اطلاعات آی‌پی")

        def scoped(fn):                          # SZ1: انتخاب‌شده‌ها؛ بدون انتخاب = همه
            return lambda: fn("selected" if self.acc_selected() else "all")
        for lab, fn in (("Delay test", lambda s: self.acc_test("real", s)), ("Speed test", self.acc_speed),
                        ("IP info", self.acc_info), ("Full test", self.acc_full_test)):
            tm.add_command(label=lab, command=scoped(fn))
        tm.add_command(label="Stop", command=lambda: self.acc_full_stop() if getattr(self, "_ft", None)
                       else self.acc_test_cancel())
        tm.add_separator()
        tm.add_command(label="Test settings...", command=self.acc_test_settings)
        mb["menu"] = tm
        mb.pack(side="left")
        self.acc_search_build(tools.add_group())
        # نوارهای پیشرفت ردیف جدای خودشان را دارند و فقط حین تست دیده می‌شوند؛ دکمه‌های بالا هیچ‌وقت جابه‌جا نمی‌شوند
        prog = self._acc_prog = ttk.Frame(self.test_dock)                        # TP2: پایین تب، نه زیر دکمه‌ها
        g = self._acc_prog_one = ttk.Frame(prog)                                 # تست تکی
        g2 = self._acc_prog_full = ttk.Frame(prog)                               # V5: Full test (Stop + progress + step label)
        self.test_bar = ttk.Progressbar(g, length=160, mode="determinate")
        self.test_bar.pack(side="left", padx=(0, 4))
        self.test_pct = ttk.Label(g, text="0%", width=5)
        self.test_pct.pack(side="left")
        self.test_cancel_btn = ttk.Button(g, text="Cancel", command=self.acc_test_cancel, state="disabled")
        self.test_cancel_btn.pack(side="left")
        self.ft_btn = ttk.Button(g2, text="Stop full test", command=self.acc_full_stop, state="disabled")
        self.ft_btn.pack(side="left")
        self.ft_bar = ttk.Progressbar(g2, length=160, mode="determinate", maximum=1000)
        self.ft_bar.pack(side="left", padx=4)
        self.ft_pct = ttk.Label(g2, text="0%", width=5)
        self.ft_pct.pack(side="left")
        self.ft_lbl = ttk.Label(g2, text="")
        self._ft = None                  # ft_lbl نشان داده نمی‌شود: متن در همان خط وضعیت است
        self.trep_click(self.test_bar, self.test_pct, self.ft_bar, self.ft_pct, self.ft_lbl)     # TP3

    def acc_progress_sync(self):
        """ردیف پیشرفت: حین Full test فقط نوار کلی، حین تست تکی فقط نوار همان تست، وگرنه هیچ."""
        full = bool(getattr(self, "_ft", None))
        if not (full or self._test_busy):
            self._acc_prog.grid_remove()
            return
        show, hide = ((self._acc_prog_full, self._acc_prog_one) if full
                      else (self._acc_prog_one, self._acc_prog_full))
        hide.pack_forget()
        show.pack(fill="x")
        self._acc_prog.grid(row=0, column=1, sticky="e", padx=(8, 0))

    # ---------- ماوس: کشیدن از ردیف انتخاب‌نشده = انتخاب بازه؛ کشیدن ردیف انتخاب‌شده = جابه‌جایی ----------
    _acc_drag = None

    def acc_drag_press(self, e):
        tv = self.acc_tree
        self._acc_drag = None
        if e.state & 0x0005 or tv.identify_region(e.x, e.y) in ("heading", "separator"):     # Shift/Ctrl = رفتار عادی
            return None
        row, sel = tv.identify_row(e.y), tv.selection()
        if row in self._acc_members and self.acc_sign_hit(e, row):
            tv.focus_set()
            return self.acc_toggle(row)
        self._acc_drag = {"row": row, "y": e.y, "moved": False, "mode": "move" if row and row in sel else "select"}
        tv.focus_set()
        if self._acc_drag["mode"] == "select":
            self.drag_sel.press(e)          # DS: کادر خط‌چین از همین‌جا
        if not row:
            tv.selection_set([])
            return "break"
        tv.focus(row)
        if row not in sel:
            tv.selection_set(row)
        return "break"                      # انتخاب چندتایی با شروع درگ از بین نرود

    def acc_drag_motion(self, e):
        d, tv = self._acc_drag, self.acc_tree
        if not d:
            return None
        if d["mode"] == "select":
            res = self.drag_sel.motion(e)
            d["moved"] = d["moved"] or res == "break"
            return res
        if not d["moved"] and abs(e.y - d["y"]) < 5:
            return None
        d["moved"] = True
        if e.y < 25:
            tv.yview_scroll(-1, "units")
        elif e.y > tv.winfo_height() - 10:
            tv.yview_scroll(1, "units")
        row = tv.identify_row(e.y)
        tv.configure(cursor="sb_v_double_arrow")
        if row:
            tv.focus(row)
        return "break"

    def acc_drag_release(self, e):
        d, tv = self._acc_drag, self.acc_tree
        self._acc_drag = None
        if not d:
            return None
        self.drag_sel.stop()
        tv.configure(cursor="")
        if not d["moved"]:
            if d["row"] and tv.exists(d["row"]):
                tv.selection_set(d["row"])       # کلیک ساده = فقط همان ردیف
            return None
        if d["mode"] == "move":
            self.acc_drag_drop(tv.identify_row(e.y))
        return "break"

    @staticmethod
    def acc_reorder(view, selected, target):
        """ترتیب تازه‌ی ردیف‌های دیده‌شده؛ None = بدون تغییر."""
        moved = [i for i in view if i in set(selected)]
        if not moved or target not in view or target in moved:
            return None
        down = view.index(target) > view.index(moved[0])
        rest = [i for i in view if i not in set(moved)]
        k = rest.index(target) + (1 if down else 0)
        return rest[:k] + moved + rest[k:]

    def acc_drag_drop(self, target):
        tv = self.acc_tree
        mine = next((set(m) for h, m in self._acc_members.items() if h != self.ACC_CHAIN_GROUP and target in m), None)
        if mine is None:            # سرگروه/زنجیره/فضای خالی: جابه‌جایی فقط داخل همان گروه
            return
        view = [i for i in self.acc_visible() if i in mine]
        new = self.acc_reorder(view, tv.selection(), target)
        if new is None:
            return
        with self.tstore.lock:          # ردیف‌های فیلترشده سر جای خودشان می‌مانند
            lst = self.tstore.accounts
            shown = set(view)
            slots = [n for n, a in enumerate(lst) if a["id"] in shown]
            by_id = {a["id"]: a for a in lst}
            new = [i for i in new if i in by_id]               # CH5: ردیف‌های زنجیره جابه‌جا نمی‌شوند
            for n, aid in zip(slots, new):
                lst[n] = by_id[aid]
        self.settings["acc_sort"] = ["", False]       # جابه‌جایی دستی = ترتیب دستی
        self.save_soon()
        self.acc_done("Moved")

    FA_UI.setdefault("Delete accounts", "حذف حساب‌ها")
    FA_UI.setdefault("Edit subscription...", "ویرایش اشتراک...")
    FA_UI.setdefault("Delete subscription...", "حذف اشتراک...")
    FA_UI.setdefault("Update all subscriptions", "به‌روزرسانی همه‌ی اشتراک‌ها")

    def acc_context(self, e):
        tv = self.acc_tree
        if tv.identify_region(e.x, e.y) == "heading":
            return self.acc_column_menu(e)
        row = tv.identify_row(e.y)
        if row.startswith("h:"):                                   # حساب ذخیره = منوی اشتراک خودش
            row = "g:" + row.split(":")[1]
            tv.selection_set(row)
        if row and row not in tv.selection():
            tv.selection_set(row)
        tv.focus_set()
        m = tk.Menu(self, tearoff=0)
        head = self.acc_header_focus()
        if head == self.ACC_CHAIN_GROUP:                          # AG2: سرگروه زنجیره‌ها
            m.add_command(label="New chain", command=lambda: (self.tun_nb.select(4), self.chain_new()))
            m.add_command(label="Expand / collapse all", command=self.acc_toggle_all)
            m.tk_popup(e.x_root, e.y_root)
            return
        if head:                                                  # سرگروه: کارهای کل گروه
            ids = list(self._acc_members[head])
            sid = head[2:]
            sub = self.tstore.get_sub(sid) if sid else None
            if sub:                                               # SZ11: کارهای تب Subscriptions
                m.add_command(label="Update", command=lambda: self.sub_update(False, ids=[sid]))
                m.add_command(label="Update through another account (⛓)",
                              command=lambda: self.sub_update(False, chain=True, ids=[sid]))
                m.add_command(label="Edit subscription...", command=lambda: self.sub_dialog(self.tstore.get_sub(sid)))
                m.add_command(label="Delete subscription...", command=lambda: self.sub_delete([sid]))
                if sub.get("reserve"):
                    m.add_command(label="Use now (move into accounts)", command=lambda: self.sub_reserve_set([sid], False))
                else:
                    m.add_command(label="Keep for later (no testing)", command=lambda: self.sub_reserve_set([sid], True))
                m.add_separator()
            if ids:
                for label, cmd in (("Delay test", lambda: self.acc_test("real", ids)),
                                   ("Speed test", lambda: self.acc_speed(ids)),
                                   ("IP info", lambda: self.acc_info(ids)),
                                   ("Full test", lambda: self.acc_full_test(ids))):
                    m.add_command(label=label, command=cmd)
                m.add_command(label="Share...", command=self.acc_share)
                m.add_command(label="Delete accounts", command=self.acc_delete)
                m.add_separator()
            m.add_command(label="Add subscription...", command=self.acc_add_sub)
            m.add_command(label="Update all subscriptions", command=lambda: self.sub_update(True))
            m.add_command(label="Expand / collapse all", command=self.acc_toggle_all)
            m.tk_popup(e.x_root, e.y_root)
            return
        cid = self.chain_focus_id()                              # CH5: دستورهای اکانت برای زنجیره بی‌معنی‌اند
        if cid:
            for label, cmd in (("Edit chain", self.chain_open), ("Test path", lambda c: (self.chain_open(c), self.chain_test(c))),
                               ("Delete", self.chain_delete)):
                m.add_command(label=label, command=lambda f=cmd, c=cid: f(c))
            m.add_command(label="Send to another system...", command=self.share_dialog)
            m.tk_popup(e.x_root, e.y_root)
            return
        for label, cmd in self.acc_commands():
            m.add_command(label=label, command=cmd)
        sel = self.acc_selected()                                                  # W2: برنامه‌های متصل به این اکانت
        if sel:
            att = self.acc_apps_map().get(sel[0]["id"], [])
            ap = tk.Menu(m, tearoff=0)
            for n in att[:15]:
                ap.add_command(label=n, state="disabled")
            if not att:
                ap.add_command(label="(none)", state="disabled")
            ap.add_separator()
            ap.add_command(label="Manage...", command=self.acc_programs)
            m.add_cascade(label=f"Attached programs ({len(att)})", menu=ap)
        if sel:                                                                    # RA1
            m.add_cascade(label="Rules", menu=self.account_rules_menu(m, [a["id"] for a in sel]))
            self.chain_fa()
            m.add_cascade(label="Test through chain", menu=self.via_menu(m))
        m.add_separator()
        for label, cmd in (("Delay test", lambda: self.acc_test("real", "selected")),
                           ("Speed test", lambda: self.acc_speed("selected")),
                           ("IP info", lambda: self.acc_info("selected")),
                           ("Detect location (server)...", self.acc_detect_location),
                           ("Select fastest", self.acc_select_fastest),
                           ("Remove dead (timeouts)...", self.acc_remove_dead)):
            m.add_command(label=label, command=cmd)
        m.add_separator()
        for label, cmd in (("Paste from clipboard", self.acc_paste), ("Select all", lambda: self.acc_select("all")),
                           ("Invert selection", lambda: self.acc_select("invert")),
                           ("Clear selection", lambda: self.acc_select("none")),
                           ("Expand / collapse all", self.acc_toggle_all)):
            m.add_command(label=label, command=cmd)
        m.add_separator()
        m.add_command(label="Add subscription...", command=self.acc_add_sub)
        m.add_command(label="Update all subscriptions", command=lambda: self.sub_update(True))
        m.add_command(label="Auto groups...", command=self.acc_groups)             # SZ6: گروه‌ها و Failover در یک پنجره
        m.tk_popup(e.x_root, e.y_root)

    def acc_sig(self):
        with self.tstore.lock:
            return hash((self.tstore.data.get("default_account"), json.dumps(self.tstore.accounts, sort_keys=True),
                         tuple((s["id"], s["name"]) for s in self.tstore.data["subs"]),
                         tuple((i.get("id"), i.get("tunnel", ""), i.get("name")) for i in getattr(self, "items", []))))      # W2: ستون Programs با تغییر آیتم‌ها تازه شود

    def acc_done(self, msg, save=True):
        if save and not self.tstore.save():
            msg = fa_text('Not saved! (tunnel.json)')
        self._acc_sig = self.acc_sig()
        self.acc_refresh()
        self.tun_status.config(text=msg)
        return "break"

    def acc_selected(self, everything=False):
        ids = self._acc_view if everything else self.acc_expand(self.acc_tree.selection())
        return [a for a in map(self.tstore.get_account, ids) if a]

    def acc_select(self, kind):
        tv = self.acc_tree
        rows, sel = self.acc_visible(), set(tv.selection())
        if kind == "invert":
            sel = set(self.acc_expand(tv.selection()))
        tv.selection_set(rows if kind == "all" else [r for r in rows if r not in sel and r not in self._acc_members]
                         if kind == "invert" else [])
        return "break"

    def acc_set_default(self):
        if self.acc_header_focus():
            return self.acc_toggle(self.acc_header_focus())
        sel = self.acc_selected()
        if sel:
            self.tstore.set_default(sel[0]["id"])
            self.acc_done(f"Default: {sel[0]['name']}")
        return "break"

    # ---------- 7.4: ادیت اکانت ----------
    def acc_open_dialog(self, acct=None):
        with self.tstore.lock:
            groups = sorted({a["group"] for a in self.tstore.accounts if a["group"]})
        dlg = AccountDialog(self, acct, groups)
        self._center(dlg, 680)
        self._modal(dlg)
        return dlg.result

    def acc_add_manual(self):
        res = self.acc_open_dialog(None)
        if not res:
            return
        added, skipped, _rep = self.tstore.add_accounts([res])
        self.acc_done(f"Added: {res['name']}" if added else fa_text('This account already exists (duplicate)'))

    def acc_edit(self):
        cid = self.chain_focus_id()                              # CH5
        if cid:
            self.chain_open(cid)
            return "break"
        if self.acc_header_focus():
            return self.acc_toggle(self.acc_header_focus())
        sel = self.acc_selected()
        if not sel:
            return "break"
        a = sel[0]
        if a["protocol"] in ("psiphon", "opera"):
            self.psiphon_rename(a)
            return "break"
        with self.tstore.lock:
            snap = json.loads(json.dumps(a))
        res = self.acc_open_dialog(snap)
        if not res:
            return "break"
        with self.tstore.lock:
            cur = self.tstore.get_account(a["id"])
            if cur is None:
                return "break"
            res["id"] = cur["id"]
            if account_key(res) != account_key(cur) or res["extra"] != cur["extra"]:      # سرور عوض شده: نتایج تست قدیمی بی‌اعتبارن
                res.update(delay_ms=None, last_test=0, speed_down=None, speed_up=None, exit_ip="", country="", isp="",
                           dns_info="", test_kind="", health_hist=[], via_ms=0)
                if (cur.get("geo") or {}).get("src") == "manual":
                    res["geo"] = cur["geo"]
                else:
                    res["geo"] = {}
            cur.clear()
            cur.update(res)
        self._tcfg = None                       # کانفیگ زنده باید دوباره ساخته بشه
        self.acc_done(f"Saved: {res['name']}")
        return "break"

    def acc_set_location(self):
        """T2.3: ویرایش دستی کشور (اولویت اول). خالی = پاک کردن ویرایش دستی."""
        from tkinter import simpledialog
        sel = self.acc_selected()
        if not sel:
            return "break"
        v = simpledialog.askstring("Set location", fa_text('Country code (2 letters, e.g. DE, US, NL).\nEmpty = remove the manual edit'),
                                   initialvalue=(account_geo(sel[0]) or {}).get("cc", ""), parent=self)
        if v is None:
            return "break"
        v = v.strip().upper()
        if v and v not in COUNTRIES:
            messagebox.showwarning("Set location", fa_text('Unknown country code (two letters like DE, US, NL).'), parent=self)
            return "break"
        with self.tstore.lock:
            for a in sel:
                if v:
                    a["geo"] = {"cc": v, "lat": None, "lon": None, "src": "manual", "ts": int(time.time())}
                elif (a.get("geo") or {}).get("src") == "manual":
                    a["geo"] = {}
        return self.acc_done(f"Location: {v or 'auto'} ({len(sel)})")

    def acc_detect_location(self):
        """T2.3: کشور از IP سرور اکانت. آدرس سرور به سرویس بیرونی می‌ره پس فقط با تایید کاربر."""
        sel = [a for a in self.acc_selected() if (a.get("geo") or {}).get("src") != "manual" and a.get("address") and a["protocol"] != "opera"]
        if not sel:
            self.tun_status.config(text=fa_text('No account selected for location detection'))
            return "break"
        if not messagebox.askyesno(
                "Detect location", fa_text('The server address of {0} accounts is sent to {1} to find the country (directly, not through the tunnel).\nIf you do not want your server addresses to leave: use "Info (IP)" (uses the account itself) or "Set location" by hand.\n\nContinue?').format(min(len(sel), 200), GEO_HOST),
                icon="warning", parent=self):
            return "break"
        targets = [(a["id"], a["address"]) for a in sel][:200]
        self.tun_status.config(text=f"Detect location 0/{len(targets)} ...")

        def job():
            out = []
            for aid, host in targets:
                try:
                    out.append((aid, geo_lookup_server(host)))
                except (OSError, CoreError, ValueError):
                    out.append((aid, None))
                time.sleep(0.25)
            return out

        def done(ok, res):
            if not ok:
                self.log(f"detect location failed: {mask_secret(str(res))[:150]}")
                self.tun_status.config(text=fa_text('Detect location failed'))
                return
            n = 0
            with self.tstore.lock:
                for aid, g in res:
                    a = self.tstore.get_account(aid)
                    if a is not None and g and (a.get("geo") or {}).get("src") not in ("manual", "exit"):
                        a["geo"] = g
                        n += 1
            self.acc_done(f"Location detected: {n}/{len(res)}")
        self.run_bg(job, done)
        return "break"

    def acc_map(self, win):
        """T3: نقشه‌ی آفلاین اکانت‌ها (مرزها از sm_data\\world.json؛ نبود = فقط شبکه). کلیک = انتخاب در جدول."""
        land = world_rings(os.path.join(SM_DIR, "world.json"))      # T3.1: world.json (اگر باشد) وگرنه بلوب داخل کد
        land = [r for r in land if isinstance(r, list) and len(r) >= 3]
        try:
            bbox = [(min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r)) for r in land]
        except (TypeError, IndexError, ValueError):
            land, bbox = [], []
        groups, lost, state = {}, [], {"sig": None}
        themes = {"dark": {"bg": "#10222f", "grid": "#1c3647", "land": "#2f4f4a", "edge": "#5d8078", "dot": "#10222f", "act": "white"},
                  "light": {"bg": "#e6eff6", "grid": "#d0dde8", "land": "#c8d6c3", "edge": "#8fa58f", "dot": "#ffffff", "act": "#1d6fb8"}}
        pref = {"light": bool(self.settings.get("map_light")), "pulse": bool(self.settings.get("map_pulse", True))}
        pulse_r, pulse = (11, 12, 13, 14, 15, 14, 13, 12), {"i": 0}

        def th():
            return themes["light" if pref["light"] else "dark"]
        bar = ttk.Frame(win)                 # win = صفحه‌ی تب Map در Tunnel (قبلا پنجره‌ی جدا)
        bar.pack(fill="x")
        show = ttk.Combobox(bar, values=("All", "Selected"), state="readonly", width=10)
        show.set("All")
        show.pack(side="left", padx=4, pady=3)
        v_light, v_pulse = tk.BooleanVar(value=pref["light"]), tk.BooleanVar(value=pref["pulse"])
        ttk.Checkbutton(bar, text="Light", variable=v_light, command=lambda: set_pref()).pack(side="left", padx=2)
        ttk.Checkbutton(bar, text="Pulse", variable=v_pulse, command=lambda: set_pref()).pack(side="left", padx=2)
        v_dest = self._map_dest_var = tk.BooleanVar(value=bool(self.settings.get("map_dest_geo")))

        def set_dest():
            if v_dest.get() and not self.settings.get("map_dest_geo"):
                if not messagebox.askyesno("Map", fa_text('To show the destination country flag on direct lines, the IP addresses your direct connections go to are sent to {0}. Nothing is saved to disk.\n\nContinue?').format(GEO_HOST), icon="warning", parent=self):
                    v_dest.set(False)
            self.settings["map_dest_geo"] = v_dest.get()
            self.save_soon()
        ttk.Checkbutton(bar, text="Destination flags", variable=v_dest, command=set_dest).pack(side="left", padx=2)
        v_me = tk.BooleanVar(value=self.settings.get("geo_me_consent") is True)

        def set_me():                                    # GE1: تنها راه عوض کردن جواب «نه»/«بله»
            if v_me.get():
                self.settings["geo_me_consent"] = None
                v_me.set(self.geo_me_consent())
                state.update(path=None, sig=None)
            else:
                self.settings["geo_me_consent"] = False
                self.save_soon()
        ttk.Checkbutton(bar, text="My location", variable=v_me, command=set_me).pack(side="left", padx=2)
        ttk.Button(bar, text="Reset view", command=lambda: reset()).pack(side="left", padx=4)
        me_note = ttk.Label(bar, foreground="#b0502a")
        me_note.pack(side="left", padx=4)
        title_lbl = ttk.Label(bar)
        title_lbl.pack(side="left", padx=8)

        def load():
            sel = set(self.acc_tree.selection())
            with self.tstore.lock:
                default = self.tstore.data.get("default_account")
                accts = [dict(a) for a in self.tstore.accounts]
                me = dict(self.tstore.data.get("geo_me") or {})
                chains = [(c.get("id"), list(c.get("hops") or []), c.get("delay_ms"), c.get("fail_hop"))
                          for c in self.tstore.data.get("chains") or []]
            routes = sorted(str(self.tunnel_ref(it)) for it in self.items)      # تغییر مسیر برنامه‌ها = رسم دوباره (CH9/MP16)
            sig = (show.get(), default, sel, me, self.geo_me_reveal, chains, routes,
                   [(a["id"], a.get("delay_ms"), account_geo(a)) for a in accts])
            if sig == state["sig"]:
                return False
            state.update(sig=sig, sel=sel, default=default, me=me)
            groups.clear()
            lost.clear()
            for a in accts:
                if (a.get("delay_ms") or 0) <= 0:          # فقط اکانت‌های دارای پینگ/دیلی (مرده و تست‌نشده نمایش داده نمی‌شوند)
                    continue
                g = account_geo(a)
                if not g:
                    lost.append(a["id"])
                elif show.get() == "All" or a["id"] in sel:
                    groups.setdefault(g["cc"], (g["lat"], g["lon"], []))[2].append(a)
            title_lbl.config(text=f"unlocated: {len(lost)}" + ("" if land else "  -  world.json not found"))
            detect.config(text=f"Detect unlocated ({len(lost)})")
            detect.state(["!disabled"] if lost else ["disabled"])
            return True

        def detect_lost():
            self.acc_reveal(lost)
            self.acc_tree.selection_set([i for i in lost if self.acc_tree.exists(i)])
            self.acc_detect_location()
        detect = ttk.Button(bar, command=detect_lost)
        detect.pack(side="left", padx=4)
        ttk.Label(bar, text=fa_text('Green <500ms | Yellow <1500 | Red: slow | Bigger flag: better ping | White ring: active | Blue: selected')).pack(side="right", padx=6)
        cv = tk.Canvas(win, bg=th()["bg"], highlightthickness=0)
        cv.pack(fill="both", expand=True)
        try:
            mv = [float(v) for v in self.settings.get("map_view", [1.0, 0.0, 0.0])][:3]
            if len(mv) != 3:
                raise ValueError(mv)
        except (TypeError, ValueError):
            mv = [1.0, 0.0, 0.0]
        view = {"z": min(12.0, max(1.0, mv[0])), "x": mv[1], "y": mv[2], "drag": None}      # زوم/جابه‌جایی نشست قبل

        def xy(lon, lat):
            k, span = scale(), scale() * 360        # نقشه از چپ و راست تکرار می‌شود: نزدیک‌ترین نسخه به وسط صفحه
            return (cv.winfo_width() / 2 + (lon * k + view["x"] + span / 2) % span - span / 2,
                    cv.winfo_height() / 2 - lat * k + view["y"])

        def scale():                                # در زوم ۱ هم کل کادر پر است
            return max(cv.winfo_width() / 360, cv.winfo_height() / 180, 0.01) * view["z"]

        def clamp():                                # چپ/راست بی‌انتها؛ بالا/پایین تا لبه‌ی نقشه
            span, room = scale() * 360, max(0.0, (scale() * 180 - cv.winfo_height()) / 2)
            view["x"] = (view["x"] + span / 2) % span - span / 2
            view["y"] = min(room, max(-room, view["y"]))

        def draw(_e=None):
            cv.delete("all")
            w, h = cv.winfo_width(), cv.winfo_height()
            clamp()
            k = scale()
            span, mx = 360 * k, w / 2                   # mx: حاشیه‌ی بیرون صفحه تا هنگام کشیدن جای خالی نیفتد
            ox, oy = w / 2 + view["x"], h / 2 + view["y"]
            copies = [ox + n * span for n in (-2, -1, 0, 1, 2)]
            for base in copies:
                for lon in range(-180, 180, 30):
                    x = base + lon * k
                    if -mx <= x <= w + mx:
                        cv.create_line(x, oy - 90 * k, x, oy + 90 * k, fill=th()["grid"])
            for lat in range(-90, 91, 30):
                cv.create_line(-mx, oy - lat * k, w + mx, oy - lat * k, fill=th()["grid"])
            for base in copies:
                for ring, (x0, y0, x1, y1) in zip(land, bbox):          # T3.4: حلقه‌های خارج از صفحه رسم نمی‌شوند
                    if base + x1 * k < -mx or base + x0 * k > w + mx or oy - y0 * k < 0 or oy - y1 * k > h:
                        continue
                    cv.create_polygon([c for lon, lat in ring for c in (base + lon * k, oy - lat * k)],
                                      fill=th()["land"], outline=th()["edge"])
            for cc, (lat, lon, accs) in groups.items():
                ds = [a["delay_ms"] for a in accs]          # همه‌ی اکانت‌های روی نقشه دیلی دارند
                best = min(ds)
                color = "#3ecf6a" if best < 500 else "#f0c040" if best < 1500 else "#e25555"
                x, y = xy(lon, lat)
                if not -20 <= x <= w + 20 or not -20 <= y <= h + 20:
                    continue
                active = any(a["id"] == state["default"] for a in accs)
                if any(a["id"] in state["sel"] for a in accs):
                    cv.create_oval(x - 14, y - 14, x + 14, y + 14, outline="#4fc3ff", width=2)
                if active:      # حلقه‌ی پالس‌دار (pulse_tick)
                    cv.create_oval(x - 11, y - 11, x + 11, y + 11, outline=th()["act"], width=1, tags="pulse")
                cv.create_oval(x - 9, y - 9, x + 9, y + 9, fill=color, outline=th()["act"] if active else th()["dot"],
                               width=3 if active else 1, tags=("dot", cc))
                cv.create_text(x, y, text=str(len(accs)), font=("Segoe UI", 8, "bold"), tags=("dot", cc))
            mp = geo_me_point(state.get("me"))          # P4: نشانگر «You» (موقعیت واقعی خود سیستم)
            if mp:
                x, y = xy(mp[1], mp[0])
                if -20 <= x <= w + 20 and -20 <= y <= h + 20:
                    cv.create_polygon(x, y - 12, x + 12, y, x, y + 12, x - 12, y, fill="#b46bff", outline="white", width=2, tags=("me",))
                    mcc = (state.get("me") or {}).get("cc")       # پرچم کشوری که الان در آن هستم
                    flag = self.tdash_flag(mcc, 30) if mcc in COUNTRIES else None
                    if flag:
                        cv.create_image(x, y - 15, image=flag, anchor="s", tags=("me",))
                    cv.create_text(x, y + 23, text="You", fill="#5a2a99" if pref["light"] else "#e6d4ff",
                                   font=("Segoe UI", 8, "bold"), tags=("me",))
            if state.get("fx"):                        # MP1: قوس‌های متحرک (158b)
                state["fx"].redraw()

        def cc_at():
            tags = mapfx_tags_under(cv, "dot")          # حتی اگر خط ترافیک روی نقطه باشد
            return tags[1] if len(tags) > 1 else ""

        def me_hit():
            return bool(mapfx_tags_under(cv, "me"))

        def hover(e):
            cv.delete("tip")
            cc = cc_at()
            if not cc:
                if me_hit():
                    t = cv.create_text(e.x + 14, e.y + 14, anchor="nw", text=self.geo_me_text(state.get("me")), fill="black", tags="tip")
                    cv.tag_raise(t, cv.create_rectangle(cv.bbox(t), fill="#fffbe6", tags="tip"))
                return
            accs = groups[cc][2]
            text = f"{COUNTRIES[cc][0]} ({cc})\n" + "\n".join(
                f"{a.get('name') or a.get('address')}  {a.get('protocol')}  {a.get('delay_ms') or '--'} ms" for a in accs[:8])
            t = cv.create_text(e.x + 14, e.y + 14, anchor="nw", text=text, fill="black", tags="tip")
            cv.tag_raise(t, cv.create_rectangle(cv.bbox(t), fill="#fffbe6", tags="tip"))

        def press(e):
            view["drag"] = (e.x, e.y)
            view["moved"] = 0
            cc = cc_at()
            view["click"] = (e.x, e.y, cc) if cc else None                     # MP16
            if cc:
                self.acc_reveal(a["id"] for a in groups[cc][2])
                ids = [a["id"] for a in groups[cc][2] if self.acc_tree.exists(a["id"])]
                self.acc_tree.selection_set(ids)
                if ids:
                    self.acc_tree.see(ids[0])

        def drag(e):
            if view["drag"]:
                dx, dy = e.x - view["drag"][0], e.y - view["drag"][1]
                before = view["y"]
                view["x"] += dx
                view["y"] += dy
                clamp()
                dy = view["y"] - before
                view["drag"] = (e.x, e.y)
                view["moved"] += abs(dx) + abs(dy)
                cv.delete("tip")
                if view["moved"] > cv.winfo_width() / 4:    # کشیدن طولانی: بخش بعدی نقشه رسم شود
                    view["moved"] = 0
                    draw()
                else:
                    cv.move("all", dx, dy)        # T3.4: جابه‌جایی ارزان؛ رسم کامل بعد از رها کردن

        def release(e=None):
            if view["drag"]:
                view["drag"] = None
                draw()
            hit, view["click"] = view.get("click"), None
            if hit and e is not None and abs(e.x - hit[0]) + abs(e.y - hit[1]) < 5 and hit[2] in groups:
                self.map_flag_menu(hit[2], groups[hit[2]][2], e.x_root, e.y_root)     # MP16: کلیک (نه کشیدن)

        def zoom(e):
            f = 1.25 if e.delta > 0 else 0.8
            z = min(12.0, max(1.0, view["z"] * f))
            f = z / view["z"]
            cx, cy = e.x - cv.winfo_width() / 2, e.y - cv.winfo_height() / 2
            view.update(z=z, x=cx - (cx - view["x"]) * f, y=cy - (cy - view["y"]) * f)
            draw()

        def reset(_e=None):
            view.update(z=1.0, x=0.0, y=0.0)
            draw()
        def me_menu(e):
            pop = tk.Menu(win, tearoff=False)
            pop.add_command(label="Show full IP in tooltip...", command=lambda: self.geo_me_reveal_ask() and state.update(sig=None))
            pop.add_command(label="Hide full IP", command=lambda: (setattr(self, "geo_me_reveal", False), state.update(sig=None)))
            pop.add_separator()
            pop.add_command(label="Forget my location", command=lambda: (self.geo_me_forget(), state.update(sig=None)))
            pop.tk_popup(e.x_root, e.y_root)

        def menu(e):
            cc = cc_at()
            if not cc:
                if me_hit():
                    me_menu(e)
                return
            pop = tk.Menu(win, tearoff=False)
            for a in groups[cc][2][:20]:
                sub = tk.Menu(pop, tearoff=False)
                for label, act in (("Use", self.acc_set_default), ("Test", lambda: self.acc_test("real", "selected")),
                                   ("Set location...", self.acc_set_location)):
                    def run(aid=a["id"], act=act):
                        self.acc_reveal([aid])
                        if self.acc_tree.exists(aid):      # ردیف ممکنه با فیلتر جدول مخفی باشه
                            self.acc_tree.selection_set(aid)
                            act()
                    sub.add_command(label=label, command=run)
                pop.add_cascade(label=a.get("name") or a.get("address"), menu=sub)
            pop.tk_popup(e.x_root, e.y_root)

        def set_pref():
            pref.update(light=v_light.get(), pulse=v_pulse.get())
            cv.config(bg=th()["bg"])
            draw()

        def pulse_tick():
            """T3.2: پالس نقطه‌ی اکانت فعال؛ فقط وقتی پنجره دیده می‌شود و Pulse روشن است (بیکار = تایمر کند 1 ثانیه)."""
            if not win.winfo_exists():
                return
            ids = cv.find_withtag("pulse") if pref["pulse"] and win.winfo_ismapped() else ()
            if ids:
                x0, y0, x1, y1 = cv.coords(ids[0])
                cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, pulse_r[pulse["i"] % len(pulse_r)]
                pulse["i"] += 1
                cv.coords(ids[0], cx - r, cy - r, cx + r, cy + r)
            win.after(120 if ids else 1000, pulse_tick)

        def closing(e):
            if e.widget is win:       # ماندگاری زوم/جابه‌جایی و تم بین نشست‌ها
                self.settings.update(map_light=pref["light"], map_pulse=pref["pulse"],
                                     map_view=[round(view["z"], 3), round(view["x"], 1), round(view["y"], 1)])
                try:
                    self.save_soon()
                except tk.TclError:       # کل برنامه دارد بسته می‌شود
                    pass

        def me_auto():
            """کاملا خودکار: با باز شدن نقشه، با عوض شدن وضعیت مسیر مستقیم (هسته روشن/خاموش، Lockdown) و در صورت نبودن موقعیت هر 60 ثانیه موقعیت خود را می‌گیرد."""
            ok, why = self.geo_me_path()
            me_note.config(text="" if ok else why)
            sig = (ok, bool(self.core.running()))
            first = state.get("path") is None
            changed = sig != state.get("path")
            state["path"] = sig
            if not ok:
                return
            if self.settings.get("geo_me_consent") is None:       # فقط یک بار؛ جواب ذخیره می‌شود
                v_me.set(self.geo_me_consent())
            if self.settings.get("geo_me_consent") is not True:
                return
            now = time.time()
            if changed or (not (state.get("me") or {}).get("cc") and now - state.get("me_try", 0) > 60):
                state["me_try"] = now
                self.geo_me_detect(force=changed and not first, done=lambda: state.update(sig=None))

        def refresh():
            if not win.winfo_exists():
                return
            if win.winfo_ismapped():          # فقط وقتی تب Map دیده می‌شود (بیکار = CPU صفر)
                me_auto()
                if load():
                    draw()
            win.after(1000, refresh)
        cv.bind("<Configure>", draw)
        cv.bind("<ButtonRelease-1>", release)
        win.bind("<Destroy>", closing)
        win.bind("<Unmap>", closing)          # ذخیره‌ی زوم/تم وقتی از تب خارج می‌شوی
        cv.bind("<Motion>", hover)
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", drag)
        cv.bind("<MouseWheel>", zoom)
        cv.bind("<Double-Button-1>", reset)
        cv.bind("<Button-3>", menu)
        state["fx"] = MapArcs(self, cv, win, xy, lambda: groups, lambda: state.get("me"), lambda: th()["bg"])
        state["fx"].dragging = lambda: bool(view["drag"])
        refresh()
        pulse_tick()
        return win

    # ---------- MP16: کلیک روی پرچم نقشه -> بردن یک برنامه به VPN همان کشور ----------
    def map_flag_menu(self, cc, accs, x_root, y_root):
        for k, v in {"Auto (best in this country)": "خودکار (بهترین همین کشور)", "Direct (no VPN)": "مستقیم (بدون VPN)",
                     "(no programs)": "(برنامه‌ای نیست)"}.items():
            FA_UI.setdefault(k, v)
        old = getattr(self, "_map_pop", None)
        if old is not None:
            old.destroy()                                  # زیرمنوها هم پاک می‌شوند
        pop = self._map_pop = tk.Menu(self, tearoff=False)
        accs = accs[:20]
        ids = {a["id"] for a in accs}
        auto = group_ref({"id": "geo-" + cc})
        pop.add_command(label=f"{COUNTRIES[cc][0]} ({cc})", state="disabled")
        pop.add_separator()
        if not self.items:
            pop.add_command(label="(no programs)", state="disabled")
        for it in self.items:
            ref = self.tunnel_ref(it)
            sub = tk.Menu(pop, tearoff=False)

            def add(label, on, target, sub=sub, iid=it["id"]):
                sub.add_command(label=("\u2713 " if on else "    ") + label,
                                command=lambda: self.map_route(iid, target, cc, sorted(ids)))
            for a in accs:
                add(str(a.get("name") or a.get("address") or "?"), ref == a["id"], a["id"])
            if len(accs) > 1:
                add(fa_text("Auto (best in this country)"), ref == auto, auto)
            sub.add_separator()
            add(fa_text("Direct (no VPN)"), not ref, "off")
            mark = "\u2713 " if ref in ids or ref == auto else "    "
            pop.add_cascade(label=mark + str(it.get("name") or "?"), menu=sub)
        try:
            pop.tk_popup(x_root, y_root)
        finally:
            pop.grab_release()

    def map_route(self, iid, ref, cc, ids):
        it = self.get(iid)
        if not it:
            return
        if ref == group_ref({"id": "geo-" + cc}):          # گروه Auto همان کشور (ساخته/به‌روز می‌شود)
            with self.tstore.lock:
                groups = self.tstore.data.setdefault("groups", [])
                g = next((x for x in groups if isinstance(x, dict) and x.get("id") == "geo-" + cc), None)
                if g is None:
                    g = {"id": "geo-" + cc, "name": COUNTRIES[cc][0], "source": "", "members": [],
                         "interval_s": GROUP_DEFAULTS["interval_s"], "tolerance_ms": GROUP_DEFAULTS["tolerance_ms"],
                         "url": GROUP_DEFAULTS["url"]}
                    groups.append(g)
                g["members"] = list(ids)
            self.tstore.save()
        self.set_row_tunnel(lambda _it: ref, items=[it])
        self.update_rows()

    def acc_dblclick(self, e):
        if self.acc_tree.identify_region(e.x, e.y) in ("cell", "tree"):
            row = self.acc_tree.identify_row(e.y)
            if row in self._acc_members:                 # روی + / − کلیک اول کافی است
                return "break" if self.acc_sign_hit(e, row) else self.acc_toggle(row)
            self.after_idle(self.acc_edit)
            return "break"

    # ---------- 7.5: تست اکانت‌ها ----------
    def test_cfg(self, key):
        v = (self.tstore.data.get("settings") or {}).get(key)
        return TEST_DEFAULTS[key] if v in (None, "") else v

    def acc_scope(self, scope):
        if isinstance(scope, (list, tuple, set)):                 # لیست id اکانت‌ها (مثلا همه‌ی اکانت‌های یک اشتراک)
            return [a for a in (self.tstore.get_account(i) for i in scope) if a]
        if scope == "selected":
            return self.acc_selected()
        if scope == "view":
            return self.acc_selected(True)
        with self.tstore.lock:
            return list(self.tstore.accounts)

    def acc_test(self, kind, scope):
        """kind: tcp | real؛ scope: selected | view | all. همه‌ی کار توی thread پس‌زمینه؛ نتیجه‌ها یکی‌یکی توی UI میان."""
        if self._test_busy:
            self.tun_status.config(text=fa_text('A test is already running (press Cancel or wait)'))
            return "break"
        accts = self.acc_scope(scope)
        if not accts:
            self.tun_status.config(text=fa_text('No account selected for testing'))
            return "break"
        skipped_udp = 0
        if kind == "tcp":
            keep = [a for a in accts if a["protocol"] not in UDP_PROTOCOLS]
            skipped_udp, accts = len(accts) - len(keep), keep
            if not accts:
                self.tun_status.config(text=fa_text('TCP ping is meaningless for Hysteria2/TUIC/WireGuard (UDP); use Real delay'))
                return "break"
        targets = [{"id": a["id"], "name": a["name"], "address": a["address"], "port": a["port"],
                    "was_ok": (a.get("delay_ms") or 0) > 0 or any(health_samples(a)),
                    "ps": a["protocol"] == "psiphon",
                    "ovpn": a["extra"].get("ovpn") if a["protocol"] == "openvpn" else None} for a in accts]
        url, tmo = self.test_cfg("test_url"), int(self.test_cfg("test_timeout_ms"))
        tcp_tmo = int(self.test_cfg("tcp_timeout_ms")) / 1000.0
        workers = TCP_PING_WORKERS if kind == "tcp" else max(1, int(self.test_cfg("test_concurrency")))
        self._test_busy = True
        self._test_cancel.clear()
        self._test_stat = {"kind": kind, "n": len(targets), "done": 0, "ok": 0, "bad": 0, "udp": skipped_udp}
        self.test_bar.config(maximum=len(targets), value=0)
        self.test_cancel_btn.state(["!disabled"])
        self.acc_progress_sync()
        self.tun_status.config(text=f"Testing 0/{len(targets)} ...")

        def job():
            tags = skipped = clash = None
            # سایفون: هر اکانت یک هسته‌ی سنگین است؛ بعد از بقیه و دسته‌دسته تست می‌شود
            ps = [t for t in targets if t["ps"]] if kind == "real" else []
            rest = [t for t in targets if not t["ps"]] if ps else targets
            if kind == "real" and any(t["ovpn"] is None for t in rest):
                tags, skipped, clash = self.test_core_ready()
            ovpn_slots = threading.Semaphore(6)      # VG6a: هر تست OpenVPN یک پروسه است

            def probe(t, factor):                    # factor = ضریب مهلت (تلاش دوم دو برابر)
                if kind == "tcp":
                    return tcp_ping(t["address"], t["port"], tcp_tmo * factor)
                if t["ovpn"] is not None:            # OV4: sing-box موقت و عبور واقعی از تونل
                    with ovpn_slots:
                        ms = ovpn_probe(t["ovpn"], t["id"], self._test_cancel)
                    if ms <= 0:
                        raise CoreError("timeout")
                    return ms
                tag = tags.get(t["id"])
                if not tag:
                    raise UnsupportedAccount(skipped.get(t["id"], "unsupported"))
                ms = clash.delay(tag, url, min(tmo * factor, 60000))
                if ms <= 0:
                    raise CoreError("timeout")
                return ms

            def lost():                              # هسته‌ی تست وسط کار از دست رفته؟
                tc = self.tcore
                return kind == "real" and (tc is None or not tc.running() or tc.clash is not clash)

            def one(t):
                for factor in (1, 2):
                    try:
                        return probe(t, factor)
                    except UnsupportedAccount:
                        raise
                    except Exception:
                        if t["ovpn"] is None and lost():
                            raise TestAborted()
                        # اکانتی که قبلا سالم بوده با یک شکست «مرده» نمی‌شود: یک تلاش دیگر با مهلت بیشتر
                        if factor == 2 or not t["was_ok"] or self._test_cancel.is_set():
                            raise

            def res(t, ok, val):
                self._bgq.put((self.acc_test_result, (True, (kind, t["id"], ok, val))))
            count = run_parallel(rest, one, workers, self._test_cancel, res)
            # اگر هسته‌ی زنده همه‌ی جاها را گرفته باشد، تک‌تک تست می‌شود و یکی از اتصال‌ها موقتا متوقف می‌شود
            free = max(1, min(PSIPHON_TEST_BATCH, PSIPHON_MAX_PROCS - psiphon_running(exclude="probe")))
            for i in range(0, len(ps), free):
                if self._test_cancel.is_set():
                    break
                batch = ps[i:i + free]
                tags, skipped, clash = self.test_core_ready(need=[t["id"] for t in batch])
                count += run_parallel(batch, one, len(batch), self._test_cancel, res)
            return count
        self.run_bg(job, self.acc_test_done)
        return "break"

    def acc_full_test(self, scope):
        """آیتم 6: TCP ping -> Real delay -> Info (IP/لوکیشن) -> Speed، پشت‌سر هم؛ Cancel کل زنجیره را قطع می‌کند."""
        if self._test_busy:
            self.tun_status.config(text=fa_text('A test is already running (press Cancel or wait)'))
            return "break"
        if not self.acc_scope(scope):
            self.tun_status.config(text=fa_text('No account selected for testing'))
            return "break"
        if getattr(self, "_ft", None):                                       # V5: یک Full test در جریان است
            self.tun_status.config(text="Full test is already running (press Stop full test first)")
            return "break"
        scoped = self.acc_scope(scope)
        steps = [("TCP ping", lambda: self.acc_test("tcp", scope)),
                 ("Delay", lambda: self.acc_test("real", scope)),
                 ("Info/IP/Location", lambda: self.acc_info(scope)),
                 ("Speed", lambda: self.acc_speed(scope))]
        ft = self._ft = {"i": 0, "n": len(steps), "names": [s[0] for s in steps], "stop": False,       # V5
                         "ids": [a["id"] for a in scoped], "t0": time.time()}
        self.log(f"full test: {scope} ({len(ft['ids'])} accounts)")
        self.ft_btn.state(["!disabled"])
        self.ft_bar["value"] = 0
        self.acc_progress_sync()
        self.ft_tick()

        def finish(i):
            stopped = i < len(steps)
            with self.tstore.lock:
                accs = [a for a in (self.tstore.get_account(x) for x in ft["ids"]) if a]
                ok = sum(1 for a in accs if (a.get("delay_ms") or 0) > 0 and a.get("test_kind") != "tcp")
                dead = len(accs) - ok                     # فقط TCP ping موفق = سالم حساب نمی‌شود
            took = int(time.time() - ft["t0"])
            if stopped:
                msg = f"Full test stopped at step {i + 1}/{len(steps)} ({ft['names'][i]}) · OK {ok} · Dead {dead} · {took}s"
            else:
                msg = f"Full test finished: {ok} OK · {dead} dead of {len(accs)} · {took}s"
            self._ft = None
            self.ft_btn.state(["disabled"])
            self.ft_bar["value"] = 0 if stopped else 1000
            self.ft_lbl.config(text=msg)
            self.acc_progress_sync()
            self.tun_status.config(text=msg)
            self.log(msg)
            self.toast(msg)
            self.mini_ctl_update_safe()

        def run(i):
            if self._ft is not ft:
                return
            if i >= len(steps) or ft["stop"] or self._test_cancel.is_set():
                finish(i)
                return
            ft["i"] = i
            self._test_cancel.clear()
            steps[i][1]()
            self.after(500, lambda: wait(i))

        def wait(i):
            if self._ft is not ft:
                return
            if self._test_busy:
                self.after(500, lambda: wait(i))
                return
            if ft["stop"] or self._test_cancel.is_set():           # کاربر وسط مرحله Cancel زد
                finish(i)
                return
            run(i + 1)
        self.mini_ctl_update_safe()
        run(0)
        return "break"

    def acc_full_stop(self):
        """V5: Full test stop now; the running step ends and no later step starts."""
        ft = getattr(self, "_ft", None)
        if not ft:
            return "break"
        ft["stop"] = True
        self._test_cancel.set()
        self.ft_btn.state(["disabled"])
        self.tun_status.config(text="Stopping full test ...")
        return "break"

    def ft_tick(self):
        """V5: label + overall progress bar, only while a Full test runs (idle = no timer)."""
        ft = getattr(self, "_ft", None)
        if not ft:
            return
        st = getattr(self, "_test_stat", None) or {}
        busy = bool(self._test_busy)
        done, total = (st.get("done", 0), st.get("n", 0)) if busy else (0, 0)
        frac = (ft["i"] + (done / total if total else 0.0)) / max(1, ft["n"])
        try:
            self.ft_bar["value"] = int(min(1.0, frac) * 1000)
            self.ft_lbl.config(text=f"Full test: step {ft['i'] + 1}/{ft['n']} · {ft['names'][ft['i']]}"
                                    + (f" · {done}/{total}" if total else " ..."))
        except tk.TclError:
            return
        self.after(400, self.ft_tick)

    def acc_test_result(self, ok, payload):                  # thread اصلی
        kind, aid, good, val = payload
        st = self._test_stat
        if isinstance(val, TestAborted):            # نتیجه‌ای نداریم: وضعیت قبلی اکانت دست نمی‌خورد
            st["done"] = st.get("done", 0) + 1
            st["aborted"] = st.get("aborted", 0) + 1
            self.test_bar["value"] = st["done"]
            return
        with self.tstore.lock:
            a = self.tstore.get_account(aid)
            if a is not None:
                ready = os.path.isfile(xray_exe_path())
                picked = core_pref_apply(a, (self.tstore.data.get("settings") or {}).get("core_pref"), ready)   # کومبوی هسته
                if kind == "real":                                    # 7.4: هسته‌ی استفاده‌شده
                    try:
                        used = resolve_core(picked, ready)
                    except UnsupportedAccount:
                        used = ""
                    if good and used != a.get("core_used", ""):
                        a["health_hist"] = []          # شکست‌های قبلی مال هسته‌ی دیگر بود؛ «ناپایدار» حساب نشود
                        a["core_used"] = used
                hist = list(a.get("health_hist") or [])
                apply_test_result(a, kind, val if good else 0)
                if not good and isinstance(val, UnsupportedAccount):
                    a["health_hist"] = hist            # تست اصلا اجرا نشده
                if good:
                    self.acc_msg.pop(aid, None)
                else:
                    self.acc_msg[aid], detail = self.fail_info(aid, val)
                    if kind == "real":
                        self.log(f"delay test failed ({a['name']}): {detail}")
                        if aid in self.__dict__.get("_flipping", ()):      # 7.3: هسته‌ی دوم هم جواب نداد
                            a.pop("core_learned", None)
                        else:
                            other = core_flip(a, ready, detail) if picked is a else ""   # انتخاب کلی: امتحان هسته‌ی دیگر بی‌اثر است
                            if other:
                                a["core_learned"] = other
                                a["health_hist"] = hist        # تلاش اول در سابقه‌ی سلامت حساب نمی‌شود
                                self.__dict__.setdefault("_flip_queue", []).append(aid)
                                self.log(f"delay test failed ({a['name']}): retrying once with {other}")
        st["done"] = st.get("done", 0) + 1
        st["ok" if good else "bad"] = st.get("ok" if good else "bad", 0) + 1
        self.test_bar["value"] = st["done"]
        self.tun_status.config(text=f"Testing {st['done']}/{st['n']}   OK {st['ok']} · Dead {st['bad']}")
        if not getattr(self, "_acc_refresh_pending", False):
            self._acc_refresh_pending = True
            self.after(self._acc_gap, self._acc_refresh_later)

    _acc_gap = 400

    def _acc_refresh_later(self):
        self._acc_refresh_pending = False
        txt = self.tun_status.cget("text")               # پیام نهایی (Done/Cancelled) پاک نشه
        t0 = time.monotonic()
        self.acc_refresh()
        self._acc_gap = int(min(15000, max(400, (time.monotonic() - t0) * 15000)))     # جدول بزرگ = تازه‌سازی کمتر
        self.tun_status.config(text=txt)

    def acc_test_done(self, ok, res):
        self._test_busy = False
        self.psiphon_test_release()
        self.test_cancel_btn.state(["disabled"])
        self.acc_progress_sync()
        self._tcore_last = time.time()
        self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
        st = self._test_stat
        flip = self.__dict__.pop("_flip_queue", [])
        self._flipping = set()
        if not ok:
            self.log(f"test failed: {type(res).__name__}: {mask_secret(str(res))}")
            self.test_bar["value"] = 0
            self.tstore.save()
            self.acc_done(fa_text('The test did not run'), save=False)
            messagebox.showerror("Test", mask_secret(str(res)), parent=self)
            return
        cancelled = self._test_cancel.is_set() and st.get("done", 0) < st.get("n", 0)
        extra = fa_text(' · UDP rejected {0}').format(st['udp']) if st.get("udp") else ""
        if st.get("aborted"):
            extra += fa_text(' · not tested (test core restarted) {0}').format(st['aborted'])
            self.log(f"test: core restarted during the run, {st['aborted']} accounts not tested")
        best = fastest_account(self.acc_selected(True))
        tail = f" · fastest {best['delay_ms']} ms ({best['name']})" if best else ""
        self.acc_done(f"{'Cancelled' if cancelled else 'Done'}: {st['done']}/{st['n']} · OK {st['ok']} · Dead {st['bad']}{extra}{tail}")
        if flip:
            self._tcfg = None                       # کانفیگ زنده هم با هسته‌ی تازه ساخته شود
            if cancelled:
                with self.tstore.lock:
                    for a in filter(None, map(self.tstore.get_account, flip)):
                        a.pop("core_learned", None)
            else:
                self._flipping = set(flip)
                self.acc_test("real", flip)          # 7.3: فقط یک بار

    def acc_test_cancel(self):
        if self._test_busy:
            self._test_cancel.set()
            self.tun_status.config(text=fa_text('Cancelling (running tests will finish)...'))

