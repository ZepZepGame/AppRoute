    # ---------- SH2/SH4: «ارسال به سیستم دیگر» و دریافت فایل .arshare ----------
    def share_fa(self):
        for en, fa in (
                ("Send to another system...", "ارسال به سیستم دیگر..."),
                ("From shared file (.arshare)...", "از فایل دریافتی (.arshare)..."),
                ("Send accounts", "ارسال به سیستم دیگر"), ("Receive accounts", "دریافت از فایل"),
                ("Tick what you want to send:", "هرچه را می‌فرستید تیک بزنید:"),
                ("Search:", "جستجو:"), ("Tick shown", "تیک همه‌ی نمایش‌داده‌ها"), ("Untick all", "برداشتن همه‌ی تیک‌ها"),
                ("{0} selected", "{0} مورد انتخاب شده"),
                ("Subscriptions (link and all accounts)", "اشتراک‌ها (لینک و همه‌ی اکانت‌ها)"),
                ("Single accounts", "اکانت‌های تکی"), ("Chains", "زنجیره‌ها"), ("Auto groups", "گروه‌های خودکار"),
                ("Browser shortcuts", "شورتکات‌های مرورگر"),
                ("Add a normal browser shortcut for the other person:", "یک شورتکات معمولی مرورگر برای طرف مقابل:"),
                ("Tunnel:", "تونل:"), ("Password (optional):", "رمز (اختیاری):"), ("Repeat:", "تکرار رمز:"),
                ("Save file...", "ذخیره‌ی فایل..."), ("Nothing is selected.", "چیزی انتخاب نشده است."),
                ("The two passwords do not match.", "دو رمز یکسان نیستند."),
                ("Choose a tunnel for the browser shortcut.", "برای شورتکات مرورگر یک تونل انتخاب کنید."),
                ("Saved: {0} accounts, {1} subscriptions, {2} shortcuts",
                 "ذخیره شد: {0} اکانت، {1} اشتراک، {2} شورتکات"),
                ("Not included:", "داخل فایل نیامد:"),
                ("The Psiphon config could not be read", "تنظیم سایفون خوانده نشد"),
                ("The tunnel of this shortcut cannot be shared", "تونل این شورتکات قابل ارسال نیست"),
                ("The saved password could not be read", "رمز ذخیره‌شده خوانده نشد"),
                ("Accounts updated: {0}", "اکانت‌های تازه‌شده: {0}"), ("Shortcuts updated: {0}", "شورتکات‌های تازه‌شده: {0}"),
                ("Also create the shortcuts on the receiver's desktop", "شورتکات‌ها روی دسکتاپ گیرنده هم ساخته شود"),
                ("If one account drops, use the next one (tick 2 or more single accounts)", "اگر یک اکانت قطع شد برو سراغ بعدی (دو یا چند اکانت تکی تیک بزنید)"),
                ("Tick at least two single accounts.", "حداقل دو اکانت تکی تیک بزنید."),
                ("It is ready.", "آماده است."), ("These did not connect:", "این‌ها وصل نشدند:"),
                ("This file needs a password", "این فایل رمز لازم دارد"),
                ("Password of the file:", "رمز فایل:"),
                ("This file is not a valid AppRoute share file", "این فایل، فایل اشتراک معتبر این برنامه نیست"),
                ("Accounts: {0} · subscriptions: {1} · chains: {2} · shortcuts: {3}",
                 "اکانت: {0} · اشتراک: {1} · زنجیره: {2} · شورتکات: {3}"),
                ("Add them to this program?", "به برنامه اضافه شوند؟"),
                ("Only add files from a person you trust: their server can see your traffic.",
                 "فقط فایل آدم مورد اعتماد را اضافه کنید: سرور او می‌تواند ترافیک شما را ببیند."),
                ("Added: {0} accounts, {1} subscriptions, {2} chains, {3} shortcuts · already here: {4} · failed: {5}",
                 "اضافه شد: {0} اکانت، {1} اشتراک، {2} زنجیره، {3} شورتکات · از قبل بود: {4} · ناموفق: {5}"),
                ("{0}: the browser is not installed on this system", "{0}: این مرورگر روی این سیستم نصب نیست"),
                ("Two shortcuts of {0} use different tunnels: the browser runs once, so only one tunnel works at a time. Close it completely before starting the other one.",
                 "دو شورتکات {0} تونل متفاوت دارند: مرورگر فقط یک بار اجرا می‌شود و در هر زمان یک تونل کار می‌کند. قبل از اجرای دیگری مرورگر را کامل ببندید.")):
            FA_UI.setdefault(en, fa)

    def share_browser_items(self):
        """شورتکات‌های مرورگرِ لیست برنامه‌ها -> [(id آیتم, {name, browser, opts, tunnel})]."""
        out = []
        for it in self.items:
            browser = _base(item_exe(it)).lower()
            if browser not in SHARE_BROWSERS:
                continue
            sp = it.get("special")
            if isinstance(sp, dict):
                opts = sp.get("opts") or {}
            else:
                target = it.get("target", "")
                url = re.search(r"https?://[^\s\"']+", target)
                opts = {"url": url.group(0) if url else "",
                        "incognito": "--incognito" in target or "-inprivate" in target,
                        "private": "-private-window" in target}
            off = it.get("tunnel") == "off" or it.get("proxy") == "off"
            tunnel = "off" if off else self.tunnel_ref(it) or ""     # Default = همان اکانتی که واقعا استفاده می‌شود
            out.append((it["id"], {"sid": it.get("share_sid") or it["id"], "name": it.get("name") or browser, "browser": browser,
                                   "opts": opts, "tunnel": tunnel}))
        return out

    def share_dialog(self):
        self.share_fa()
        with self.tstore.lock:
            data = self.tstore.data
            accts = list(data["accounts"])
            subs = list(data["subs"])
            chains = [c for c in data.get("chains") or [] if c.get("id")]
            groups = [g for g in data.get("groups") or [] if g.get("id")]
        cuts = dict(self.share_browser_items())

        def label(a):
            return f"{a['name'] or a['address']}   [{a['protocol']}]"

        labels, tree = {}, []          # tree = [(شناسه‌ی سرشاخه, عنوان, [(ref, [ref فرزندها])])]
        sub_of = {}
        kids = []
        for s in subs:
            ref = SUB_PREFIX + s["id"]
            mine = [a["id"] for a in accts if a.get("sub_id") == s["id"]]
            labels[ref] = f"{s['name']}   ({len(mine)})"
            sub_of.update(dict.fromkeys(mine, ref))
            kids.append((ref, mine))
        tree.append(("#subs", "Subscriptions (link and all accounts)", kids))
        labels.update((a["id"], label(a)) for a in accts)
        tree.append(("#accounts", "Single accounts", [(a["id"], []) for a in accts if a["id"] not in sub_of]))
        for c in chains:
            labels[chain_ref(c)] = "\u26d3 " + (c.get("name") or "Chain")
        tree.append(("#chains", "Chains", [(chain_ref(c), []) for c in chains]))
        for g in groups:
            labels[group_ref(g)] = "\u2605 " + (g.get("name") or "Auto")
        tree.append(("#groups", "Auto groups", [(group_ref(g), []) for g in groups]))
        names = {ref: lbl for lbl, ref in self.tunnel_choices()}
        for iid, sc in cuts.items():
            tun = names.get(sc["tunnel"]) or names.get("off" if sc["tunnel"] == "off" else None) or "-"
            labels["cut:" + iid] = f"{sc['name']}   \u2192 {tun}"
        tree.append(("#cuts", "Browser shortcuts", [("cut:" + iid, []) for iid in cuts]))

        picked = {r for r in self.acc_tree.selection() if r in labels}      # ردیف‌های انتخاب‌شده از قبل تیک دارند
        if self.current_tab() == "programs":
            picked = {"cut:" + i for i in self.tree.selection() if i in cuts}

        dlg = tk.Toplevel(self)
        dlg.title("Send accounts")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Tick what you want to send:").pack(anchor="w")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Search:").pack(side="left")
        query = tk.StringVar()
        entry = EditEntry(row, query, width=30)
        entry.pack(side="left", fill="x", expand=True, padx=4)
        box = ttk.Frame(frm)
        box.pack(fill="both", expand=True)
        tv = ttk.Treeview(box, show="tree", height=14, selectmode="browse")
        tv.column("#0", width=480)
        tv.pack(side="left", fill="both", expand=True)
        bar = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        bar.pack(side="right", fill="y")
        tv.configure(yscrollcommand=bar.set)
        tools = ttk.Frame(frm)
        tools.pack(fill="x", pady=4)
        count = ttk.Label(tools, text="")
        opened = {"#subs", "#chains", "#cuts"}
        job = [None]

        def ticked(ref):
            return ref in picked or sub_of.get(ref) in picked

        def text(ref):
            return ("\u2611 " if ticked(ref) else "\u2610 ") + labels[ref]

        def fill(*_):
            job[0] = None
            q = query.get().strip().lower()
            tv.delete(*tv.get_children())
            for head, title, rows in tree:
                shown = []
                for ref, children in rows:
                    hit = q in labels[ref].lower()
                    found = [c for c in children if hit or q in labels[c].lower()]
                    if hit or found:
                        shown.append((ref, found))
                if not shown:
                    continue
                tv.insert("", "end", iid=head, text=fa_text(title), open=bool(q) or head in opened)
                for ref, children in shown:
                    tv.insert(head, "end", iid=ref, text=text(ref), open=bool(q) or ref in opened)
                    for c in children:
                        tv.insert(ref, "end", iid=c, text=text(c), open=False)
            count.config(text=fa_text("{0} selected").format(len(picked)))

        def later(*_):
            if job[0]:
                dlg.after_cancel(job[0])
            job[0] = dlg.after(200, fill)

        def repaint():
            stack = list(tv.get_children())
            while stack:
                iid = stack.pop()
                stack.extend(tv.get_children(iid))
                if iid in labels:
                    tv.item(iid, text=text(iid))
            count.config(text=fa_text("{0} selected").format(len(picked)))

        def toggle(ref):
            if not ref:
                return
            if ref.startswith("#"):                   # سرشاخه = همه‌ی زیرمجموعه‌ی نمایش‌داده‌شده
                refs = set(tv.get_children(ref))
                picked.difference_update(refs) if refs <= picked else picked.update(refs)
            elif sub_of.get(ref) not in picked:       # زیر اشتراک تیک‌خورده خودش همراه است
                picked.symmetric_difference_update({ref})
            repaint()

        def click(e):
            if "indicator" not in tv.identify_element(e.x, e.y).lower():
                toggle(tv.identify_row(e.y))

        def tick_shown():
            for head in tv.get_children():
                picked.update(tv.get_children(head))
            repaint()

        def untick():
            picked.clear()
            repaint()
        tv.bind("<ButtonRelease-1>", click)
        tv.bind("<space>", lambda e: toggle(tv.focus()))
        tv.bind("<<TreeviewOpen>>", lambda e: opened.add(tv.focus()))
        tv.bind("<<TreeviewClose>>", lambda e: opened.discard(tv.focus()))
        query.trace_add("write", later)
        ttk.Button(tools, text="Tick shown", command=tick_shown).pack(side="left")
        ttk.Button(tools, text="Untick all", command=untick).pack(side="left", padx=4)
        count.pack(side="right")

        # شورتکات معمولی مرورگر با تونل دلخواه (پروفایل همیشگی خود آن شخص)
        ttk.Label(frm, text="Add a normal browser shortcut for the other person:").pack(anchor="w", pady=(6, 0))
        tunnels = [(lbl, ref) for lbl, ref in self.tunnel_choices() if ref not in ("", "off", "manual")]
        by_label = dict(tunnels)
        grid = ttk.Frame(frm)
        grid.pack(fill="x")
        new_cuts = []
        for n, (title, browser) in enumerate((("Google Chrome", "chrome.exe"), ("Firefox", "firefox.exe"))):
            on = tk.BooleanVar(value=False)
            tun = tk.StringVar(value="")          # تونل را کاربر آگاهانه انتخاب می‌کند
            ttk.Checkbutton(grid, text=title, variable=on).grid(row=n, column=0, sticky="w", pady=2)
            ttk.Label(grid, text="Tunnel:").grid(row=n, column=1, padx=(10, 4))
            ttk.Combobox(grid, textvariable=tun, values=[t for t, _r in tunnels], state="readonly", width=42).grid(
                row=n, column=2, sticky="w")
            new_cuts.append((title, browser, on, tun))

        fall = tk.BooleanVar(value=False)        # SH8
        ttk.Checkbutton(frm, text="If one account drops, use the next one (tick 2 or more single accounts)", variable=fall).pack(anchor="w", pady=(4, 0))
        desk = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Also create the shortcuts on the receiver's desktop", variable=desk).pack(anchor="w", pady=(4, 0))
        v1, v2 = tk.StringVar(), tk.StringVar()
        if crypto_available():
            pw = ttk.Frame(frm)
            pw.pack(fill="x", pady=(6, 0))
            for n, (caption, var) in enumerate((("Password (optional):", v1), ("Repeat:", v2))):
                ttk.Label(pw, text=caption).grid(row=n, column=0, sticky="w", pady=2, padx=(0, 8))
                EditEntry(pw, var, width=30, show="*").grid(row=n, column=1, sticky="w", pady=2)

        def save():
            extra = []
            order = [a["id"] for a in accts if a["id"] in picked]     # ترتیب لیست اکانت‌ها = ترتیب جایگزینی
            if fall.get() and len(order) < 2:
                messagebox.showwarning("Send accounts", fa_text("Tick at least two single accounts."), parent=dlg)
                return
            for title, browser, on, tun in new_cuts:
                if on.get():
                    if tun.get() not in by_label and not fall.get():
                        messagebox.showwarning("Send accounts", fa_text("Choose a tunnel for the browser shortcut."),
                                               parent=dlg)
                        return
                    ref = "fb-" + order[0] if fall.get() else by_label[tun.get()]
                    extra.append({"sid": f"new:{browser}:{ref}", "name": title, "browser": browser, "opts": {}, "tunnel": ref})
            if not picked and not extra:
                messagebox.showwarning("Send accounts", fa_text("Nothing is selected."), parent=dlg)
                return
            if v1.get() != v2.get():
                messagebox.showerror("Send accounts", fa_text("The two passwords do not match."), parent=dlg)
                return
            shortcuts = [dict(sc, desktop=desk.get()) for sc in
                         [c for iid, c in cuts.items() if "cut:" + iid in picked] + extra]
            with self.tstore.lock:
                data, refs = self.tstore.data, [r for r in picked if not r.startswith("cut:")]
                if fall.get():            # گروه Failover فقط داخل فایل ساخته می‌شود؛ تونل همه‌ی شورتکات‌های فایل می‌شود
                    first = self.tstore.get_account(order[0])
                    group = {"id": "fb-" + order[0], "name": "\u21c4 " + (first["name"] or first["address"]),
                             "mode": "failover", "source": "", "members": order, "primary": order[0]}
                    data = dict(data, groups=list(data.get("groups") or []) + [group])
                    refs.append(group_ref(group))
                    for sc in shortcuts:
                        sc["tunnel"] = group_ref(group)
                bundle, skipped = share_collect(data, refs, shortcuts, self.AUTO_ALL_ID)
            note = "\n".join(f"• {name}: {fa_text(why)}" for name, why in skipped[:8])
            if note:
                note = fa_text("Not included:") + "\n" + note
            if not (bundle["accounts"] or bundle["subs"] or bundle["shortcuts"]):
                messagebox.showwarning("Send accounts", note or fa_text("Nothing is selected."), parent=dlg)
                return
            path = filedialog.asksaveasfilename(parent=dlg, defaultextension=SHARE_EXT,
                                                initialfile="accounts" + SHARE_EXT,
                                                filetypes=[("AppRoute", "*" + SHARE_EXT)])
            if not path:
                return
            try:
                blob = share_build(bundle, v1.get())
                if len(blob) > SHARE_MAX:
                    raise BackupError(fa_text("The file is too large"))
                with open(path, "wb") as f:
                    f.write(blob)
            except (OSError, BackupError) as e:
                messagebox.showerror("Send accounts", str(e), parent=dlg)
                return
            sizes = (len(bundle["accounts"]), len(bundle["subs"]), len(bundle["shortcuts"]))
            self.log("share: exported accounts=%d subs=%d shortcuts=%d password=%s" % (*sizes, bool(v1.get())))
            dlg.destroy()
            msg = fa_text("Saved: {0} accounts, {1} subscriptions, {2} shortcuts").format(*sizes)
            messagebox.showinfo("Send accounts", msg + ("\n\n" + note if note else ""), parent=self)
            self.tun_status.config(text=msg)
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Save file...", command=save).pack(side="right")
        ttk.Button(row, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        fill()
        self._center(dlg, 640)
        self._modal(dlg, entry)

    def share_sniff(self, path):
        """True = فایل اشتراک برنامه (از پسوند یا محتوا)."""
        if str(path).lower().endswith(SHARE_EXT):
            return True
        try:
            with open(path, "rb") as f:
                return share_is(f.read(len(SHARE_MAGIC)))
        except OSError:
            return False

    def share_open(self):
        self.share_fa()
        path = filedialog.askopenfilename(parent=self, filetypes=[("AppRoute", "*" + SHARE_EXT), ("All", "*.*")])
        if path:
            self.share_import(path)

    def share_add_shortcuts(self, cuts, refmap):
        """-> (تعداد تازه, تکراری, پیام‌ها). مسیر مرورگر از همین سیستم پیدا می‌شود."""
        added = dup = changed = 0
        notes = []
        desk = []                              # SH7: آیتم‌هایی که روی دسکتاپ هم ساخته می‌شوند
        apps = {_base(p).lower(): p for _t, p in find_special_apps()} if cuts else {}
        for sc in cuts:
            exe = apps.get(sc["browser"])
            if not exe:
                notes.append(fa_text("{0}: the browser is not installed on this system").format(sc["name"]))
                continue
            if sc["tunnel"] not in refmap:
                notes.append(f"{sc['name']}: " + fa_text("The tunnel of this shortcut cannot be shared"))
                continue
            ref, kind, opts = refmap[sc["tunnel"]], special_kind(exe), dict(sc["opts"])
            if kind == "chromium":
                opts["isolated"] = False          # پروفایل معمولی خود شخص؛ تونل روی همین مرورگر
            target, start_in = build_special_cmdline(exe, kind, opts)
            sid = sc.get("sid")
            mine = next((i for i in self.items if sid and (i.get("share_sid") == sid or i.get("id") == sid)), None)
            if mine is not None:           # همان شورتکات قبلی تازه می‌شود
                if sc.get("desktop"):
                    desk.append(mine)
                new = {"target": target, "start_in": start_in, "tunnel": ref, "name": sc["name"] or mine.get("name"),
                       "special": {"kind": kind, "exe": exe, "opts": opts}}
                if any(mine.get(k) != new[k] for k in ("target", "tunnel", "name")):
                    mine.update(new)
                    changed += 1
                else:
                    dup += 1
                continue
            if any(i.get("target") == target and i.get("tunnel", "") == ref for i in self.items):
                dup += 1
                continue
            it = self.new_item(target, start_in, sc["name"] or special_title(exe))
            it.update(tunnel=ref, share_sid=sid, special={"kind": kind, "exe": exe, "opts": opts})
            normalize_item(it)
            added += 1
            if sc.get("desktop"):
                desk.append(it)
            same = [i for i in self.items if _base(item_exe(i)).lower() == sc["browser"] and not self.inst_on(i)]
            if len({self.tunnel_ref(i) for i in same} - {None}) > 1:
                note = fa_text("Two shortcuts of {0} use different tunnels: the browser runs once, so only one tunnel works at a time. Close it completely before starting the other one.").format(special_title(exe))
                if note not in notes:
                    notes.append(note)
        if added or changed:
            self.save()
            self.refresh_tree()
        for it in desk:
            try:                               # نام جدا تا شورتکات خود مرورگر روی دسکتاپ بازنویسی نشود
                make_cli_shortcut(f"{it['name']} (AppRoute)", "start", it["id"])
            except Exception as e:
                self.log(f"share: desktop shortcut failed: {type(e).__name__}")
                notes.append(f"{it['name']}: " + fa_text("Not created: ") + mask_secret(str(e)))
        if changed:
            notes.append(fa_text("Shortcuts updated: {0}").format(changed))
        return added, dup, notes

    def share_import(self, path):
        """از منو یا رها کردن فایل روی برنامه. تا کاربر تایید نکند چیزی اضافه نمی‌شود."""
        self.share_fa()
        self.mini_guard()
        title = "Receive accounts"
        try:
            with open(path, "rb") as f:
                blob = f.read(SHARE_MAX + 1)
            password = ""
            while True:
                try:
                    bundle = share_parse(blob, password)
                    break
                except (BackupNeedsPassword, BackupBadPassword) as e:
                    if isinstance(e, BackupBadPassword):
                        messagebox.showerror(title, str(e), parent=self)
                    password = self.bk_ask_password(title, fa_text("Password of the file:"))
                    if password is None:
                        return
        except (OSError, BackupError) as e:
            messagebox.showerror(title, f"{os.path.basename(path)}\n{e}", parent=self)
            return
        lines = [fa_text("Accounts: {0} · subscriptions: {1} · chains: {2} · shortcuts: {3}").format(
            len(bundle["accounts"]), len(bundle["subs"]), len(bundle["chains"]), len(bundle["shortcuts"])), ""]
        names = [f"• {s['name']}" for s in bundle["subs"]]
        names += [f"• \u26d3 {c['name']}" for c in bundle["chains"]]
        names += [f"• {c['name']}" for c in bundle["shortcuts"]]
        names += [f"• {a['name'] or a['address']}  [{a['protocol']}]" for a in bundle["accounts"] if not a["sub"]]
        lines += names[:14] + (["• ..."] if len(names) > 14 else [])
        lines += ["", fa_text("Only add files from a person you trust: their server can see your traffic."),
                  "", fa_text("Add them to this program?")]
        if not messagebox.askyesno(title, "\n".join(lines), parent=self):
            return
        stat, refmap = share_apply(self.tstore, bundle, self.AUTO_ALL_ID)
        self.ensure_auto_all()
        cuts, cut_dup, notes = self.share_add_shortcuts(bundle["shortcuts"], refmap)
        self.log("share: imported accounts=%d subs=%d chains=%d shortcuts=%d failed=%d"
                 % (stat["accounts"], stat["subs"], stat["chains"], cuts, stat["failed"]))
        result = fa_text("Added: {0} accounts, {1} subscriptions, {2} chains, {3} shortcuts · already here: {4} · failed: {5}").format(
            stat["accounts"], stat["subs"], stat["chains"], cuts, stat["dup"] + cut_dup, stat["failed"])
        if stat["updated"]:
            notes.insert(0, fa_text("Accounts updated: {0}").format(stat["updated"]))
        self.acc_done(result)
        self._sub_sig = None
        self.subs_refresh()
        self.chain_refresh()
        if bundle["shortcuts"]:
            self.select_tab("programs")
        elif self.ui_advanced():
            self.select_tab("tunnel")
            self.tun_nb.select(0)
        messagebox.showinfo(title, "\n\n".join([result] + notes), parent=self)
        if any(a["protocol"] == "psiphon" for a in bundle["accounts"]) and not psiphon_available():
            self.psiphon_get_core(then_add=False)      # هسته داخل exe نیست: دانلود با تایید کاربر
        self.share_check([refmap[a["id"]] for a in bundle["accounts"] if a["id"] in refmap])

    def share_check(self, ids):
        """SH6: تست خودکار اکانت‌های دریافتی (Real delay)؛ اگر تست دیگری در جریان است منتظر می‌ماند."""
        skip = set() if psiphon_available() else {a["id"] for a in self.tstore.accounts if a["protocol"] == "psiphon"}
        ids = [i for i in dict.fromkeys(ids) if i not in skip and self.tstore.get_account(i)]
        if not ids:
            return
        if self._test_busy:
            self.after(1000, lambda: self.share_check(ids))
            return
        with self.tstore.lock:
            for i in ids:
                self.tstore.get_account(i)["delay_ms"] = 0      # نتیجه‌ی قدیمی حساب نشود
        self.acc_test("real", ids)
        self.after(500, lambda: self.share_report(ids))

    def share_report(self, ids):
        if self._test_busy:
            self.after(500, lambda: self.share_report(ids))
            return
        accts = [a for a in map(self.tstore.get_account, ids) if a]
        bad = [a["name"] or a["address"] for a in accts if (a.get("delay_ms") or 0) <= 0]
        if not bad:
            messagebox.showinfo("Receive accounts", fa_text("It is ready."), parent=self)
            return
        lines = [f"• {n}" for n in bad[:12]] + (["• ..."] if len(bad) > 12 else [])
        messagebox.showwarning("Receive accounts", "\n".join([fa_text("These did not connect:")] + lines), parent=self)
