    # ---------- CH4..CH7: تب Chain (اتصال زنجیره‌ای) ----------
    CHAIN_HINT = "Traffic goes: you -> hop 1 -> ... -> last hop -> internet. The exit IP is the last hop."

    def chain_fa(self):
        for en, fa in (
                ("Chain", "زنجیره"), ("Chain: {0}", "زنجیره: {0}"), ("(chain missing)", "(زنجیره پیدا نشد)"),
                ("Chain name:", "نام زنجیره:"), ("Hop {0}:", "حلقه‌ی {0}:"), ("Path", "مسیر"), ("Delay", "تأخیر"), ("Name", "نام"),
                ("New", "جدید"), ("Save", "ذخیره"), ("Delete", "حذف"), ("Test path", "تست مرحله‌ای"),
                ("Edit chain", "ویرایش زنجیره"),
                (self.CHAIN_HINT, "مسیر ترافیک: شما ← حلقه‌ی ۱ ← ... ← حلقه‌ی آخر ← اینترنت. آی‌پی خروجی همان حلقه‌ی آخر است."),
                ("Broken", "خراب"), ("Chain not found", "زنجیره پیدا نشد"),
                ("A chain needs 2 to 4 accounts", "زنجیره ۲ تا ۴ اکانت لازم دارد"),
                ("Chains and groups cannot be a hop of a chain", "زنجیره و گروه نمی‌توانند حلقه‌ی زنجیره باشند"),
                ("An account cannot be used twice in a chain", "یک اکانت دو بار در زنجیره نمی‌آید"),
                ("An account of this chain no longer exists", "یکی از اکانت‌های این زنجیره دیگر وجود ندارد"),
                ("Psiphon can only be the first hop", "سایفون فقط می‌تواند حلقه‌ی اول باشد"),
                ("The first hop cannot be used", "حلقه‌ی اول قابل استفاده نیست"),
                ("Chains with 3 or 4 hops are noticeably slower.", "زنجیره‌ی ۳ یا ۴ حلقه‌ای محسوس کندتر است."),
                ("A later hop uses UDP; the hop before it must support UDP.",
                 "یکی از حلقه‌های بعدی با یو‌دی‌پی کار می‌کند؛ حلقه‌ی قبل از آن باید یو‌دی‌پی را پشتیبانی کند."),
                ("Chain saved", "زنجیره ذخیره شد"), ("Delete this chain?", "این زنجیره حذف شود؟"),
                ("These programs use it and will stay blocked: {0}",
                 "این برنامه‌ها از آن استفاده می‌کنند و مسدود می‌مانند: {0}"),
                ("Save the chain first", "اول زنجیره را ذخیره کنید"), ("Testing the path...", "در حال تست مسیر..."),
                ("Up to hop {0} ({1}): {2} ms", "تا حلقه‌ی {0} ({1}): {2} میلی‌ثانیه"),
                ("Hop {0} ({1}) does not answer", "حلقه‌ی {0} ({1}) جواب نمی‌دهد"),
                ("Test through chain", "تست از طریق زنجیره"), ("Chain failed", "زنجیره هم جواب نداد"),
                ("Choose account...", "انتخاب اکانت..."),
                ("Automatic (fastest healthy account)", "خودکار (سریع‌ترین اکانت سالم)"),
                ("Account to test through:", "تست از طریق کدام اکانت:"),
                ("Choose a different account to test through", "برای واسطه، اکانت دیگری انتخاب کنید"),
                ("The chosen account does not answer: {0}", "اکانت انتخاب‌شده جواب نمی‌دهد: {0}"),
                ("Chain only", "فقط با زنجیره"),
                ("Answers only through another account (chain)", "فقط از طریق یک اکانت دیگر (زنجیره) جواب می‌دهد"),
                ("No account with a healthy delay. Run Test delay first.",
                 "اکانتی با تأخیر سالم نیست. اول تست تأخیر بگیرید."),
                ("These accounts cannot be tested through a chain", "این اکانت‌ها را نمی‌شود از طریق زنجیره تست کرد"),
                ("None of the healthy accounts answers now", "هیچ‌کدام از اکانت‌های سالم الان جواب نمی‌دهد"),
                ("Testing through chain {0}/{1}   OK {2} · Failed {3}",
                 "تست از طریق زنجیره {0}/{1}   سالم {2} · ناموفق {3}"),
                ("Chain test via {0}: OK {1} · Failed {2}", "تست زنجیره از طریق {0}: سالم {1} · ناموفق {2}")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)     # برگشت زنده از فارسی به انگلیسی

    def chain_list(self):
        with self.tstore.lock:
            return [c for c in self.tstore.data.get("chains") or [] if c.get("id")]

    def chain_names(self):
        with self.tstore.lock:
            return {a["id"]: (a.get("name") or a.get("address") or "?") for a in self.tstore.accounts}

    def chain_path(self, c, names):
        return " -> ".join(names.get(h, "?") for h in c.get("hops") or [])

    def chain_membership(self):
        """TN1: {id اکانت: [«نام زنجیره #شماره‌ی حلقه», ...]} برای ستون Group/Sub در فهرست اکانت‌ها."""
        out = {}
        for c in self.chain_list():
            name = c.get("name") or "Chain"
            for n, hid in enumerate(c.get("hops") or [], 1):
                out.setdefault(hid, []).append(fa_text("{0} #{1}").format(name, n))
        return out

    def chain_problem(self, c):
        with self.tstore.lock:
            return chain_check(c.get("hops") or [], {a["id"]: a for a in self.tstore.accounts})[0]

    def chain_break(self, c):
        """CH9: -> (شماره‌ی حلقه‌ی خراب از 1، دلیل)؛ سالم = (0, ""). دلیل همیشه جمله‌ی ثابت (بدون آدرس/رمز)."""
        for k, v in {"Blocked at hop {0}: {1}": "مسدود در حلقه‌ی {0}: {1}",
                     "An OpenVPN account after the first hop needs a TCP server": "اکانت اوپن‌وی‌پی‌ان بعد از حلقه‌ی اول باید سرور تی‌سی‌پی داشته باشد",
                     "This hop does not answer": "این حلقه جواب نمی‌دهد"}.items():
            FA_UI.setdefault(k, v)
        hops = list(c.get("hops") or [])
        with self.tstore.lock:
            accts = {a["id"]: a for a in self.tstore.accounts}
        err = chain_check(hops, accts)[0]
        if err:
            n = next((i for i, h in enumerate(hops, 1) if h not in accts), 0)
            if not n:
                n = next((i for i, h in enumerate(hops, 1) if i > 1 and (accts[h].get("protocol") == "psiphon" or
                          (accts[h].get("protocol") == "openvpn" and not ovpn_tcp_only(accts[h])))), 1)
            return n, err
        fail = int(c.get("fail_hop") or 0)
        if 0 < fail <= len(hops) and c.get("last_test") and not (c.get("delay_ms") or 0):
            return fail, "This hop does not answer"
        return 0, ""

    # --- تب ---
    def chain_tab_build(self, page):
        self.chain_fa()
        self._chain_id, self._chain_map = "", {}
        ttk.Label(page, text=self.CHAIN_HINT, wraplength=700, justify="left").pack(anchor="w", padx=6, pady=(6, 2))
        split = ttk.Frame(page)                       # CH12: نیمی فرم، نیمی نقشه
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=1, uniform="half")
        split.columnconfigure(1, weight=1, uniform="half")
        split.rowconfigure(0, weight=1)
        page, right = ttk.Frame(split), ttk.Frame(split)
        page.grid(row=0, column=0, sticky="nsew")
        right.grid(row=0, column=1, sticky="nsew", padx=(0, 6), pady=(0, 4))
        self.chain_map_build(right)
        form = ttk.Frame(page, padding=6)
        form.pack(side="bottom", fill="x")
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text="Chain name:").grid(row=0, column=0, sticky="w", pady=2)
        self.v_chain_name = tk.StringVar()
        EditEntry(form, self.v_chain_name, width=30).grid(row=0, column=1, sticky="ew", pady=2)
        self.v_chain_hops, self.chain_hop_lbls = [], []
        for n in range(CHAIN_MAX):
            ttk.Label(form, text=fa_text("Hop {0}:").format(n + 1)).grid(row=n + 1, column=0, sticky="w", pady=2)
            v = tk.StringVar()
            box = ttk.Combobox(form, textvariable=v, width=20)
            box.configure(postcommand=lambda b=box, var=v: self.chain_fill_box(b, var))
            box.bind("<<ComboboxSelected>>", lambda _e, var=v: self.chain_picked(var), add="+")
            box.grid(row=n + 1, column=1, sticky="ew", pady=2)
            for ev in ("<<ComboboxSelected>>", "<Return>", "<FocusOut>"):      # CH12: با گذاشتن اکانت درجا تست
                box.bind(ev, self.chain_hops_later, add="+")
            lbl = ttk.Label(form, text="", width=11)
            lbl.grid(row=n + 1, column=2, sticky="w", padx=(6, 0))
            self.chain_hop_lbls.append(lbl)
            self.v_chain_hops.append(v)
        bar = ttk.Frame(form)
        bar.grid(row=CHAIN_MAX + 1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        for text, cmd in (("New", self.chain_new), ("Save", self.chain_save), ("Delete", self.chain_delete),
                          ("Test path", self.chain_test)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=2)
        self.chain_result = ttk.Label(form, text="", justify="left")
        self.chain_result.grid(row=CHAIN_MAX + 2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        form.bind("<Configure>", lambda e: self.chain_result.config(wraplength=max(100, e.width - 20)))
        tv = self.chain_tree = ttk.Treeview(page, columns=("name", "path", "delay"), show="headings", height=6,
                                            selectmode="browse")
        for cid, title, width in (("name", "Name", 110), ("path", "Path", 220), ("delay", "Delay", 70)):
            tv.heading(cid, text=title)
            tv.column(cid, width=width, stretch=cid == "path")
        tv.pack(fill="both", expand=True, padx=6)
        tv.bind("<<TreeviewSelect>>", self.chain_on_select)
        self.chain_refresh()

    def chain_labels(self):
        """-> {id: برچسب}: نام اکانت؛ فقط نام‌های تکراری شماره می‌گیرند (به ترتیب id تا با جابه‌جایی عوض نشود)."""
        with self.tstore.lock:
            rows = sorted((a["id"], str(a.get("name") or a.get("address") or "?").strip()) for a in self.tstore.accounts)
        count = collections.Counter(name.lower() for _i, name in rows)
        out, used, seen = {}, set(), collections.Counter()
        for aid, name in rows:
            key, label = name.lower(), name
            if count[key] > 1 or label.lower() in used:
                while True:
                    seen[key] += 1
                    label = f"{name} ({seen[key]})"
                    if label.lower() not in used and label.lower() not in count:
                        break
            used.add(label.lower())
            out[aid] = label
        old = getattr(self, "_chain_map", None) or {}
        self._chain_map = {label: aid for aid, label in out.items()}
        # شماره‌ی نام‌های تکراری با تغییر اکانت‌ها جابه‌جا می‌شود: متن حلقه‌ها روی همان اکانت بماند
        for var in getattr(self, "v_chain_hops", []):
            aid = old.get(var.get().strip())
            if aid in out and var.get().strip() != out[aid]:
                var.set(out[aid])
                self.chain_picked(var)
        return out

    def chain_picked(self, var):
        """متنی که انتخاب شده (نه تایپ‌شده): در باز کردن بعدی لیست نباید فیلتر کند."""
        var._picked = var.get()

    def chain_fill_box(self, box, var):
        """با هزاران اکانت: فقط موارد جور با متن تایپ‌شده (حداکثر 200)."""
        labels = self.chain_labels()
        raw = var.get()
        q = raw.strip().lower()
        if raw == getattr(var, "_picked", None) or q in (k.lower() for k in self._chain_map):
            q = ""
        out = [""]
        with self.tstore.lock:
            for a in self.tstore.accounts:
                label = labels.get(a["id"], "")
                if label and (not q or q in label.lower()):
                    out.append(label)
                    if len(out) > 200:
                        break
        box["values"] = out

    def chain_refresh(self):
        if not getattr(self, "chain_tree", None):
            return
        tv, names = self.chain_tree, self.chain_names()
        tv.delete(*tv.get_children())
        for c in self.chain_list():
            d = c.get("delay_ms") or 0
            delay = fa_text("Broken") if self.chain_problem(c) else (f"{d} ms" if d > 0 else ("Timeout" if c.get("last_test") else ""))
            tv.insert("", "end", iid=c["id"], values=(c.get("name"), self.chain_path(c, names), delay))
        if self._chain_id and tv.exists(self._chain_id):
            tv.selection_set(self._chain_id)

    def chain_on_select(self, _e=None):
        sel = self.chain_tree.selection()
        if sel and sel[0] != self._chain_id:
            self.chain_load(sel[0])

    def chain_load(self, cid):
        c = next((x for x in self.chain_list() if x["id"] == cid), None)
        if not c:
            return
        self._chain_id = cid
        self.v_chain_name.set(c.get("name") or "")
        hops = list(c.get("hops") or [])
        labels = self.chain_labels()
        for n, var in enumerate(self.v_chain_hops):
            var.set(labels.get(hops[n], "") if n < len(hops) else "")
            self.chain_picked(var)
        self.chain_result.config(text="")
        self._hop_last = [a for _r, a in self.chain_form_hops()]     # CH12: فقط نمایش؛ تست با گذاشتن اکانت یا دکمه
        self._cmap_view = [1.0, 0.0, 0.0]
        self.chain_hop_show()

    def chain_new(self):
        self._chain_id = ""
        self.chain_tree.selection_set([])
        self.v_chain_name.set("")
        for var in self.v_chain_hops:
            var.set("")
        self.chain_result.config(text="")
        self._hop_last = []
        self.chain_hop_show()

    def chain_changed(self):
        self.tstore.save()
        self._tcfg = None                       # کانفیگ زنده باید دوباره ساخته شود
        self.chain_refresh()
        self.acc_refresh()

    def chain_save(self):
        hops = []
        for var in self.v_chain_hops:
            text = var.get().strip()
            if text:
                hops.append(self._chain_map.get(text, text))
        with self.tstore.lock:
            warns = chain_check(hops, {a["id"]: a for a in self.tstore.accounts})[1]
        if self._chain_id:
            c, err = self.tstore.edit_chain(self._chain_id, self.v_chain_name.get(), hops)
        else:
            c, err = self.tstore.add_chain(self.v_chain_name.get(), hops)
        if err:
            self.chain_result.config(text=fa_text(err))
            return
        self._chain_id = c["id"]
        c.pop("delay_ms", None)
        c.pop("last_test", None)
        self.chain_changed()
        notes = [fa_text(t) for k, t in (("slow", "Chains with 3 or 4 hops are noticeably slower."),
                                         ("udp", "A later hop uses UDP; the hop before it must support UDP.")) if k in warns]
        self.chain_result.config(text="\n".join([fa_text("Chain saved")] + notes))
        self._hop_last = None
        self.chain_hops_changed()

    def chain_delete(self, cid=None):
        cid = cid or self._chain_id
        if not cid:
            return
        ref = CHAIN_PREFIX + cid
        msg = fa_text("Delete this chain?")
        used = [it.get("name") or "?" for it in self.items if it.get("tunnel") == ref]
        if used:
            msg += "\n" + fa_text("These programs use it and will stay blocked: {0}").format(", ".join(used[:8]))
        if not messagebox.askyesno("Chain", msg, parent=self):
            return
        self.tstore.remove_chain(cid)
        if cid == self._chain_id:
            self.chain_new()
        self.chain_changed()

    def chain_open(self, cid):
        """CH5: از لیست اکانت‌ها به تب Chain."""
        self.tun_nb.select(4)
        self.chain_refresh()
        self.chain_load(cid)
        if self.chain_tree.exists(cid):
            self.chain_tree.selection_set(cid)

    def chain_focus_id(self):
        """id زنجیره‌ی ردیف انتخاب‌شده‌ی لیست اکانت‌ها یا ""."""
        sel = self.acc_tree.selection()
        return sel[0][len(CHAIN_PREFIX):] if len(sel) == 1 and sel[0].startswith(CHAIN_PREFIX) else ""

    # --- CH5: ردیف‌های زنجیره در لیست اکانت‌ها ---
    def chain_rows(self):
        names, out = self.chain_names(), []
        for c in self.chain_list():
            d = c.get("delay_ms") or 0
            broken = self.chain_problem(c)
            row = {k[0]: "" for k in self.ACC_COLS}
            row.update(name=c.get("name") or "Chain", protocol="Chain", loc="--", address=self.chain_path(c, names),
                       delay=d if d > 0 else "",
                       status=fa_text("Broken") if broken else ("OK" if d > 0 else (fa_text("Timeout") if c.get("last_test") else "")))
            tag = "bad" if broken or (c.get("last_test") and d <= 0) else ("" if d <= 0 else "good" if d < 500 else "mid" if d < 1500 else "bad")
            out.append((chain_ref(c), row, tag))
        return out

    # --- تست از طریق زنجیره: اکانت انتخاب‌شده پشت یک اکانت سالم (من -> واسطه -> اکانت -> اینترنت) ---
    VIA_TRIES = 5               # حداکثر چند واسطه‌ی سالم امتحان شود

    def via_relays(self):
        """id اکانت‌هایی که آخرین Real delay آن‌ها موفق بوده، از سریع به کند."""
        with self.tstore.lock:
            ok = [a for a in self.tstore.accounts if (a.get("delay_ms") or 0) > 0
                  and a.get("test_kind") == "real" and a.get("protocol") != "openvpn"]
            return [a["id"] for a in sorted(ok, key=lambda a: a["delay_ms"])]

    def via_names(self, a):
        """نام اکانت(های) واسطه‌ای که پینگ زنجیره با آن‌ها گرفته شده؛ نبود = ""."""
        relay = a.get("via_relay")
        if not relay:
            return ""
        hops = a.get("via_hops") or []
        if not hops or hops[-1] != relay:           # داده‌ی قدیمی: فقط واسطه‌ی آخر
            hops = [relay]
        out = []
        for h in hops:
            x = self.tstore.get_account(h)
            out.append(str(x.get("name") or x.get("address") or "?") if x else "?")
        return " -> ".join(out)

    VIA_MENU_MAX = 15           # تعداد اکانت‌های سالم داخل زیرمنو

    def via_menu(self, parent):
        """زیرمنوی «تست از طریق زنجیره»: کاربر اکانت واسطه (حلقه‌ی اول) را تعیین می‌کند."""
        self.chain_fa()
        m = tk.Menu(parent, tearoff=0)
        labels = self.chain_labels()
        with self.tstore.lock:
            accts = {a["id"]: a for a in self.tstore.accounts}

        def add(aid):
            d = accts[aid].get("delay_ms") or 0
            text = labels.get(aid, "?") + (f"   ({d} ms)" if d > 0 else "")
            m.add_command(label=text, command=lambda i=aid: self.acc_test_via(i))

        m.add_command(label="Choose account...", command=self.via_pick_dialog)
        m.add_command(label="Automatic (fastest healthy account)", command=self.acc_test_via)
        last = self.settings.get("via_last")
        if last in accts:
            m.add_separator()
            add(last)
        healthy = [i for i in self.via_relays() if i != last][:self.VIA_MENU_MAX]
        if healthy:
            m.add_separator()
            for aid in healthy:
                add(aid)
        return m

    def via_pick_dialog(self):
        """انتخاب واسطه از همه‌ی اکانت‌ها با جستجو."""
        self.chain_fa()
        targets = {a["id"] for a in self.acc_selected()}
        labels = self.chain_labels()
        with self.tstore.lock:
            rows = [(a["id"], labels.get(a["id"], "?"), a.get("delay_ms") or 0)
                    for a in self.tstore.accounts if a.get("protocol") != "openvpn"]
        if len(targets) == 1:
            rows = [r for r in rows if r[0] not in targets]
        rows.sort(key=lambda r: (r[2] <= 0, r[2]))          # سالم‌ها اول، از سریع به کند
        dlg = tk.Toplevel(self)
        dlg.title("Test through chain")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Account to test through:").pack(anchor="w")
        query = tk.StringVar()
        entry = EditEntry(frm, query, width=50)
        entry.pack(fill="x", pady=(4, 0))
        lb = tk.Listbox(frm, height=14, width=60, exportselection=False)
        lb.pack(fill="both", expand=True, pady=6)
        shown = []

        def fill(*_):
            q = query.get().strip().lower()
            shown[:] = [r for r in rows if q in r[1].lower()][:200]
            lb.delete(0, "end")
            for _aid, name, d in shown:
                lb.insert("end", name + (f"   ({d} ms)" if d > 0 else ""))
            if shown:
                lb.selection_set(0)

        def ok(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            aid = shown[sel[0]][0]
            dlg.destroy()
            self.acc_test_via(aid)
        query.trace_add("write", fill)
        bar = ttk.Frame(frm)
        bar.pack(fill="x")
        ttk.Button(bar, text="Test delay", command=ok).pack(side="right")
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        lb.bind("<Double-Button-1>", ok)
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        fill()
        self._center(dlg)
        entry.focus_set()
        self._modal(dlg)

    def acc_test_via(self, picked=None):
        """picked = id واسطه‌ی انتخاب کاربر؛ None = خودکار."""
        self.chain_fa()
        if self._test_busy:
            self.tun_status.config(text=fa_text('A test is already running (press Cancel or wait)'))
            return "break"
        sel = self.acc_selected()
        if not sel:
            self.tun_status.config(text=fa_text('No account selected for testing'))
            return "break"
        # VG6c: سایفون فقط حلقه‌ی اول می‌شود؛ OpenVPN فقط با سرور TCP پشت واسطه می‌رود
        targets = [a["id"] for a in sel if a["protocol"] != "psiphon"
                   and (a["protocol"] != "openvpn" or ovpn_tcp_only(a))]
        if not targets:
            self.tun_status.config(text=fa_text("These accounts cannot be tested through a chain"))
            return "break"
        if picked:
            if targets == [picked]:
                self.tun_status.config(text=fa_text("Choose a different account to test through"))
                return "break"
            relays = [picked]               # فقط همان؛ بدون جایگزین خودکار
            self.settings["via_last"] = picked
            self.save_soon()
        else:
            relays = sorted(self.via_relays(), key=lambda i: i in targets)      # اول بیرون از انتخاب‌شده‌ها
            if not relays or (len(targets) == 1 and relays == targets):
                self.tun_status.config(text=fa_text("No account with a healthy delay. Run Test delay first."))
                return "break"
        url, tmo = self.test_cfg("test_url"), int(self.test_cfg("test_timeout_ms"))
        workers = max(1, min(4, int(self.test_cfg("test_concurrency"))))     # همه از یک واسطه رد می‌شوند
        self._test_busy = True
        self._test_cancel.clear()
        self._test_stat = {"kind": "via", "n": len(targets), "done": 0, "ok": 0, "bad": 0, "picked": picked}
        self.test_bar.config(maximum=len(targets), value=0)
        self.test_cancel_btn.state(["!disabled"])
        self.acc_progress_sync()
        self.tun_status.config(text=fa_text("Testing the path..."))

        def job():
            tags, _skipped, clash = self.test_core_ready(need=relays[:self.VIA_TRIES])
            relay = ""
            for rid in relays[:self.VIA_TRIES]:          # واسطه همین الان هم باید جواب بدهد
                if self._test_cancel.is_set():
                    break
                try:
                    if rid in tags and clash.delay(tags[rid], url, tmo) > 0:
                        relay = rid
                        break
                except Exception:
                    pass
            todo = [t for t in targets if t != relay]
            if not relay or not todo:
                return relay
            chains = [{"id": "via-" + t, "name": "via", "hops": [relay, t]} for t in todo]
            tags, skipped, clash = self.test_core_ready(extra_chains=chains)

            def one(aid):
                ref = CHAIN_PREFIX + "via-" + aid
                if ref not in tags:
                    raise UnsupportedAccount(str(skipped.get(ref) or "unsupported"))
                try:
                    ms = clash.delay(ref, url, min(tmo * 2, 60000))       # دو حلقه = مهلت دو برابر
                    if ms <= 0:
                        raise CoreError("timeout")
                except Exception:
                    tc = self.tcore
                    if tc is None or not tc.running() or tc.clash is not clash:
                        raise TestAborted()
                    raise
                return ms

            def res(aid, good, val):
                self._bgq.put((self.via_result, (True, (aid, relay, good, val))))
            run_parallel(todo, one, workers, self._test_cancel, res)
            return relay
        self.run_bg(job, self.via_done)
        return "break"

    def via_result(self, ok, payload):                        # thread اصلی
        aid, relay, good, val = payload
        st = self._test_stat
        st["done"] += 1
        self.test_bar["value"] = st["done"]
        if isinstance(val, TestAborted):
            return
        with self.tstore.lock:
            a = self.tstore.get_account(aid)
            if a is not None:
                if good:                        # delay_ms (اتصال مستقیم) دست نمی‌خورد
                    a.update(via_ms=int(val), via_relay=relay, via_hops=[relay], via_ts=int(time.time()))
                    self.acc_msg.pop(aid, None)
                else:
                    for k in ("via_ms", "via_relay", "via_ts"):
                        a.pop(k, None)
                    self.acc_msg[aid] = "Chain failed"
                    self.log(f"chain test failed ({a['name']}): {test_fail_text(val)}")
        st["ok" if good else "bad"] += 1
        self.tun_status.config(text=fa_text("Testing through chain {0}/{1}   OK {2} · Failed {3}").format(
            st["done"], st["n"], st["ok"], st["bad"]))
        if not getattr(self, "_acc_refresh_pending", False):
            self._acc_refresh_pending = True
            self.after(self._acc_gap, self._acc_refresh_later)

    def via_done(self, ok, res):
        self._test_busy = False
        self.test_cancel_btn.state(["disabled"])
        self.acc_progress_sync()
        self._tcore_last = time.time()
        self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
        if not ok:
            self.log(f"chain test failed: {type(res).__name__}: {mask_secret(str(res))}")
            self.acc_done(fa_text('The test did not run'), save=False)
            messagebox.showerror("Test", mask_secret(str(res)), parent=self)
            return
        st = self._test_stat
        if res:
            msg = fa_text("Chain test via {0}: OK {1} · Failed {2}").format(
                self.chain_names().get(res, "?"), st["ok"], st["bad"])
        elif self._test_cancel.is_set():
            msg = "Cancelled"
        elif st.get("picked"):
            msg = fa_text("The chosen account does not answer: {0}").format(self.chain_names().get(st["picked"], "?"))
        else:
            msg = fa_text("None of the healthy accounts answers now")
        self.acc_done(msg)

    # --- CH7: تست مرحله‌ای ---
    def chain_test(self, cid=None):
        """دکمه/منوی «تست مرحله‌ای»: همه‌ی حلقه‌ها از نو."""
        if cid and cid != self._chain_id:
            self.chain_load(cid)
        if len(self.chain_form_hops()) < 2:
            self.chain_result.config(text=fa_text("A chain needs 2 to 4 accounts"))
            return
        if self._test_busy:
            self.tun_status.config(text=fa_text('A test is already running (press Cancel or wait)'))
            return
        self.chain_hop_run(force=True)               # CH12: موتور تست درجا (381)

