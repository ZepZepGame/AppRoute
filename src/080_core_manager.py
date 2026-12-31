DL_PROXY = [None]          # DL1: پروکسی لوکالِ دانلود هسته‌ها (None = مستقیم)


def dl_open(req, timeout):
    url = DL_PROXY[0]
    if not url:
        return urllib.request.urlopen(req, timeout=timeout)
    return urllib.request.build_opener(urllib.request.ProxyHandler({"http": url, "https": url})).open(req, timeout=timeout)


class CoreManager:
    """نصب/اجرا/پایش هسته‌ی sing-box داخل sm_data\\core. start/stop/restart/download/install آهسته‌ان؛ توی thread پس‌زمینه صدا بزن.
    poll() و status() سریع و بدون قفل‌ان و برای تیک 1 ثانیه‌ای thread اصلی امنن."""

    LOG_NAME = "core.log"

    def __init__(self, log=None, jobtr=None, cfg=None, fixed_ports=False):
        self.log = log or (lambda m: None)
        self.fixed_ports = fixed_ports                  # فقط هسته‌ی زنده پورت ثابت کاربر رو استفاده می‌کنه
        self.jobtr = jobtr
        self._cfg = cfg or (lambda k: CORE_DEFAULTS.get(k))
        self.op_lock = threading.RLock()
        self.proc = None
        self.job = None
        self.ring = collections.deque(maxlen=2000)      # 4.3: آخرین 2000 خط خروجی هسته
        self.listeners = []                             # callback(line) برای لاگ زنده‌ی UI (فاز 7.11)
        self.state = "stopped"      # stopped / starting / running / crashed / failed
        self.last_error = ""
        self.cfg_path = ""
        self.session = None         # {"clash_port", "mixed_port", "secret"}
        self.clash = None
        self.started_at = 0.0
        self.restarts = []          # زمان auto-restart های اخیر (برای backoff / سقف)
        self._stopping = False
        self._ver = None            # (mtime, size, version)
        self._reader = None
        self.xray = None            # فاز XR: XrayManager همراه (فقط برای هسته‌ی sing-box)
        self.psiphon = None         # PsiphonManager همراه
        self.opera = None           # OperaManager همراه
        self._xray_busy = False
        self._xray_next = 0.0

    # ---------- مسیرها / نسخه ----------
    def cfg(self, key):
        v = self._cfg(key)
        return CORE_DEFAULTS.get(key) if v is None else v

    def exe_path(self):
        return os.path.join(CORE_DIR, CORE_EXE)

    def installed(self):
        return os.path.isfile(self.exe_path())

    def wintun_present(self):
        """فقط اطلاعاتی: wintun.dll کنار هسته. (zip رسمی 1.14.11 فقط sing-box.exe و libcronet.dll داره.)"""
        return os.path.isfile(os.path.join(CORE_DIR, "wintun.dll"))

    def version(self, force=False):
        """نسخه‌ی نصب‌شده از `sing-box version` (کش شده با mtime/size). نصب نباشه/خراب باشه = ""."""
        exe = self.exe_path()
        try:
            st = os.stat(exe)
        except OSError:
            return ""
        if not force and self._ver and self._ver[:2] == (st.st_mtime, st.st_size):
            return self._ver[2]
        ver = ""
        try:
            r = subprocess.run([exe, "version"], capture_output=True, timeout=15, creationflags=NO_WINDOW, cwd=CORE_DIR)
            m = re.search(r"version\s+([0-9][0-9A-Za-z.\-+]*)", r.stdout.decode("utf-8", "replace"))
            ver = m.group(1) if m else ""
        except (OSError, subprocess.SubprocessError):
            ver = ""
        self._ver = (st.st_mtime, st.st_size, ver)
        return ver

    # ---------- دانلود (4.2) ----------
    def _mirror(self, url):
        m = (self.cfg("mirror") or "").strip()
        if not m:
            return url
        return m.replace("{url}", url) if "{url}" in m else m.rstrip("/") + "/" + url

    def release_info(self, version=None, fetch_digest=True):
        """اطلاعات دانلود نسخه‌ی خواسته‌شده (پیش‌فرض: pin‌شده). هیچ فایلی دانلود نمی‌شه.
        -> {version, name, url, sha256, sha256_source (pinned/api/none), size}"""
        ver = (version or self.cfg("version") or CORE_PINNED_VERSION).lstrip("v")
        if not IS_WIN:
            raise CoreError("auto-download is only supported on Windows (use Select zip/exe manually)")
        arch = core_arch()
        name = f"sing-box-{ver}-windows-{arch}.zip"
        raw = f"https://github.com/{CORE_REPO}/releases/download/v{ver}/{name}"
        info = {"version": ver, "name": name, "url": self._mirror(raw), "raw_url": raw, "sha256": "",
                "sha256_source": "none", "size": 0}
        pinned = CORE_PINNED_SHA256.get(f"{ver}-windows-{arch}")
        if pinned:
            info["sha256"], info["sha256_source"] = pinned, "pinned"
        elif fetch_digest:
            try:
                d = self._api(f"/repos/{CORE_REPO}/releases/tags/v{ver}")
                for a in d.get("assets", []):
                    if a.get("name") == name:
                        dg = str(a.get("digest") or "")
                        if dg.startswith("sha256:"):
                            info["sha256"], info["sha256_source"] = dg[7:].lower(), "api"
                        info["size"] = int(a.get("size") or 0)
            except CoreError as e:
                self.log(f"core: digest lookup failed: {e}")
        return info

    def latest_version(self):
        """آخرین نسخه‌ی پایدار (فقط برای اطلاع؛ نصبش فقط با تایید کاربر). نسخه یا CoreError."""
        d = self._api(f"/repos/{CORE_REPO}/releases/latest")
        tag = str(d.get("tag_name") or "").lstrip("v")
        if not tag:
            raise CoreError("latest release not found")
        return tag

    def _api(self, path):
        req = urllib.request.Request(self._mirror_api("https://api.github.com" + path),
                                     headers={"User-Agent": "AppRoute", "Accept": "application/vnd.github+json"})
        try:
            with dl_open(req, 15) as r:
                return json.loads(r.read(4000000).decode("utf-8", "replace"))
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise CoreError(f"GitHub API: {e}")

    def _mirror_api(self, url):
        return url      # API همیشه مستقیم؛ mirror فقط برای فایل دانلودی

    def download(self, info, confirmed=False, progress=None, cancel=None):
        """zip هسته رو دانلود و sha256 رو چک می‌کنه. بدون confirmed=True هیچ‌چیز دانلود نمی‌شه.
        -> (مسیر zip, sha256 محاسبه‌شده, آیا با مقدار مورد انتظار تایید شد)"""
        if not confirmed:
            raise CoreError("download needs explicit user confirmation")
        dl = ensure_dir(os.path.join(CORE_DIR, "dl"))
        part = os.path.join(dl, info["name"] + ".part")
        h = hashlib.sha256()
        done = 0
        req = urllib.request.Request(info["url"], headers={"User-Agent": "AppRoute/" + APP_VERSION})
        try:
            with dl_open(req, 30) as r, open(part, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0) or int(info.get("size") or 0)
                while True:
                    if cancel is not None and cancel.is_set():
                        raise CoreError("cancelled")
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        except CoreError:
            self._rm(part)
            raise
        except (urllib.error.URLError, OSError) as e:
            self._rm(part)
            raise CoreError(f"download failed: {e}")
        digest = h.hexdigest()
        want = (info.get("sha256") or "").lower()
        if want and digest != want:
            self._rm(part)
            raise CoreError(f"sha256 mismatch (expected {want[:12]}..., got {digest[:12]}...); file deleted")
        final = part[:-5]
        os.replace(part, final)
        self.log(f"core: downloaded {info['name']} sha256={digest[:16]}... verified={bool(want)}")
        return final, digest, bool(want)

    @staticmethod
    def _rm(path):
        try:
            os.remove(path)
        except OSError:
            pass

    def install(self, path):
        """از zip (دانلودی یا دستی) یا مستقیم از exe نصب/جایگزین می‌کنه. هسته در حال اجرا = خطا. -> نسخه‌ی نصب‌شده."""
        with self.op_lock:
            if self.running():
                raise CoreError("stop the core before installing")
            ensure_dir(CORE_DIR)
            stage = os.path.join(CORE_DIR, "new")
            shutil.rmtree(stage, ignore_errors=True)
            ensure_dir(stage)
            try:
                names = {}
                if zipfile.is_zipfile(path):
                    with zipfile.ZipFile(path) as z:
                        for zi in z.infolist():
                            base = os.path.basename(zi.filename.replace("\\", "/"))      # فقط اسم فایل؛ بدون خطر zip-slip
                            if zi.is_dir() or not base:
                                continue
                            low = base.lower()
                            if low in ("sing-box.exe", "sing-box"):
                                dest = CORE_EXE
                            elif low in ("libcronet.dll", "wintun.dll", "libcronet.so", "license"):
                                dest = base
                            else:
                                continue
                            if zi.file_size > 400000000:
                                raise CoreError(f"suspicious file size in zip: {base}")
                            with z.open(zi) as src, open(os.path.join(stage, dest), "wb") as out:
                                shutil.copyfileobj(src, out)
                            names[dest] = True
                else:
                    shutil.copy2(path, os.path.join(stage, CORE_EXE))
                    names[CORE_EXE] = True
                if CORE_EXE not in names:
                    raise CoreError(f"{CORE_EXE} not found in the selected file")
                new_exe = os.path.join(stage, CORE_EXE)
                if not IS_WIN:
                    os.chmod(new_exe, 0o755)
                try:
                    r = subprocess.run([new_exe, "version"], capture_output=True, timeout=20, creationflags=NO_WINDOW, cwd=stage)
                except (OSError, subprocess.SubprocessError) as e:
                    raise CoreError(f"the new core does not run: {e}")
                out = r.stdout.decode("utf-8", "replace")
                m = re.search(r"version\s+([0-9][0-9A-Za-z.\-+]*)", out)
                if r.returncode != 0 or not m:
                    raise CoreError("the selected file is not a valid sing-box executable")
                for fn in names:            # جایگزینی امن: قبلی -> .old
                    dst = os.path.join(CORE_DIR, fn)
                    if os.path.exists(dst):
                        self._rm(dst + ".old")
                        os.replace(dst, dst + ".old")
                    shutil.move(os.path.join(stage, fn), dst)
                self._ver = None
                self.log(f"core: installed sing-box {m.group(1)} ({', '.join(sorted(names))})")
                return m.group(1)
            finally:
                shutil.rmtree(stage, ignore_errors=True)

    def cleanup_old(self):
        try:
            for fn in os.listdir(CORE_DIR):
                if fn.endswith(".old"):
                    self._rm(os.path.join(CORE_DIR, fn))
        except OSError:
            pass

    # ---------- کانفیگ / اجرا (4.3, 4.4) ----------
    def new_session(self):
        """پورت‌های رندوم + secret تازه برای یه اجرا. ژنراتور کانفیگ (فاز 5) از همین‌ها استفاده می‌کنه."""
        want = {k: int(self.cfg(k) or 0) if self.fixed_ports else 0 for k in ("clash_port", "mixed_port")}
        for k, p in want.items():
            if p:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    s.bind(("127.0.0.1", p))
                except OSError as e:
                    raise CoreError(fa_text('{0} {1} is not free: {2}').format(k, p, e))
                finally:
                    s.close()
        a = want["clash_port"] or free_port()
        b = want["mixed_port"] or free_port()
        while b == a:
            b = free_port()
        self.session = {"clash_port": a, "mixed_port": b, "secret": secrets.token_hex(16)}
        return self.session

    def check_config(self, cfg_path):
        """`sing-box check -c cfg` -> (ok, خروجی). یک اکانت خراب نباید کل کانفیگ را بیندازد: outbound ردشده‌ی اکانت
        با یک مسیر بسته (بدون نشت به direct) و همان تگ جایگزین می‌شود و دوباره بررسی می‌شود."""
        ok, out = self._check_once(cfg_path)
        done = set()
        while not ok:
            m = re.search(r"outbounds?\[(\d+)\]", out)
            if not m or int(m.group(1)) in done:
                break
            n = int(m.group(1))
            done.add(n)
            try:
                with open(cfg_path, encoding="utf-8-sig") as f:
                    cfg = json.load(f)
                tag = str(cfg["outbounds"][n].get("tag", ""))
                if not tag.startswith("acct-"):
                    break
                cfg["outbounds"][n] = {"type": "socks", "tag": tag, "server": "127.0.0.1", "server_port": 9}
                atomic_write_json(cfg_path, cfg, backup=False)
            except (OSError, ValueError, KeyError, IndexError) as e:
                self.log(f"core: cannot skip outbound {n}: {type(e).__name__}")
                break
            self.log(f"core: account {tag[5:]} rejected and skipped: {out[-200:]}")
            ok, out = self._check_once(cfg_path)
        return ok, out

    def _check_once(self, cfg_path):
        """یک بار `sing-box check`."""
        if not self.installed():
            raise CoreError("sing-box is not installed")
        try:
            r = subprocess.run([self.exe_path(), "check", "-c", cfg_path, "-D", CORE_DIR], capture_output=True,
                               timeout=30, creationflags=NO_WINDOW, cwd=CORE_DIR)
        except (OSError, subprocess.SubprocessError) as e:
            return False, str(e)
        out = _RE_ANSI.sub("", (r.stdout + r.stderr).decode("utf-8", "replace")).strip()
        return r.returncode == 0, mask_secret(out)

    def running(self):
        p = self.proc
        return p is not None and p.poll() is None

    def start(self, cfg_path, session=None, skip_check=False):
        """هسته رو با کانفیگ cfg_path بالا میاره و تا آماده شدن Clash API صبر می‌کنه.
        خطا = CoreError با پیام واضح (شامل خروجی `sing-box check` یا آخرین خطوط لاگ)."""
        with self.op_lock:
            if self.running():
                raise CoreError("core is already running")
            if not self.installed():
                raise CoreError("sing-box is not installed (download it from the Tunnel tab > Core)")
            ensure_dir(LOGS_DIR)
            self.cleanup_old()
            sess = session or self.session or self.new_session()
            self.session = sess
            self.cfg_path = cfg_path
            if not skip_check:
                ok, out = self.check_config(cfg_path)
                if not ok:
                    self.state, self.last_error = "failed", "config check failed"
                    raise CoreError("sing-box check rejected the config:\n" + out)
            self.state, self.last_error, self._stopping = "starting", "", False
            self.ring.clear()
            self._start_xray(cfg_path)                      # اول Xray، بعد sing-box
            self._start_psiphon(cfg_path)
            args = [self.exe_path(), "run", "-c", cfg_path, "-D", CORE_DIR]
            flags = (NO_WINDOW | 0x200) if IS_WIN else 0          # 0x200 = CREATE_NEW_PROCESS_GROUP
            try:
                proc = subprocess.Popen(args, cwd=CORE_DIR, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, creationflags=flags)
            except OSError as e:
                self._stop_xray()
                self.state, self.last_error = "failed", str(e)
                raise CoreError(f"cannot start sing-box: {e}")
            self.proc = proc
            self.job = None
            if self.jobtr:
                try:
                    self.job = self.jobtr.create(proc, kill_on_close=True)      # مدیر بمیره = هسته هم می‌میره
                except Exception as e:
                    self.log(f"core: job object failed: {type(e).__name__}: {e}")
            self._reader = threading.Thread(target=self._read_output, args=(proc,), daemon=True)
            self._reader.start()
            self.clash = ClashApi(sess["clash_port"], sess["secret"])
            deadline = time.time() + float(self.cfg("ready_timeout_s") or 20)
            while True:
                rc = proc.poll()
                if rc is not None:
                    self._reader.join(2)
                    tail = self.log_tail(25)
                    self._release()
                    self._stop_xray()
                    self.state, self.last_error = "failed", f"exit code {rc}"
                    raise CoreError(f"sing-box exited immediately (code {rc}):\n{tail}" + self._hint(tail))
                try:
                    self.clash.version()
                    break
                except CoreError:
                    if time.time() > deadline:
                        tail = self.log_tail(25)
                        self._kill(proc)
                        self._release()
                        self._stop_xray()
                        self.state, self.last_error = "failed", "timeout"
                        raise CoreError("sing-box did not become ready in time:\n" + tail + self._hint(tail))
                    time.sleep(0.25)
            self.state, self.started_at = "running", time.time()
            self.log(f"core: running pid={proc.pid} clash=127.0.0.1:{sess['clash_port']} cfg={os.path.basename(cfg_path)}")

    @staticmethod
    def _hint(text):
        t = text.lower()
        if "wintun" in t:
            return fa_text('\n\nHint: wintun.dll seems to be missing or failed to load. Put the official wintun.dll (from wintun.net) next to sing-box.exe and try again.')
        if "access is denied" in t or "administrator" in t or "permission" in t:
            return fa_text('\n\nHint: creating TUN needs Administrator rights.')
        return ""

    def _read_output(self, proc):
        logf = None
        try:
            ensure_dir(LOGS_DIR)
            path = os.path.join(LOGS_DIR, self.LOG_NAME)
            try:
                if os.path.exists(path) and os.path.getsize(path) > 1000000:
                    os.replace(path, path + ".old")
                logf = open(path, "a", encoding="utf-8")
                logf.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} start pid={proc.pid} =====\n")
            except OSError:
                logf = None
            for raw in iter(proc.stdout.readline, b""):
                line = mask_secret(_RE_ANSI.sub("", raw.decode("utf-8", "replace")).rstrip())
                if not line:
                    continue
                self.ring.append(line)
                if logf:
                    try:
                        logf.write(line + "\n")
                        logf.flush()
                    except (OSError, ValueError):
                        logf = None
                for cb in list(self.listeners):
                    try:
                        cb(line)
                    except Exception:
                        pass
        except (OSError, ValueError):
            pass
        finally:
            if logf:
                try:
                    logf.close()
                except OSError:
                    pass

    def log_tail(self, n=30):
        return "\n".join(list(self.ring)[-n:])

    def _kill(self, proc):
        try:
            proc.terminate()
        except OSError:
            pass
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.wait(3)
            except (OSError, subprocess.SubprocessError):
                pass

    def _release(self):
        if self.job and self.jobtr:
            try:
                self.jobtr.close(self.job)         # KILL_ON_JOB_CLOSE: هر پروسه‌ی باقی‌مونده‌ی هسته هم می‌میره
            except Exception:
                pass
        self.job = None
        try:
            if self.proc is not None and self.proc.stdout:
                self.proc.stdout.close()
        except (OSError, ValueError):
            pass
        self.proc = None
        self.clash = None

    def stop(self):
        with self.op_lock:
            self._stopping = True
            p = self.proc
            if p is not None and p.poll() is None:
                self._kill(p)
                self.log("core: stopped")
            if self._reader is not None:
                self._reader.join(2)
            self._release()
            self._stop_xray()                               # توقف برعکس: اول sing-box، بعد Xray
            self.state = "stopped"

    # ---------- فاز XR: Xray همراه ----------
    def _start_xray(self, cfg_path):
        side = xray_sidecar(cfg_path)
        if not os.path.isfile(side):
            self._stop_xray()
            return
        if self.xray is None:
            self.xray = XrayManager(log=self.log, jobtr=self.jobtr, cfg=self._cfg)
        self.xray.stop()
        try:
            self.xray.start(side)
        except CoreError as e:
            self.state, self.last_error = "failed", "Xray failed"
            raise CoreError(f"Xray: {e}")

    def _stop_xray(self):
        if self.opera is not None:
            self.opera.stop()
        if self.psiphon is not None:                    # هر جا Xray بسته می‌شود Psiphon هم بسته می‌شود
            self.psiphon.stop()
        if self.xray is not None:
            self.xray.stop()

    def _start_psiphon(self, cfg_path):
        oside = opera_sidecar(cfg_path)                 # OH6
        if self.opera is not None:
            self.opera.stop()
        if os.path.isfile(oside):
            if self.opera is None:
                self.opera = OperaManager(log=self.log, jobtr=self.jobtr)
            self.opera.start(oside)
        side = psiphon_sidecar(cfg_path)
        if not os.path.isfile(side):
            return
        if self.psiphon is None:
            self.psiphon = PsiphonManager(log=self.log, jobtr=self.jobtr)
        self.psiphon.start(side)

    def _watch_xray(self):
        """اگر Xray بمیرد فقط خودش دوباره اجرا می‌شود؛ sing-box و TUN می‌مانند، پس برنامه‌های تونل‌شده نشت ندارند."""
        x = self.xray
        if x is None or self._xray_busy:
            return
        if x.poll() == "crashed":
            self._xray_next = time.time() + x.backoff_s()
        if x.state != "crashed" or time.time() < self._xray_next or not x.may_restart():
            return
        x.note_restart()
        self._xray_busy = True
        self._xray_next = time.time() + x.backoff_s()

        def job():
            try:
                with self.op_lock:
                    if self.state == "running" and not self._stopping:
                        x.stop()
                        x.start(x.cfg_path)
            except CoreError as e:
                x.state = "crashed"
                self.log(f"xray: restart failed: {mask_secret(str(e))}")
            finally:
                self._xray_busy = False
        threading.Thread(target=job, daemon=True).start()

    def restart(self, cfg_path=None):
        with self.op_lock:
            path = cfg_path or self.cfg_path
            if not path:
                raise CoreError("no config to start")
            sess = self.session
            self.stop()
            self.start(path, sess)

    reload = restart        # sing-box تغییر کانفیگ رو با ری‌استارت سریع می‌گیره (چک شده در 5.5)

    def shutdown(self):
        """موقع بستن مدیر."""
        try:
            self.stop()
        except Exception as e:
            self.log(f"core: shutdown error: {type(e).__name__}: {e}")

    # ---------- پایش خرابی (4.5) ----------
    def poll(self):
        """سریع و بدون قفل؛ از thread اصلی هر ثانیه. فقط یک بار بعد از هر مرگ ناگهانی 'crashed' برمی‌گردونه."""
        p = self.proc
        if p is None or self.state != "running" or self._stopping:
            return None
        self._watch_xray()
        if self.psiphon is not None:
            self.psiphon.watch()
        rc = p.poll()
        if rc is None:
            return None
        self.state, self.last_error = "crashed", f"exit code {rc}"
        self.log(f"core: CRASHED exit code {rc}; last lines: " + " | ".join(list(self.ring)[-5:]))
        return "crashed"

    def may_restart(self):
        """auto-restart مجازه؟ (گزینه‌ی روشن + سقف N بار در بازه)"""
        if not self.cfg("auto_restart"):
            return False
        now = time.time()
        win = float(self.cfg("restart_window_s") or 300)
        self.restarts = [t for t in self.restarts if now - t < win]
        return len(self.restarts) < int(self.cfg("max_restarts") or 5)

    def backoff_s(self):
        return min(60, 2 ** len(self.restarts))      # 1, 2, 4, 8, ... حداکثر 60 ثانیه

    def note_restart(self):
        self.restarts.append(time.time())

    # ---------- پروسه‌های یتیم (4.6) ----------
    def cleanup_orphans(self, scanner=None, kill_fn=None):
        """پروسه‌های sing-box از همین مسیر که مدیر قبلی جا گذاشته رو می‌بنده (TUN/wintun با مرگ پروسه پاک می‌شه). -> تعداد."""
        self.cleanup_old()
        if not IS_WIN and scanner is None:
            return 0
        extra = 0
        if type(self) is CoreManager:
            extra = XrayManager(log=self.log).cleanup_orphans(scanner, kill_fn)
            extra += psiphon_cleanup_orphans(self.log, scanner, kill_fn)
        try:
            scanner = scanner or ProcScanner()
            snap = scanner.snapshot()
        except Exception as e:
            self.log(f"core: orphan scan failed: {type(e).__name__}: {e}")
            return 0
        mine = os.path.normcase(os.path.abspath(self.exe_path()))
        own = self.proc.pid if self.proc is not None else -1
        n = 0
        for pid, (name, path, _created, _ppid) in snap.items():
            if pid == own or not path or os.path.normcase(os.path.abspath(path)) != mine:
                continue
            try:
                if kill_fn:
                    kill_fn(pid)
                else:
                    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=15,
                                   creationflags=NO_WINDOW)
                n += 1
                self.log(f"core: killed orphan sing-box pid={pid}")
            except (OSError, subprocess.SubprocessError) as e:
                self.log(f"core: cannot kill orphan pid={pid}: {e}")
        return n + extra

    def status(self):
        p = self.proc
        s = self.session or {}
        return {"state": self.state, "installed": self.installed(), "version": (self._ver[2] if self._ver else ""),
                "pid": (p.pid if p is not None and p.poll() is None else 0), "last_error": self.last_error,
                "uptime": (time.time() - self.started_at if self.state == "running" else 0),
                "clash_port": s.get("clash_port", 0), "mixed_port": s.get("mixed_port", 0),
                "restarts": len(self.restarts)}


