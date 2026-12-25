    # ---------- «دسترسی بدون اکانت»: MITM + Domain Fronting با Xray (طرح XTLS/Xray-examples و patterniha/MITM-DomainFronting) ----------
    # گواهی فقط در پنجره‌های جدای مرورگرِ همین بخش پذیرفته می‌شود (ignore-certificate-errors-spki-list)؛ چیزی در ویندوز نصب نمی‌شود.
    # هر سایت Xray، پورت و پروفایل مرورگر جدا دارد و جدا از هسته‌ی اصلی است. با بستن پنجره، Xray آن هم بسته می‌شود.
    # هر سایت چند «روش» دارد که به ترتیب تست می‌شوند؛ اولین روشی که جواب بدهد استفاده می‌شود.
    YT_META_NAMES = ("www.google.com,www.microsoft.com,www.whatsapp.com,www.facebook.com,www.fb.com,www.whatsapp.net,"
                     "www.instagram.com,www.meta.com,www.secure.facebook.com,www.extern.facebook.com")
    YT_WAYS = {   # نام روش -> (SNI بیرونی، نام‌های مجاز گواهی سرور، مقصد ثابت، تکه‌تکه کردن ClientHello)
        "google": ("www.google.com", "www.google.com,dns.google,www.googlevideo.com,www.youtube.com", "", False),
        "google-yt": ("www.google.com", "www.google.com,dns.google,www.googlevideo.com,www.youtube.com", "www.youtube.com:0", False),
        "meta": ("www.microsoft.com", YT_META_NAMES, "", False),
        "meta2": ("www.whatsapp.com", YT_META_NAMES, "", False),
        "fastly": ("www.python.org", "www.python.org,fastly.com,www.fastly.com,www.reddit.com", "", False),
        "fastly-ip": ("www.python.org", "www.python.org,fastly.com,www.fastly.com,www.reddit.com", "151.101.0.223:0", False),
        "cf": ("fromMitM", "", "188.114.99.0:0", True),
        "split": ("fromMitM", "", "", True),
        "front-split": ("www.google.com", "www.google.com", "", True),
    }
    # کلید -> (عنوان، نشانی، دامنه‌ها، روش‌ها، آزمایش‌ها[(نشانی، اصلی؟)])
    YT_SITES = {
        "youtube": ("YouTube", "https://www.youtube.com/",
                    ("youtube.com", "youtu.be", "ytimg.com", "ggpht.com", "youtube-nocookie.com", "youtubei.googleapis.com",
                     "googlevideo.com"), ("google",),
                    (("https://www.youtube.com/", True), ("https://redirector.googlevideo.com/report_mapping", True))),
        "google": ("Google search", "https://www.google.com/",
                   ("google.com", "gstatic.com", "googleusercontent.com", "googleapis.com"), ("google",),
                   (("https://www.google.com/", True), ("https://www.gstatic.com/generate_204", False))),
        "instagram": ("Instagram", "https://www.instagram.com/",
                      ("instagram.com", "cdninstagram.com", "fbcdn.net", "facebook.com", "facebook.net", "fbsbx.com", "ig.me"),
                      ("meta", "meta2"),
                      (("https://www.instagram.com/", True), ("https://static.cdninstagram.com/", False))),
        "facebook": ("Facebook", "https://www.facebook.com/",
                     ("facebook.com", "fb.com", "fbcdn.net", "facebook.net", "fbsbx.com", "messenger.com"),
                     ("meta", "meta2"),
                     (("https://www.facebook.com/", True), ("https://static.xx.fbcdn.net/", False))),
        "whatsapp": ("WhatsApp Web", "https://web.whatsapp.com/",
                     ("whatsapp.com", "whatsapp.net", "wa.me", "fbcdn.net", "facebook.com", "facebook.net"),
                     ("meta", "meta2"),
                     (("https://web.whatsapp.com/", True), ("https://static.whatsapp.net/", False))),
        "x": ("X (Twitter)", "https://x.com/", ("x.com", "twitter.com", "t.co", "twimg.com"), ("cf", "split", "fastly-ip"),
              (("https://x.com/", True), ("https://abs.twimg.com/", False))),
        "reddit": ("Reddit", "https://www.reddit.com/", ("reddit.com", "redd.it", "redditstatic.com", "redditmedia.com"),
                   ("fastly", "fastly-ip"),
                   (("https://www.reddit.com/", True), ("https://www.redditstatic.com/", False))),
        "telegram": ("Telegram Web", "https://web.telegram.org/",
                     ("telegram.org", "t.me", "telegram.me", "telesco.pe", "cdn-telegram.org"), ("split", "front-split"),
                     (("https://web.telegram.org/", True), ("https://venus.web.telegram.org/apiws", False),
                      ("https://pluto.web.telegram.org/apiws", False))),
        # پیش‌نمایش عمومی کانال (t.me/s/…) از داخل پروکسی مترجم گوگل؛ {0} = نام کانال
        "tgview": ("Telegram public channels", "https://t.me/s/telegram",
                   ("translate.goog", "google.com", "gstatic.com", "googleapis.com", "googleusercontent.com"),
                   ("google-yt", "google"),
                   (("https://t-me.translate.goog/s/telegram?_x_tr_sl=auto&_x_tr_tl=fa&_x_tr_hl=fa", True),)),
        # هر نشانی که در این پنجره باز شود به مترجم گوگل هدایت می‌شود (yt_redirector)
        "web": ("Any website (Google Translate)", "https://www.google.com/",
                ("translate.goog", "google.com", "gstatic.com", "googleapis.com", "googleusercontent.com"),
                ("google-yt", "google"),
                (("https://t-me.translate.goog/s/telegram?_x_tr_sl=auto&_x_tr_tl=fa&_x_tr_hl=fa", True),)),
    }
    YT_H11 = ("whatsapp", "telegram", "x")            # وب‌سوکت / سرورهای HTTP/1.1
    YT_TRANSLATED = ("web", "tgview")                 # بقیه‌ی نشانی‌ها در این پنجره‌ها -> مترجم گوگل

    for _k, _v in {
            "Any website (Google Translate)": "هر سایتی (از مترجم گوگل)",
            "Pages and forms in this window go through Google Translate, so Google can see them. Do not enter a username or password; if you do, it is at your own risk. Continue?":
                "صفحه‌ها و فرم‌های این پنجره از مترجم گوگل رد می‌شوند و گوگل می‌تواند آن‌ها را ببیند. نام کاربری یا رمز وارد نکن؛ اگر وارد کنی، مسئولیتش با خودت است. ادامه می‌دهی؟",
            "No-account access": "دسترسی بدون اکانت",
            "Telegram public channels": "کانال‌های عمومی تلگرام",
            "Google search": "جستجوی گوگل",
            "{0}: testing...": "{0}: در حال تست...",
            "This code does not work.": "این کد کار نمی‌کند.",
            "Disconnect the tunnel first, so the test is honest.": "اول تونل را قطع کن تا تست درست باشد.",
            "Turn off Lockdown first.": "اول «قفل اینترنت» را خاموش کن.",
            "The Xray core is not installed. Install it in the core settings first.":
                "هسته‌ی Xray نصب نیست. اول از تنظیمات هسته نصبش کن.",
            "Chrome or Edge was not found.": "کروم یا اج پیدا نشد.",
            "It works. A separate browser window is open; only that window uses this method. Close it to turn it off.":
                "کار می‌کند. یک پنجره‌ی جدای مرورگر باز شد و فقط همان پنجره از این روش استفاده می‌کند. برای خاموش کردن، آن را ببند.",
            "The window is already open. Close it first to test again.":
                "پنجره از قبل باز است. برای تست دوباره اول آن را ببند.",
            "This method is for getting around filtering, it does not hide your IP. Avoid your main account in this window.":
                "این روش فقط فیلتر را دور می‌زند و آی‌پی را مخفی نمی‌کند. بهتر است در این پنجره وارد حساب اصلی‌ات نشوی.",
            "The Xray core is too old for this method. Update it in the core settings.":
                "هسته‌ی Xray برای این روش قدیمی است. از تنظیمات هسته به‌روزش کن."}.items():
        FA_UI.setdefault(_k, _v)

    def yt_menu_fill(self, menu):
        for key, site in self.YT_SITES.items():
            menu.add_command(label=site[0], command=lambda k=key: self.youtube_direct(k))

    @staticmethod
    def yt_config(site, way, port, dec_port, crt, key, redir=0):
        doms = ["domain:" + d for d in App.YT_SITES[site][2]]
        sni, names, target, split = App.YT_WAYS[way]

        def decrypt(tag, p, alpn):
            return {"tag": tag, "listen": "127.0.0.1", "port": p, "protocol": "dokodemo-door",
                    "settings": {"network": "tcp", "port": 443, "followRedirect": True},
                    "streamSettings": {"security": "tls", "tlsSettings": {"alpn": alpn, "certificates": [
                        {"usage": "issue", "certificateFile": crt, "keyFile": key, "buildChain": True}]}}}

        def repack(tag, sni, names, target="", split=False):
            out = {"tag": tag, "protocol": "freedom",
                   "streamSettings": {"sockopt": {"domainStrategy": "ForceIP"}, "security": "tls", "tlsSettings": {
                       "serverName": sni, "verifyPeerCertByName": "fromMitM" + ("," + names if names else ""),
                       "alpn": ["fromMitM"], "fingerprint": "chrome"}}}
            if target:
                out["settings"] = {"redirect": target}
            if split:                                  # ClientHello تکه‌تکه تا فیلتر نام را نخواند
                out["streamSettings"]["finalmask"] = {"tcp": [
                    {"type": "fragment", "settings": {"packets": "tlshello", "lengths": ["6", "99", "1"],
                                                      "delays": ["0"], "maxSplit": "0"}},
                    {"type": "fragment", "settings": {"packets": "1-1", "lengths": ["115", "1"],
                                                      "delays": ["1"], "maxSplit": "11"}}]}
            return out

        def redirect(tag, p):
            return {"tag": tag, "protocol": "freedom", "settings": {"redirect": f"127.0.0.1:{p}"}}

        def via(out, domain):
            return {"outboundTag": out, "inboundTag": ["in"], "network": "tcp", "port": 443, "domain": domain}
        rules = [{"outboundTag": "doh", "inboundTag": ["dns-query"]},
                 {"outboundTag": "block", "ip": ["10.10.34.0/24"]}]
        if site == "youtube":
            rules.append(via("to-h11", ["domain:googlevideo.com"]))
        rules += [via("to-h11" if site in App.YT_H11 else "to-h2", doms),
                  {"outboundTag": "front", "inboundTag": ["dec-h11", "dec-h2"]}]
        cfg = {
            "log": {"loglevel": "warning", "access": "none"},
            "dns": {"tag": "dns-query", "servers": ["h2c://1.1.1.1/dns-query", "localhost"]},
            "inbounds": [{"tag": "in", "listen": "127.0.0.1", "port": port, "protocol": "http",
                          "sniffing": {"enabled": True, "destOverride": ["http", "tls"]}},
                         decrypt("dec-h11", dec_port[0], ["http/1.1"]),
                         decrypt("dec-h2", dec_port[1], ["h2", "http/1.1"])],
            "outbounds": [{"tag": "direct", "protocol": "freedom",
                           "streamSettings": {"sockopt": {"domainStrategy": "ForceIP"}}},
                          {"tag": "block", "protocol": "blackhole"},
                          redirect("to-h11", dec_port[0]), redirect("to-h2", dec_port[1]),
                          repack("front", sni, names, target, split),
                          repack("doh", "www.microsoft.com", "www.microsoft.com")],
            "routing": {"rules": rules}}
        if redir:       # دامنه‌های دیگر: TLS باز می‌شود و به هدایت‌کننده‌ی محلی می‌رود
            cfg["inbounds"].append(decrypt("dec-any", dec_port[2], ["http/1.1"]))
            cfg["outbounds"] += [redirect("to-any", dec_port[2]), redirect("to-translate", redir)]
            rules += [{"outboundTag": "to-translate", "inboundTag": ["dec-any"]},
                      {"outboundTag": "to-any", "inboundTag": ["in"], "network": "tcp", "port": 443},
                      {"outboundTag": "to-translate", "inboundTag": ["in"], "network": "tcp", "port": 80}]
        return cfg

    @staticmethod
    def yt_spki_hash(pem):
        """base64(sha256(SubjectPublicKeyInfo)) از گواهی PEM، بدون کتابخانه‌ی خارجی."""
        body = pem.split("-----BEGIN CERTIFICATE-----")[1].split("-----END CERTIFICATE-----")[0]
        der = base64.b64decode("".join(body.split()))

        def tlv(i):                              # -> (شروع محتوا، پایان)
            n, j = der[i + 1], i + 2
            if n & 0x80:
                size = n & 0x7F
                n, j = int.from_bytes(der[j:j + size], "big"), j + size
            return j, j + n
        i = tlv(tlv(0)[0])[0]                    # Certificate -> tbsCertificate -> اولین فیلد
        if der[i] == 0xA0:                       # version
            i = tlv(i)[1]
        for _ in range(5):                       # serial, signature, issuer, validity, subject
            i = tlv(i)[1]
        return base64.b64encode(hashlib.sha256(der[i:tlv(i)[1]]).digest()).decode()

    def yt_make_cert(self, exe):
        d = ensure_dir(os.path.join(SM_DIR, "ytfront"))
        base = os.path.join(d, "ca")
        crt, key = base + ".crt", base + ".key"
        if not (os.path.isfile(crt) and os.path.isfile(key)):
            r = subprocess.run([exe, "tls", "cert", "-ca", "-expire=87600h", "-file=" + base], capture_output=True,
                               timeout=30, creationflags=NO_WINDOW, cwd=d)
            if r.returncode != 0 or not os.path.isfile(crt):
                raise OSError("cannot create the certificate")
        return d, crt, key

    @staticmethod
    def yt_probe(port, crt, checks):
        """همه‌ی نشانی‌های سایت باید از همین مسیر جواب بدهند. خطا = علت."""
        import http.client
        import ssl
        ctx = ssl.create_default_context(cafile=crt)
        ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
        op = urllib.request.build_opener(urllib.request.ProxyHandler({"https": f"http://127.0.0.1:{port}"}),
                                         urllib.request.HTTPSHandler(context=ctx))
        op.addheaders = [("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36")]
        for url, main in checks:
            err = None
            for _try in range(2):
                try:
                    with op.open(url, timeout=12) as r:
                        r.read(2000)
                    err = None
                    break
                except urllib.error.HTTPError as e:
                    # خود سرور جواب داده؛ 421 و 5xx (و 404 صفحه‌ی اصلی) = فرانت رد شده
                    err = e if e.code == 421 or e.code >= 500 or (main and e.code == 404) else None
                    if err is None:
                        break
                except (OSError, ValueError, http.client.HTTPException) as e:
                    err = e
            if err is not None:
                raise OSError(f"{urllib.parse.urlsplit(url).hostname}: {type(err).__name__} {getattr(err, 'code', '')}")

    @staticmethod
    def yt_browser():
        found = {os.path.basename(path).lower(): path for _title, path in find_special_apps() if os.path.isfile(path)}
        return found.get("chrome.exe") or found.get("msedge.exe") or ""

    def yt_sessions(self):
        if not hasattr(self, "_yt"):
            self._yt = {}
        return self._yt

    def youtube_direct(self, site="youtube"):
        """یک کلیک: روش‌ها را تست می‌کند؛ اگر یکی جواب داد پنجره باز می‌شود، وگرنه «این کد کار نمی‌کند»."""
        name, ways = self.YT_SITES[site][0], self.YT_SITES[site][3]
        title = fa_text(name)
        old = self.yt_sessions().get(site)
        if old:
            if old.get("busy"):
                return
            if old.get("win") is not None and old["win"].poll() is None:
                if site in self.YT_TRANSLATED:         # همان پروفایل = پنجره‌ی تازه روی همین مسیر
                    try:
                        self.yt_spawn(old["cmd"] + [self.YT_SITES[site][1]], old["folder"])
                    except OSError as e:
                        messagebox.showerror(title, str(e), parent=self)
                    return
                messagebox.showinfo(title, fa_text("The window is already open. Close it first to test again."), parent=self)
                return
        exe, browser = xray_exe_path(), self.yt_browser()
        why = ("The Xray core is not installed. Install it in the core settings first." if not os.path.isfile(exe)
               else "Chrome or Edge was not found." if not browser
               else "Turn off Lockdown first." if self.lockdown_on()
               else "Disconnect the tunnel first, so the test is honest." if self.core.running() else "")
        if why:
            messagebox.showwarning(title, fa_text(why), parent=self)
            return
        if site in self.YT_TRANSLATED and not messagebox.askyesno(title, fa_text(
                "Pages and forms in this window go through Google Translate, so Google can see them. Do not enter a username or password; if you do, it is at your own risk. Continue?"),
                icon="warning", parent=self):
            return
        self.yt_stop(site)
        ses = self.yt_sessions()[site] = {"busy": True}
        self.flash(fa_text("{0}: testing...").format(title), 30)
        res = {}

        def stopped():
            return self.yt_sessions().get(site) is not ses

        def work():
            try:
                d, crt, key = self.yt_make_cert(exe)
                cfg = os.path.join(d, f"config-{site}.json")
                for way in ways:
                    if stopped():
                        return
                    ports = [free_port(), free_port(), free_port(), free_port()]
                    redir = 0
                    if site in self.YT_TRANSLATED:
                        ses["redir"] = self.yt_redirector()
                        redir = ses["redir"].server_address[1]
                    atomic_write_json(cfg, self.yt_config(site, way, ports[0], ports[1:], crt, key, redir), backup=False)
                    test = subprocess.run([exe, "run", "-test", "-c", cfg], cwd=d, capture_output=True, timeout=30,
                                          creationflags=NO_WINDOW)
                    if test.returncode != 0:             # معمولا هسته‌ی قدیمی؛ «کد کار نمی‌کند» گمراه‌کننده است
                        res["old"] = True
                        res["err"] = f"{way}: xray -test: " + (test.stdout + test.stderr).decode("utf-8", "replace")[-200:]
                        continue
                    proc = subprocess.Popen([exe, "run", "-c", cfg], cwd=d, stdin=subprocess.DEVNULL,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
                    ses["proc"] = proc
                    jt = getattr(self.core, "jobtr", None)
                    if jt:
                        ses["job"] = jt.create(proc, kill_on_close=True)     # بسته شدن مدیر = بسته شدن Xray
                    try:
                        time.sleep(1.5)
                        if proc.poll() is not None:
                            raise OSError(f"Xray exited (code {proc.returncode})")
                        self.yt_probe(ports[0], crt, self.YT_SITES[site][4])
                        with open(crt, encoding="ascii") as f:
                            res["ok"] = (ports[0], self.yt_spki_hash(f.read()), d, way)
                        return
                    except (OSError, ValueError) as e:
                        res["old"] = False
                        res["err"] = f"{way}: {e}"[:200]
                        self.yt_kill(ses)
            except Exception as e:                  # هر خطا = کار نمی‌کند؛ دکمه نباید قفل بماند
                res["err"] = str(e)[:200]

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def done():
            if th.is_alive():
                self.after(300, done)
                return
            if stopped():
                self.yt_kill(ses)
                return
            ses["busy"] = False
            self._flash = None                  # «در حال تست» تمام شد (ساعت شنی بسته شود)
            if "ok" in res:
                port, spki, folder, way = res["ok"]
                try:
                    self.yt_open(site, browser, port, spki, folder)
                except OSError as e:
                    self.yt_stop(site)
                    messagebox.showerror(title, str(e), parent=self)
                    return
                self.log(f"no-account: {site} passed ({way})")
                messagebox.showinfo(title, fa_text(
                    "It works. A separate browser window is open; only that window uses this method. Close it to turn it off.")
                    + ("" if site in self.YT_TRANSLATED else "\n\n" + fa_text(
                        "This method is for getting around filtering, it does not hide your IP. Avoid your main account in this window.")),
                    parent=self)
            else:
                self.yt_stop(site)
                self.log(f"no-account: {site} failed: " + mask_secret(res.get("err", "")))
                messagebox.showwarning(title, fa_text(
                    "The Xray core is too old for this method. Update it in the core settings." if res.get("old")
                    else "This code does not work."), parent=self)
        self.after(300, done)

    @staticmethod
    def yt_translate_url(text):
        """-> نشانی translate.goog یا "". قالب نام میزبان طبق مستند گوگل (Ad Networks & Translation):
        خط تیره -> دو تا، نقطه -> خط تیره؛ پیشوند 0- برای دامنه‌ی غیرلاتین و 1- وقتی جای 3 و 4 «--» باشد."""
        text = text.strip()
        if not text or any(c.isspace() for c in text):
            return ""
        try:
            u = urllib.parse.urlsplit(text if "://" in text else "https://" + text)
            host = (u.hostname or "").rstrip(".").encode("idna").decode("ascii")
            port = u.port
        except (ValueError, UnicodeError):
            return ""
        if (u.scheme not in ("http", "https") or port not in (None, 80, 443)
                or not re.fullmatch(r"(?:[a-z0-9_-]+\.)+(?:[a-z]{2,}|xn--[a-z0-9-]+)", host)):
            return ""
        if host.endswith(".translate.goog"):           # خودش از قبل نشانی مترجم است
            return urllib.parse.urlunsplit(("https", host, u.path or "/", u.query, u.fragment))
        enc, label = [], host
        if label.startswith("xn--"):
            label, enc = label[4:], ["0"]
        label = label.replace("-", "--").replace(".", "-")
        if enc:
            label = "0-" + label
        if label[2:4] == "--":
            label, enc = "1-" + label, enc + ["1"]
        if len(label) > 63:
            return ""
        extra = "_x_tr_sl=auto&_x_tr_tl=fa&_x_tr_hl=fa"
        if u.scheme == "http":
            extra += "&_x_tr_sch=http"
        if enc:
            extra += "&_x_tr_enc=" + ",".join(enc)
        query = u.query + "&" + extra if u.query else extra
        return urllib.parse.urlunsplit(("https", label + ".translate.goog", u.path or "/", query, u.fragment))

    @classmethod
    def yt_redirector(cls):
        """سرور محلی که هر درخواست را به همان صفحه در مترجم گوگل می‌فرستد. نشانی‌ها لاگ نمی‌شوند."""
        import http.server

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                host = (self.headers.get("Host") or "").split(":")[0].lower()
                path = self.path
                if path.startswith(("http://", "https://")):
                    u = urllib.parse.urlsplit(path)
                    path = (u.path or "/") + ("?" + u.query if u.query else "")
                if host in ("t.me", "telegram.me") and re.fullmatch(r"/[A-Za-z]\w{3,31}/?", path):
                    path = "/s" + path             # صفحه‌ی پیش‌نمایش پیام‌های کانال
                url = cls.yt_translate_url("https://" + host + path)
                left = int(self.headers.get("Content-Length") or 0)
                while left > 0:                     # بدنه‌ی فرم خوانده شود تا اتصال قطع نشود؛ مرورگر دوباره می‌فرستدش
                    chunk = self.rfile.read(min(left, 65536))
                    if not chunk:
                        break
                    left -= len(chunk)
                self.send_response((307 if self.command == "POST" else 302) if url else 502)
                if url:
                    self.send_header("Location", url)
                    self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", "0")
                self.end_headers()
            do_HEAD = do_POST = do_GET              # 307 = همان فرم به نشانی مترجم فرستاده می‌شود

            def log_message(self, *args):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv

    @staticmethod
    def yt_spawn(cmd, folder):
        if IS_WIN and is_admin():                    # مرورگر هیچ‌وقت با دسترسی Admin باز نشود
            return spawn_unelevated(subprocess.list2cmdline(cmd), folder, None, 0, 1)
        return subprocess.Popen(cmd, cwd=folder)

    def yt_open(self, site, browser, port, spki, folder):
        url = self.YT_SITES[site][1]
        profile = "browser" if site == "youtube" else "browser-" + site
        cmd = [browser, "--user-data-dir=" + os.path.join(folder, profile), f"--proxy-server=http://127.0.0.1:{port}",
               "--ignore-certificate-errors-spki-list=" + spki, "--disable-quic", "--disable-background-mode",
               "--no-first-run", "--no-default-browser-check", "--new-window"]
        win = self.yt_spawn(cmd + [url], folder)
        ses = self.yt_sessions()[site]
        ses.update(win=win, cmd=cmd, folder=folder)

        def watch():
            if win.poll() is None:
                ses["watch"] = self.after(2000, watch)
            else:
                self.yt_stop(site)
                self.log(f"no-account: {site} window closed, stopped")
        ses["watch"] = self.after(2000, watch)

    def yt_kill(self, ses):
        proc = ses.pop("proc", None)
        if proc and proc.poll() is None:
            proc.kill()
        srv = ses.pop("redir", None)
        if srv:
            srv.shutdown()
            srv.server_close()
        handle = ses.pop("job", None)
        if handle:
            self.core.jobtr.close(handle)

    def yt_stop(self, site=None):
        """site=None: همه."""
        for key in ([site] if site else list(self.yt_sessions())):
            ses = self.yt_sessions().pop(key, None)
            if ses is None:
                continue
            if ses.get("watch"):
                self.after_cancel(ses["watch"])
            self.yt_kill(ses)
