# ---------------------------------------------------------------------------
# Tor (TO6a): کلاینت خودمان core_tor -> sm-tor.exe. داخل exe برنامه است؛ کاربر چیزی دانلود نمی‌کند.
# پروکسی آن فقط HTTP CONNECT روی 127.0.0.1 است (SOCKS نیست).
# ---------------------------------------------------------------------------
TOR_EXE_NAME = "sm-tor.exe" if IS_WIN else "sm-tor"
TOR_START_WAIT_S = 120          # مهلت آماده شدن اولین مدار
TOR_SUB_URL = "tor://"
TOR_REGIONS = ("AUTO", "DE", "NL", "US", "FR", "SE", "CH", "FI", "AT", "PL", "GB")    # AUTO = بدون انتخاب کشور
TOR_INSTALL_LOCK = threading.Lock()
TOR_BRIDGE_GEN = [0]            # با هر تغییر خط پل زیاد می‌شود تا تونل‌های روشن دوباره اجرا شوند


def tor_dir():
    return os.path.join(CORE_DIR, "tor")


def tor_exe_path():
    return os.path.join(tor_dir(), TOR_EXE_NAME)


def tor_bridge_ok(line):
    """TO10/TO11: یک خط پل WebTunnel یا obfs4 (همان قاعده‌های core_tor). خط پل هرگز لاگ نشود."""
    f = line.split()
    if f and f[0].lower() == "bridge":
        f = f[1:]
    if len(f) >= 4 and f[0] == "obfs4":
        args = dict(a.split("=", 1) for a in f[3:] if "=" in a)
        return bool(re.fullmatch(r"(\[[0-9A-Fa-f:.]+\]|[^\s:\[\]]+):\d{1,5}", f[1])
                    and re.fullmatch(r"[0-9A-Fa-f]{40}", f[2])
                    and re.fullmatch(r"[A-Za-z0-9+/]{70}", args.get("cert", ""))
                    and args.get("iat-mode") in ("0", "1", "2"))
    if len(f) < 4 or f[0] != "webtunnel" or not re.fullmatch(r"[0-9A-Fa-f]{40}", f[2]):
        return False
    hostport = r"(\[[0-9A-Fa-f:.]+\]|[^\s:\[\]]+):\d{1,5}"
    args = dict(a.split("=", 1) for a in f[3:] if "=" in a)
    if not re.fullmatch(hostport, f[1]) or (args.get("addr") and not re.fullmatch(hostport, args["addr"])):
        return False
    try:
        u = urllib.parse.urlsplit(args.get("url", ""))
        u.port                                      # پورت خراب = ValueError
    except ValueError:
        return False
    return u.scheme == "https" and bool(u.hostname)


def tor_bridge_split(text):
    """-> (خط‌های درست, شماره‌ی خط‌های خراب). هر پل یک خط؛ خط خالی و # نادیده."""
    good, bad = [], []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if line and not line.startswith("#"):
            if tor_bridge_ok(line):
                good.append(line)
            else:
                bad.append(n)
    return good, bad


def tor_bridge_load():
    """خط‌های پل ذخیره‌شده (هر پل یک خط). نبود یا خراب = ""."""
    try:
        with open(os.path.join(tor_dir(), "bridges.txt"), encoding="utf-8") as f:
            text = f.read(20000)
    except (OSError, ValueError):
        return ""
    return "\n".join(tor_bridge_split(text)[0])


def tor_bridge_save(text):
    line = "\n".join(tor_bridge_split(text)[0])
    if line == tor_bridge_load():
        return
    ensure_dir(tor_dir())
    with open(os.path.join(tor_dir(), "bridges.txt"), "w", encoding="utf-8") as f:
        f.write(line)
    TOR_BRIDGE_GEN[0] += 1


def tor_bundled():
    """فایل داخل exe؛ در اجرای اسکریپتی، کنار خود برنامه. نبود = ""."""
    p = os.path.join(getattr(sys, "_MEIPASS", "") or app_dir(), TOR_EXE_NAME)
    return p if os.path.isfile(p) else ""


def tor_geoip():
    """فایل geoip (برای کشور خروجی). نبود = ""."""
    base = getattr(sys, "_MEIPASS", "")
    p = os.path.join(base, "geoip") if base else os.path.join(app_dir(), "core_tor", "geoip")
    return p if os.path.isfile(p) else ""


def tor_seed_data(data):
    """کشور تازه فهرست رله‌های کشور دیگر را بردارد تا دوباره دانلود نکند (امضا را خود sm-tor دوباره بررسی می‌کند)."""
    if os.path.exists(os.path.join(data, "consensus")):
        return
    root = os.path.dirname(data)
    found = [os.path.join(root, d) for d in os.listdir(root)]
    found = [d for d in found if all(os.path.isfile(os.path.join(d, n)) for n in ("consensus", "certs"))]
    if not found:
        return
    src = max(found, key=lambda d: os.path.getmtime(os.path.join(d, "consensus")))
    try:
        for n in ("certs", "consensus"):
            shutil.copyfile(os.path.join(src, n), os.path.join(data, n))
    except OSError:
        pass


