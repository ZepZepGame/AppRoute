# ---------------------------------------------------------------------------
# هسته‌ی Psiphon (psiphon-tunnel-core، GPL-3.0) — اختیاری
# برنامه -> sing-box -> socks روی 127.0.0.1 -> psiphon-tunnel-core -> شبکه‌ی Psiphon
# هر اکانت یک پروسه‌ی جدا؛ فقط TCP (UDP رد می‌شود، هرگز direct نمی‌شود). config را خود کاربر می‌دهد.
# config شامل شناسه‌های صادرشده است: با DPAPI ذخیره می‌شود و هرگز در لاگ نمی‌آید.
# ---------------------------------------------------------------------------
PSIPHON_SOURCE_URL = "https://github.com/Psiphon-Labs/psiphon-tunnel-core"
# همان فایل رسمی که قبلا داخل exe گذاشته می‌شد (revision f58f61c2c1)
PSIPHON_EXE_URL = ("https://raw.githubusercontent.com/Psiphon-Labs/psiphon-tunnel-core-binaries/"
                   "5ef8dc79dc7cb19b0db998bbe6c595e856f49439/windows/psiphon-tunnel-core-i686.exe")
PSIPHON_EXE_SHA256 = "1e211bdd7a584faa9f9bad345595ed57249e6b867d17bb5da4c70a6f0e041db4"
PSIPHON_LIVE_WAIT_S = 20          # مهلت باز شدن پورت محلی
PSIPHON_TEST_WAIT_S = 45          # هسته‌ی تست: صبر برای برقرار شدن تونل، وگرنه Delay همیشه شکست می‌خورد
PSIPHON_MAX_RESTARTS = 5


def psiphon_dir():
    return os.path.join(CORE_DIR, "psiphon")


def psiphon_exe_path():
    return os.path.join(psiphon_dir(), "psiphon-tunnel-core.exe" if IS_WIN else "psiphon-tunnel-core")


def psiphon_available():
    return os.path.isfile(psiphon_exe_path())


def psiphon_install():
    """هسته داخل برنامه نیست؛ کاربر خودش دانلودش می‌کند. -> مسیر exe."""
    if not psiphon_available():
        raise CoreError("the Psiphon core is not downloaded (Add > Psiphon config file)")
    return psiphon_exe_path()


def psiphon_store(data):
    """فقط همان فایل رسمیِ pin‌شده پذیرفته می‌شود (sha256)، بعد ذخیره‌ی اتمیک. -> مسیر exe."""
    if hashlib.sha256(data).hexdigest() != PSIPHON_EXE_SHA256:
        raise CoreError("sha256 mismatch")
    ensure_dir(psiphon_dir())
    exe = psiphon_exe_path()
    with open(exe + ".new", "wb") as f:
        f.write(data)
    os.replace(exe + ".new", exe)
    return exe


def psiphon_download():
    """دانلود هسته‌ی رسمی از GitHub (فقط بعد از تایید کاربر)."""
    req = urllib.request.Request(PSIPHON_EXE_URL, headers={"User-Agent": "AppRoute/" + APP_VERSION})
    with dl_open(req, 60) as r:
        return psiphon_store(r.read(100000000))


def psiphon_from_file(path):
    """فایلی که کاربر خودش دانلود کرده."""
    with open(path, "rb") as f:
        return psiphon_store(f.read(100000000))


def psiphon_source_link():
    """لینک سورس همان نسخه‌ی هسته (GPL-3.0): از Revision خروجی `-v`؛ نشد = مخزن رسمی."""
    try:
        psiphon_install()
        r = subprocess.run([psiphon_exe_path(), "-v"], capture_output=True, timeout=10, creationflags=NO_WINDOW)
        m = re.search(r"Revision:\s*([0-9a-f]{7,40})\b", r.stdout.decode("utf-8", "replace"))
        if m:
            return PSIPHON_SOURCE_URL + "/tree/" + m.group(1)
    except (CoreError, OSError, subprocess.SubprocessError):
        pass
    return PSIPHON_SOURCE_URL


def psiphon_parse_config(text):
    """config کاربر -> dict. ValueError اگر JSON نیست یا شناسه‌ها را ندارد."""
    cfg = json.loads(str(text).lstrip("\ufeff"))
    if not isinstance(cfg, dict) or not all(str(cfg.get(k) or "").strip() for k in ("PropagationChannelId", "SponsorId")):
        raise ValueError("not a Psiphon config")
    return cfg


def psiphon_config_file(path):
    """فایل کانفیگ سایفون؟ برای کشیدن و رها کردن، تا به‌عنوان برنامه اضافه نشود."""
    if os.path.splitext(path)[1].lower() not in (".json", ".config", ".conf", ".txt"):
        return False
    try:
        if os.path.getsize(path) > 4000000:
            return False
        with open(path, "rb") as f:
            psiphon_parse_config(f.read().decode("utf-8-sig"))
    except (OSError, ValueError):
        return False
    return True


