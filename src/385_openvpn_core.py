
    # ---------- VG2: هسته‌ی OpenVPN (فقط نصب و بررسی؛ اتصال در VG3) ----------
    OVPN_MSI_URL = ("https://swupdate.openvpn.org/community/releases/OpenVPN-2.7.10-I001-"
                    + {"386": "x86"}.get(core_arch(), core_arch()) + ".msi")

    def ovpn_exe(self):
        for var in ("ProgramW6432", "ProgramFiles"):
            base = os.environ.get(var)
            path = os.path.join(base, "OpenVPN", "bin", "openvpn.exe") if base else ""
            if path and os.path.isfile(path):
                return path
        return ""

    def ovpn_signed(self, path):
        """امضای Authenticode معتبر و به نام OpenVPN. مسیر از env می‌رود تا در دستور تزریق نشود."""
        script = ("$s = Get-AuthenticodeSignature -LiteralPath $env:OVPN_FILE; "
                  "Write-Output $s.Status; Write-Output $s.SignerCertificate.Subject")
        ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                          "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        env = dict(os.environ, OVPN_FILE=os.path.abspath(path))
        env.pop("PSModulePath", None)
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", script], env=env,
                           capture_output=True, timeout=60, creationflags=NO_WINDOW)
        lines = r.stdout.decode("utf-8", "replace").splitlines()
        return (len(lines) >= 2 and lines[0].strip() == "Valid"
                and re.search(r'(^|, )O="?OpenVPN\b', " ".join(lines[1:])) is not None)

    OVPN_CAUSES = {
        "cut": "The secure connection to the download server was cut before it finished. This usually happens because of filtering or an unstable connection. Running as Administrator does not change it.",
        "dns": "The address of the download server was not found. Check your internet connection and name server settings.",
        "timeout": "The download server did not answer in time. The connection is very slow or blocked.",
        "refused": "The connection was refused. A proxy, firewall or filter is blocking it.",
        "cert": "The security certificate of the server could not be verified. Check the date and time of Windows; the connection may also be intercepted.",
        "http": "The download server rejected the request or does not have the file.",
        "disk": "The installer file could not be saved or opened. Check free disk space and antivirus.",
        "other": "An unexpected error happened. The technical details are in the program log.",
    }

    def ovpn_cause(self, err):
        """علت خطا به زبان برنامه؛ متن فنی خام نشان داده نمی‌شود."""
        text = str(err).lower()

        def has(*words):
            return any(w in text for w in words)
        if isinstance(err, (CoreError, ValueError)) and text != "too large":
            return str(err)                     # پیام خود برنامه (از قبل ترجمه شده)
        if getattr(err, "code", None):
            key = "http"
        elif has("certificate"):
            key = "cert"
        elif has("eof", "10054", "10053", "reset", "forcibly closed"):
            key = "cut"
        elif has("getaddrinfo", "11001"):
            key = "dns"
        elif has("timed out", "10060"):
            key = "timeout"
        elif has("refused", "10061"):
            key = "refused"
        elif isinstance(err, PermissionError) or has("errno 28"):
            key = "disk"
        else:
            key = "other"
        return fa_text(self.OVPN_CAUSES[key])

    def ovpn_download(self):
        folder = os.path.join(SM_DIR, "downloads")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, self.OVPN_MSI_URL.rsplit("/", 1)[1])
        with dl_open(self.OVPN_MSI_URL, 60) as r:
            data = r.read(40000001)
        if len(data) > 40000000:
            raise ValueError("too large")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def ovpn_run_installer(self, msi):
        """نصب‌کننده‌ی رسمی با پنجره‌ی خودش؛ UAC = اجازه‌ی کاربر برای نصب درایور."""
        if not self.ovpn_signed(msi):
            raise ValueError(fa_text("The file is not signed by OpenVPN"))
        msiexec = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "msiexec.exe")
        code = ctypes.windll.shell32.ShellExecuteW(None, "runas", msiexec, f'/i "{os.path.abspath(msi)}"', None, 1)
        if code <= 32:
            raise ValueError(fa_text("The installer was not started"))

    def ovpn_setup(self):
        self.ovpn_fa()
        exe = self.ovpn_exe()
        if exe:
            messagebox.showinfo("OpenVPN", fa_text("The OpenVPN core is installed:\n{0}").format(exe), parent=self)
            return
        ans = messagebox.askyesnocancel("OpenVPN", fa_text(
            "The OpenVPN core is not installed. It installs a network driver and needs Administrator.\n\n"
            "Yes = download the official installer\nNo = choose an installer you downloaded yourself\n\n{0}"
        ).format(self.OVPN_MSI_URL), parent=self)
        if ans is None:
            return
        if ans:
            path = ""
        else:
            path = filedialog.askopenfilename(parent=self, filetypes=[("MSI", "*.msi")])
            if not path:
                return

        def done(ok, res):
            nonlocal path
            self.after(10000, self.tcore_idle_check)
            if not ok:
                if not path and self.dl_net_error(res):
                    if self.dl_offer(self):   # سرور فیلتر = از تونل
                        return start()
                    if messagebox.askyesno("OpenVPN", self.ovpn_cause(res) + "\n\n" + fa_text(
                            "Choose an installer file you already have?"),
                            icon="warning", parent=self):
                        path = filedialog.askopenfilename(parent=self, filetypes=[("MSI", "*.msi")])
                        if path:
                            return start()
                # متن فنی فقط در لاگ؛ پنجره فقط دلیل‌های خود برنامه را نشان می‌دهد
                self.log(f"openvpn: install failed: {res}")
                msg = fa_text("Installing the OpenVPN core failed.")
                msg += "\n\n" + self.ovpn_cause(res)
                messagebox.showwarning("OpenVPN", msg, parent=self)
                return
            self.log("openvpn: installer started")

        def start():
            self.log("openvpn: preparing installer...")
            self.run_bg(lambda: self.ovpn_run_installer(
                path or self.dl_run(self.ovpn_download, "https://swupdate.openvpn.org")), done)
        start()

    # ---------- DL1: دانلود هسته‌ها از تونل وقتی سرور فیلتر است ----------
    # settings[dl_via] = direct | auto (بهترین اکانت) | account id
    DEFAULT_SETTINGS.setdefault("dl_via", "direct")

    def dl_choices(self):
        """عنوان -> مقدار."""
        out = {fa_text("Direct"): "direct", fa_text("Automatic (best account)"): "auto"}
        with self.tstore.lock:
            for a in self.tstore.accounts:
                out[f"{a['name']} [{a['id'][:6]}]"] = a["id"]
        return out

    def dl_proxy(self, url="https://github.com"):
        """thread پس‌زمینه. -> آدرس پروکسی لوکال هسته‌ی تست یا None (مستقیم)."""
        via = self.settings.get("dl_via", "direct")
        if via == "direct":
            return None
        tags, _skipped, clash = self.test_core_ready(keep=True)
        if via == "auto":
            got = {}
            run_parallel(list(tags), lambda aid: clash.delay(tags[aid], url=url), 12, threading.Event(),
                         lambda aid, ok, ms: got.__setitem__(aid, ms) if ok and ms > 0 else None)
            if not got:
                raise CoreError(fa_text("No account can reach the download server"))
            via = min(got, key=got.get)
        if via not in tags:
            raise CoreError(fa_text("The selected download account was not found or is unusable"))
        with self._sel_lock:
            clash.select("proxy-select", tags[via])
        return f"http://127.0.0.1:{self.tcore.session['mixed_port']}"

    def dl_run(self, fn, url="https://github.com"):
        """thread پس‌زمینه: fn را با مسیر انتخاب‌شده‌ی دانلود اجرا می‌کند."""
        DL_PROXY[0] = self.dl_proxy(url)
        try:
            self._tcore_last = time.time() + 600      # هسته‌ی تست وسط دانلود خاموش نشود
            return fn()
        finally:
            DL_PROXY[0] = None
            self._tcore_last = time.time()

    @staticmethod
    def dl_net_error(err):
        return (isinstance(err, OSError)              # URLError هم OSError است
                or str(err).startswith(("download failed", "GitHub API", "sha256 mismatch")))

    def dl_offer(self, parent):
        """دانلود مستقیم شکست خورد: هشدار + پیشنهاد تونل. -> True = دوباره تلاش کن."""
        if self.settings.get("dl_via", "direct") != "direct":
            return False
        msg = ("The download server could not be reached. It may be filtered.\n\n"
               "Download through the tunnel with the best account?\n(To pick an account, use \"Download through\" in Core settings.)")
        FA_UI.setdefault(msg, "سرور دانلود در دسترس نیست و احتمالا فیلتر است.\n\n"
                              "از تونل و با بهترین اکانت دانلود شود؟\n(برای انتخاب اکانت، «دانلود از مسیر» در تنظیمات هسته.)")
        if not messagebox.askyesno("Download core", fa_text(msg), parent=parent, icon="warning"):
            return False
        self.settings["dl_via"] = "auto"
        self.save_soon()
        return True

    FA_UI.setdefault("Direct", "مستقیم")
    FA_UI.setdefault("Automatic (best account)", "خودکار (بهترین اکانت)")
    FA_UI.setdefault("Download through", "دانلود از مسیر")
    FA_UI.setdefault("No account can reach the download server", "هیچ اکانتی به سرور دانلود نمی‌رسد")
    FA_UI.setdefault("The selected download account was not found or is unusable", "اکانت انتخاب‌شده برای دانلود پیدا نشد یا قابل استفاده نیست")

    # ---------- EG2: فایل .ovpn خود کاربر ----------
    def ovpn_add_file(self, path):
        """همان پاک‌سازی سخت‌گیرانه‌ی VPN Gate: دستورهای اجرایی دور ریخته می‌شوند."""
        self.ovpn_fa()
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, "rb") as f:
                text = f.read(1000001).decode("utf-8-sig", "replace")
            conf = ovpn_sanitize(text, public_only=False)
            if conf.get("userpass"):
                from tkinter import simpledialog
                user = simpledialog.askstring("OpenVPN", fa_text("OpenVPN user name:"), parent=self)
                if not user:
                    return
                password = simpledialog.askstring("OpenVPN", fa_text("OpenVPN password:"), show="*", parent=self)
                if not password:
                    return
                conf["secret"] = protect_secret(user.strip() + "\n" + password)
            if not ovpn_check(conf):
                raise ValueError("rejected by the core")
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            self.log(f"openvpn: import failed: {type(e).__name__}")
            messagebox.showwarning("OpenVPN", fa_text(
                "This OpenVPN file could not be added. It must contain a server address and an inline certificate."),
                parent=self)
            return
        acct = new_account(protocol="openvpn", name=name, address=conf["address"], port=conf["port"],
                           extra={"ovpn": conf})
        added, _skipped, _rep = self.tstore.add_accounts([acct])
        self.tstore.save()
        self.acc_done(f"Added: {name}" if added else fa_text("This account already exists (duplicate)"))

    def ovpn_fa(self):
        for en, fa in (
                ("OpenVPN user name:", "نام کاربری اوپن‌وی‌پی‌ان:"),
                ("OpenVPN password:", "رمز اوپن‌وی‌پی‌ان:"),
                ("The OpenVPN user name or password is missing", "نام کاربری یا رمز اوپن‌وی‌پی‌ان وجود ندارد"),
                ("This OpenVPN file could not be added. It must contain a server address and an inline certificate.",
                 "این فایل اضافه نشد. باید نشانی سرور و گواهی داخل خود فایل باشد."),
                ("Installing the OpenVPN core failed.", "نصب هسته‌ی اوپن‌وی‌پی‌ان شکست خورد."),
                ("Choose an installer file you already have?", "فایل نصبی که از قبل دارید انتخاب شود؟"),
                ("The secure connection to the download server was cut before it finished. This usually happens because of filtering or an unstable connection. Running as Administrator does not change it.",
                 "اتصال امن با سرور دانلود پیش از کامل شدن قطع شد. معمولا علت آن فیلترینگ یا ناپایدار بودن اینترنت است. اجرا با دسترسی مدیر تأثیری بر آن ندارد."),
                ("The address of the download server was not found. Check your internet connection and name server settings.",
                 "نشانی سرور دانلود پیدا نشد. اتصال اینترنت و تنظیمات سرور نام را بررسی کنید."),
                ("The download server did not answer in time. The connection is very slow or blocked.",
                 "سرور دانلود به موقع پاسخ نداد. اتصال خیلی کند یا مسدود است."),
                ("The connection was refused. A proxy, firewall or filter is blocking it.",
                 "اتصال رد شد. یک پروکسی، دیوار آتش یا فیلتر جلوی آن را گرفته است."),
                ("The security certificate of the server could not be verified. Check the date and time of Windows; the connection may also be intercepted.",
                 "گواهی امنیتی سرور تأیید نشد. تاریخ و ساعت ویندوز را بررسی کنید؛ ممکن است کسی در مسیر اتصال دخالت کرده باشد."),
                ("The download server rejected the request or does not have the file.",
                 "سرور دانلود درخواست را رد کرد یا فایل را ندارد."),
                ("The installer file could not be saved or opened. Check free disk space and antivirus.",
                 "فایل نصب ذخیره یا باز نشد. فضای خالی دیسک و ضدویروس را بررسی کنید."),
                ("An unexpected error happened. The technical details are in the program log.",
                 "خطای پیش‌بینی‌نشده‌ای رخ داد. جزئیات فنی در گزارش برنامه ثبت شده است."),
                ("OpenVPN core...", "هسته‌ی اوپن‌وی‌پی‌ان..."),
                ("VPN Gate: get servers...", "وی‌پی‌ان گیت: دریافت سرورها..."),
                ("VPN Gate: test servers", "وی‌پی‌ان گیت: تست سرورها"),
                ("VPN Gate: simultaneous connections...", "وی‌پی‌ان گیت: تعداد اتصال هم‌زمان..."),
                ("How many OpenVPN connections at the same time? (1 to 10)",
                 "چند اتصال اوپن‌وی‌پی‌ان هم‌زمان باشد؟ (۱ تا ۱۰)"),
                ("VPN Gate servers are run by unknown volunteers. The operator of a server can see your traffic.\n"
                 "Do not use them for banking or private accounts.\n\nTurn VPN Gate on?",
                 "سرورهای وی‌پی‌ان گیت را داوطلبان ناشناس اداره می‌کنند. گرداننده‌ی سرور ترافیک شما را می‌بیند.\n"
                 "برای بانک یا حساب‌های خصوصی استفاده نکنید.\n\nوی‌پی‌ان گیت روشن شود؟"),
                ("The server list was not received: {0}", "فهرست سرورها دریافت نشد: {0}"),
                ("{0} new servers were added to the VPN Gate group", "{0} سرور تازه به گروه وی‌پی‌ان گیت اضافه شد"),
                ("There is no OpenVPN account to test", "اکانت اوپن‌وی‌پی‌ان برای تست وجود ندارد"),
                ("{0} servers work. Delete the {1} dead ones?", "{0} سرور کار می‌کند. {1} سرور از کار افتاده حذف شود؟"),
                ("OpenVPN accounts cannot be used in a chain", "اکانت اوپن‌وی‌پی‌ان در زنجیره قابل استفاده نیست"),
                ("The OpenVPN config is missing", "تنظیم اوپن‌وی‌پی‌ان وجود ندارد"),
                ("Too many OpenVPN accounts at the same time", "تعداد اکانت‌های هم‌زمان اوپن‌وی‌پی‌ان زیاد است"),
                ("OpenVPN accounts are tested with the VPN Gate test", "اکانت اوپن‌وی‌پی‌ان با تست وی‌پی‌ان گیت سنجیده می‌شود"),
                ("The OpenVPN core is not installed", "هسته‌ی اوپن‌وی‌پی‌ان نصب نیست"),
                ("Add OpenVPN accounts from Add > VPN Gate.", "اکانت اوپن‌وی‌پی‌ان را از افزودن > وی‌پی‌ان گیت اضافه کنید."),
                ("The file is not signed by OpenVPN", "این فایل امضای معتبر اوپن‌وی‌پی‌ان را ندارد"),
                ("The installer was not started", "نصب‌کننده اجرا نشد"),
                ("The OpenVPN core is installed:\n{0}", "هسته‌ی اوپن‌وی‌پی‌ان نصب است:\n{0}"),
                ("The OpenVPN core is not installed. It installs a network driver and needs Administrator.\n\n"
                 "Yes = download the official installer\nNo = choose an installer you downloaded yourself\n\n{0}",
                 "هسته‌ی اوپن‌وی‌پی‌ان نصب نیست. درایور شبکه نصب می‌کند و دسترسی مدیر لازم دارد.\n\n"
                 "بله = دانلود نصب‌کننده‌ی رسمی\nخیر = انتخاب نصب‌کننده‌ای که خودتان دانلود کرده‌اید\n\n{0}")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)

    # ---------- VG1/VG4: فهرست و تست VPN Gate (پیش‌فرض خاموش) ----------
    def vpngate_get(self):
        self.ovpn_fa()
        cfg = self.tstore.data.setdefault("settings", {})
        if not cfg.get("vpngate_ok"):
            if not messagebox.askyesno("VPN Gate", fa_text(
                    "VPN Gate servers are run by unknown volunteers. The operator of a server can see your traffic.\n"
                    "Do not use them for banking or private accounts.\n\nTurn VPN Gate on?"),
                    icon="warning", default="no", parent=self):
                return
            cfg["vpngate_ok"] = True
            self.tstore.save()
        core = self.core
        proxy = f"http://127.0.0.1:{core.session['mixed_port']}" if core.running() and core.session else None

        def work():
            try:
                return vpngate_fetch()
            except ValueError:
                if not proxy:
                    raise
                return vpngate_fetch(proxy)

        def done(ok, res):
            if not ok:
                messagebox.showwarning("VPN Gate", fa_text("The server list was not received: {0}").format(res),
                                       parent=self)
                return
            added, _skipped, _replaced = self.tstore.add_accounts(vpngate_accounts(res))
            self.tstore.save()
            self.acc_refresh()
            self.log(f"vpngate: {added} servers added")
            messagebox.showinfo("VPN Gate", fa_text("{0} new servers were added to the VPN Gate group").format(added),
                                parent=self)

        self.log("vpngate: downloading the server list...")
        self.run_bg(work, done)

    def vpngate_limit(self):
        self.ovpn_fa()
        value = self.ask_text("VPN Gate", fa_text("How many OpenVPN connections at the same time? (1 to 10)"),
                              str(ovpn_limit(self.tstore.data)))
        if value is None or not value.strip().isdigit():
            return
        with self.tstore.lock:
            self.tstore.data.setdefault("settings", {})["ovpn_max_live"] = min(10, max(1, int(value.strip())))
        self.tstore.save()
        self._tcfg = None                       # کانفیگ بعدی با سقف تازه
        self.log(f"openvpn: max connections = {ovpn_limit(self.tstore.data)}")

    def vpngate_test(self):
        self.ovpn_fa()
        if getattr(self, "_vg_busy", False):
            return
        with self.tstore.lock:
            targets = [(a["id"], a["extra"]["ovpn"]) for a in self.tstore.accounts
                       if a["protocol"] == "openvpn" and a["extra"].get("ovpn")]
        if not targets:
            messagebox.showinfo("VPN Gate", fa_text("There is no OpenVPN account to test"), parent=self)
            return
        self._vg_busy = True

        def work():
            res, sem = {}, threading.Semaphore(6)

            def one(aid, conf):
                with sem:
                    res[aid] = ovpn_probe(conf, aid)
            ts = [threading.Thread(target=one, args=t, daemon=True) for t in targets]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            return res

        def done(ok, res):
            self._vg_busy = False
            if not ok:
                self.log(f"vpngate: test failed: {res}")
                return
            used = set(self.acc_apps_map()) | {self.tstore.data.get("default_account")}
            with self.tstore.lock:
                for aid, ms in res.items():
                    a = self.tstore.get_account(aid)
                    if a:
                        a["delay_ms"], a["last_test"], a["test_kind"] = ms, int(time.time()), "openvpn"
                dead = [aid for aid, ms in res.items() if ms < 0 and aid not in used
                        and (self.tstore.get_account(aid) or {}).get("group") == VPNGATE_GROUP]
                live = sorted((a for a in self.tstore.accounts if a.get("group") == VPNGATE_GROUP),
                              key=lambda a: a["delay_ms"] if (a.get("delay_ms") or 0) > 0 else 10 ** 9)
                it = iter(live)          # مرتب‌سازی فقط داخل جای خود گروه؛ بقیه‌ی اکانت‌ها جابه‌جا نمی‌شوند
                self.tstore.data["accounts"] = [next(it) if a.get("group") == VPNGATE_GROUP else a
                                                for a in self.tstore.accounts]
            alive = sum(1 for ms in res.values() if ms > 0)
            if alive and dead and messagebox.askyesno("VPN Gate", fa_text(
                    "{0} servers work. Delete the {1} dead ones?").format(alive, len(dead)), parent=self):
                self.tstore.remove_accounts(dead)
            self.tstore.save()
            self.acc_refresh()
            self.log(f"vpngate: test done, {alive}/{len(res)} work")

        self.log(f"vpngate: testing {len(targets)} servers...")
        self.run_bg(work, done)