def tor_install():
    """نسخه‌ی همراه برنامه را (اگر sha256 فرق دارد) در sm_data\\core\\tor می‌گذارد. -> مسیر exe."""
    src, dst = tor_bundled(), tor_exe_path()
    if not src:
        raise CoreError("sm-tor is not part of this build")
    try:
        want = sha256_file(src)
        if not os.path.isfile(dst) or sha256_file(dst) != want:
            ensure_dir(tor_dir())
            shutil.copyfile(src, dst + ".new")
            if sha256_file(dst + ".new") != want:
                raise CoreError("sm-tor sha256 mismatch")
            os.replace(dst + ".new", dst)
            if not IS_WIN:
                os.chmod(dst, 0o755)
    except OSError as e:
        raise CoreError(f"cannot install sm-tor: {type(e).__name__}")
    return dst


class TorProcess:
    """یک پروسه‌ی sm-tor روی یک پورت محلی. start/stop آهسته‌اند؛ در thread پس‌زمینه صدا زده شوند."""

    def __init__(self, log=None, jobtr=None):
        self.log = log or (lambda m: None)
        self.jobtr = jobtr
        self.proc = self.job = None
        self.bridge_gen = 0
        self.ready = threading.Event()
        self.last_error = ""

    def start(self, port, name="default", upstream="", country="", geoip=""):
        """name = پوشه‌ی داده (فهرست رله‌ها و guard)؛ برای پروسه‌های هم‌زمان فرق کند."""
        self.stop()
        with TOR_INSTALL_LOCK:
            exe = tor_install()
        data = ensure_dir(os.path.join(tor_dir(), "data", re.sub(r"[^\w-]", "_", name)))
        tor_seed_data(data)
        args = [exe, "-listen", f"127.0.0.1:{int(port)}", "-data", data]
        if upstream:
            args += ["-upstream", upstream]
        if country:
            if not geoip:
                raise CoreError("an exit country needs the geoip file")
            args += ["-exit", country, "-geoip", geoip]
        self.ready.clear()
        self.last_error = ""
        env = dict(os.environ)
        env.pop("SMTOR_BRIDGES", None)
        self.bridge_gen, bridge = TOR_BRIDGE_GEN[0], tor_bridge_load()
        if bridge:
            env["SMTOR_BRIDGES"] = bridge          # نه در خط فرمان (R6)
        try:
            proc = subprocess.Popen(args, cwd=tor_dir(), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, creationflags=(NO_WINDOW | 0x200) if IS_WIN else 0)
        except OSError as e:
            raise CoreError(f"cannot start sm-tor: {type(e).__name__}")
        self.proc = proc
        if self.jobtr:
            try:
                self.job = self.jobtr.create(proc, kill_on_close=True)      # برنامه بمیرد = sm-tor هم می‌میرد
            except Exception as e:
                self.log(f"tor: job object failed: {type(e).__name__}")
        threading.Thread(target=self._read, args=(proc,), daemon=True).start()

    def _read(self, proc):
        try:
            for raw in iter(proc.stdout.readline, b""):
                line = mask_secret(raw.decode("utf-8", "replace").strip())
                if "circuit ready" in line:
                    self.ready.set()
                elif line and "connect failed" not in line:
                    self.last_error = line
                    self.log(f"tor: {line}")
        except (OSError, ValueError):
            pass

    def running(self):
        p = self.proc
        return p is not None and p.poll() is None

    def wait_ready(self, wait_s=None):
        """-> True وقتی اولین مدار ساخته شد؛ False اگر پروسه مرد یا مهلت تمام شد."""
        end = time.time() + (TOR_START_WAIT_S if wait_s is None else wait_s)
        while not self.ready.wait(0.2):
            if not self.running() or time.time() > end:
                return False
        return True

    def stop(self):
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    p.kill()
                except OSError:
                    pass
        if self.job and self.jobtr:
            try:
                self.jobtr.close(self.job)
            except Exception:
                pass
        self.job = None
        self.ready.clear()


class TorTunnel(OperaTunnel):
    """همان پروکسی محلی Opera؛ sm-tor فقط با اولین اتصال اجرا می‌شود (هر کشور یک پروسه)."""

    def __init__(self, region, port, log=None, via=None, jobtr=None):
        super().__init__(region, port, log=log, via=via, lazy=True)
        self.name = "Tor"
        self.tor = TorProcess(log=log, jobtr=jobtr)
        self.inner = 0

    def open_upstream(self, target):
        with self._lock:
            if self.stopping.is_set():
                raise CoreError("Tor: stopped")
            if not self.tor.running() or self.tor.bridge_gen != TOR_BRIDGE_GEN[0]:
                country = "" if self.region == "AUTO" else self.region
                geoip = tor_geoip() if country else ""
                self.inner = free_port()
                self.tor.start(self.inner, name=self.region, country=country, geoip=geoip,
                               upstream=f"http://127.0.0.1:{int(self.via)}" if self.via else "")
        if not self.tor.wait_ready():
            raise CoreError("Tor: the circuit is not ready yet")
        host, _sep, port = target.rpartition(":")
        return opera_dial(host, int(port), self.inner), b""      # CONNECT از داخل sm-tor

    def stop(self):
        super().stop()
        with self._lock:
            self.tor.stop()