def psiphon_run_config(user_cfg, port, data_dir):
    """کپی config کاربر با مقادیر اجباری برنامه: فقط SOCKS روی loopback، پیام‌ها روی خروجی، بدون مهلت خروج."""
    c = dict(user_cfg)
    for k in ("ListenInterface", "UseNoticeFiles", "LocalHttpProxyPort", "PacketTunnelTunFileDescriptor"):
        c.pop(k, None)
    c.update({"LocalSocksProxyPort": int(port), "DisableLocalSocksProxy": False, "DisableLocalHTTPProxy": True,
              "DataRootDirectory": data_dir, "EstablishTunnelTimeoutSeconds": 0, "EmitDiagnosticNotices": False})
    return c


def psiphon_link(session, a):
    """اکانت psiphon -> (outbound از نوع socks برای sing-box, ورودی sidecar). پورت برای هر (اکانت، config) ثابت است؛
    با عوض شدن config پورت هم عوض می‌شود تا کانفیگ sing-box تغییر کند و هسته‌ها دوباره اجرا شوند."""
    secret = a["extra"].get("psiphon_secret") or ""
    if not secret:
        raise UnsupportedAccount(fa_text("Psiphon config is missing; add the config file again"))
    ports = session.setdefault("psiphon_ports", {})
    key = a["id"] + ":" + hashlib.sha256(secret.encode("utf-8")).hexdigest()[:12]
    if key not in ports:
        used = (set(ports.values()) | set(session.get("xray_ports", {}).values())
                | {session["clash_port"], session["mixed_port"]})
        port = free_port()
        while port in used:
            port = free_port()
        ports[key] = port
    out = {"type": "socks", "tag": acct_tag(a), "server": "127.0.0.1", "server_port": ports[key],
           "version": "5", "network": "tcp"}
    return out, {"id": a["id"], "port": ports[key], "secret": secret}


def psiphon_sidecar(cfg_path):
    """live.json -> live.psiphon.json (config رمزشده می‌ماند)."""
    return os.path.splitext(cfg_path)[0] + ".psiphon.json"


def psiphon_notice(line):
    """یک خط خروجی هسته -> (noticeType, data) یا ("", {})."""
    try:
        d = json.loads(line)
        return str(d.get("noticeType") or ""), d.get("data") if isinstance(d.get("data"), dict) else {}
    except (ValueError, AttributeError):
        return "", {}


