# ---------------------------------------------------------------------------
# فاز 4: مدیریت هسته‌ی sing-box (D1): دانلود / نصب / اجرا / پایش / Clash API
# ---------------------------------------------------------------------------
CORE_REPO = "SagerNet/sing-box"
CORE_PINNED_VERSION = "1.14.11"        # نسخه‌ی pin‌شده (D8)؛ کانفیگ‌ها با همین تست می‌شن. آپدیت فقط با تایید کاربر
# sha256 فایل‌های رسمی (از دانلود مستقیم GitHub روی TLS گرفته شده). معماری‌هایی که اینجا نیستن: digest مربوط به API یا "تایید نشده"
CORE_PINNED_SHA256 = {
    "1.14.11-windows-amd64": "8cccfc8e6c8f1fe5c52095f62140b86c0b507a94b94010db4281b7dec7c27405",
    "1.14.11-windows-arm64": "a5f7c429fd35d258310f47ecd5a2ba94e1758dd41ae7ef2608072389010c3312",
}
CORE_DIR = os.path.join(SM_DIR, "core")
XRAY_REPO = "XTLS/Xray-core"              # فاز XR: هسته‌ی دوم
XRAY_PINNED_VERSION = "26.12.22"
XRAY_PINNED_SHA256 = {
    "26.12.22-windows-amd64": "911102b2e68f91e38c44a54081657c25c586a1f4119a809b68e24c2e382a369d",
    "26.12.22-windows-arm64": "7617ed02a0cbe8c1257d042b3adc0ce480df148fbd60dce72259341e606811db",
}


def xray_exe_path():
    return os.path.join(CORE_DIR, "xray", "xray.exe" if IS_WIN else "xray")


CFG_DIR = os.path.join(SM_DIR, "cfg")
LOGS_DIR = os.path.join(SM_DIR, "logs")
CORE_EXE = "sing-box.exe" if IS_WIN else "sing-box"
CORE_DEFAULTS = {"version": CORE_PINNED_VERSION, "mirror": "", "auto_restart": True, "max_restarts": 5,
                 "restart_window_s": 300, "log_level": "info", "stop_when_idle": True, "ready_timeout_s": 20,
                 "clash_port": 0, "mixed_port": 0}       # 0 = پورت رندوم
_RE_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class CoreError(Exception):
    pass


def free_port(host="127.0.0.1"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, 0))
        return s.getsockname()[1]
    finally:
        s.close()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def native_arch():
    """معماری خود ویندوز، نه پروسه (مثلا Python x64 روی ARM64). "" = نامعلوم."""
    if not IS_WIN:
        return ""
    try:
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.IsWow64Process2.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        proc, native = ctypes.c_ushort(), ctypes.c_ushort()
        if k.IsWow64Process2(k.GetCurrentProcess(), ctypes.byref(proc), ctypes.byref(native)):
            return {0xAA64: "arm64", 0x8664: "amd64", 0x14C: "386"}.get(native.value, "")
    except (OSError, AttributeError):
        pass
    return ""


def core_arch():
    if native_arch():
        return native_arch()
    m = (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or platform.machine()).lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    if m in ("x86", "i386", "i686"):
        return "386"
    return "amd64"


