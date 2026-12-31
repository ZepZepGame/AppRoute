# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 7.4: اعتبارسنجی و دیالوگ ادیت اکانت
# ---------------------------------------------------------------------------
SS_METHODS = ("aes-128-gcm", "aes-256-gcm", "chacha20-ietf-poly1305", "xchacha20-ietf-poly1305",
              "2022-blake3-aes-128-gcm", "2022-blake3-aes-256-gcm", "2022-blake3-chacha20-poly1305", "none")
VMESS_SECURITY = ("auto", "aes-128-gcm", "chacha20-poly1305", "none", "zero")
VLESS_FLOWS = ("", "xtls-rprx-vision", "xtls-rprx-vision-udp443")
FP_LIST = ("", "chrome", "firefox", "safari", "ios", "android", "edge", "360", "qq", "random", "randomized")
ACC_PROTO_UUID = ("vmess", "vless", "tuic")
ACC_PROTO_PASS = ("trojan", "shadowsocks", "hysteria2", "tuic", "socks", "http")
ACC_PROTO_STREAM = ("vmess", "vless", "trojan")          # فقط این‌ها ترنسپورت/Reality دارن
ACC_PROTO_TLS_ALWAYS = ("hysteria2", "tuic")             # TLS اجباریه (QUIC)


def acc_tls_choices(protocol):
    if protocol == "vless":
        return ("none", "tls", "reality")
    if protocol in ("vmess", "trojan"):
        return ("none", "tls", "reality") if protocol == "trojan" else ("none", "tls")
    if protocol in ACC_PROTO_TLS_ALWAYS:
        return ("tls",)
    if protocol == "http":
        return ("none", "tls")
    return ("none",)


def acc_network_choices(protocol):
    return TUNNEL_NETWORKS if protocol in ACC_PROTO_STREAM else ("tcp",)