class PsiphonManager:
    """اجرا/پایش پروسه‌های psiphon-tunnel-core برای یک هسته‌ی sing-box (زنده یا تست)."""

    def __init__(self, log=None, jobtr=None):
        self.log = log or (lambda m: None)
        self.jobtr = jobtr
        self.lock = threading.RLock()
        self.items = {}           # account id -> وضعیت پروسه
        self.mode = "live"

    def start(self, side):
        """خطای یک اکانت بقیه و sing-box را از کار نمی‌اندازد: پورت آن بسته می‌ماند (بدون direct)."""
        with self.lock:
            self.stop()
            try:
                with open(side, encoding="utf-8-sig") as f:
                    entries = json.load(f)["accounts"]
                psiphon_install()
            except (OSError, ValueError, KeyError, CoreError) as e:
                self.log(f"psiphon: cannot start: {e if isinstance(e, CoreError) else type(e).__name__}")
                return
            self.mode = os.path.basename(side).split(".")[0]
            for ent in entries:
                st = {"entry": ent, "proc": None, "job": None, "tunnels": 0, "restarts": 0, "next": 0.0,
                      "listening": threading.Event(), "up": threading.Event(), "conf": ""}
                self.items[ent["id"]] = st
                self._spawn(st)
            self._wait()

    def _wait(self):
        live = self.mode == "live"
        deadline = time.time() + (PSIPHON_LIVE_WAIT_S if live else PSIPHON_TEST_WAIT_S)
        for aid, st in self.items.items():
            ev = st["listening"] if live else st["up"]
            while not ev.wait(0.2):
                p = st["proc"]
                if p is None or p.poll() is not None or time.time() > deadline:
                    self.log(f"psiphon: account {aid} is not ready yet")
                    break

    def _spawn(self, st):
        aid, ent = st["entry"]["id"], st["entry"]
        st["listening"].clear()
        st["up"].clear()
        st["tunnels"] = 0
        try:
            user = psiphon_parse_config(unprotect_secret(ent["secret"]))
            safe = re.sub(r"[^\w-]", "_", str(aid))
            data_dir = ensure_dir(os.path.join(psiphon_dir(), "data", f"{self.mode}-{safe}"))
            run_dir = ensure_dir(os.path.join(psiphon_dir(), "run"))
            st["conf"] = os.path.join(run_dir, f"{self.mode}-{safe}.json")
            atomic_write_json(st["conf"], psiphon_run_config(user, ent["port"], data_dir), backup=False)
            proc = subprocess.Popen([psiphon_exe_path(), "-config", st["conf"]], cwd=psiphon_dir(),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    creationflags=(NO_WINDOW | 0x200) if IS_WIN else 0)
        except (OSError, ValueError, KeyError) as e:
            self._drop_conf(st)
            self.log(f"psiphon: account {aid} cannot start: {type(e).__name__}")
            return
        st["proc"], st["job"] = proc, None
        if self.jobtr:
            try:
                st["job"] = self.jobtr.create(proc, kill_on_close=True)
            except Exception as e:
                self.log(f"psiphon: job object failed: {type(e).__name__}")
        threading.Thread(target=self._read, args=(st, proc), daemon=True).start()

    def _read(self, st, proc):
        aid = st["entry"]["id"]
        try:
            for raw in iter(proc.stdout.readline, b""):
                kind, data = psiphon_notice(raw.decode("utf-8", "replace"))
                if kind == "ListeningSocksProxyPort":
                    st["listening"].set()
                    self._drop_conf(st)                       # config خوانده شده؛ متن خام روی دیسک نماند
                elif kind == "Tunnels":
                    n = int(data.get("count") or 0)
                    if n and not st["tunnels"]:
                        self.log(f"psiphon: account {aid} connected")
                        st["restarts"] = 0
                        st["up"].set()
                    elif st["tunnels"] and not n:
                        self.log(f"psiphon: account {aid} connection lost, reconnecting")
                        st["up"].clear()
                    st["tunnels"] = n
                elif kind == "SocksProxyPortInUse":
                    self.log(f"psiphon: account {aid}: local port is in use")
                elif kind == "UpstreamProxyError":
                    self.log(f"psiphon: account {aid}: upstream proxy error")
        except (OSError, ValueError):
            pass
        finally:
            self._drop_conf(st)

    @staticmethod
    def _drop_conf(st):
        if st.get("conf"):
            try:
                os.remove(st["conf"])
            except OSError:
                pass

    def _end(self, st):
        p = st["proc"]
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    p.kill()
                except OSError:
                    pass
        if st["job"] and self.jobtr:
            try:
                self.jobtr.close(st["job"])
            except Exception:
                pass
        st["proc"] = st["job"] = None
        self._drop_conf(st)

    def stop(self):
        with self.lock:
            for st in self.items.values():
                self._end(st)
            self.items = {}

    def watch(self):
        """از thread اصلی، سریع و بدون انتظار: پروسه‌ی مرده با backoff دوباره اجرا می‌شود (سقف دارد)."""
        if not self.lock.acquire(blocking=False):
            return
        try:
            for aid, st in self.items.items():
                p = st["proc"]
                if p is None or p.poll() is None or st["restarts"] >= PSIPHON_MAX_RESTARTS:
                    continue
                if not st["next"]:
                    st["next"] = time.time() + min(60, 2 ** st["restarts"])
                    self.log(f"psiphon: account {aid} stopped (code {p.returncode})")
                elif time.time() >= st["next"]:
                    st["next"] = 0.0
                    st["restarts"] += 1
                    self._end(st)
                    self._spawn(st)
        finally:
            self.lock.release()


def psiphon_cleanup_orphans(log, scanner=None, kill_fn=None):
    """پروسه و config خامِ جامانده از اجرای قبلی. -> تعداد پروسه‌های بسته‌شده."""
    run_dir = os.path.join(psiphon_dir(), "run")
    if os.path.isdir(run_dir):
        for fn in os.listdir(run_dir):
            try:
                os.remove(os.path.join(run_dir, fn))
            except OSError:
                pass
    if (not IS_WIN and scanner is None) or not os.path.isfile(psiphon_exe_path()):
        return 0
    try:
        snap = (scanner or ProcScanner()).snapshot()
    except Exception as e:
        log(f"psiphon: orphan scan failed: {type(e).__name__}")
        return 0
    mine = os.path.normcase(os.path.abspath(psiphon_exe_path()))
    n = 0
    for pid, (_name, path, _created, _ppid) in snap.items():
        if not path or os.path.normcase(os.path.abspath(path)) != mine:
            continue
        try:
            if kill_fn:
                kill_fn(pid)
            else:
                subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=15,
                               creationflags=NO_WINDOW)
            n += 1
        except (OSError, subprocess.SubprocessError) as e:
            log(f"psiphon: cannot kill orphan pid={pid}: {type(e).__name__}")
    return n
