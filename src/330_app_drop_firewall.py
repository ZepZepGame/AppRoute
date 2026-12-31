    # ---------- drop / import ----------
    def on_drop(self, files):
        shared = [f for f in files if self.share_sniff(f)]      # SH2: فایل اکانت دریافتی، از هر تبی
        if shared:
            for f in shared:
                self.share_import(f)
            files = [f for f in files if f not in shared]
            if not files:
                return
        if self.current_tab() != "programs":
            self.select_tab("programs")         # Drop فقط برای لیست برنامه‌هاست
        save, rest = None, []
        for f in files:
            try:
                data = backup_read_save(f)
            except BackupError as e:
                messagebox.showerror("Restore", f"{os.path.basename(f)}\n{e}", parent=self)
                continue
            if data is None:
                rest.append(f)
            elif save is None:                  # چند فایل داده با هم: فقط اولی
                save = (os.path.basename(f), data)
        if rest:
            self.add_paths(rest)
        if save and not self.bk_busy("Restore"):
            man = {"created": "", "encrypted": False, "stripped": False}
            self.bk_apply_dialog(man, save[1], save[0], default_mode="replace")

    def edit_special(self):
        self.mini_guard()           # M6.1: دیالوگ به پنجره‌ی کامل نیاز دارد
        it = self.selected()
        if it:
            self.special_dialog(it)
        else:
            self.flash(fa_text('First select a row'))

    def special_dialog(self, it=None):
        """M4.3: ساخت/ویرایش «شورتکات خاص»: برنامه + گزینه‌های قالب (مثلا پروفایل Chrome) → یک آیتم عادی."""
        if it is not None and not isinstance(it.get("special"), dict):
            messagebox.showinfo("Special shortcut", fa_text('This item is not a Special one. To create: Add ▾ > Special shortcut...'), parent=self)
            return
        sp = (it or {}).get("special") or {}
        dlg = tk.Toplevel(self)
        dlg.title("Edit special shortcut" if it else "Special shortcut")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)
        load_special_templates(os.path.join(SM_DIR, "special_templates.json"))
        apps = find_special_apps()
        by_label = {f"{t}  \u2014  {p}": p for t, p in apps}
        v_exe = tk.StringVar(value=sp.get("exe", ""))
        v_name = tk.StringVar(value=(it or {}).get("name", ""))
        v_prev = tk.StringVar()
        v_cd = tk.StringVar(value=str((it or {}).get("cooldown_h") or ""))
        choices = self.tunnel_choices()
        tun_by_label = {lbl: ref for lbl, ref in choices}
        cur_ref = (it or {}).get("tunnel", "")
        v_tun = tk.StringVar(value=next((lbl for lbl, ref in choices if ref == cur_ref), choices[0][0]))
        st = {"touched": bool(it), "vars": {}, "labels": {}}      # labels: برچسب نمایشی -> مقدار واقعی پروفایل

        ttk.Label(frm, text="Program").grid(row=0, column=0, sticky="w", pady=3)
        cb = ttk.Combobox(frm, textvariable=v_exe, values=list(by_label), width=58)
        cb.grid(row=0, column=1, sticky="ew", pady=3)

        def browse_exe():
            p = filedialog.askopenfilename(parent=dlg, title="Program",
                                           filetypes=[("Programs", "*.exe"), ("All files", "*.*")])
            if p:
                v_exe.set(os.path.normpath(p))

        ttk.Button(frm, text="...", width=3, command=browse_exe).grid(row=0, column=2, padx=(4, 0))
        ttk.Label(frm, text=fa_text('Pick the program from the list (popular installed ones) or browse to its exe with ...'),
                  foreground="#666").grid(row=1, column=1, sticky="w")
        head = ttk.Label(frm, font=("", 10, "bold"))
        head.grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 2))
        ff = ttk.Frame(frm)
        ff.grid(row=3, column=0, columnspan=3, sticky="ew")
        ff.columnconfigure(1, weight=1)

        def exe_path():
            p = v_exe.get().strip()
            return by_label.get(p, p).strip('"')

        def collect():
            o = {}
            for key, var in st["vars"].items():
                val = var.get()
                o[key] = st["labels"].get(val, val) if isinstance(val, str) else bool(val)
            return {k: v for k, v in o.items() if v not in ("", False, None)}

        def profile_label():
            val = st["vars"].get("profile")
            return val.get() if val is not None and val.get() in st["labels"] else ""

        def refresh(*_a):
            exe = exe_path()
            kind = special_kind(exe)
            o = collect()
            tgt, _wd = build_special_cmdline(exe, kind, o) if exe else ("", "")
            v_prev.set(tgt)
            if not st["touched"] and exe:
                v_name.set(suggest_special_name(exe, kind, o, profile_label().split(" (")[0]))

        def rebuild(*_a):
            for w in ff.winfo_children():
                w.destroy()
            st["vars"], st["labels"] = {}, {}
            exe = exe_path()
            kind = special_kind(exe)
            head.config(text=f"Template: {SPECIAL_TITLES[kind]}" + ("" if exe else fa_text('  (select the program first)')))
            note.config(text=(fa_text('For a separate tunnel account per item (several countries at once, no core restart): just pick the tunnel account. For Chrome/Edge/Brave tick Isolated profile or give a separate User Data dir; VS Code is isolated automatically; for Firefox give a separate Profile (one per item); for Claude Desktop the account name is enough. Without these, the tunnel covers the whole exe, all profiles get one account and Kill closes all windows. If the program is already open, the Running state may be inaccurate.')
                              if kind in SHARED_EXE_KINDS else ""))
            saved = sp.get("opts") if special_kind(sp.get("exe", "")) == kind and sp.get("exe") == exe else {}
            saved = saved or {}
            row = 0
            for key, label, typ in SPECIAL_FIELDS[kind] + [("extra", "Extra arguments", "text")]:
                if typ == "check":
                    var = tk.BooleanVar(value=bool(saved.get(key)))
                    ttk.Checkbutton(ff, text=label, variable=var).grid(row=row, column=1, sticky="w", pady=1)
                else:
                    var = tk.StringVar(value=str(saved.get(key, "")))
                    ttk.Label(ff, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))
                    if typ == "profile":
                        profs = special_profiles(exe)
                        st["labels"] = {lbl: val for val, lbl in profs}
                        back = {val: lbl for val, lbl in profs}
                        var.set(back.get(saved.get(key, ""), str(saved.get(key, ""))))
                        ttk.Combobox(ff, textvariable=var, values=[lbl for _v, lbl in profs]).grid(
                            row=row, column=1, sticky="ew")
                    else:
                        ttk.Entry(ff, textvariable=var).grid(row=row, column=1, sticky="ew")
                        if typ in ("dir", "file"):
                            def pick(v=var, t=typ):
                                p = (filedialog.askdirectory(parent=dlg) if t == "dir"
                                     else filedialog.askopenfilename(parent=dlg))
                                if p:
                                    v.set(os.path.normpath(p))
                            ttk.Button(ff, text="...", width=3, command=pick).grid(row=row, column=2, padx=(4, 0))
                st["vars"][key] = var
                var.trace_add("write", refresh)
                row += 1
            if kind == "chromium" and chromium_root(exe):
                for en, fa in (("Isolated profile (separate tunnel account)", "پروفایل جدا (اکانت تونل مستقل)"),
                               ("With a tunnel account, this shortcut gets its own copy of the browser profile and you will have to sign in again in it. Close the browser before the first Start. Turn on?",
                                "وقتی اکانت تونل انتخاب شده باشد، این شورتکات نسخه‌ی جدای خودش از پروفایل مرورگر را می‌گیرد و باید دوباره در آن وارد حساب شوید. پیش از اولین اجرا مرورگر را ببندید. روشن شود؟")):
                    FA_UI.setdefault(en, fa)
                    FA_REV.setdefault(FA_UI[en], en)
                iso = tk.BooleanVar(value=bool(saved.get("isolated", True)))

                def iso_warn(v=iso):
                    if v.get() and not messagebox.askokcancel(
                            "Special shortcut", fa_text('With a tunnel account, this shortcut gets its own copy of the browser profile and you will have to sign in again in it. Close the browser before the first Start. Turn on?'),
                            icon="warning", parent=dlg):
                        v.set(False)

                ttk.Checkbutton(ff, text="Isolated profile (separate tunnel account)", variable=iso,
                                command=iso_warn).grid(row=row, column=1, sticky="w", pady=1)
                st["vars"]["isolated"] = iso
            refresh()

        cb.bind("<<ComboboxSelected>>", lambda e: v_exe.set(by_label.get(cb.get(), cb.get())))
        v_exe.trace_add("write", lambda *a: (dlg.after(50, rebuild) if st.get("exe") != exe_path() else None,
                                             st.__setitem__("exe", exe_path())))

        ttk.Label(frm, text="Command").grid(row=4, column=0, sticky="w", pady=(10, 3))
        ttk.Entry(frm, textvariable=v_prev, state="readonly").grid(row=4, column=1, columnspan=2, sticky="ew", pady=(10, 3))
        ttk.Label(frm, text="Name").grid(row=5, column=0, sticky="w", pady=3)
        ne = ttk.Entry(frm, textvariable=v_name)
        ne.grid(row=5, column=1, columnspan=2, sticky="ew", pady=3)
        ne.bind("<KeyPress>", lambda e: st.__setitem__("touched", True))
        ttk.Label(frm, text="Tunnel").grid(row=6, column=0, sticky="w", pady=3)
        ttk.Combobox(frm, textvariable=v_tun, values=[lbl for lbl, _r in choices], state="readonly").grid(
            row=6, column=1, columnspan=2, sticky="ew", pady=3)
        ttk.Label(frm, text="Cooldown (hours)").grid(row=7, column=0, sticky="w", pady=3)
        ttk.Entry(frm, textvariable=v_cd, width=10).grid(row=7, column=1, sticky="w", pady=3)

        def ok():
            exe = exe_path()
            if not exe or not os.path.isfile(exe):
                messagebox.showerror("Special shortcut", fa_text('Program file not found.'), parent=dlg)
                return
            kind = special_kind(exe)
            o = collect()
            if "isolated" in st["vars"]:          # خاموش هم باید ذخیره شود چون پیش‌فرض روشن است
                o["isolated"] = bool(st["vars"]["isolated"].get())
            tgt, wd = build_special_cmdline(exe, kind, o)
            name = v_name.get().strip() or suggest_special_name(exe, kind, o)
            ref = tun_by_label.get(v_tun.get(), "")
            try:
                cd = float(v_cd.get().strip().replace(",", ".") or 0)
            except ValueError:
                messagebox.showerror("Special shortcut", fa_text('Cooldown must be a number (hours).'), parent=dlg)
                return
            running = bool(it) and self.states.get(it["id"]) == "running"
            target = it if it else self.new_item(tgt, wd, name)
            target.update(target=tgt, start_in=wd, name=name, special={"kind": kind, "exe": exe, "opts": o})
            if not running:
                target["tunnel"] = ref
            if cd > 0:
                target["cooldown_h"] = cd
            elif "cooldown_h" in target and it:
                target.pop("cooldown_h")
            self.save()
            self.refresh_tree(select=target["id"])
            self.log(f"special shortcut {'edited' if it else 'created'}: kind={kind} name={name!r}")
            if running:
                self.flash(fa_text('The program is running; the change applies on the next Start (tunnel unchanged)'))
            dlg.destroy()

        def test_run():
            exe = exe_path()
            if not os.path.isfile(exe):
                messagebox.showerror("Test run", fa_text('Program file not found.'), parent=dlg)
                return
            tgt, wd = build_special_cmdline(exe, special_kind(exe), collect())
            try:
                subprocess.Popen(tgt, cwd=wd if os.path.isdir(wd) else None)
            except OSError as e:
                messagebox.showerror("Test run", str(e), parent=dlg)

        note = ttk.Label(frm, foreground="#a60", wraplength=480, justify="right")
        note.grid(row=9, column=0, columnspan=3, sticky="w", pady=(8, 0))
        foot = ttk.Frame(dlg, padding=(12, 0, 12, 12))            # U3: دکمه‌ها ثابت پایین
        foot.pack(side="bottom", fill="x", before=frm)
        bb = ttk.Frame(foot)
        bb.pack(side="right")
        if not it:                                                # U5: «افزودن پیشرفته» داخل افزودن شورتکات
            def custom():
                dlg.destroy()
                self.add_item()
            ttk.Button(foot, text="Custom command...", command=custom).pack(side="left")
        ttk.Button(bb, text="Test run", command=test_run).pack(side="left", padx=4)
        ttk.Button(bb, text="Save" if it else "Create", command=ok).pack(side="left", padx=4)
        ttk.Button(bb, text="Cancel", command=dlg.destroy).pack(side="left")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        st["exe"] = exe_path()
        rebuild()

    def add_files_dialog(self):
        """M3.1: یک دکمه‌ی Add — انتخاب چندفایلی exe/lnk/bat/cmd/url/هر فایل (همان مسیر add_paths: نام، Target، Start in و آیکون خودکار؛ lnk هدف واقعی‌اش را می‌سازد)."""
        paths = filedialog.askopenfilenames(
            parent=self, title="Add program / shortcut",
            filetypes=[("Programs & shortcuts", "*.exe *.lnk *.bat *.cmd *.url"), ("Programs", "*.exe"),
                       ("All files", "*.*")])
        if paths:
            self.add_paths([os.path.normpath(p) for p in paths])

    def resolve_lnks(self, paths):
        """Target / Arguments / Start in رو از چند فایل .lnk با یک بار اجرای PowerShell می‌خونه."""
        ps = r'''[Console]::OutputEncoding=[Text.Encoding]::UTF8
$w=New-Object -ComObject WScript.Shell
foreach($p in $env:SM_LNKS.Split('|')){
  try{ $s=$w.CreateShortcut($p); "$($s.TargetPath)`t$($s.Arguments)`t$($s.WorkingDirectory)`t$($s.IconLocation)" }
  catch{ "`t`t`t" }
}'''
        enc = base64.b64encode(ps.encode("utf-16-le")).decode()
        env = dict(os.environ, SM_LNKS="|".join(paths))
        res = {}
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                capture_output=True, text=True, encoding="utf-8-sig", env=env,
                stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=60).stdout
            lines = out.split("\n")
            for p, line in zip(paths, lines):
                parts = line.rstrip("\r\n").split("\t") + ["", "", "", ""]
                res[p] = tuple(x.strip() for x in parts[:4])
        except Exception:
            pass
        return res

    def fix_lnk_targets(self, items):
        """Target از نوع .lnk -> exe واقعی؛ وگرنه پروسه شناسایی نمی‌شه و Kill/تونل کار نمی‌کنه."""
        todo = {}
        for it in items:
            p = (it.get("target") or "").strip().strip('"')
            if p.lower().endswith(".lnk") and os.path.isfile(p):
                todo[it["id"]] = p
        if not (IS_WIN and todo):
            return
        info = self.resolve_lnks(list(todo.values()))
        for it in items:
            target, args, wd, icon = info.get(todo.get(it["id"]), ("", "", "", ""))
            if target.lower().endswith((".exe", ".com")) and os.path.isfile(target):
                it["target"] = f'"{target}"' + (f" {args}" if args else "")
                it["start_in"] = wd if wd and os.path.isdir(wd) else os.path.dirname(target)
                if not it.get("icon") and parse_icon_ref(icon)[0]:
                    it["icon"] = icon
                self.log(f"lnk resolved: {it.get('name')!r} -> {target}")
                self.save_soon()
            elif it["id"] in todo:
                self.log(f"lnk not resolved: {it.get('name')!r} target={target!r}; "
                         f"matching by name {lnk_exe_name(todo[it['id']])!r}")

    def is_self_item(self, it):
        """آیتمی که خود همین مدیر را اجرا می‌کند (میان‌بر برنامه داخل خودش)."""
        text = f"{it.get('target', '')} {it.get('process', '')}".lower()
        if "shortcut_manager.py" in text or "approute.exe" in text:
            return True
        return bool(getattr(sys, "frozen", False)) and sys.executable.lower() in text

    def add_paths(self, paths):
        paths = [p for p in paths if os.path.isfile(p)]
        confs = [p for p in paths if wireguard_conf_file(p)]     # کانفیگ وایرگارد = اکانت تونل، نه برنامه
        for p in confs:
            self.acc_imported(lambda p=p: self.tunnel_import_file(p))
        paths = [p for p in paths if p not in confs]
        psi = [p for p in paths if psiphon_config_file(p)]        # کانفیگ سایفون = اکانت تونل
        for p in psi:
            self.psiphon_add(p)
        paths = [p for p in paths if p not in psi]
        ovpns = [p for p in paths if p.lower().endswith(".ovpn")]   # فایل اوپن‌وی‌پی‌ان = اکانت تونل
        for p in ovpns:
            self.ovpn_add_file(p)
        paths = [p for p in paths if p not in ovpns]
        if not paths:
            return
        lnks = [p for p in paths if p.lower().endswith(".lnk")]
        info = self.resolve_lnks(lnks) if (lnks and IS_WIN) else {}
        last = None
        bad = []
        before = len(self.items)
        for p in paths:
            name = os.path.splitext(os.path.basename(p))[0]   # اسم اصلی شورتکات/برنامه
            if p in info and info[p][0]:
                target, args, wd, icon = info[p]
                cmd = f'"{target}"' + (f" {args}" if args else "")
                last = self.new_item(cmd, wd or os.path.dirname(target), name)
                icon_path = parse_icon_ref(icon)[0]          # ",0" = همان آیکون Target
                if icon_path and os.path.normcase(icon_path) != os.path.normcase(target):
                    last["icon"] = icon
            elif p in lnks:
                # مثلا برنامه‌های Store: Target نداره، خود .lnk رو اجرا می‌کنیم
                bad.append(os.path.basename(p))
                last = self.new_item(p, os.path.dirname(p), name)
            else:
                last = self.new_item(p, os.path.dirname(p), name)
        mine = [i for i in self.items[before:] if self.is_self_item(i)]   # خود برنامه به لیست خودش اضافه نمی‌شود
        if mine:
            for i in mine:
                self.items.remove(i)
            if last in mine:
                last = None
            messagebox.showinfo("Import", fa_text("AppRoute itself cannot be added to its own list."), parent=self)
        self.ask_route(self.items[before:])
        self.ask_isolate(self.items[before:])
        self.same_exe_check(self.items[before:])                # TT1 (340)
        self.ask_cooldown(self.items[before:])
        self.save()
        self.refresh_tree(select=last["id"] if last else None)
        if bad:
            messagebox.showinfo(
                "Import",
                fa_text('No Target was found for these files; the .lnk itself was added:\n') + "\n".join(bad) +
                fa_text("\n\nFor exact detection and Kill, put the program's exe name in the Process field."))

    def ask_cooldown(self, new):
        """بعد از افزودن بپرس برنامه کول‌داون می‌خواهد یا نه (تنظیم ask_cooldown_add خاموش = پیش‌فرض، بدون سؤال)."""
        if not new or not self.settings.get("ask_cooldown_add", False):
            return
        who = f"«{new[0]['name']}»" if len(new) == 1 else fa_text('{0} new programs').format(len(new))
        if not messagebox.askyesno("Cooldown", fa_text('Should {0} have a cooldown after closing?\n\nYes = {1} hours (can be changed in Edit)\nNo = no cooldown').format(who, "%g" % COOLDOWN_HOURS), parent=self):
            for it in new:
                it["no_cooldown"] = True

    def ask_isolate(self, new):
        """مرورگر تازه: پروفایل جدا پیش‌فرض روشن است؛ اگر از تونل رد می‌شود پرسیده می‌شود."""
        new = [it for it in new if self.iso_exe(it)]
        if not new:
            return
        on = True
        if any(self.tunnel_ref(it) not in (None, "", "off", "manual") for it in new):
            en = "Give each new browser shortcut its own profile and tunnel account?\n\nYes = separate (you sign in once again in it)\nNo = shared browser profile (all windows use one tunnel)"
            FA_UI.setdefault(en, "برای هر شورتکات تازه‌ی مرورگر پروفایل و اکانت تونل جدا باشد؟\n\nبله = جدا (یک بار دوباره در آن وارد حساب می‌شوید)\nخیر = پروفایل مشترک مرورگر (همه‌ی پنجره‌ها یک تونل دارند)")
            FA_REV.setdefault(FA_UI[en], en)
            on = messagebox.askyesno("Tunnel", fa_text(en), parent=self)
        for it in new:
            self.set_iso(it, on)

    def ask_route(self, new):
        """B2: بعد از افزودن ساده بپرس برنامه از تونل رد شود یا آزاد باشد (یک بار برای همه‌ی انتخاب‌شده‌ها).
        بدون هیچ اکانت تونل سؤالی نیست (برنامه آزاد است)."""
        if not new or not self.tstore.data.get("accounts") or not self.settings.get("ask_tunnel_add", True):
            return
        who = f"«{new[0]['name']}»" if len(new) == 1 else fa_text('{0} new programs').format(len(new))
        if messagebox.askyesno("Tunnel", fa_text('Send {0} through the tunnel?\n\nYes = through tunnel\nNo = free (no tunnel)').format(who), parent=self):
            if self.default_route_ref():
                ref = ""
            else:
                da = self.tstore.data.get("default_account") or ""
                if any(a.get("id") == da for a in self.tstore.data.get("accounts", [])):
                    ref = da
                else:
                    self.ensure_auto_all()
                    ref = group_ref({"id": self.AUTO_ALL_ID})
        else:
            ref = "off"
        for it in new:
            it["tunnel"] = ref

    # ---------- proxy ----------
    def refresh_title(self):
        c = self._counts
        fa = get_lang() == "fa"
        if self._flash and time.time() < self._flash[1]:
            first = self._flash[0]
        elif fa:             # Y2: عنوان کاملا فارسی (هم‌جهت، بدون کلمه‌ی انگلیسی مانده)
            first = (fa_text('{0}: {1}   {2}: {3}   Total: {4}').format(state_fa('Running'), c['running'], state_fa('Cooldown'), c['cooldown'] + c['soon'], len(self.items)))
        else:
            first = f"Running: {c['running']}   Cooldown: {c['cooldown'] + c['soon']}   Total: {len(self.items)}"
        parts = [first]
        if self.admin:
            parts.append(state_fa("Admin"))
        # RLM ابتدای رشته: جهت کل عنوان همیشه یکسان (هوک wm_title هم موقع نیاز همین را می‌گذارد؛ دوباره نمی‌گذارد)
        self.title(("\u200f" if fa else "") + f"AppRoute {APP_VERSION} [{os.path.basename(APP_DIR)}]  -  "
                   + "   |   ".join(parts))

    def proxy_cfg(self):
        s = self.settings
        host = s["proxy_host"].strip()
        port = str(s["proxy_port"]).strip()
        if not host or not port.isdigit() or not 1 <= int(port) <= 65535:
            raise ProxyError(fa_text('Proxy IP / port is not set (pick an account from right-click > Tunnel).'))
        try:
            ip = socket.gethostbyname(host)
        except OSError:
            raise ProxyError(fa_text('Proxy address "{0}" could not be resolved (only IPv4 is supported).').format(host))
        port = int(port)
        socks = s["proxy_type"] == "socks5"
        return {"type": s["proxy_type"], "host": host, "ip": ip, "port": port,
                "user": (s.get("proxy_user") or "").strip(), "pass": s.get("proxy_pass") or "",
                "url": f"{'socks5h' if socks else 'http'}://{ip}:{port}",
                "url_browser": f"{'socks5' if socks else 'http'}://{ip}:{port}"}

    def item_wants_proxy(self, it):
        m = it.get("proxy", "")
        return m == "on" or (m == "" and bool(self.settings["proxy_on"]))

    def proxy_env(self, px, local=True):
        env = dict(os.environ)
        for k in list(env):
            if k.lower() in ("http_proxy", "https_proxy", "all_proxy", "ftp_proxy", "no_proxy"):
                del env[k]
        names = ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"]
        if not IS_WIN:
            names += [n.lower() for n in names]
        for n in names:
            env[n] = px["url"]
        env["NO_PROXY"] = NO_PROXY_LOCAL if local else ""
        return env

    def expand_proxy(self, text, px):
        if "{proxy" not in text:
            return text
        vals = {"{proxy_url}": px["url_browser"] if px else "", "{proxy_host}": px["ip"] if px else "",
                "{proxy_port}": str(px["port"]) if px else "",
                "{proxy}": f"{px['ip']}:{px['port']}" if px else ""}
        for k, val in vals.items():
            text = text.replace(k, val)
        return text

    def add_proxy_args(self, cmd, it, px):
        exe = exe_from_target(it["target"])
        if os.path.basename(exe).lower() in CHROMIUM_EXES and "--proxy-server" not in cmd:
            cmd += f' --proxy-server="{px["url_browser"]}"'
            local = it.get("local_direct", True)
            cmd += f' --proxy-bypass-list="{CHROMIUM_BYPASS_LOCAL if local else "<-loopback>"}"'
            cmd += ' --force-webrtc-ip-handling-policy=disable_non_proxied_udp'
            cmd += ' --webrtc-ip-handling-policy=disable_non_proxied_udp'
            if px["type"] != "socks5":
                keep = " , EXCLUDE localhost" if local else ""
                cmd += f' --host-resolver-rules="MAP * ~NOTFOUND , EXCLUDE {px["ip"]}{keep}"'
        return cmd

    # --- فایروال ویندوز (حالت Strict) ---
    def netsh(self, *args):
        try:
            r = subprocess.run(["netsh", "advfirewall", "firewall", *args], capture_output=True, text=True,
                               errors="replace", stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=30)
            return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
        except Exception as e:
            return 1, str(e)

    def fw_paths(self, it):
        paths, names = {}, []
        exe = exe_from_target(it["target"])
        if exe.lower().endswith((".exe", ".com")) and os.path.isfile(exe):
            paths[os.path.normcase(exe)] = exe
        for kind, val in match_specs(it):
            if kind == "path":
                if os.path.isfile(val):
                    paths[os.path.normcase(val)] = val
            else:
                names.append(val)
        if not paths:
            raise ProxyError(fa_text('Strict mode needs the full exe path: set Target to an exe or write the full exe path in Process.'))
        covered = {os.path.basename(x).lower() for x in paths.values()}
        missing = [n for n in names if n not in covered]
        if missing:
            raise ProxyError(fa_text('Process has names without a full path, which the firewall cannot restrict:\n')
                             + ", ".join(missing) + fa_text('\nWrite the full exe path.'))
        return list(paths.values())

    def fw_add(self, name, path, remoteip, protocol="any", remoteport=None):
        args = ["add", "rule", f"name={name}", "dir=out", "action=block", f"program={path}",
                "enable=yes", "profile=any", f"remoteip={remoteip}", f"protocol={protocol}"]
        if remoteport:
            args.append(f"remoteport={remoteport}")
        rc, out = self.netsh(*args)
        return rc == 0, out

    def fw_block_one(self, name, pth, px, local=True):
        """سه قانون Block برای یک exe: هر IPv4 جز پروکسی، کل IPv6، پورت‌های دیگه‌ی IP پروکسی."""
        ip = px["ip"]
        ok, out = self.fw_add(name, pth, ipv4_except_local(ip) if local else ipv4_except(ip))
        if not ok:
            return False, out
        ok6 = False
        cands = ("::/0", "::-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff")
        for cand in ((LOCAL_V6_EXCEPT,) + cands if local else cands):
            ok6, out = self.fw_add(name, pth, cand)
            if ok6:
                break
        if not ok6:
            return False, out
        pe = ports_except(px["port"])
        if pe and not (local and is_local_ip(ip)):      # پروکسی روی خود سیستم/LAN: بقیه‌ی پورت‌ها (MCP) آزاد
            ok, out = self.fw_add(name, pth, ip, "tcp", pe)
            if not ok:
                return False, out
        return True, ""

    def app_root(self, it):
        """پوشه‌ی برنامه (از روی exe توی Target)؛ اگه ریشه‌ی درایو یا پوشه‌ی سیستمی بود خالی برمی‌گردونه."""
        exe = item_exe(it)
        root = os.path.dirname(exe) if exe and not exe.lower().endswith(".lnk") else ""   # پوشه‌ی شورتکات ≠ پوشه‌ی برنامه
        if not root or not os.path.isdir(root):
            return ""
        r = os.path.normcase(os.path.abspath(root))
        drive, tail = os.path.splitdrive(r)
        parts = [x for x in tail.split(os.sep) if x]
        bad = (os.path.normcase(os.environ.get("WINDIR", r"c:\windows")),
               os.path.normcase(os.environ.get("ProgramFiles", r"c:\program files")),
               os.path.normcase(os.environ.get("ProgramFiles(x86)", r"c:\program files (x86)")),
               os.path.normcase(os.path.expanduser("~")))
        if len(parts) < 2 or r in bad or r.startswith(bad[0] + os.sep):
            return ""          # کل پوشه‌ی ویندوز (System32 و ...) هیچ‌وقت «پوشه‌ی برنامه» حساب نمی‌شه
        return root

    def fw_folder_exes(self, it, limit=250):
        """همه‌ی exe‌های پوشه‌ی برنامه (و زیرپوشه‌ها)؛ لانچر/آپدیتر/هلپرها هم محدود بشن."""
        if not (self.settings.get("proxy_cover_dir", True) or self.lockdown_on()):
            return []
        root = self.app_root(it)
        if not root:
            return []
        out = []
        for dp, dn, fn in os.walk(root):
            if dp[len(root):].count(os.sep) >= 4:
                dn[:] = []
            for f in fn:
                if f.lower().endswith(".exe"):
                    out.append(os.path.join(dp, f))
                    if len(out) >= limit:
                        return out
        return out

    def fw_apply(self, it, px):
        """برنامه رو طوری محدود می‌کنه که فقط به ip:port پروکسی بتونه وصل بشه (بقیه‌ی اینترنت/LAN بلاک)."""
        if not IS_WIN:
            raise ProxyError(fa_text('Strict mode works only on Windows.'))
        if not self.admin:
            raise NeedAdmin(fa_text('Strict mode (firewall) needs Administrator rights.'))
        paths = self.fw_paths(it)
        seen = {os.path.normcase(x) for x in paths}
        for x in self.fw_folder_exes(it):
            if os.path.normcase(x) not in seen:
                seen.add(os.path.normcase(x))
                paths.append(x)
        name = FW_PREFIX + it["id"]
        self.netsh("delete", "rule", f"name={name}")
        err = None
        for pth in paths:
            ok, out = self.fw_block_one(name, pth, px, it.get("local_direct", True))
            if not ok:
                err = out
                break
        if err is not None:
            self.netsh("delete", "rule", f"name={name}")
            it["fw"] = False
            raise ProxyError(fa_text('Could not create the firewall rule:\n') + (err[:400] or fa_text('(no message)')))
        self.fw_cov[it["id"]] = seen
        it["fw"] = True
        self.save_soon()

    def fw_cover_tree(self, it):
        """هر زیرپروسه‌ی جدیدی (با exe جدید) از درخت برنامه رو هم همون لحظه محدود می‌کنه."""
        if not (IS_WIN and self.admin and it.get("fw")):
            return
        iid = it["id"]
        cov = self.fw_cov.setdefault(iid, set())
        new = []
        retry = self.__dict__.setdefault("_fw_retry", {})   # قانون ناموفق: هر 30 ثانیه، نه هر ثانیه
        now = time.time()
        for pid in self.owned.get(iid, {}):
            info = self.proc_info.get(pid)
            if info and info[1] and info[1].lower().endswith(".exe"):
                k = os.path.normcase(info[1])
                if k not in cov and retry.get((iid, k), 0) <= now:
                    new.append((k, info[1]))
        if not new:
            return
        try:
            px = self.proxy_cfg()
        except ProxyError:
            return
        name = FW_PREFIX + iid
        for k, pth in new:
            ok, out = self.fw_block_one(name, pth, px, it.get("local_direct", True))
            if ok:
                cov.add(k)
            else:
                retry[(iid, k)] = now + 30
                self.log(f"firewall: rule failed for {it['name']!r}: {out[:200]}")

    # ---------- قفل «فقط تونل» (9A.1): قانون دائمی، مستقل از هسته و خود مدیر ----------
    def lock_apply(self, it, more=()):
        """قبل از اجرا: همه‌ی exeهای برنامه رو قفل می‌کنه. هر خطا = ProxyError (برنامه نباید اجرا بشه)."""
        if not IS_WIN:
            raise ProxyError(fa_text('The "tunnel only" lock works only on Windows.'))
        if not self.admin:
            raise NeedAdmin(fa_text('The "tunnel only" lock needs Administrator rights.'))
        if not firewall_enabled():
            raise ProxyError(fa_text('Windows Firewall is off; the "tunnel only" lock has no effect without it. Turn it on.'))
        name = LOCK_PREFIX + it["id"]
        if it.get("lock_paths") and self.netsh("show", "rule", f"name={name}")[0] != 0:
            it["lock_paths"] = []          # قانون‌ها از بیرون پاک شدن -> دوباره بساز
        paths = self.fw_paths(it) + self.fw_folder_exes(it) + list(more)
        paths += [p for p in it.get("px_paths", []) if os.path.isfile(p)]
        done = it.setdefault("lock_paths", [])
        have = {os.path.normcase(p) for p in done}
        todo = []
        for p in paths:
            if os.path.normcase(p) not in have and not self.tunnel_skip_path(p):
                have.add(os.path.normcase(p))
                todo.append(p)
        try:
            for n, p in enumerate(todo, 1):
                self.flash(fa_text('"Tunnel only" lock: {0} / {1}').format(n, len(todo)), 60)
                self.update_idletasks()
                for localip, remoteip in lock_rule_specs():
                    rc, out = self.netsh("add", "rule", f"name={name}", "dir=out", "action=block", f"program={p}",
                                         "enable=yes", "profile=any", f"localip={localip}",
                                         f"remoteip={remoteip}", "protocol=any")
                    if rc != 0:
                        raise ProxyError(fa_text('Could not create the lock rule:\n') + out[:400])
                done.append(p)
        finally:
            if todo:
                self._flash = None
                self.refresh_title()
                self.save_soon()
                self.log(f"lock: {it['name']!r} {len(done)} exe")

    def lock_remove(self, it):
        """-> True اگه دیگه قانونی نمونده."""
        if IS_WIN and (it.get("lock_paths") or it.get("strict")):
            if not self.admin:
                return False
            name = LOCK_PREFIX + it["id"]
            self.netsh("delete", "rule", f"name={name}")
            if self.netsh("show", "rule", f"name={name}")[0] == 0:
                return False
        it["lock_paths"] = []
        self.save_soon()
        return True

    def fw_remove(self, it):
        if IS_WIN:
            if not self.admin:
                return          # بدون ادمین نمی‌شه پاک کرد؛ flag می‌مونه تا دفعه‌ی بعد
            self.netsh("delete", "rule", f"name={FW_PREFIX}{it['id']}")
        self.fw_cov.pop(it["id"], None)
        it["fw"] = False
        self.save_soon()

    def fw_stale_names(self, names):
        """SZ9: از نام قانون‌ها فقط قانون پروکسیِ مانده (برنامه‌ی بسته یا حذف‌شده). kill-switch (ks-) و نگهبان خروج (guard-) دست نمی‌خورند."""
        if not self.items:              # لیست خالی/لود نشده: چیزی پاک نشود
            return []
        busy = {i["id"] for i in self.items if self.states.get(i["id"]) == "running" or self.owned.get(i["id"])
                or self.pids.get(i["id"]) or i["id"] in self.jobs}
        out = []
        for n in sorted(set(names)):
            rest = n[len(FW_PREFIX):]
            if n.startswith(FW_PREFIX) and not rest.startswith(("ks-", "guard-")) and rest not in busy:
                out.append(n)
        return out

    def fw_cleanup_stale(self):
        """SZ9: پاکسازی بی‌صدای قانون‌های قدیمی پروکسی (فقط Admin)؛ قفل «فقط تونل» و Lockdown پیشوند دیگری دارند."""
        if not (IS_WIN and self.admin):
            return
        ps = f"Get-NetFirewallRule -DisplayName '{FW_PREFIX}*' -ErrorAction SilentlyContinue | ForEach-Object {{ $_.DisplayName }}"

        def work():
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                               errors="replace", stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=60)
            return [x.strip() for x in r.stdout.splitlines() if x.strip()]

        def done(ok, names):
            if not ok:
                self.log(f"firewall cleanup failed: {names}")
                return
            gone = {n for n in self.fw_stale_names(names) if self.netsh("delete", "rule", f"name={n}")[0] == 0}
            if not gone:
                return
            for it in self.items:
                if FW_PREFIX + it["id"] in gone:
                    it["fw"] = False
                    self.fw_cov.pop(it["id"], None)
            self.save_soon()
            self.log(f"firewall: {len(gone)} old proxy rule(s) removed")
        self.run_bg(work, done)


    def restart_admin(self, ask=True):
        if not IS_WIN:
            return
        if self.admin:
            messagebox.showinfo("Administrator", fa_text('The program is already running as Administrator.'))
            return
        if ask and not messagebox.askyesno("Administrator", fa_text('Reopen the program as Administrator?')):
            return
        import ctypes
        exe = sys.executable
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        try:
            params = self_args() + " --relaunch"
            if LOCAL_APPDATA:                     # N7
                params += " " + subprocess.list2cmdline(["--localappdata", LOCAL_APPDATA])
            r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        except Exception:
            r = 0
        if r > 32:
            try:
                self.settings["geometry"] = self.geometry()
            except tk.TclError:
                pass
            self.save()
            self.destroy()
        else:
            messagebox.showwarning("Administrator", fa_text('Could not run as Administrator (UAC declined?).'))

    # --- پنجره‌ی تنظیمات / تست ---
    def brand_window(self):
        """آیکون برنامه (تصویر داخل کد، بدون فایل جانبی) و Splash کوتاه (10.9). -> پنجره‌ی Splash یا None."""
        try:
            icon = img_asset(self, "app32")                     # B6 (198)
            self.app_icon = icon
            self.iconphoto(True, *[img_asset(self, n) for n in ("app256", "app64", "app48") if n in IMG_DATA],
                           icon, img_asset(self, "app16"))
            if "--minimized" in sys.argv:
                return None
            splash = tk.Toplevel(self)
            splash.overrideredirect(True)
            splash.attributes("-topmost", True)
            tk.Label(splash, image=img_asset(self, "app48"), text=f"  AppRoute {APP_VERSION}", compound="left",
                     bg="#ffffff", padx=28, pady=18, relief="solid", borderwidth=1).pack()
            x, y = (self.winfo_screenwidth() - 280) // 2, (self.winfo_screenheight() - 80) // 2
            splash.geometry(f"+{x}+{y}")
            splash.update()
            return splash
        except tk.TclError:
            return None

    def show_about(self):
        fa = get_lang() == "fa"
        intro = ("مدیر برنامه‌ها با مسیر شبکه‌ی جدا برای هر برنامه: اکانت‌ها و زنجیره‌ها، تور، اپرا، هولا، اوپن‌وی‌پی‌ان و سایفون، و دستیار هوش مصنوعی." if fa else
                 "Program manager with a separate network route per program: accounts and chains, Tor, Opera, Hola, "
                 "OpenVPN and Psiphon, plus an AI assistant.")
        data = ("داده‌ها روی همین رایانه می‌ماند (در پوشه‌ی داده‌ی برنامه):" if fa else
                "Data stays on this computer, in:") + "\n" + DATA_ROOT
        credits = ("sing-box (SagerNet), GPL-3.0-or-later\nhttps://github.com/SagerNet/sing-box"
                   "\nXray-core (XTLS), MPL-2.0\nhttps://github.com/XTLS/Xray-core"
                   "\nsm-tor (own client, not official Tor), GPL-3.0; obfs4 (Yawning Angel)"
                   "\nopera-proxy, hola-proxy (Snawoot), MIT"
                   "\nNatural Earth, world-atlas; flag-icons (MIT)")
        if psiphon_available():
            credits += ("\npsiphon-tunnel-core (Psiphon Inc.), GPL-3.0\nhttps://www.gnu.org/licenses/gpl-3.0.html\n"
                        + psiphon_source_link())
        messagebox.showinfo("About", "\n\n".join((f"AppRoute {APP_VERSION}", intro, credits, data)), parent=self)

    CHANGES_TEXT = (
        "What's new\n"
        "\n"
        "Version 2.2\n"
        "• Added: Xray core next to sing-box (XHTTP, mKCP, VLESS encryption, Reality), with a core choice per account: Auto / sing-box / Xray. sing-box updated to 1.14.11.\n"
        "• Failed tests show the reason; accounts in menus are ordered by test result and grouped by subscription.\n"
        "• Simpler Add / Edit window, rename by clicking the name, scrolling in tall dialogs.\n"
        "• Mini bar: speed graph, connection indicator, system proxy button. Route summary in the Traffic tab. New icons.\n"
        "• Routing rules can apply to tunneled programs, selected programs or the whole system, with ready rules.\n"
        "\n"
        "Version 2.1\n"
        "• Fixed: Google / Gmail accounts looked signed out when Chrome (or another Chromium browser) was started from the app. Browsers now start with normal user rights.\n"
        "\n"
        "Tunnel\n"
        "• sing-box core inside the app (TUN, per-program routing, Lockdown, Verify/Diagnose).\n"
        "• Tunnel entire system (final route = chosen account/group) and System proxy / PAC.\n"
        "• Auto groups with Failover, periodic delay of the active accounts, subscription quota warnings.\n"
        "• Map tab with the 'You' marker, Loc column, traffic per program and limits.\n"
        "• Per program 'Also use proxy' (Edit): besides the tunnel rule the program gets a local proxy 127.0.0.1:<own port> bound to its own account.\n"
        "\n"
        "Programs & Mini\n"
        "• Mini bar on four edges (drag an empty spot of the bar to any screen edge or monitor and it snaps there; Reserve / Overlay / Auto-hide): single click = select + details, double click = Start,\n"
        "  cooldown slider on tiles, tabs Programs / Tunnel / Traffic / AI.\n"
        "• Special shortcuts (browser profiles), Sort/Arrange, tags, bulk edit, undo.\n"
        "\n"
        "AI & tools\n"
        "• Floating AI panel with adjustable selected text, history, form filling, saved phrases.\n"
        "• Hotkeys (global + per program), command line --show / --start / --kill, optional Lock, Backup & Restore (optionally encrypted).\n"
        "\n"
        "Look\n"
        "• Dark theme by default, accent colors, effects (On / Reduced / Off), Persian UI, setup wizard.\n"
        "• One tabbed Settings window (Options > Settings, Ctrl+,): General, Tunnel & Network, AI & Hotkeys, Backup & Updates.\n"
        "• Simpler main window: Programs / Tunnel / Accounts toolbars keep the daily buttons; the rest moved to menus and right-click.\n"
        "\n"
        "Easier for new users\n"
        "• Connect / Disconnect button (Programs tab and Mini): adds a link from the clipboard, picks the fastest healthy account and starts the core.\n"
        "• Simple / Advanced mode (Settings > General): Simple shows only Programs, Connect and the status light. Switching never turns off a Lockdown, Guard or any saved setting.\n"
        "• Three clear routes per program: VPN (an account), Direct, Best automatic. 'Default account' follows the starred account. Free / Guarded / Release stay under Advanced.\n"
        "• Quick check (one window) and 'Fix it' buttons with plain sentences; Diagnose / Verify start with a short summary.\n"
        "• Presets (Programs tab, Mini, tray): one click sets the route of all programs; save your own.\n"
        "• Health column for accounts, 'This app's IP' on right-click, merged notifications, '?' tips and 'What is this column?' on table headers, Settings search and per-tab reset.\n"
    )

    def show_changes(self):
        """11.9: خلاصه‌ی تغییرات (Help > What's new). tk.Text معمولی؛ فقط‌خواندنی ولی انتخاب/کپی کار می‌کند (R11)."""
        dlg = tk.Toplevel(self)
        dlg.title("What's new")
        dlg.transient(self)
        dlg.geometry("620x420")
        dlg.minsize(360, 240)
        frm = ttk.Frame(dlg, padding=8)
        frm.pack(fill="both", expand=True)
        txt = tk.Text(frm, wrap="word", height=10, width=40)
        sb = ttk.Scrollbar(frm, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        if get_lang() == "fa":                      # FA3: متن فارسی در 156d
            txt.insert("1.0", fa_text("CHANGES_TEXT"))
            txt.tag_configure("rtl", justify="right")
            txt.tag_add("rtl", "1.0", "end")
        else:
            txt.insert("1.0", self.CHANGES_TEXT)
        txt.bind("<Key>", lambda e: None if (e.state & 4) else "break")      # فقط Ctrl+C/A مجاز
        ttk.Button(dlg, text="Close", command=dlg.destroy).pack(pady=(0, 8))
        dlg.bind("<Escape>", lambda e: dlg.destroy())

    def show_help(self):
        # B4: فارسی ساده و بدون انگلیسی وسط جمله؛ کلیدها هر کدام در خط جدا (ترتیب جمله‌ها به هم نریزد)
        txt = "\n".join((
            fa_text('Getting started'),
            fa_text('• To add a program, press "Add" or drag its file onto the window.'),
            fa_text('• After adding, you are asked whether it goes through the tunnel or stays free.'),
            fa_text('• "Connect" finds the best healthy account and turns the tunnel on.'),
            fa_text('• If you copied an account link, the same button also adds it.'),
            fa_text('• If something goes wrong, click the status light and choose "Fix it".'),
            "",
            fa_text('Working with programs'),
            fa_text('• Double-click a program name to run it or bring it to front.'),
            fa_text('• Right-click a program for everything else.'),
            fa_text('• The "Times" submenu is for the timer and cooldown.'),
            fa_text('• The "More" submenu is for copy, tags and undo.'),
            fa_text('• Drag rows with the mouse to reorder.'),
            fa_text('• Green means running. Red means you must wait. Yellow means less than two minutes left.'),
            "",
            fa_text('Tunnel'),
            fa_text('• Each program can use one account, the automatic best account, or direct internet.'),
            fa_text('• Only that program uses the tunnel; the rest of the computer stays as before.'),
            fa_text('• To turn the tunnel on, the program must run with Windows administrator rights.'),
            fa_text('• "This app\'s IP" in the right-click menu shows where the program exits from.'),
            fa_text('• "Lockdown" blocks tunneled programs\' internet while the tunnel is down.'),
            fa_text('• "Restore internet" always opens this lock.'),
            fa_text('• Two tunnel cores work together; the right one is chosen automatically for each account.'),
            fa_text('• If a test says a second core is needed, install it from the Tunnel tab, Core section.'),
            "",
            fa_text('Mini mode and Simple mode'),
            fa_text('• Mini mode is a small bar at the screen edge, opened from the View menu.'),
            fa_text('• Drag an empty part of the bar to dock it to any screen edge.'),
            fa_text("• The program icon is next to the clock. If you don't see it, open the small arrow there."),
            fa_text('• Simple mode shows only everyday things. Your settings are not erased.'),
            "",
            fa_text('Settings'),
            fa_text('• All settings are in the "Options" menu, under "Settings".'),
            fa_text('• Language, theme, app lock, hotkeys and backup are there too.'),
            fa_text('• The AI assistant is in the last tab.'),
            "",
            fa_text('Capturing text and asking the AI'),
            fa_text('• In any program, select text or point at it with the mouse, then use the shortcut.'),
            fa_text('• The program takes the text and sends it with your question to the AI service. The answer appears in a small panel.'),
            fa_text('• If there is a picture under the mouse, the picture is sent.'),
            fa_text('• Mouse shortcuts must be turned on. The option is in the assistant tab.'),
            fa_text('• In Settings, under AI, you can change the service, the ready questions and the shortcut of each question.'),
            fa_text('• History keeps earlier answers. In private mode nothing is saved.'),
            fa_text('• Shortcuts do not work in programs on the excluded list.'),
            fa_text('• The text or picture is sent outside your computer. Do not select passwords or confidential information.'),
            fa_text('Open the question list:'), "Alt + Left click",
            fa_text('Plain explanation of the text:'), "Ctrl + Right click",
            "",
            fa_text('Hotkeys'),
            fa_text('Edit program:'), "F2",
            fa_text('Move row:'), "Alt + Up / Down",
            fa_text('Mini mode:'), "Ctrl + Shift + M",
            fa_text('Command list:'), "Ctrl + K",
            fa_text('Show or hide the window:'), "Ctrl + Alt + Space",
            fa_text('App lock:'), "Ctrl + L",
            fa_text('Settings window:'), "Ctrl + ,",
            fa_text('Fill a form with AI:'), "Alt + Shift + F",
            fa_text('If you forget the lock password, run the program with:'), "--reset-lock",
        ))
        if IS_WIN and not self.drop_ok:
            txt += fa_text('\n\nDragging files onto the window could not be enabled. Use the "Add" button.')
        dlg = tk.Toplevel(self)                    # متن بلند است: پنجره‌ی Text اسکرول‌دار (messagebox در صفحه‌ی کوچک بریده می‌شد)
        dlg.title("Usage")
        dlg.transient(self)
        dlg.geometry("760x520")
        dlg.minsize(380, 260)
        frm = ttk.Frame(dlg, padding=8)
        frm.pack(fill="both", expand=True)
        tx = tk.Text(frm, wrap="word", height=10, width=40)
        sb = ttk.Scrollbar(frm, orient="vertical", command=tx.yview)
        tx.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tx.pack(side="left", fill="both", expand=True)
        tx.tag_configure("rtl", justify="right", spacing3=4)               # متن فارسی راست‌چین
        tx.insert("1.0", "\n".join(("\u200f" if _RE_FA_LETTER.search(ln) else "\u200e") + ln
                                    for ln in txt.split("\n")), "rtl")      # خط فارسی RLM، خط فقط‌کلید LRM
        tx.bind("<Key>", lambda e: None if (e.state & 4) else "break")      # فقط Ctrl+C/A مجاز (R11)
        ttk.Button(dlg, text="Close", command=dlg.destroy).pack(pady=(0, 8))
        dlg.bind("<Escape>", lambda e: dlg.destroy())

    # ---------- اکانت‌های تونل / کارهای پس‌زمینه ----------
    def migrate_proxy(self):
        """رابط پروکسی حذف شد: تنظیم قبلی هر برنامه به Tunnel منتقل می‌شود تا مسیرش عوض نشود."""
        if self.settings.get("proxy_engine") != "builtin":
            return
        target = self.tstore.data.get("default_account") or ("manual" if self.settings.get("proxy_host") else "")
        changed, left = 0, 0
        for it in self.items:
            mode = it.get("proxy", "")
            wants = self.item_wants_proxy(it)
            if mode == "off":
                it.update(tunnel="off", proxy="")
            elif wants and not it.get("tunnel"):
                if not target:          # مقصدی نیست: دست نزن تا بی‌صدا مستقیم نشود
                    left += 1
                    continue
                it.update(tunnel=target, proxy="")
            elif mode:
                it["proxy"] = ""
            else:
                continue
            changed += 1
        if not left and self.settings.get("proxy_on"):
            self.settings["proxy_on"] = False
            changed += 1
        if changed:
            self.log(f"proxy settings migrated to Tunnel: {changed}")
            self.save_soon()

    def init_tunnel(self):
        self.tstore = TunnelStore()
        self.tstore.load()
        self.migrate_proxy()
        self.after(10000, self.fw_cleanup_stale)     # SZ9: بعد از چند tick تا وضعیت برنامه‌ها معلوم باشد
        lp = getattr(self, "_legacy_pf", None) or {}
        if lp:                                       # one-time migration of old UDP/LAN options (only if the user had turned them off)
            with self.tstore.lock:
                if lp.get("pf_udp") is False:
                    self.tstore.data.setdefault("settings", {}).setdefault("tun_udp", False)
                if lp.get("pf_bypass_lan") is False:
                    self.tstore.data.setdefault("routing", {}).setdefault("bypass_lan", False)
            self.tstore.save()
        self._bgq = queue.Queue()
        self._sub_busy = set()
        self._sel_lock = threading.Lock()
        self.after(150, self._bg_poll)
        self.after(15000, self.sub_auto_check)
        self.init_core()
        paths = (DATA_FILE, self.tstore.path, os.path.join(SM_DIR, "ai.json"))
        self.run_bg(lambda: daily_backup(os.path.join(SM_DIR, "backups"), paths),
                    lambda ok, res: None if ok else self.log(f"backup: failed: {type(res).__name__}"))
        self.after(500, lambda: self.fix_lnk_targets(self.items))
        self.after(1200, self.lockdown_startup)

    def run_bg(self, fn, cb=None):
        """fn توی یه thread اجرا می‌شه؛ cb(ok, نتیجه_یا_exception) فقط توی thread اصلی Tk صدا زده می‌شه."""
        def work():
            try:
                res = (True, fn())
            except Exception as e:
                res = (False, e)
            self._bgq.put((cb, res))
        threading.Thread(target=work, daemon=True).start()