def validate_account(a):
    """اعتبارسنجی بدون UI. -> لیست پیام خطا (خالی = سالم)."""
    errs = []
    p = a.get("protocol")
    if p not in TUNNEL_PROTOCOLS:
        errs.append(fa_text('Invalid protocol.'))
        return errs
    if p == "opera":                       # OH7: نشانی و رمز از سرویس گرفته می‌شود
        return errs
    if p == "psiphon":
        if not (a.get("extra") or {}).get("psiphon_secret"):
            errs.append(fa_text("Add Psiphon accounts from Add > Psiphon config file."))
        return errs
    if p == "openvpn":
        if not (a.get("extra") or {}).get("ovpn"):
            errs.append(fa_text("Add OpenVPN accounts from Add > VPN Gate."))
        return errs
    if not (a.get("address") or "").strip():
        errs.append(fa_text('Address is empty.'))
    try:
        port = int(a.get("port"))
        if not 0 < port < 65536:
            raise ValueError
    except (TypeError, ValueError):
        errs.append(fa_text('Port must be between 1 and 65535.'))
    if p in ACC_PROTO_UUID:
        try:
            uuid.UUID(str(a.get("uuid") or ""))
        except ValueError:
            errs.append(fa_text('Invalid UUID (like xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx).'))
    if p in ("trojan", "shadowsocks", "hysteria2") and not a.get("password"):
        errs.append(fa_text('Password is empty.'))
    if p == "shadowsocks" and not a.get("method"):
        errs.append(fa_text('Shadowsocks needs a Method.'))
    if p == "wireguard" and not (a.get("extra") or {}).get("secretKey"):
        errs.append(fa_text('WireGuard: secretKey must be in Advanced (extra JSON).'))
    if a.get("tls") == "reality":
        pbk = a.get("pbk") or ""
        try:
            raw = base64.urlsafe_b64decode(pbk + "=" * (-len(pbk) % 4))
            if len(raw) != 32:
                raise ValueError
        except (ValueError, TypeError):
            errs.append(fa_text('Reality: Public key (pbk) must be a 32-byte x25519 key (base64url, 43 characters).'))
        sid = a.get("sid") or ""
        if sid and (len(sid) > 16 or len(sid) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", sid)):
            errs.append(fa_text('Reality: Short ID must be hex, even length, at most 16 characters.'))
        if not a.get("sni"):
            errs.append(fa_text('Reality: SNI (serverName) is empty.'))
    return errs


class AccountDialog(tk.Toplevel):
    """دیالوگ ادیت/ساخت اکانت: تب‌های Basic / Transport / TLS-Reality / Advanced / Raw JSON.
    فیلدها بر اساس protocol/network/tls پویا نشون داده می‌شن. بعد از بستن: self.result = dict اکانت یا None."""

    def __init__(self, master, acct=None, groups=(), title=None):
        super().__init__(master)
        self.app = master
        self.result = None
        self._orig = json.loads(json.dumps(acct)) if acct else None
        a = normalize_account(json.loads(json.dumps(acct))) if acct else new_account(name="New account")
        self.title(title or ("Edit account" if acct else "New account"))
        self.transient(master)
        self.resizable(True, True)
        self.vars, self.rows = {}, {}
        nb = self.nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        self.pages = {}
        for key, label in (("basic", "Basic"), ("transport", "Transport"), ("tls", "TLS / Reality"),
                           ("adv", "Advanced"), ("raw", "Raw JSON")):
            f = ttk.Frame(nb, padding=10)
            f.columnconfigure(1, weight=1)
            nb.add(f, text=f" {label} ")
            self.pages[key] = f
        self._n = {k: 0 for k in self.pages}

        P = lambda: self.vars["protocol"].get()          # noqa: E731
        self._field("basic", "name", "Name")
        self._field("basic", "protocol", "Protocol", "combo", tuple(p for p in TUNNEL_PROTOCOLS if p not in ("psiphon", "openvpn", "opera")))
        self._field("basic", "address", "Address")
        self._field("basic", "port", "Port")
        self._field("basic", "uuid", "UUID", show=lambda: P() in ACC_PROTO_UUID)
        self._field("basic", "username", "Username", show=lambda: P() in ("socks", "http"))
        self._field("basic", "password", "Password", secret=True, show=lambda: P() in ACC_PROTO_PASS)
        self._field("basic", "method", "Method / Security", "combo", (), show=lambda: P() in ("vmess", "shadowsocks"))
        self._field("basic", "flow", "Flow", "combo", VLESS_FLOWS, show=lambda: P() == "vless")
        self._field("basic", "alterId", "AlterId", show=lambda: P() == "vmess")
        self._field("basic", "group", "Group", "combo", tuple(groups))
        self._field("basic", "notes", "Notes")

        N = lambda: self.vars["network"].get()           # noqa: E731
        self._field("transport", "network", "Network", "combo", TUNNEL_NETWORKS, show=lambda: P() in ACC_PROTO_STREAM)
        self._field("transport", "headerType", "Header type", "combo", ("none", "http", "srtp", "utp", "wechat-video", "dtls", "wireguard"),
                    show=lambda: P() in ACC_PROTO_STREAM and N() in ("tcp", "kcp", "quic"))
        self._field("transport", "host", "Host", show=lambda: P() in ACC_PROTO_STREAM and N() in ("tcp", "ws", "h2", "httpupgrade", "xhttp"))
        self._field("transport", "path", "Path", show=lambda: P() in ACC_PROTO_STREAM and N() in ("ws", "h2", "httpupgrade", "xhttp"))
        self._field("transport", "serviceName", "gRPC serviceName", show=lambda: P() in ACC_PROTO_STREAM and N() == "grpc")
        self.tr_note = ttk.Label(self.pages["transport"], foreground="#666666", wraplength=520, justify="left")
        self.tr_note.grid(row=99, column=0, columnspan=2, sticky="w", pady=(12, 0))

        T = lambda: self.vars["tls"].get()               # noqa: E731
        tls_on = lambda: T() in ("tls", "reality") or P() in ACC_PROTO_TLS_ALWAYS     # noqa: E731
        self._field("tls", "tls", "Security", "combo", ("none", "tls", "reality"), show=lambda: P() not in ("shadowsocks", "wireguard", "socks"))
        self._field("tls", "sni", "SNI (serverName)", show=lambda: tls_on() and P() not in ("shadowsocks", "wireguard", "socks"))
        self._field("tls", "alpn", "ALPN (h2,http/1.1)", show=lambda: tls_on() and P() not in ("shadowsocks", "wireguard", "socks"))
        self._field("tls", "fp", "Fingerprint (uTLS)", "combo", FP_LIST, show=lambda: T() in ("tls", "reality") and P() in ACC_PROTO_STREAM)
        self._field("tls", "allowInsecure", "Allow insecure", "check", show=lambda: T() == "tls" or P() in ACC_PROTO_TLS_ALWAYS)
        self._field("tls", "pbk", "Reality public key", show=lambda: T() == "reality")
        self._field("tls", "sid", "Reality short ID", show=lambda: T() == "reality")
        self._field("tls", "spx", "Reality spiderX", show=lambda: T() == "reality")

        ttk.Label(self.pages["adv"], wraplength=560, justify="left", foreground="#666666",
                  text=fa_text('Extra JSON: protocol-specific extra fields (e.g. mux = "h2mux", fragment = true, hysteria2: obfs / obfs-password / up / down, tuic: congestion_control / udp_relay_mode, wireguard: secretKey / publicKey / address / reserved / mtu).')).pack(anchor="w")
        self.adv_txt = tk.Text(self.pages["adv"], width=70, height=12, wrap="none", undo=True)
        self.adv_txt.pack(fill="both", expand=True, pady=(6, 0))
        self.pages["adv"].rowconfigure(0, weight=1)
        ttk.Label(self.pages["raw"], wraplength=560, justify="left", foreground="#666666",
                  text=fa_text('Raw outbound JSON (optional): a complete sing-box outbound here is used instead of the fields above (tag is set automatically). Empty = built from the fields.')).pack(anchor="w")
        self.raw_txt = tk.Text(self.pages["raw"], width=70, height=12, wrap="none", undo=True)
        self.raw_txt.pack(fill="both", expand=True, pady=(6, 0))

        for k, v in a.items():
            if k in self.vars:
                if k == "allowInsecure":
                    self.vars[k].set(bool(v))
                else:
                    self.vars[k].set("" if v is None else str(v))
        extra = dict(a.get("extra") or {})
        raw = extra.pop("outbound_json", None)
        self.adv_txt.insert("1.0", json.dumps(extra, indent=2, ensure_ascii=False) if extra else "")
        if isinstance(raw, dict):
            self.raw_txt.insert("1.0", json.dumps(raw, indent=2, ensure_ascii=False))
        self._acc = a

        pv = ttk.Frame(self)
        pv.pack(fill="x", padx=8)
        ttk.Label(pv, text="Share link:").pack(side="left")
        self.link_var = tk.StringVar()
        ttk.Entry(pv, textvariable=self.link_var, state="readonly").pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(pv, text="Copy", command=self._copy_link).pack(side="left")
        ttk.Button(pv, text="Outbound JSON...", command=self._show_outbound).pack(side="left", padx=(6, 0))
        self.err_lbl = ttk.Label(self, foreground="#b3261e", wraplength=620, justify="left")
        self.err_lbl.pack(fill="x", padx=8, pady=(4, 0))
        bf = ttk.Frame(self)
        bf.pack(fill="x", padx=8, pady=8)
        ttk.Button(bf, text="Cancel", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=self._ok).pack(side="right")

        self.vars["protocol"].trace_add("write", lambda *x: self._on_protocol())
        for k in ("network", "tls"):
            self.vars[k].trace_add("write", lambda *x: self._refresh())
        for k, v in self.vars.items():
            v.trace_add("write", lambda *x: self._preview())
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Control-Return>", lambda e: self._ok())
        self._on_protocol(initial=True)

    # ---------- ساخت فیلد ----------
    def _field(self, page, key, label, kind="entry", values=(), show=None, secret=False):
        f = self.pages[page]
        r = self._n[page]
        self._n[page] += 1
        lbl = ttk.Label(f, text=label)
        lbl.grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
        if kind == "check":
            var = tk.BooleanVar()
            w = ttk.Checkbutton(f, variable=var)
        else:
            var = tk.StringVar()
            if kind == "combo":
                w = ttk.Combobox(f, textvariable=var, values=list(values),
                                 state="readonly" if key in ("protocol", "network", "tls", "core") else "normal")
            else:
                w = EditEntry(f, var, show="•" if secret else "")
        w.grid(row=r, column=1, sticky="ew", pady=3)
        extras = []
        if secret:
            btn = ttk.Button(f, text="Show", width=6)
            btn.grid(row=r, column=2, padx=(6, 0))
            extras.append(btn)

            def toggle(w=w, btn=btn):
                hid = str(w.cget("show")) != ""
                w.config(show="" if hid else "•")
                btn.config(text="Hide" if hid else "Show")
            btn.config(command=toggle)
        self.vars[key] = var
        self.rows[key] = (lbl, w, show, extras)

    def _refresh(self):
        for key, (lbl, w, show, extras) in self.rows.items():
            vis = True if show is None else bool(show())
            for x in (lbl, w, *extras):
                (x.grid if vis else x.grid_remove)()
        p = self.vars["protocol"].get()
        notes = {"wireguard": fa_text('WireGuard: keys and the internal address are set in Advanced (extra JSON).'),
                 "shadowsocks": fa_text('Shadowsocks: plugin works only through a share link (import); it has no other transport.'),
                 "hysteria2": fa_text('Hysteria2/TUIC run over QUIC and TLS is required.'),
                 "tuic": fa_text('Hysteria2/TUIC run over QUIC and TLS is required.'),
                 "socks": fa_text('SOCKS5: no transport or TLS.'), "http": fa_text('HTTP proxy: plain TCP or TLS (https) only.')}
        self.tr_note.config(text=notes.get(p, fa_text('xhttp, kcp and VLESS encryption run with the Xray core (Tunnel tab > Core).')))
        self._preview()

    def _on_protocol(self, initial=False):
        p = self.vars["protocol"].get()
        if p not in TUNNEL_PROTOCOLS:
            return
        meth = self.rows["method"][1]
        meth["values"] = list(VMESS_SECURITY if p == "vmess" else SS_METHODS)
        if not self.vars["method"].get() or (not initial and self.vars["method"].get() not in meth["values"]):
            self.vars["method"].set("auto" if p == "vmess" else "aes-128-gcm" if p == "shadowsocks" else "")
        nets = acc_network_choices(p)
        self.rows["network"][1]["values"] = list(nets)
        if self.vars["network"].get() not in nets:
            self.vars["network"].set("tcp")
        tls = acc_tls_choices(p)
        self.rows["tls"][1]["values"] = list(tls)
        if self.vars["tls"].get() not in tls:
            self.vars["tls"].set(tls[0] if tls[0] == "tls" or len(tls) == 1 else "none")
        self._refresh()

    # ---------- جمع‌آوری / پیش‌نمایش ----------
    def collect(self):
        """-> (account dict, errors). JSON نامعتبر Advanced/Raw هم خطاست."""
        a = json.loads(json.dumps(self._acc))
        errs = []
        for k, v in self.vars.items():
            a[k] = bool(v.get()) if k == "allowInsecure" else v.get().strip() if k != "password" else v.get()
        for k in ("uuid",):
            a[k] = a[k].strip()
        try:
            a["port"] = int(a["port"])
        except (TypeError, ValueError):
            a["port"] = 0
        try:
            a["alterId"] = int(a["alterId"] or 0)
        except (TypeError, ValueError):
            errs.append(fa_text('AlterId must be a number.'))
            a["alterId"] = 0
        extra = {}
        txt = self.adv_txt.get("1.0", "end").strip()
        if txt:
            try:
                extra = json.loads(txt)
                if not isinstance(extra, dict):
                    raise ValueError
            except ValueError:
                errs.append(fa_text('Advanced: Extra JSON must be a valid JSON object.'))
                extra = {}
        raw = self.raw_txt.get("1.0", "end").strip()
        if raw:
            try:
                o = json.loads(raw)
                if not isinstance(o, dict) or not o.get("type"):
                    raise ValueError
                extra["outbound_json"] = o
            except ValueError:
                errs.append(fa_text('Raw JSON: must be a valid JSON object with a type field.'))
        a["extra"] = extra
        if a["protocol"] not in ACC_PROTO_STREAM:
            a["network"] = "tcp"
        if a["tls"] not in acc_tls_choices(a["protocol"]):
            a["tls"] = acc_tls_choices(a["protocol"])[0]
        a = normalize_account(a)
        if not raw:
            errs += validate_account(a)
        return a, errs

    def _preview(self):
        try:
            a, errs = self.collect()
            self.err_lbl.config(text=("• " + "\n• ".join(errs)) if errs else "")
            self.link_var.set(account_to_link(a))
        except Exception as e:       # پیش‌نمایش نباید دیالوگ رو بشکنه
            self.link_var.set("")
            self.err_lbl.config(text=f"({type(e).__name__})")

    def _copy_link(self):
        self.clipboard_clear()
        self.clipboard_append(self.link_var.get())

    def _show_outbound(self):
        a, _errs = self.collect()
        try:
            o, kind = account_to_outbound(a)
            text = json.dumps(o, indent=2, ensure_ascii=False)
            title = f"{kind} JSON"
        except ConfigError as e:
            text, title = str(e), "Outbound JSON"
        d = tk.Toplevel(self)
        d.title(title)
        d.transient(self)
        t = tk.Text(d, width=80, height=22, wrap="none")
        t.pack(fill="both", expand=True, padx=8, pady=8)
        t.insert("1.0", text)
        d.bind("<Escape>", lambda e: d.destroy())

    def _ok(self):
        a, errs = self.collect()
        if errs:
            messagebox.showerror("Account", "\n".join(errs), parent=self)
            return
        if not a["name"]:
            a["name"] = f"{a['protocol']}-{a['address']}:{a['port']}"
        self.result = a
        self.destroy()


# ---------------------------------------------------------------------------
# 7.5: تست اکانت‌ها (TCP ping / Real delay) — منطق بدون UI
# ---------------------------------------------------------------------------
TEST_DEFAULTS = {"test_url": "https://www.gstatic.com/generate_204", "test_timeout_ms": 5000,
                 "test_concurrency": 8, "tcp_timeout_ms": 3000, "test_core_idle_s": 90,
                 "speed_url": "https://speed.cloudflare.com/__down?bytes=50000000", "speed_max_s": 10, "speed_max_mb": 50,
                 "speed_upload": False, "speed_up_url": "https://speed.cloudflare.com/__up", "speed_up_mb": 8,
                 "info_url": "https://ipwho.is/", "info_dns": True}
DNS_CHECK_HOST = "edns.ip-api.com"             # هر بار با یه زیردامنه‌ی تصادفی ۳۲ حرفی تا کش نشه (فقط http)
UDP_PROTOCOLS = ("hysteria2", "tuic", "wireguard", "psiphon", "openvpn", "opera")        # TCP ping برای این‌ها بی‌معنیه (QUIC/UDP)
TCP_PING_WORKERS = 32


def tcp_ping(host, port, timeout=3.0):
    """زمان TCP connect به host:port (ms، حداقل 1). خطا = OSError (timeout / refused / DNS)."""
    t0 = time.perf_counter()
    with socket.create_connection((host, int(port)), timeout=timeout):
        pass
    return max(1, int((time.perf_counter() - t0) * 1000))


def run_parallel(items, fn, workers, cancel, on_result):
    """fn(item) رو با چند thread روی items اجرا می‌کنه. on_result(item, ok, value_or_exception) از thread کارگر صدا زده می‌شه
    (باید سریع باشه). cancel = threading.Event: بعد از ست شدن، آیتم جدیدی شروع نمی‌شه. -> تعداد آیتم‌های پردازش‌شده."""
    q = queue.Queue()
    for it in items:
        q.put(it)
    count, lock = [0], threading.Lock()

    def work():
        while not cancel.is_set():
            try:
                it = q.get_nowait()
            except queue.Empty:
                return
            try:
                res = (True, fn(it))
            except Exception as e:           # هر خطایی = نتیجه‌ی همون آیتم، نه مرگ thread
                res = (False, e)
            try:
                on_result(it, res[0], res[1])
            except Exception:
                pass
            with lock:
                count[0] += 1
    ths = [threading.Thread(target=work, daemon=True) for _ in range(max(1, min(int(workers), len(items))))]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    return count[0]


class TestAborted(Exception):
    """هسته‌ی تست وسط کار متوقف/ری‌استارت شد: نتیجه‌ای نداریم و اکانت نباید «مرده» ثبت شود."""


def test_fail_text(exc):
    """علت کوتاه شکست تست برای ستون Status."""
    if isinstance(exc, UnsupportedAccount):
        return "Unsupported"
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "Timeout"
    if isinstance(exc, ConnectionRefusedError):
        return "Refused"
    if isinstance(exc, socket.gaierror):
        return "DNS error"
    if isinstance(exc, OSError):
        return "Unreachable"
    if isinstance(exc, CoreError):
        msg = str(exc).lower()
        return "Timeout" if ("timeout" in msg or "503" in msg or "504" in msg or "deadline" in msg) else "Failed"
    return "Failed"


def fail_detail(exc, ring=(), tag="", reality=False):
    """فاز XR: علت واقعی شکست تست -> (برچسب ستون Status, آخرین خط خطای همان اکانت از لاگ هسته).
    sing-box تگ اکانت را روی خط خطا می‌گذارد؛ Xray فقط شماره‌ی نشست را، پس نشست‌ها هم دنبال می‌شوند."""
    ids, line = set(), ""
    mark = f"[{tag}]" if tag else None
    for ln in list(ring):
        m = re.search(r"\[(\d{4,})[ \]]", ln)
        if mark and mark in ln and m:
            ids.add(m.group(1))
        if ((mark and mark in ln) or (m and m.group(1) in ids)) and re.search(r"(?i)error|fail|reject|invalid|x509", ln):
            line = ln
    line = mask_secret(line)[-300:]
    if isinstance(exc, UnsupportedAccount):
        return ("Xray core needed" if str(exc) == fa_text(XRAY_NEEDED_TEXT) else "Unsupported"), str(exc)
    t = f"{exc} {line}".lower()
    for label, words in (("Reality failed", ("reality verification", "reality: ")),
                         ("Refused", ("connection refused", "actively refused")),
                         ("DNS error", ("no such host", "lookup ")),
                         ("Reality failed" if reality else "TLS error", ("x509", "certificate", "tls: ", "handshake")),
                         ("Auth failed", ("authentication", "invalid user", "unauthorized")),
                         ("Timeout", ("timeout", "timed out", "deadline", "503", "504"))):
        if any(w in t for w in words):
            return label, line
    if isinstance(exc, CoreError) and "xray" in str(exc).lower():
        return "Core error", line or mask_secret(str(exc))[-300:]
    return test_fail_text(exc), line


def apply_test_result(a, kind, ms, now=None):
    """نتیجه‌ی تست رو روی اکانت می‌نویسه. ms > 0 = موفق، وگرنه 0 (تست شده ولی خراب)."""
    a["delay_ms"] = int(ms) if ms and ms > 0 else 0
    if kind == "tcp":                       # V3: ستون Ping جدا (آخرین TCP ping)؛ delay_ms مثل قبل همان آخرین تست است
        a["ping_ms"] = int(ms) if ms and ms > 0 else 0
    a["last_test"] = now or time.time()
    a["test_kind"] = kind
    if kind == "real":                      # Y16: تاریخچه‌ی Real delay برای تشخیص «ناپایدار»
        for k in ("via_ms", "via_relay", "via_ts"):      # تست مستقیم تازه جای نتیجه‌ی زنجیره را می‌گیرد
            a.pop(k, None)
        health_record(a, ms, now)


def is_dead(a):
    return bool(a.get("last_test")) and not (a.get("delay_ms") or 0) > 0 and not (a.get("via_ms") or 0) > 0


# ---------- Y16: سلامت اکانت (ناپایدار + نشت IP) ----------
HEALTH_HIST = 12            # چند Real delay آخر هر اکانت نگه داشته می‌شود (a["health_hist"] = [[ts, ms], ...]؛ ms=0 یعنی شکست)
HEALTH_MIN_SAMPLES = 4      # کمتر از این تعداد تست = قضاوت درباره‌ی پایداری نمی‌کنیم
HEALTH_WINDOW_S = 300       # پایداری فقط از تست‌های ۵ دقیقه‌ی گذشته قضاوت می‌شود
HEALTH_FAIL_PCT = 40        # درصد شکست از این بیشتر یا مساوی = «ناپایدار»
HEALTH_JITTER_PCT = 150     # (max-min)/median بر حسب درصد از این بیشتر یا مساوی = «ناپایدار»
HEALTH_SYMBOLS = {"ok": "\u2714", "warn": "\u26a0", "bad": "\u2716", "unknown": "\u25cb"}
# L3: آستانه‌های قابل تنظیم (tunnel.json > settings)
HEALTH_DEFAULTS = {"health_fail_pct": 40, "health_jitter_pct": 150, "health_min_samples": 4}
HEALTH_RANGES = {"health_fail_pct": (1, 100), "health_jitter_pct": (10, 1000), "health_min_samples": (1, HEALTH_HIST)}


def health_apply(settings):
    """آستانه‌ها را از settings می‌خواند (نبود/خراب = پیش‌فرض، خارج از بازه = محدود) -> dict مقدارهای اعمال‌شده."""
    global HEALTH_FAIL_PCT, HEALTH_JITTER_PCT, HEALTH_MIN_SAMPLES
    out = {}
    for key, default in HEALTH_DEFAULTS.items():
        lo, hi = HEALTH_RANGES[key]
        try:
            out[key] = max(lo, min(hi, int((settings or {}).get(key, default))))
        except (TypeError, ValueError):
            out[key] = default
    HEALTH_FAIL_PCT = out["health_fail_pct"]
    HEALTH_JITTER_PCT = out["health_jitter_pct"]
    HEALTH_MIN_SAMPLES = out["health_min_samples"]
    return out


def health_why_text(why):
    """جمله‌(های) why از account_health -> فارسی (برای نشانگر اتصال که متنش همیشه فارسی است)."""
    out = []
    for part in str(why or "").split("; "):
        fa = FA_UI.get(part)
        if not fa:
            nums = re.findall(r"\d+", part)
            tpl = FA_UI.get(re.sub(r"\d+", "{}", part))
            fa = tpl.format(*nums) if tpl else part
        out.append(fa)
    return fa_text('; ').join(out)


def health_record(a, ms, now=None):
    """نتیجه‌ی یک Real delay را به a["health_hist"] اضافه می‌کند (ms > 0 موفق، وگرنه شکست)؛ فقط HEALTH_HIST تای آخر می‌ماند.
    json قدیمی بدون این کلید سالم است (R5)."""
    h = a.get("health_hist")
    if not isinstance(h, list):
        h = []
    try:
        val = int(ms) if ms and ms > 0 else 0
    except (TypeError, ValueError):
        val = 0
    h.append([int(now or time.time()), val])
    a["health_hist"] = h[-HEALTH_HIST:]


def health_samples(a, now=None):
    """نتیجه‌ی تست‌های HEALTH_WINDOW_S ثانیه‌ی گذشته (قدیمی‌ترها در قضاوت نمی‌آیند)."""
    since = (now or time.time()) - HEALTH_WINDOW_S
    out = []
    for r in a.get("health_hist") or []:
        try:
            if float(r[0]) >= since:
                out.append(max(0, int(r[1])))
        except (TypeError, ValueError, IndexError, KeyError):
            continue
    return out


def account_health(a, real_ip="", real_mask=""):
    """Y16 (منطق خالص): -> (level, short, why). level: ok | warn | bad | unknown.
    real_ip = IP واقعی کامل (فقط حافظه، ممکن است خالی باشد)؛ real_mask = ip_mask دیسک (1.2.x.x).
    why جمله‌ی انگلیسی (ترجمه با FA_UI) و هرگز شامل IP نیست (R6)."""
    exit_ip = str(a.get("exit_ip") or "").strip()
    if exit_ip and real_ip and exit_ip == str(real_ip).strip():
        return "bad", "Leak", "Exit IP is your real IP: this account does not hide you"
    if (a.get("via_ms") or 0) > 0 and not ((a.get("delay_ms") or 0) > 0 and a.get("test_kind") == "real"):
        return "warn", "Chain only", "Answers only through another account (chain)"
    if is_dead(a):
        return "bad", "Dead", "The last test failed: no response through this account"
    suspicious, unstable = [], []
    if exit_ip and real_mask and ip_mask(exit_ip) == real_mask:
        suspicious.append("Exit IP is in the same network as your real IP")
    country = str(a.get("country") or "").strip()
    if country.upper() == "IR" or country.lower().startswith("iran"):
        suspicious.append("Exit country is Iran")
    dns_country = str(a.get("dns_info") or "").lstrip("\u2713\u2260 ").split(" - ")[0].strip().lower()      # L3: تست DNS (120: dns_verdict)
    if dns_country.startswith("iran"):
        suspicious.append("Exit DNS is in Iran")
    geo = a.get("geo") if isinstance(a.get("geo"), dict) else {}
    if (geo.get("src") == "manual" and len(country) == 2 and len(str(geo.get("cc") or "")) == 2
            and country.upper() != str(geo["cc"]).upper()):
        suspicious.append("Exit country differs from the location you set")
    samples = health_samples(a)
    if len(samples) >= HEALTH_MIN_SAMPLES:
        fails = sum(1 for s in samples if s == 0)
        if fails * 100 >= HEALTH_FAIL_PCT * len(samples):
            unstable.append(f"{fails} of the last {len(samples)} delay tests failed")
        oks = sorted(s for s in samples if s > 0)
        if len(oks) >= 3:
            med = oks[len(oks) // 2]
            if med > 0 and (oks[-1] - oks[0]) * 100 >= HEALTH_JITTER_PCT * med:
                unstable.append(f"Delay swings a lot ({oks[0]} to {oks[-1]} ms)")
    if suspicious or unstable:
        return "warn", ("Suspicious" if suspicious else "Unstable"), "; ".join(suspicious + unstable)
    if not a.get("last_test"):
        return "unknown", "Unknown", "Not tested yet"
    if not exit_ip:
        return "unknown", "Unknown", "Exit IP not checked yet: run Info or Full test"
    if not real_ip and not real_mask:
        return "unknown", "Unknown", "Your real IP is not known yet, so the exit IP cannot be compared"
    return "ok", "Healthy", "Exit IP differs from your real IP and recent tests are stable"


def fastest_account(accts):
    ok = [a for a in accts if (a.get("delay_ms") or 0) > 0]
    return min(ok, key=lambda a: a["delay_ms"]) if ok else None


