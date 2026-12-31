    # ---------- فاز 9T (T1.1/T1.4): Diagnose tunnel + تست واقعی بعد از Start ----------
    def tunnel_e2e_async(self):
        """T1.4: بعد از Start، خارج از نخ اصلی؛ فقط هشدار (Start را بلاک نمی‌کند)."""
        sess = self.core.session or {}
        if not self.core.running() or not sess.get("mixed_port") or time.time() - getattr(self, "_e2e_last", 0) < 120:
            return
        self._e2e_last = time.time()
        port = sess["mixed_port"]

        def done(ok, res):
            if not ok:
                self.log(f"e2e check error: {mask_secret(str(res))[:150]}")
                return
            for _s, _k, txt in res:
                self.log("e2e: " + txt)
            bad = [k for s, k, _t in res if s is False]
            if bad:
                self.flash(fa_text("Tunnel: the account delay test passes but the real internet test failed ({bad}) - run Tools > Diagnose tunnel")
                           .format(bad=", ".join(bad)), 25)
        self.run_bg(lambda: tunnel_e2e_check(port), done)

    def diag_window(self, title, text, path="", summary=None):
        """summary (Y6) = (ok, مشکل, کار پیشنهادی, [(برچسب, تابع)]): اول خلاصه‌ی سه‌خطی؛ گزارش کامل زیر «Details» جمع‌شده؛
        Copy report همان گزارش کامل را کپی می‌کند. بدون summary رفتار قبلی."""
        w = tk.Toplevel(self)
        w.title(title)
        w.geometry("620x240" if summary else "860x580")
        bar = ttk.Frame(w)
        bar.pack(side="bottom", fill="x", padx=8, pady=6)
        box = ttk.Frame(w)
        if summary:
            ok, problem, todo, acts = summary
            sm = ttk.Frame(w)
            sm.pack(side="top", fill="x", padx=12, pady=(12, 0))
            head = fa_text("\u2714 Healthy") if ok else fa_text("\u2716 The problem is here: {problem}").format(problem=problem)
            side = ("right", "e") if get_lang() == "fa" else ("left", "w")
            ttk.Label(sm, text=head, wraplength=580, justify=side[0], anchor=side[1]).pack(fill="x")
            if not ok and todo:
                ttk.Label(sm, text=fa_text("\u2190 Do this: {todo}").format(todo=todo), wraplength=580, justify=side[0], anchor=side[1]).pack(fill="x", pady=(6, 0))
            if acts:
                ab = ttk.Frame(sm)
                ab.pack(anchor="e", pady=(8, 0))
                for lab, fn in acts:
                    ttk.Button(ab, text=lab, command=lambda f=fn: (w.destroy(), f())).pack(side="left", padx=3)
            det = ttk.Button(bar, text="Details \u25b8")
            det.pack(side="left", padx=(0, 6))

            def toggle():
                if box.winfo_ismapped():
                    box.pack_forget()
                    w.geometry("620x240")
                    det.configure(text="Details \u25b8")
                else:
                    box.pack(fill="both", expand=True, padx=8, pady=(8, 0))
                    w.geometry("860x580")
                    det.configure(text="Details \u25be")
            det.configure(command=toggle)
        else:
            box.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        t = tk.Text(box, wrap="word", font=("Consolas", 9))
        sb = ttk.Scrollbar(box, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.insert("1.0", text)

        def copy():
            self.clipboard_clear()
            self.clipboard_append(text)
        ttk.Button(bar, text="Copy report" if summary else "Copy all", command=copy).pack(side="left")
        if path and IS_WIN:
            ttk.Button(bar, text="Open file", command=lambda: os.startfile(path)).pack(side="left", padx=6)
        ttk.Button(bar, text="Close", command=w.destroy).pack(side="right")
        return w

    def tunnel_diagnose(self):
        """T1.1: تست لایه‌ای فقط‌خواندنی مسیر تونل -> پنجره + لاگ + sm_data\\logs\\tunnel_diag.txt (بدون اسرار)."""
        if getattr(self, "_diag_busy", False):
            return
        core = self.core
        FA_UI.setdefault("This program is not running through the tunnel now; the leak check was skipped.",
                         "این برنامه الان از تونل اجرا نشده؛ بررسی نشتی انجام نشد.")
        sel, snap, extra = self.selected(), None, []       # SZ8: برنامه‌ی انتخاب‌شده هم بررسی می‌شود
        if sel:
            extra = ["", "---- Program ----"] + self.diagnose_lines(sel)
            if sel["id"] not in self.tunnel_live:
                extra += ["", fa_text("This program is not running through the tunnel now; the leak check was skipped.")]
            elif self.inst_on(sel):
                extra += ["", fa_text("This profile is connected to its own account through the dedicated proxy 127.0.0.1:{0}.\nTo test: open an IP site (e.g. my-ip) in this profile; it should show that account's country.").format(self.inst_port(sel))]
            else:
                snap = self.tunnel_verify_snapshot(sel)
        apps = []
        for it in self.items:
            if self.tunnel_ref(it):
                owned = set()
                for pid in list(self.owned.get(it["id"], {})):
                    info = self.proc_info.get(pid)
                    if info and info[1]:
                        owned.add(os.path.normcase(info[1]))
                apps.append((it["name"], list(self.app_entries(it)), owned))
        lockdown = self.lockdown_on()

        def run_text(args, timeout=15):
            try:
                r = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
                return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
            except (OSError, subprocess.SubprocessError) as e:
                return -1, str(e)

        def tun_probe():
            _rc, txt = run_text(["netsh", "interface", "ipv4", "show", "interfaces"])
            found = TUN_NAME.lower() in txt.lower()
            _rc, rt = run_text(["route", "print", "-4"])
            n = sum(1 for ln in rt.splitlines() if "172.19.0." in ln)
            return found and n > 0, f"TUN adapter {TUN_NAME}: {'found' if found else 'NOT found'}; IPv4 route lines with 172.19.0.x: {n}"

        def firewall():
            out = []
            try:
                pol = read_firewall_policy()
            except (OSError, ImportError) as e:
                return [(None, f"Firewall policy unreadable: {e}")]
            blocked = all(v.endswith(",blockoutbound") for v in pol.values())
            out.append((None, "Firewall outbound default: " + ", ".join(f"{k}={v.split(',')[-1]}" for k, v in pol.items())))
            if lockdown:
                out.append((blocked, "Lockdown is ON: outbound default should be Block"))
                for n in LD_RULES:
                    rc, _o = run_text(["netsh", "advfirewall", "firewall", "show", "rule", f"name={LD_PREFIX}{n}"])
                    out.append((rc == 0, f"Allow rule {LD_PREFIX}{n}: {'present' if rc == 0 else 'MISSING'}"))
            elif blocked:
                out.append((False, "Lockdown is OFF but the outbound default is still Block (leftover) - run Restore internet"))
            _rc, txt = run_text(["netsh", "advfirewall", "firewall", "show", "rule", "name=all"], 40)
            names = sorted(set(re.findall(r"SM(?:Proxy|Lock)[\w-]*", txt)))
            ks = [n for n in names if n.startswith(FW_PREFIX + "ks-")]
            out.append((None, f"Firewall rules made by this app: {len(names)}" + (f" ({', '.join(names[:12])})" if names else "")))
            if ks and core.running():
                out.append((False, "Leftover kill-switch rule(s) while the core is running (they block the app): " + ", ".join(ks)))
            return out

        def resolve():
            try:
                ips = sorted({i[4][0] for i in socket.getaddrinfo("example.com", 443, socket.AF_UNSPEC, socket.SOCK_STREAM)})
            except OSError as e:
                return False, f"System DNS: resolving example.com failed: {e}"
            bad = [ip for ip in ips if ipaddress.ip_address(ip.split("%")[0]).is_private or ip.startswith("198.18.")]
            return not bad, f"System DNS: example.com -> {', '.join(ips[:4])}" + ("  (private/fake address!)" if bad else "")

        def cfg_check():
            if not core.cfg_path or not os.path.isfile(core.cfg_path):
                return None, "sing-box check: config file not found"
            try:
                r = subprocess.run([core.exe_path(), "check", "-c", core.cfg_path], capture_output=True, timeout=30,
                                   cwd=CORE_DIR, creationflags=NO_WINDOW)
            except (OSError, subprocess.SubprocessError) as e:
                return None, f"sing-box check not run: {e}"
            out = mask_secret((r.stdout + r.stderr).decode("utf-8", "replace").strip())[:500]
            return r.returncode == 0, "sing-box check: " + (out or "OK")
        env = {"admin": self.admin, "core_ver": core.version(), "core_state": core.state, "last_error": core.last_error,
               "wintun": core.wintun_present(), "lockdown": lockdown, "clash": core.clash,
               "mixed_port": (core.session or {}).get("mixed_port"), "apps": apps, "ring": list(core.ring),
               "resolve": resolve, "cfg_check": cfg_check}
        if IS_WIN:
            env["tun_probe"], env["firewall"] = tun_probe, firewall
        self._diag_busy = True
        self.flash("Diagnose tunnel...", 90)

        def work():
            try:
                now = core.clash.proxies()["proxies"]["proxy-select"].get("now", "") if core.clash else ""
            except (CoreError, KeyError, TypeError, AttributeError):
                now = ""
            env["tag"] = now if now and now != "direct" else ""
            res = tunnel_diag_run(env)
            verify = None
            if snap:
                try:
                    verify = self.tunnel_verify_run(snap)
                except (CoreError, OSError) as e:
                    verify = ([f"Verify tunnel: {e}"], [])
            return res, verify

        def done(ok, res):
            self._diag_busy = False
            self._flash = None
            self.refresh_title()
            if not ok:
                self.log(f"diagnose tunnel error: {mask_secret(str(res))[:200]}")
                messagebox.showerror("Diagnose tunnel", mask_secret(str(res)), parent=self)
                return
            res, verify = res
            lines, failed = tunnel_diag_report(res)
            verdict = tunnel_diag_verdict(res)
            text = (f"Diagnose tunnel  -  AppRoute {APP_VERSION}  -  {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"{failed} check(s) FAILED\n\n" + "\n".join(lines) + "\n\n>>> " + verdict + "\n")
            for s in lines:
                self.log("diag: " + s.replace("\n", " | ")[:400])
            self.log("diag verdict: " + verdict)
            path = ""
            try:
                ensure_dir(LOGS_DIR)
                with open(DIAG_FILE, "w", encoding="utf-8") as f:
                    f.write(text)
                path = DIAG_FILE
            except OSError as e:
                self.log(f"diag file not written: {e}")
            summary = self.diag_summary(res, failed, verdict)                                              # Y6
            more = list(extra)
            if verify:
                more += ["", "---- Verify tunnel ----"] + verify[0]
                if verify[1] and summary[0]:          # تونل سالم ولی برنامه نشتی دارد
                    summary = self.verify_summary(snap, verify[1])
            if more:
                text += mask_secret("\n".join(more)) + "\n"
            self.diag_window("Diagnose tunnel", text, path, summary=summary)
        self.run_bg(work, done)

    # ---------- Verify tunnel (6.8) ----------
    def tunnel_verify_snapshot(self, it):
        """روی thread اصلی صدا بزن (به proc_info/owned دست می‌زنه)؛ داده‌ی ثابت برای tunnel_verify_run."""
        owned = set()
        for pid in list(self.owned.get(it["id"], {})):
            info = self.proc_info.get(pid)
            if info and info[1]:
                owned.add(os.path.normcase(info[1]))
        return {"name": it["name"], "entries": list(self.app_entries(it)), "owned": owned,
                "label": self.tunnel_label(it) or "-"}

    def tunnel_verify_run(self, snap):
        """blocking (فقط Clash API لوکال): -> (lines, leaks). خطا = CoreError."""
        if not self.core.running() or not self.core.clash:
            raise CoreError(fa_text('The tunnel core is off (this program was not started with the tunnel).'))
        data = self.core.clash.connections()
        rows, cnt = classify_tunnel_conns(data.get("connections") or [], snap["entries"], snap["owned"])
        lines = [f"Verify tunnel: {snap['name']}   account: {snap['label']}",
                 f"Connections of this app: {len(rows)}  (tunnel {cnt['tunnel']}, local-direct {cnt['local']}, "
                 f"LEAK {cnt['leak']}, blocked {cnt['blocked']}, other {cnt['other']})"]
        if cnt["leak"]:
            lines.append(fa_text("!! Leak warning: a direct connection to a non-local destination was seen (either a custom routing rule made it direct, or this program's exe is not in the rules)."))
        elif not rows:
            lines.append(fa_text('This program has no active connection; if it is using the network now, check Target/Process.'))
        else:
            lines.append(fa_text('No leak seen: all non-local connections went through the tunnel.'))
        lines.append("")
        lines += [r["text"] for r in rows[:60]]
        if len(rows) > 60:
            lines.append(fa_text('... and {0} more connections').format(len(rows) - 60))
        return lines, cnt["leak"]

    def tunnel_verify_now(self, it):
        return self.tunnel_verify_run(self.tunnel_verify_snapshot(it))

    def verify_tunnel(self):
        it = self.selected()
        if not it:
            self.flash(fa_text('First select a row'))
            return
        if it["id"] not in self.tunnel_live:
            messagebox.showinfo("Verify tunnel", fa_text('This program is not running with the tunnel now.\nStart it first (Running + tunnel account needed), then test again.'))
            return
        if self.inst_on(it):
            messagebox.showinfo("Verify tunnel", fa_text("This profile is connected to its own account through the dedicated proxy 127.0.0.1:{0}.\nTo test: open an IP site (e.g. my-ip) in this profile; it should show that account's country.").format(self.inst_port(it)))
            return
        snap = self.tunnel_verify_snapshot(it)
        self.flash("Verify tunnel...", 5)

        def done(ok, res):
            if not ok:
                self.log(f"verify tunnel failed: {res}")
                messagebox.showerror("Verify tunnel", str(res))
                return
            lines, leaks = res
            self.log(f"verify tunnel: {snap['name']!r} leaks={leaks}")
            self.diag_window("Verify tunnel", "\n".join(lines), summary=self.verify_summary(snap, leaks))      # Y6
        self.run_bg(lambda: self.tunnel_verify_run(snap), done)

    # ---------- kill-switch (6.6) ----------
    def killswitch_engage(self, crash=True, only=None):
        """هسته مرده/داره ری‌استارت می‌شه: برنامه‌های تونل‌شده‌ی در حال اجرا بلاک می‌شن (لوکال آزاد)."""
        if not IS_WIN:
            return
        for iid in list(only or self.tunnel_live):
            it = self.get(iid)
            if not it or self.states.get(iid) != "running" or self.inst_on(it):    # U19: قانون مسیر exe کل مرورگر را می‌بندد
                continue
            if crash and self.settings.get("ks_mode") == "kill":
                self.kill(iid, cooldown=False)
                continue
            if not self.admin:
                self.flash(fa_text('Kill-switch does not work without Administrator!'), 15, level="safety")
                return
            ap = self.tunnel_app(it, self.tunnel_live[iid])
            paths = {p for p in ap["paths"] if not self.tooling_path(p)}
            for pid in self.owned.get(iid, {}):
                info = self.proc_info.get(pid)
                if info and info[1] and info[1].lower().endswith(".exe") and not self.tooling_path(info[1]):      # U24
                    paths.add(info[1])
            local = self.lockdown_on() or it.get("local_direct", True)     # Lockdown: لوکال همیشه آزاد
            name = FW_PREFIX + "ks-" + iid
            it["ks"] = True
            for p in paths:
                ok, out = self.fw_add(name, p, ipv4_except_local("0.0.0.0") if local else "0.0.0.0-255.255.255.255")
                if not ok:
                    self.log(f"kill-switch: rule failed: {out[:200]}")
                if not (local and self.fw_add(name, p, LOCAL_V6_EXCEPT)[0]):
                    self.fw_add(name, p, "::/0")
            self.log(f"kill-switch: blocked {it['name']!r} ({len(paths)} exe)")
            if crash:
                self.flash(fa_text('Tunnel is down; internet of "{0}" is blocked for now').format(it['name']), 30, level="safety")
        self.save_soon()

    def killswitch_release(self):
        for it in self.items:
            if it.get("ks") and IS_WIN and self.admin:
                self.netsh("delete", "rule", f"name={FW_PREFIX}ks-{it['id']}")
                it["ks"] = False
                self.save_soon()

    def tooling_path(self, p):
        """U24: ابزارهای راه‌انداز MCP/پایتون کاربر (uv / uvx / uvw، پایتون‌های uv، کش و محیط‌های موقت uv) که فرزند برنامه‌ی تونل‌شده
        (مثلا Claude Desktop) اجرا می‌شوند؛ زنجیره‌ی uvx -> uv -> python سرور MCP یونیتی را بالا می‌آورد. اینها یاد گرفته نمی‌شوند
        و وارد قانون تونل/قفل/kill-switch نمی‌شوند (همان کاری که Release دستی برایشان می‌کرد)."""
        low = os.path.normcase(os.path.normpath(p or ""))
        roots = [os.path.join(os.path.expanduser("~"), ".local", "bin")]
        for var in ("APPDATA", "LOCALAPPDATA"):
            if os.environ.get(var):
                roots.append(os.path.join(os.environ[var], "uv"))
        return any(low.startswith(os.path.normcase(r) + os.sep) for r in roots)

    def tunnel_skip_path(self, p):
        low = os.path.normcase(p)
        win = os.path.normcase(os.environ.get("WINDIR", r"C:\Windows"))
        if low.startswith(win + os.sep) or os.path.basename(low) == "sing-box.exe" or self.tooling_path(p):
            return True
        exe = sys.executable
        return low in (os.path.normcase(exe), os.path.normcase(os.path.join(os.path.dirname(exe), "pythonw.exe")))

    # ---------- start / kill ----------
    def start(self, iid, auto=False, _delayed=False):
        it = self.get(iid)
        if not it:
            return

        def fail(title, text):
            if auto:                                  # اجرای خودکار: بدون پنجره؛ لاگ + نوتیف
                self.log(f"auto: not started {it['name']!r}: {text}")
                self.tray_notify("notify_exit", "Auto start failed", f"{it['name']}: {text}")
            else:
                messagebox.showerror(title, text)
        if self.states.get(iid) == "running":
            if not auto:
                messagebox.showinfo("Start", fa_text('This program is already Running.'))
            return
        if not it["target"].strip():
            if not auto:
                messagebox.showinfo("Start", fa_text('Target is empty. Right-click the row > Edit... and enter Target.'))
            return
        self.fix_lnk_targets([it])
        left = self.cooldown_left(it)
        if left > 0 and auto:
            self.log(f"auto: {it['name']!r} is in cooldown ({fmt(left)}), skipped")
            return
        dly = adv_cfg(it)["delay_s"]
        if dly and not _delayed:                      # 9C.3: Advanced > Start delay
            wait = self.__dict__.setdefault("_adv_wait", set())
            if iid not in wait:
                wait.add(iid)
                self.log(f"adv: {it['name']!r} will start in {dly}s")
                self.flash(fa_text('{0}: starting in {1} seconds').format(it['name'], dly), level="info", key="start-delay", many=fa_text('{0} programs: delayed start'))
                self.after(dly * 1000, lambda: (wait.discard(iid), self.start(iid, auto, _delayed=True)))
            return
        px = None
        warn_inst = False
        legacy = self.engine() == "legacy"
        ref = None if legacy else self.tunnel_ref(it)
        default_fb = (not legacy) and not it.get("tunnel") and (not it.get("strict") or not ref)      # U27: «Default» هرگز نباید مانع اجرا شود
        try:
            wants = legacy and self.item_wants_proxy(it)
            if wants or (ref == "manual"):
                px = self.proxy_cfg()
            if it.get("strict") and not legacy and not ref:           # U27: «فقط تونل» بدون تونل (Default/Free) معنی ندارد: قفل برداشته و برنامه معمولی اجرا می‌شود
                if self.lock_remove(it):
                    it["strict"] = False
                    self.log(f"strict lock removed for {it['name']!r} (no tunnel selected)")
                    self.flash(fa_text('"{0}": set to no tunnel, "tunnel only" lock removed').format(it['name']), 8)
            if it.get("strict"):
                if legacy or not ref:
                    raise ProxyError(fa_text('This program is "tunnel only": pick a tunnel account and set Engine = Built-in.'))
                self.lock_apply(it)
            if legacy:
                if wants and self.settings["proxy_strict"]:
                    self.fw_apply(it, px)
            elif ref:
                self.flash(fa_text('Tunnel: getting ready...'), 60)
                self.update_idletasks()
                self.tunnel_live[iid] = ref
                self.tunnel_sync()
                self.tunnel_preflight(ref)
                if self.inst_on(it):                               # U19: پورت پروکسی اختصاصی این پروفایل
                    self.inst_prepare(it)
                elif isinstance(it.get("special"), dict) and it["special"].get("kind") in self.INST_KINDS:
                    self.log(f"instance proxy OFF for {it.get('name')!r}: no separate --user-data-dir; the tunnel rule covers every "
                             "profile of this exe (one account only)")
                    warn_inst = True
                self.after(3000, self.tunnel_e2e_async)          # T1.4: تست واقعی (فقط هشدار)
                self._flash = None
                self.refresh_title()
                if warn_inst:
                    msg = 'For a separate VPN account per item: give it its own profile folder in Edit special shortcut and sign in there once'
                    FA_UI.setdefault(msg, 'برای اکانت جدا برای هر مورد: در ویرایش میانبر ویژه، پوشه‌ی پروفایل جدا بدهید و یک بار همان‌جا وارد شوید')
                    self.flash(fa_text(msg), 12)
        except NeedAdmin as e:
            self._flash = None
            self.tunnel_drop(iid)
            if not default_fb:
                if auto:
                    fail("Administrator", str(e))
                elif messagebox.askyesno("Administrator", fa_text('{0}\n\nReopen the program as Administrator?').format(e)):
                    self.restart_admin(ask=False)
                return
            px, ref = None, None                       # U27: Default = معمولی اجرا شود
            self.log(f"START {it['name']!r}: Default item started without tunnel ({str(e)[:100]})")
            self.flash(fa_text('"{0}": the Default tunnel was not ready; started normally (without tunnel)').format(it['name']), 10)
        except ProxyError as e:
            self._flash = None
            self.tunnel_drop(iid)
            self.refresh_title()
            self.log(f"START-FAIL {it['name']!r}: {e}")
            if not default_fb or (not auto and getattr(self, "_pf_failed", False)):   # بعد از چهار تست ناموفق: از کاربر پرسیده شود
                if auto:
                    fail("Proxy", fa_text('{0}\n\nThe program was not started (because the proxy is required).').format(e))
                else:
                    self.start_error(iid, e)                  # UX3 (376): پنجره با دکمه‌ی حل
                return
            px, ref = None, None                       # U27: Default = معمولی اجرا شود
            self.flash(fa_text('"{0}": the Default tunnel was not ready; started normally (without tunnel)').format(it['name']), 10)
        self.inst_firefox_clear(it)                       # U20: بلاک پروکسی قبلی Firefox اگر دیگر تونل اختصاصی نیست
        self.inst_unisolate(it)                           # Chromium: برگشت به پروفایل اصلی (لاگین‌ها)
        cmd = build_command(self.expand_proxy(it["target"], px))
        env = None
        if px and legacy:
            env = self.proxy_env(px, it.get("local_direct", True))
            cmd = self.add_proxy_args(cmd, it, px)
        if ref and not legacy and self.proxy_also(it):    # U28: علاوه بر تونل، پروکسی هم (پورت اختصاصی همان اکانت)
            ap_port = self.inst_port(it)
            if ap_port:
                apx = {"type": "socks5", "ip": "127.0.0.1", "port": ap_port, "url": f"http://127.0.0.1:{ap_port}",
                       "url_browser": f"socks5://127.0.0.1:{ap_port}"}
                env = self.proxy_env(apx, it.get("local_direct", True))
                cmd = self.add_proxy_args(cmd, it, apx)
                self.log(f"also proxy: {it.get('name')!r} -> 127.0.0.1:{ap_port} (tunnel rule kept)")
            else:
                self.log(f"also proxy: no free port for {it.get('name')!r}; started with the tunnel rule only")
                self.flash(fa_text('"{0}": no free port for the proxy; it only goes through the tunnel').format(it['name']), 8)
        env = self.clone_env(it, env)                    # U21: نسخه‌ی مستقل = داده (APPDATA) جدا
        cwd = it["start_in"] if it["start_in"] and os.path.isdir(it["start_in"]) else None
        link = it["target"].strip().strip('"')
        adv = adv_cfg(it)
        try:
            proc = None
            # مرورگر Chromium نباید توکن Administrator خود برنامه را به ارث ببرد (لاگین‌های گوگل دیده نمی‌شدند)
            if (IS_WIN and is_admin() and adv["run_as"] != "admin" and not link.lower().endswith((".lnk", ".url"))
                    and os.path.basename(item_exe(it)).lower() in CHROMIUM_EXES):
                try:
                    proc = spawn_unelevated(cmd, cwd, adv_env(adv, env), _ADV_PRIO[adv["priority"]], _ADV_SHOW[adv["window"]])
                    self.log(f"browser started as normal user: {it['name']!r}")
                except OSError as e:
                    self.log(f"browser as normal user failed for {it['name']!r}: {e}; starting the usual way")
            if proc is not None:
                pass
            elif not adv_is_default(adv):
                proc = adv_launch(adv, cmd, cwd, adv_env(adv, env), link)
            elif IS_WIN and env is None and link.lower().endswith((".lnk", ".url")) and os.path.isfile(link):
                proc = shell_start(link, cwd)
            else:
                proc = subprocess.Popen(cmd, cwd=cwd, env=env)
        except OSError as e0:
            if adv["run_as"] == "normal":              # هرگز fallback به اجرای با ادمین
                if it.get("fw"):
                    self.fw_remove(it)
                self.log(f"START-FAIL {it['name']!r} (run as normal user): {e0}")
                fail("Start", fa_text('Not started (Run as Normal user):\n{0}').format(e0))
                return
            try:  # برای .bat / .url / دستورات داخلی cmd
                proc = subprocess.Popen(cmd, cwd=cwd, shell=True, env=env)
            except OSError as e:
                if it.get("fw"):
                    self.fw_remove(it)
                self.log(f"START-FAIL {it['name']!r}: {e}  cmd={cmd}")
                fail("Start", fa_text('Not started:\n{0}').format(e))
                return
        now = time.time()
        self.procs[iid] = proc
        self.owned[iid] = {proc.pid: None} if proc.pid else {}   # از این به بعد همین درخت پروسه مال همین ردیفه
        self.job_attach(iid, proc)           # Job Object: نوه‌ها هم دنبال می‌شن، حتی اگه لانچر ببنده
        self.grace[iid] = now + GRACE_SEC
        self.watch[iid] = {"t0": now, "proc": proc}
        self.miss.pop(iid, None)
        self.learn_lnk_exe(it, getattr(proc, "path", None))
        sp = match_specs(it)
        base = {p for p, (n, pa, _c, _pp) in self.proc_info.items()
                if sp and proc_matches(sp, n, pa)}
        self.launch[iid] = (now, base)
        it["run_start"] = now
        it["last_run"] = now
        it["run_manual"] = False
        it["cooldown_until"] = 0
        self.log(f"START {it['name']!r} engine={self.engine()} proxy={'on' if px or ref else 'off'} "
                 f"pid={proc.pid} job={'yes' if iid in self.jobs else 'no'} cwd={cwd} cmd={cmd}")
        self.save_soon()
        self.update_rows()
        if IS_WIN and self.settings.get("open_on_primary"):
            self.main_screen_watch(iid)

    def main_screen_pids(self, iid):
        pids = set(self.pids.get(iid, [])) | set(self.owned.get(iid, {}))
        if iid in self.jobs and self.jobtr:
            try:
                pids |= set(self.jobtr.pids(self.jobs[iid]))
            except Exception:
                pass
        pids.discard(os.getpid())
        return pids

    def main_screen_watch(self, iid):
        """تا ۳۰ ثانیه بعد از اجرا، پنجره‌های تازه‌ی برنامه اگر روی مانیتور دیگر باز شدند به مانیتور اصلی می‌آیند."""
        moved, end = {}, time.time() + 30

        def step():
            try:
                move_to_primary(self.main_screen_pids(iid), moved)
            except Exception as e:
                self.log(f"main screen: {type(e).__name__}")
                return
            if time.time() < end:
                self.after(700, step)
        self.after(700, step)

    def main_screen_selected(self):
        if not IS_WIN:
            return
        self.rescan()
        for it in self.selected_items():
            try:
                move_to_primary(self.main_screen_pids(it["id"]))
            except Exception as e:
                self.log(f"main screen: {type(e).__name__}")

    def main_screen_toggle(self):
        self.settings["open_on_primary"] = bool(self.v_main_screen.get())
        self.save_soon()

    def learn_lnk_exe(self, it, path):
        """exe واقعیِ شورتکات برای دفعه‌های بعد (Kill بعد از ری‌استارت مدیر، قانون‌های تونل) ذخیره می‌شه."""
        if not path or not path.lower().endswith(".exe") or self.tunnel_skip_path(path):
            return
        if it.get("lnk_exe") != path or it.get("lnk_for") != it["target"]:
            it["lnk_exe"], it["lnk_for"] = path, it["target"]
            self._learn_sync = True
            self.log(f"lnk exe learned: {it.get('name')!r} -> {path}")
            self.save_soon()

    def terminate(self, pids):
        if IS_WIN:
            cmd = ["taskkill", "/F", "/T"]
            for p in pids:
                cmd += ["/PID", str(p)]
            try:
                subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL,
                               creationflags=NO_WINDOW, timeout=30)
            except Exception:
                pass
        else:
            import signal
            for p in pids:
                try:
                    os.kill(p, signal.SIGKILL)
                except OSError:
                    pass

    def wait_dead(self, pids):
        """بعد از taskkill تا 8 ثانیه صبر می‌کنه (مرورگرهای سنگین دیر بسته می‌شن) و یک بار دوباره taskkill می‌زنه؛ لیست زنده‌ها."""
        if not self.scanner:
            return []
        self.rescan()
        born = {p: self.proc_info[p][2] for p in pids if p in self.proc_info}     # زمان ساخت: PID دوباره‌استفاده‌شده حساب نشود
        start = time.time()
        again = False
        while True:
            alive = [p for p in born if p in self.proc_info and self.proc_info[p][2] == born[p]]
            waited = time.time() - start
            if not alive or waited > 8:
                return alive
            if not again and waited > 2:
                again = True
                self.terminate(alive)
            time.sleep(0.15)
            self.rescan()

    def kill(self, iid, cooldown=True):
        it = self.get(iid)
        if not it:
            return False
        if self.is_self_item(it):                  # Kill کردن خودمان برنامه را می‌بست و حذف ذخیره نمی‌شد
            for d in (self.procs, self.pids, self.owned):
                d.pop(iid, None)
            return True
        self._end_reason[iid] = "kill"
        self._auto_due.pop(iid, None)
        self._auto_count.pop(iid, None)
        self.fix_lnk_targets([it])
        self.rescan()
        pids = set(self.pids.get(iid, [])) | set(self.owned.get(iid, {}))
        proc = self.procs.pop(iid, None)
        if proc is not None and proc.poll() is None:
            pids.add(proc.pid)
        pids.discard(os.getpid())
        if not pids and self.states.get(iid) != "running":
            self.flash(fa_text('"{0}": no process found to Kill (not Running)').format(it['name']))
            return False
        self.grace.pop(iid, None)
        self.launch.pop(iid, None)
        self.watch.pop(iid, None)
        if pids:
            self.terminate(pids)
            alive = self.wait_dead(pids)
            if alive:
                if proc is not None and proc.poll() is None:
                    self.procs[iid] = proc
                names = ", ".join(f"{(self.proc_info.get(p) or ('?',))[0]} ({p})" for p in alive[:6])
                self.log(f"KILL {it['name']!r}: still alive after taskkill: {names}")
                self.mini_guard()
                if not cooldown:
                    messagebox.showwarning("Kill", fa_text('"{0}" was not fully closed. Still running: {1}').format(it['name'], names), parent=self)
                elif messagebox.askyesno("Kill", fa_text('"{0}" was not fully closed. Still running: {1}\n\nCount it as closed anyway and start its cooldown (if it has one)?').format(it['name'], names), parent=self):
                    return self.mark_closed(iid, ask=False)
                self.update_rows()
                return False
        else:
            self.flash(fa_text("\"{name}\": no process was detected, only the timer was set (check the Process field or Diagnose)")
                       .format(name=it["name"]), 8)
        self.owned.pop(iid, None)
        self.job_close(iid)
        self.miss.pop(iid, None)
        it["run_start"] = 0
        it["run_manual"] = False
        if cooldown:
            cd = self.cd_sec(it)
            it["cooldown_until"] = time.time() + cd if cd else 0
            it["cooldown_total"] = cd
        self.save_soon()
        self.update_rows()
        return True

    def diagnose_lines(self, it):
        """SZ8: جزئیات برنامه‌ی انتخاب‌شده برای پنجره‌ی عیب‌یابی (در لاگ و فایل نوشته نمی‌شود: مسیر/آرگومان دارد)."""
        self.rescan()
        sp = match_specs(it)
        iid = it["id"]
        jp = None
        if iid in self.jobs and self.jobtr:
            try:
                jp = self.jobtr.pids(self.jobs[iid])
            except Exception:
                jp = None
        wants = self.item_wants_proxy(it)
        lines = [f"Name: {it['name']}   State: {self.states.get(iid)}",
                 f"Match specs: {sp}",
                 f"Target args: {cmd_args(os.path.expandvars(it['target']))!r}",
                 f"Assigned PIDs: {self.pids.get(iid)}",
                 f"Owned: {list(self.owned.get(iid, {}))}",
                 f"Job object: {'yes' if iid in self.jobs else 'no'}   Job PIDs: {jp}",
                 f"Proxy engine: {self.engine()}   wants proxy: {wants}",
                 "Advanced: " + str({**adv_cfg(it), "env": f"{len(parse_env_text(adv_cfg(it)['env']) or {})} var(s)"})]
        ents = self.app_entries(it) if (self.engine() == "builtin" and self.tunnel_ref(it)) else None
        if ents is not None:
            lines.append(f"Tunnel app rules: {ents}")
        lines.append("")
        for pid in sorted(self.pids.get(iid, [])):
            n, p, _c, pp = self.proc_info.get(pid, ("?", None, None, 0))
            tag = ""
            if ents is not None:
                tag = "   [covered by tunnel rules]" if path_match(ents, p) else "   [NOT covered by tunnel rules]"
            lines.append(f"PID {pid} (parent {pp})  {n}  {p}{tag}")
        lines.append("")
        for pid, (n, p, _c, pp) in sorted(self.proc_info.items()):
            if sp and proc_matches(sp, n, p):
                cl = self.scanner.cmdline(pid) if self.scanner else None
                mark = "  <== assigned" if pid in self.pids.get(iid, []) else ""
                lines.append(f"PID {pid} (parent {pp}){mark}\n    args: {(cmd_args(cl) if cl else None)!r}")
        return lines

    def reset_cooldown(self):
        items = self.selected_items()
        for it in items:
            it["cooldown_until"] = 0
            if it["run_manual"]:
                it["run_start"] = 0
                it["run_manual"] = False
        if items:
            self.save_soon()
            self.update_rows()

    def mark_closed_selected(self):
        for it in self.selected_items():
            self.mark_closed(it["id"])

    def mark_closed(self, iid, ask=True):
        """Z1: «بسته شد / کول‌داون همین الان». وقتی برنامه کرش کرده/بسته شده ولی مدیر هنوز Running می‌بیند
        (پروسه‌ی مانده‌ی هلپر/کرش‌هندلر/پنجره‌ی خطا): برنامه را بسته حساب می‌کند و کول‌داون را شروع می‌کند.
        پروسه‌های زنده بسته نمی‌شوند؛ فقط دیگر به این آیتم نسبت داده نمی‌شوند (پروسه‌ی تازه و متفاوت دوباره شمرده می‌شود)."""
        it = self.get(iid)
        if not it:
            return False
        self.rescan()
        live = {}
        for pid in set(self.pids.get(iid, [])) | set(self.owned.get(iid, {})):
            info = self.proc_info.get(pid)
            if info:
                live[pid] = info[2]
        proc = self.procs.get(iid)
        if proc is not None and proc.poll() is None and proc.pid not in live:
            live[proc.pid] = (self.proc_info.get(proc.pid) or (None, None, None))[2]
        if live and ask:
            self.mini_guard()
            names = fa_text(', ').join(f"{(self.proc_info.get(p) or ('?',))[0]} ({p})" for p in list(live)[:6])
            if not messagebox.askyesno(
                    "Mark as closed",
                    fa_text('"{0}": {1} processes are still alive:\n{2}\n\nIf the program really closed/crashed (and these are only leftovers), it is counted as closed and the cooldown starts.\nThe processes are not closed. Continue?').format(it['name'], len(live), names)):
                return False
        if live:
            self._ignore[iid] = dict(live)
        was_running = bool(it["run_start"])
        self.procs.pop(iid, None)
        self.owned.pop(iid, None)
        for d in (self.grace, self.launch, self.watch, self.miss, self._last_rc, self._auto_due):
            d.pop(iid, None)
        self.job_close(iid)
        if was_running:
            self._end_reason[iid] = "manual"
        it["run_start"] = 0
        it["run_manual"] = False
        cd = self.cd_sec(it)
        it["cooldown_until"] = time.time() + cd if cd else 0
        it["cooldown_total"] = cd
        self.log(f"MARK-CLOSED {it['name']!r}: marked closed by user (state was "
                 f"{self.states.get(iid)}; ignoring {len(live)} live process(es): "
                 f"{', '.join((self.proc_info.get(p) or ('?',))[0] for p in list(live)[:6]) or '-'}); cooldown {fmt(cd)}")
        self.save_soon()
        self.update_rows()
        self.flash(fa_text('"{0}": counted as closed; cooldown {1} started').format(it['name'], fmt(cd)), key="closed", many=fa_text('{0} programs counted as closed; cooldown started'))
        return True

    def reset_all(self):
        if not self.items or not messagebox.askyesno("Reset", fa_text('Reset the timers of all programs?')):
            return
        for it in self.items:
            it["cooldown_until"] = 0
            if it["run_manual"]:
                it["run_start"] = 0
                it["run_manual"] = False
        self.save_soon()
        self.update_rows()

    def kill_all(self):
        running = [i for i in self.items if self.states.get(i["id"]) == "running"]
        if not running:
            return
        if not messagebox.askyesno("Kill all", fa_text("Kill {0} programs (each one's timer starts)?").format(len(running))):
            return
        for it in running:
            self.kill(it["id"])

    def start_selected(self):
        for it in self.selected_items():
            self.start(it["id"])

    def confirm_shared_kill(self, it):
        """M4.4: Kill مرورگر/تلگرامِ شورتکات خاص همه‌ی پروفایل‌های همان exe را می‌بندد."""
        sp = it.get("special")
        if not isinstance(sp, dict) or sp.get("kind") not in SHARED_EXE_KINDS or self.states.get(it["id"]) != "running":
            return True
        return messagebox.askyesno("Kill", fa_text('"{0}": the whole program and all profiles may close. Continue?').format(it['name']))

    def kill_selected(self):
        for it in self.selected_items():
            if self.confirm_shared_kill(it):
                self.kill(it["id"])

    FA_UI.setdefault("Restart", "ری‌استارت")

    def restart_selected(self):
        """بستن (بدون کول‌داون) و اجرای دوباره‌ی برنامه‌های بازِ انتخاب‌شده."""
        for it in self.selected_items():
            if self.states.get(it["id"]) == "running" and self.confirm_shared_kill(it):
                if self.kill(it["id"], cooldown=False):
                    self.after(800, self.start, it["id"])

    def toggle_selected(self):
        it = self.selected()
        if not it:
            return
        if self.states.get(it["id"]) == "running":
            if self.confirm_shared_kill(it):
                self.kill(it["id"])
        else:
            self.start(it["id"])

