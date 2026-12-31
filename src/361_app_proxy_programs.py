    # ---------- W1: آدرس/پورت پروکسی محلی (مثل v2rayN) + W2: برنامه‌های متصل به هر اکانت ----------
    # W1: mixed-in هسته (SOCKS5 + HTTP روی یک پورت) همان پروکسی است که برنامه‌های دیگر می‌توانند بهش وصل شوند؛ ترافیکش از
    #     سلکتور proxy-select (اکانت پیش‌فرض یا اکانتی که با «Use for proxy port» انتخاب شده) رد می‌شود.
    # W2: راست‌کلیک روی اکانت > «Programs on this account...» = لیست Programs را به آن اکانت وصل/جدا کن؛ ستون «Programs» هم نشان می‌دهد.
    FA_UI.setdefault("Copied", "کپی شد")
    FA_UI.setdefault("For a fixed port: Settings > Core settings", "برای پورت ثابت: تنظیمات > تنظیمات هسته")
    FA_UI.setdefault("The port is not fixed; start the core or set a fixed Mixed port in Settings > Core settings",
                     "پورت ثابت نیست؛ هسته را روشن کنید یا در تنظیمات > تنظیمات هسته، Mixed port ثابت بگذارید")

    def proxy_addr_build(self, bar):
        """کمبوی آدرس پروکسی داخل نوار هسته (bar = WrapBar)؛ انتخاب هر گزینه همان متن را کپی می‌کند."""
        g = bar.add_group()
        ttk.Label(g, text="Proxy:").pack(side="left")
        var = tk.StringVar(value="")
        box = ttk.Combobox(g, textvariable=var, width=24, state="readonly", postcommand=self.proxy_addr_choices)
        box.pack(side="left", padx=4)
        box.bind("<<ComboboxSelected>>", lambda e: self.proxy_addr_selected())
        box.bind("<MouseWheel>", lambda e: "break")          # چرخ موس نباید ناخواسته کپی کند
        self.speed_lbl = ttk.Label(bar)      # نمایش داده نمی‌شود (خواست کاربر)؛ سرعت فقط در نمودار/گیج بالاست
        base = fa_text('Local proxy address (SOCKS5 + HTTP on the same port): enter it in any program with a proxy setting to route it through the chosen account. Works only while the core is on.')
        tip = Tip(box, base, lambda: getattr(self, "_pal", None))
        self._proxy_ui = {"var": var, "box": box, "tip": tip, "base": base, "last": None}

    def proxy_addr_ips(self):
        """IPهای LAN این کامپیوتر (برای وقتی Allow LAN روشن است)؛ آدرس TUN و loopback حذف می‌شوند."""
        out = []
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("10.255.255.255", 1))            # بسته‌ای فرستاده نمی‌شود؛ فقط مسیر پیش‌فرض را می‌پرسد
                out.append(s.getsockname()[0])
            finally:
                s.close()
        except OSError:
            pass
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                if ip not in out:
                    out.append(ip)
        except OSError:
            pass
        return [ip for ip in out if ip and not ip.startswith(("127.", "0.", "169.254.", "172.19.0."))]

    def proxy_addr_info(self):
        run = bool(self.core.running())
        port = int((self.core.session or {}).get("mixed_port") or 0) if run else int(self.core_cfg("mixed_port") or 0)
        with self.tstore.lock:
            lan = bool((self.tstore.data.get("settings") or {}).get("allow_lan", TUN_DEFAULTS.get("allow_lan", False)))
        live = run and self._tcfg is not None             # هسته‌ی تست (بدون TUN) هیچ‌وقت روی LAN باز نمی‌شود
        return {"run": run, "port": port, "lan": bool(lan and live)}

    def proxy_exit_name(self):
        """اکانتی که پورت پروکسی الان از آن خارج می‌شود (انتخاب دستی همین اجرا، وگرنه پیش‌فرض)."""
        pe = getattr(self, "_proxy_exit", None)
        aid = pe[1] if pe and pe[0] == self.core.started_at else self.tstore.data.get("default_account")
        a = self.tstore.get_account(aid) if aid else None
        return (a.get("name") or a.get("address") or "") if a else ""

    def proxy_addr_update(self):
        ui = getattr(self, "_proxy_ui", None)
        if not ui:
            return
        i = self.proxy_addr_info()
        if i["port"]:
            addr = f"127.0.0.1:{i['port']}"
            note = "SOCKS5 + HTTP"
            if i["run"]:
                nm = self.proxy_exit_name()
                note += f"  →  {nm}" if nm else ""
            else:
                note += fa_text('  (only while the core is on)')
            if i["lan"]:
                ips = self.proxy_addr_ips()
                if ips:
                    note += "   LAN: " + ", ".join(f"{ip}:{i['port']}" for ip in ips[:3])
        else:
            addr = "(random on start)"
            note = fa_text('For a fixed port: Settings > Core settings')
        if ui["last"] != (addr, note):
            ui["last"] = (addr, note)
            ui["var"].set(addr)
            ui["tip"].text = note + "\n" + ui["base"]        # وضعیت پورت/خروجی/LAN در راهنمای کمبو

    def proxy_addr_choices(self):
        """لیست کمبو هنگام باز شدن ساخته می‌شود (IPهای LAN فقط وقتی لازم است خوانده شوند)."""
        i = self.proxy_addr_info()
        hosts = ["127.0.0.1"] + (self.proxy_addr_ips() if i["lan"] else [])
        values = [tpl.format(h=h, p=i["port"]) for h in hosts
                  for tpl in ("{h}:{p}", "socks5://{h}:{p}", "http://{h}:{p}")] if i["port"] else []
        self._proxy_ui["box"].configure(values=values)
        if not values:
            self.flash(fa_text('The port is not fixed; start the core or set a fixed Mixed port in Settings > Core settings'), 6)

    def proxy_addr_selected(self):
        ui = self._proxy_ui
        ui["box"].selection_clear()
        self.proxy_addr_copy(ui["var"].get())

    def proxy_addr_copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.toast(fa_text("Copied"), 2)

    def acc_proxy_use(self):
        """پورت پروکسی محلی را همین الان (بدون ری‌استارت هسته) از اکانت انتخاب‌شده رد کن."""
        sel = self.acc_selected()
        if not sel:
            self.tun_status.config(text=fa_text('Select an account in the table first.'))
            return "break"
        a = sel[0]
        if not self.core.running() or not self.core.clash:
            self.tun_status.config(text=fa_text('The core is off; press Start first (or make the account Default).'))
            return "break"
        started = self.core.started_at
        name = a.get("name") or a.get("address") or str(a["id"])[:6]

        def job():
            self.core.clash.select("proxy-select", acct_tag(a))

        def done(ok, res):
            if ok:
                self._proxy_exit = (started, a["id"])
                self.log(f"proxy port: exit account -> {str(a['id'])[:6]}")
                self.tun_status.config(text=fa_text('Proxy port now goes through "{0}"').format(name))
                self.proxy_addr_update()
            else:
                self.log(f"proxy port: select failed: {mask_secret(str(res))[:150]}")
                self.tun_status.config(text=fa_text('This account is not in the current core config; press Set as default and restart the core.'))
        self.run_bg(job, done)
        return "break"

    def acc_apps_map(self):
        """id اکانت -> اسم برنامه‌های لیست Programs که صریحا روی آن اکانت تنظیم شده‌اند."""
        out = {}
        for it in self.items:
            t = it.get("tunnel", "")
            if t and t not in ("off", "manual") and it.get("proxy") != "off":
                out.setdefault(t, []).append(it.get("name") or "?")
        return out

    def acc_apps_text(self, aid):
        names = getattr(self, "_acc_apps", {}).get(aid, [])
        if not names:
            return ""
        return ", ".join(names[:3]) + (f" +{len(names) - 3}" if len(names) > 3 else "")

    def acc_programs(self):
        """دیالوگ: کدام برنامه‌های لیست Programs به اکانت انتخاب‌شده وصل باشند (تیک = وصل؛ بی‌تیک = جدا و برگشت به Default)."""
        sel = self.acc_selected()
        if not sel:
            self.tun_status.config(text=fa_text('Select an account in the table first.'))
            return "break"
        if not self.items:
            self.tun_status.config(text=fa_text('The Programs list is empty; add a program in the Programs tab first.'))
            return "break"
        acc = sel[0]
        aid = acc["id"]
        title = acc.get("name") or acc.get("address") or str(aid)[:6]
        names = {a["id"]: (a.get("name") or a.get("address") or "?") for a in self.tstore.data.get("accounts", [])}
        dlg = tk.Toplevel(self)
        dlg.title(f"Programs on account: {title}")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, justify="left", wraplength=460,
                  text=fa_text('Tick the programs that should use this account (shortcuts and special programs). Each shows its current account; unticking moves it from this account back to Default.')).pack(anchor="w")
        box = ttk.Frame(frm)
        box.pack(fill="both", expand=True, pady=6)
        lb = tk.Listbox(box, selectmode="multiple", height=14, width=64, exportselection=False, activestyle="none")
        sb = ttk.Scrollbar(box, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        items = list(self.items)
        for n, it in enumerate(items):
            cur = self.tunnel_label(it, names) or "—"
            lb.insert("end", f"{it.get('name') or '?'}    [{cur}]")
            if it.get("tunnel", "") == aid:
                lb.selection_set(n)
        info = ttk.Label(frm, text="")
        info.pack(anchor="w")

        def apply():
            chosen = set(lb.curselection())
            attach = [it for n, it in enumerate(items) if n in chosen and it.get("tunnel", "") != aid]
            detach = [it for n, it in enumerate(items) if n not in chosen and it.get("tunnel", "") == aid]
            if not attach and not detach:
                dlg.destroy()
                return
            if not messagebox.askyesno("Programs on account",
                                       fa_text('Attach {0} programs to "{1}" and detach {2} programs from it?').format(len(attach), title, len(detach)), parent=dlg):
                return
            done_a = done_d = 0
            for it in attach:
                if self.confirm_unguard(it, aid, "", dlg):
                    it.update(tunnel=aid, proxy="")
                    done_a += 1
            for it in detach:
                if not self.confirm_unguard(it, "", "", dlg):
                    continue
                if it.get("strict"):                                    # قفل «فقط تونل» وگرنه بعد از جدا شدن هم بسته می‌ماند
                    if not self.lock_remove(it):
                        messagebox.showwarning("Programs on account", fa_text('The lock of "{0}" was not removed (Administrator needed).').format(it['name']), parent=dlg)
                        continue
                    it["strict"] = False
                it.update(tunnel="", proxy="")
                done_d += 1
                if it["id"] in self.tunnel_live:
                    self.free_now(it)
            self.log(f"account programs: {str(aid)[:6]} +{done_a} -{done_d}")
            self.save_soon()
            if done_a and self.core.running():
                try:
                    self.tunnel_sync()
                except Exception as e:
                    self.log(f"account programs: sync failed: {e}")
            self.view_refresh()
            self._acc_sig = None
            self.acc_refresh()
            msg = fa_text('{0}: {1} programs attached, {2} detached (applies on the next Start)').format(title, done_a, done_d)
            self.tun_status.config(text=msg)
            self.flash(msg, 8)
            dlg.destroy()

        bar = ttk.Frame(frm)
        bar.pack(fill="x", pady=(4, 0))
        ttk.Button(bar, text="Select all", command=lambda: lb.selection_set(0, "end")).pack(side="left")
        ttk.Button(bar, text="Clear", command=lambda: lb.selection_clear(0, "end")).pack(side="left", padx=4)
        ttk.Button(bar, text="Apply", command=apply).pack(side="right")
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="right", padx=4)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg)
        self._modal(dlg)
        return "break"