class ClashApi:
    """کلاینت کوچیک Clash API هسته (فقط 127.0.0.1، با secret رندوم). همه‌ی متدها blocking‌ان: توی thread پس‌زمینه صدا بزن."""

    def __init__(self, port, secret="", host="127.0.0.1"):
        self.port = int(port)
        self.secret = secret or ""
        self.base = f"http://{host}:{self.port}"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # لوکال هرگز از پروکسی سیستم نره

    def _open(self, method, path, body=None, timeout=5):
        hdr = {"User-Agent": "AppRoute"}
        if self.secret:
            hdr["Authorization"] = "Bearer " + self.secret
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdr["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=hdr)
        try:
            return self.opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            try:
                msg = e.read(300).decode("utf-8", "replace").strip()
            except Exception:
                msg = ""
            raise CoreError(f"Clash API {method} {path.split('?')[0]}: HTTP {e.code} {msg}")
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise CoreError(f"Clash API {method} {path.split('?')[0]}: {e}")

    def request(self, method, path, body=None, timeout=5):
        with self._open(method, path, body, timeout) as r:
            txt = r.read(8000000)
        if not txt.strip():
            return {}
        try:
            return json.loads(txt.decode("utf-8", "replace"))
        except ValueError:
            raise CoreError(f"Clash API {method} {path.split('?')[0]}: invalid JSON")

    def version(self):
        return self.request("GET", "/version", timeout=2)

    def configs(self):
        return self.request("GET", "/configs")

    def proxies(self):
        return self.request("GET", "/proxies")

    def delay(self, name, url="https://www.gstatic.com/generate_204", timeout_ms=5000):
        """تست delay یه outbound/اکانت (ms). timeout/خطا = CoreError."""
        if not str(url).lower().startswith("https://"):
            raise CoreError("delay test URL must be https:// (sing-box silently ignores http:// URLs and tests gstatic instead)")
        q = urllib.parse.urlencode({"url": url, "timeout": int(timeout_ms)})
        r = self.request("GET", "/proxies/" + urllib.parse.quote(name, safe="") + "/delay?" + q,
                         timeout=timeout_ms / 1000.0 + 3)
        return int(r.get("delay", 0))

    def select(self, group, name):
        self.request("PUT", "/proxies/" + urllib.parse.quote(group, safe=""), {"name": name})

    def connections(self):
        """-> dict: downloadTotal, uploadTotal, connections=[{id, metadata{processPath,...}, chains, rule, upload, download, start}]"""
        return self.request("GET", "/connections", timeout=5)

    def close_connection(self, cid):
        self.request("DELETE", "/connections/" + urllib.parse.quote(str(cid), safe=""))

    def close_all(self):
        self.request("DELETE", "/connections")

    def traffic(self, timeout=3):
        """یه نمونه از استریم /traffic (خط اول): {"up": B/s, "down": B/s}"""
        with self._open("GET", "/traffic", timeout=timeout) as r:
            line = r.readline()
        try:
            d = json.loads(line.decode("utf-8", "replace"))
        except ValueError:
            raise CoreError("Clash API /traffic: invalid data")
        return {"up": int(d.get("up", 0)), "down": int(d.get("down", 0))}


# ---------- فاز 9N (N1): شمارش ترافیک به تفکیک برنامه ----------
# محدودیت ذاتی (به کاربر گفته شده): Clash API فقط اتصال‌های «باز» رو نشون می‌ده. پس هر اتصال تا آخرین polling
# (حدود 1.5 ثانیه قبل از بسته شدنش) شمرده می‌شه و اتصالی که بین دو polling باز و بسته بشه اصلا دیده نمی‌شه؛
# عدد کمی کمتر از مصرف واقعی درمیاد. شمارش دقیق داخل خود هسته (v2ray_api) به تفکیک پروسس نیست و به build tag نیاز
# داره؛ بررسی مستندات (R9) برای نسخه‌ی pin‌شده هنوز انجام نشده.
UNKNOWN_APP = "?unknown"
STATS_FLUSH_SEC = 10


def traffic_app_key(path):
    """کلید برنامه = مسیر exe با حروف کوچک و بک‌اسلش؛ ترافیک بدون پروسس = UNKNOWN_APP (System/Unknown)."""
    p = str(path or "").strip().replace("/", "\\").lower()
    return p or UNKNOWN_APP


def traffic_app_name(key):
    if key == UNKNOWN_APP:
        return "System/Unknown"
    return key.rsplit("\\", 1)[-1] or key


def conn_outbound(chains):
    """outbound نهایی یه اتصال از chains (acct-<id> / manual / direct / block / reject؛ وگرنه اولین تگ)."""
    tags = [str(t) for t in (chains or [])]
    for t in tags:
        if t.startswith("acct-") or t in (MANUAL_TAG, "direct", "block", "reject"):
            return t
    return tags[0] if tags else "?"


class TrafficCounter:
    """جمع delta بایت‌ها از لیست /connections (بدون I/O؛ thread-safe). هر اتصال با id خودش فقط تفاضلش از نمونه‌ی قبل
    شمرده می‌شه. LAN/لوکال (scope=lan) جدا از اینترنت (scope=net) جمع می‌شه."""

    def __init__(self):
        self.lock = threading.Lock()
        self.seen = {}          # id اتصال -> (up, down) آخرین نمونه
        self.pending = {}       # (day, app, out, scope) -> [up, down] هنوز روی دیسک نرفته
        self.names = {}         # app -> نام نمایشی (برای ذخیره)
        self.session = {}       # app -> آمار این نشست (برای UI)
        self.dest = {}          # (app, IP یا دامنه‌ی مقصد) -> [up, down] ترافیک مستقیم (پرچم مقصد روی نقشه؛ فقط حافظه)
        self.sites = {}         # TB7: app -> {دامنه یا IP: [بایت، آخرین زمان]}؛ همه‌ی خروجی‌ها، فقط حافظه
        self._t = None

    @staticmethod
    def _fresh():
        return {"up": 0, "down": 0, "lan_up": 0, "lan_down": 0, "speed_up": 0.0, "speed_down": 0.0,
                "last": 0.0, "conns": 0, "by_out": {}}

    def reset(self):
        """هسته عوض/خاموش شد: شناسه‌ها از اول؛ سرعت‌ها صفر. مجموع نشست حفظ می‌شه."""
        with self.lock:
            self.seen.clear()
            self._t = None
            for s in self.session.values():
                s["speed_up"] = s["speed_down"] = 0.0
                s["conns"] = 0

    def feed(self, conns, now=None):
        now = time.time() if now is None else now
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        with self.lock:
            dt = (now - self._t) if self._t else 0.0
            self._t = now
            cur, delta_net, opened = {}, {}, {}
            for c in conns or []:
                cid = str(c.get("id") or "")
                if not cid:
                    continue
                try:
                    up, dn = max(0, int(c.get("upload") or 0)), max(0, int(c.get("download") or 0))
                except (TypeError, ValueError):
                    continue
                prev = self.seen.get(cid)
                du, dd = (up - prev[0], dn - prev[1]) if prev and up >= prev[0] and dn >= prev[1] else (up, dn)
                cur[cid] = (up, dn)
                meta = c.get("metadata") or {}
                app = traffic_app_key(meta.get("processPath"))
                scope = "lan" if _conn_is_local(meta) else "net"
                out = conn_outbound(c.get("chains"))
                s = self.session.setdefault(app, self._fresh())
                opened[app] = opened.get(app, 0) + 1
                if prev is None or du or dd:
                    s["last"] = now
                if du or dd:
                    p = self.pending.setdefault((day, app, out, scope), [0, 0])
                    p[0] += du
                    p[1] += dd
                    self.names[app] = traffic_app_name(app)
                    if scope == "lan":
                        s["lan_up"] += du
                        s["lan_down"] += dd
                    else:
                        s["up"] += du
                        s["down"] += dd
                        bo = s["by_out"].setdefault(out, [0, 0])
                        bo[0] += du
                        bo[1] += dd
                        host = meta.get("destinationIP") or meta.get("host")
                        site = str(meta.get("host") or meta.get("destinationIP") or "")
                        if site:
                            ss = self.sites.setdefault(app, {})
                            if site not in ss and len(ss) >= 200:          # سقف حافظه: کم‌مصرف‌ترین حذف
                                del ss[min(ss, key=lambda k: ss[k][0])]
                            v = ss.setdefault(site, [0, 0.0])
                            v[0] += du + dd
                            v[1] = now
                        if out == "direct" and host:
                            if len(self.dest) > 4000:
                                self.dest.clear()
                            d = self.dest.setdefault((app, str(host)), [0, 0])
                            d[0] += du
                            d[1] += dd
                        t = delta_net.setdefault(app, [0, 0])
                        t[0] += du
                        t[1] += dd
            self.seen = cur         # اتصال‌های بسته‌شده خودبه‌خود حذف می‌شن
            for app, s in self.session.items():
                s["conns"] = opened.get(app, 0)
                du, dd = delta_net.get(app, (0, 0))
                if dt > 0:
                    s["speed_up"] = 0.5 * s["speed_up"] + 0.5 * du / dt
                    s["speed_down"] = 0.5 * s["speed_down"] + 0.5 * dd / dt

    def take_pending(self):
        with self.lock:
            pend, names = self.pending, self.names
            self.pending, self.names = {}, {}
        return pend, names

    def restore_pending(self, pend, names):
        """ذخیره روی دیسک شکست خورد: مقدارها برگردن تا گم نشن."""
        with self.lock:
            for k, (u, d) in pend.items():
                p = self.pending.setdefault(k, [0, 0])
                p[0] += u
                p[1] += d
            for k, v in names.items():
                self.names.setdefault(k, v)

    def sites_snapshot(self, limit=50):
        """app -> [(مقصد، بایت، آخرین زمان)] پرمصرف‌ترین اول."""
        with self.lock:
            return {a: sorted(((h, v[0], v[1]) for h, v in ss.items()), key=lambda r: -r[1])[:limit]
                    for a, ss in self.sites.items()}

    def dest_snapshot(self):
        with self.lock:
            return {k: (v[0], v[1]) for k, v in self.dest.items()}

    def snapshot(self):
        with self.lock:
            return {a: dict(s, by_out={o: list(v) for o, v in s["by_out"].items()}) for a, s in self.session.items()}


class StatsStore:
    """sm_data\\stats.db (sqlite): usage(day, app, out, scope, up, down) + apps(app, name, last_seen). thread-safe."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.con = None

    def _open(self):
        ensure_dir(os.path.dirname(os.path.abspath(self.path)))
        con = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        try:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("CREATE TABLE IF NOT EXISTS usage(day TEXT NOT NULL, app TEXT NOT NULL, out TEXT NOT NULL, "
                        "scope TEXT NOT NULL, up INTEGER NOT NULL DEFAULT 0, down INTEGER NOT NULL DEFAULT 0, "
                        "PRIMARY KEY(day, app, out, scope))")
            con.execute("CREATE TABLE IF NOT EXISTS apps(app TEXT PRIMARY KEY, name TEXT, last_seen REAL)")
            con.commit()
        except sqlite3.Error:
            con.close()
            raise
        return con

    def _db(self):
        if self.con is None:
            try:
                self.con = self._open()
            except sqlite3.DatabaseError:       # فایل خراب: کنار گذاشته می‌شه و دیتابیس تازه ساخته می‌شه
                try:
                    os.replace(self.path, self.path + ".corrupt")
                except OSError:
                    pass
                self.con = self._open()
        return self.con

    def close(self):
        with self.lock:
            if self.con is not None:
                try:
                    self.con.close()
                except sqlite3.Error:
                    pass
                self.con = None

    def add(self, pending, names=None, now=None):
        """pending = {(day, app, out, scope): [up, down]} را به مقدارهای ذخیره‌شده اضافه می‌کنه (upsert)."""
        if not pending:
            return
        now = time.time() if now is None else now
        rows = [(d, a, o, s, int(u), int(dn)) for (d, a, o, s), (u, dn) in pending.items()]
        apps = [(a, (names or {}).get(a) or traffic_app_name(a), now) for a in {r[1] for r in rows}]
        with self.lock:
            con = self._db()
            with con:
                con.executemany("INSERT INTO usage(day, app, out, scope, up, down) VALUES(?,?,?,?,?,?) "
                                "ON CONFLICT(day, app, out, scope) DO UPDATE SET up = up + excluded.up, "
                                "down = down + excluded.down", rows)
                con.executemany("INSERT INTO apps(app, name, last_seen) VALUES(?,?,?) "
                                "ON CONFLICT(app) DO UPDATE SET name = excluded.name, last_seen = excluded.last_seen", apps)

    def summary(self, by="app", today=None):
        """-> {کلید: {"name", "last_seen", "net": {"today": (up, down), "month": ..., "total": ...}, "lan": {...}}}
        by = "app" (به تفکیک برنامه) یا "out" (به تفکیک اکانت/direct)."""
        if by not in ("app", "out"):
            raise ValueError("by must be 'app' or 'out'")
        today = today or time.strftime("%Y-%m-%d")
        month = today[:7]
        q = (f"SELECT {by}, scope, "
             "COALESCE(SUM(up),0), COALESCE(SUM(down),0), "
             "COALESCE(SUM(CASE WHEN day=? THEN up END),0), COALESCE(SUM(CASE WHEN day=? THEN down END),0), "
             "COALESCE(SUM(CASE WHEN substr(day,1,7)=? THEN up END),0), "
             "COALESCE(SUM(CASE WHEN substr(day,1,7)=? THEN down END),0) "
             f"FROM usage GROUP BY {by}, scope")
        out = {}
        with self.lock:
            con = self._db()
            for key, scope, tu, td, du, dd, mu, md in con.execute(q, (today, today, month, month)):
                e = out.setdefault(key, {"name": traffic_app_name(key) if by == "app" else key, "last_seen": 0.0,
                                         "net": {"today": (0, 0), "month": (0, 0), "total": (0, 0)},
                                         "lan": {"today": (0, 0), "month": (0, 0), "total": (0, 0)}})
                e[scope] = {"today": (du, dd), "month": (mu, md), "total": (tu, td)}
            if by == "app":
                for app, name, seen in con.execute("SELECT app, name, last_seen FROM apps"):
                    if app in out:
                        out[app]["name"], out[app]["last_seen"] = name or out[app]["name"], seen or 0.0
        return out


class TrafficCollector:
    """thread پس‌زمینه: هر ~1.5 ثانیه /connections هسته رو می‌خونه (فقط وقتی هسته روشنه)، با TrafficCounter جمع
    می‌کنه و هر STATS_FLUSH_SEC ثانیه توی StatsStore می‌نویسه. به UI دست نمی‌زنه؛ UI از counter.snapshot() می‌خونه."""

    def __init__(self, core, store, log=None, interval=1.5, flush_every=STATS_FLUSH_SEC):
        self.core, self.store = core, store
        self.log = log or (lambda m: None)
        self.interval, self.flush_every = interval, flush_every
        self.counter = TrafficCounter()
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="traffic-collector", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=4)
        self.flush()
        self.store.close()

    def flush(self):
        pend, names = self.counter.take_pending()
        if not pend:
            return
        try:
            self.store.add(pend, names)
        except (sqlite3.Error, OSError) as e:
            self.counter.restore_pending(pend, names)
            self.log(f"traffic: stats save failed ({type(e).__name__})")

    def _run(self):
        last_api, fails, last_flush = None, 0, time.time()
        while not self._stop.wait(self.interval):
            try:
                api = self.core.clash if self.core.running() else None
                if api is not last_api:         # هسته عوض یا خاموش شد: شناسه‌های قبلی بی‌معنی‌ان
                    self.counter.reset()
                    last_api = api
                if api:
                    data = api.connections()
                    self.counter.feed(data.get("connections") if isinstance(data, dict) else None)
                    fails = 0
            except Exception as e:      # حلقه نباید بمیره؛ فقط اولین خطا و هر 30تای بعدی لاگ می‌شه
                fails += 1
                if fails == 1 or fails % 30 == 0:
                    self.log(f"traffic: poll failed x{fails}: {type(e).__name__}: {mask_secret(str(e))[:120]}")
            if time.time() - last_flush >= self.flush_every:
                last_flush = time.time()
                self.flush()
        self.flush()


