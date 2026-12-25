# ---------------------------------------------------------------------------
# فاز XR: نصب و اجرای هسته‌ی Xray (MPL-2.0) در sm_data\core\xray. دانلود/sha256/توقف/Job از CoreManager.
# همیشه همراه sing-box اجرا می‌شود (CoreManager.start/stop آن را صدا می‌زنند).
# ---------------------------------------------------------------------------
class XrayManager(CoreManager):
    LOG_NAME = "xray.log"

    def exe_path(self):
        return xray_exe_path()

    def version(self, force=False):
        exe = self.exe_path()
        try:
            st = os.stat(exe)
        except OSError:
            return ""
        if not force and self._ver and self._ver[:2] == (st.st_mtime, st.st_size):
            return self._ver[2]
        try:
            ver = self._probe_version(exe)
        except CoreError:
            ver = ""
        self._ver = (st.st_mtime, st.st_size, ver)
        return ver

    @staticmethod
    def _probe_version(exe):
        try:
            r = subprocess.run([exe, "version"], capture_output=True, timeout=20, creationflags=NO_WINDOW,
                               cwd=os.path.dirname(exe))
        except (OSError, subprocess.SubprocessError) as e:
            raise CoreError(f"the Xray core does not run: {e}")
        m = re.search(r"Xray\s+([0-9][0-9A-Za-z.\-+]*)", r.stdout.decode("utf-8", "replace"))
        if r.returncode != 0 or not m:
            raise CoreError("the selected file is not a valid Xray executable")
        return m.group(1)

    def release_info(self, version=None, fetch_digest=True):
        ver = (version or XRAY_PINNED_VERSION).lstrip("v")
        if not IS_WIN:
            raise CoreError("auto-download is only supported on Windows (use Select zip/exe manually)")
        arch = core_arch()
        names = {"amd64": "Xray-windows-64.zip", "arm64": "Xray-windows-arm64-v8a.zip", "386": "Xray-windows-32.zip"}
        name = names[arch]
        raw = f"https://github.com/{XRAY_REPO}/releases/download/v{ver}/{name}"
        info = {"version": ver, "name": name, "url": self._mirror(raw), "raw_url": raw, "sha256": "",
                "sha256_source": "none", "size": 0}
        pinned = XRAY_PINNED_SHA256.get(f"{ver}-windows-{arch}")
        if pinned:
            info["sha256"], info["sha256_source"] = pinned, "pinned"
        elif fetch_digest:                              # فایل رسمی .dgst کنار هر zip
            try:
                req = urllib.request.Request(self._mirror(raw + ".dgst"), headers={"User-Agent": "AppRoute"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    m = re.search(r"SHA2-256=\s*([0-9a-fA-F]{64})", r.read(100000).decode("utf-8", "replace"))
                if m:
                    info["sha256"], info["sha256_source"] = m.group(1).lower(), "dgst"
            except (urllib.error.URLError, OSError) as e:
                self.log(f"xray: digest lookup failed: {e}")
        return info

    def install(self, path):
        """از zip رسمی یا مستقیم از xray.exe. -> نسخه. geoip/geosite لازم نیست."""
        with self.op_lock:
            if self.running():
                raise CoreError("stop the core before installing")
            dest = os.path.dirname(self.exe_path())
            ensure_dir(dest)
            stage = os.path.join(dest, "new")
            shutil.rmtree(stage, ignore_errors=True)
            ensure_dir(stage)
            try:
                exe_name = os.path.basename(self.exe_path())
                got = []
                if zipfile.is_zipfile(path):
                    with zipfile.ZipFile(path) as z:
                        for zi in z.infolist():
                            base = os.path.basename(zi.filename.replace("\\", "/"))
                            low = base.lower()
                            if zi.is_dir() or low not in ("xray.exe", "xray", "license"):
                                continue
                            if zi.file_size > 400000000:
                                raise CoreError(f"suspicious file size in zip: {base}")
                            out_name = base if low == "license" else exe_name
                            with z.open(zi) as src, open(os.path.join(stage, out_name), "wb") as out:
                                shutil.copyfileobj(src, out)
                            got.append(out_name)
                else:
                    shutil.copy2(path, os.path.join(stage, exe_name))
                    got.append(exe_name)
                if exe_name not in got:
                    raise CoreError(f"{exe_name} not found in the selected file")
                new_exe = os.path.join(stage, exe_name)
                if not IS_WIN:
                    os.chmod(new_exe, 0o755)
                ver = self._probe_version(new_exe)
                for fn in got:
                    os.replace(os.path.join(stage, fn), os.path.join(dest, fn))
                self._ver = None
                self.log(f"xray: installed Xray {ver}")
                return ver
            finally:
                shutil.rmtree(stage, ignore_errors=True)

    def cleanup_old(self):
        pass

    def check_config(self, cfg_path):
        try:
            r = subprocess.run([self.exe_path(), "run", "-test", "-c", cfg_path], capture_output=True, timeout=30,
                               creationflags=NO_WINDOW, cwd=os.path.dirname(self.exe_path()))
        except (OSError, subprocess.SubprocessError) as e:
            return False, str(e)
        out = _RE_ANSI.sub("", (r.stdout + r.stderr).decode("utf-8", "replace")).strip()
        return r.returncode == 0, mask_secret(out[-1500:])

    def _check_without_bad(self, cfg_path):
        """یک اکانت خراب نباید کل هسته را از کار بیندازد: outbound ردشده با blackhole جایگزین می‌شود و دوباره بررسی می‌شود."""
        ok, out = self.check_config(cfg_path)
        done = set()
        while not ok:
            m = re.search(r"outbound config with tag (acct-[\w-]+)", out)
            if not m or m.group(1) in done:
                break
            tag = m.group(1)
            done.add(tag)
            try:
                with open(cfg_path, encoding="utf-8-sig") as f:
                    cfg = json.load(f)
                cfg["outbounds"] = [{"tag": tag, "protocol": "blackhole"} if o.get("tag") == tag else o
                                    for o in cfg["outbounds"]]
                atomic_write_json(cfg_path, cfg, backup=False)
            except (OSError, ValueError, KeyError) as e:
                self.log(f"xray: cannot drop {tag}: {type(e).__name__}")
                break
            self.log(f"xray: account {tag[5:]} rejected and skipped: {out.rsplit('infra/conf: ', 1)[-1][:200]}")
            ok, out = self.check_config(cfg_path)
        return ok, out

    def start(self, cfg_path, session=None, skip_check=False):
        """آماده بودن = باز شدن پورت socks اولین inbound."""
        with self.op_lock:
            if self.running():
                raise CoreError("Xray is already running")
            if not self.installed():
                raise CoreError("Xray core is not installed (Tunnel tab > Core)")
            ensure_dir(LOGS_DIR)
            self.cfg_path = cfg_path
            ok, out = self._check_without_bad(cfg_path)
            if not ok:
                self.state, self.last_error = "failed", "config check failed"
                raise CoreError("xray -test rejected the config:\n" + out)
            try:
                with open(cfg_path, encoding="utf-8-sig") as f:
                    port = int(json.load(f)["inbounds"][0]["port"])
            except (OSError, ValueError, KeyError, IndexError) as e:
                raise CoreError(f"bad Xray config: {type(e).__name__}")
            self.state, self.last_error, self._stopping = "starting", "", False
            self.ring.clear()
            flags = (NO_WINDOW | 0x200) if IS_WIN else 0
            try:
                proc = subprocess.Popen([self.exe_path(), "run", "-c", cfg_path], cwd=os.path.dirname(self.exe_path()),
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        creationflags=flags)
            except OSError as e:
                self.state, self.last_error = "failed", str(e)
                raise CoreError(f"cannot start Xray: {e}")
            self.proc, self.job = proc, None
            if self.jobtr:
                try:
                    self.job = self.jobtr.create(proc, kill_on_close=True)
                except Exception as e:
                    self.log(f"xray: job object failed: {type(e).__name__}: {e}")
            self._reader = threading.Thread(target=self._read_output, args=(proc,), daemon=True)
            self._reader.start()
            deadline = time.time() + float(self.cfg("ready_timeout_s") or 20)
            while True:
                rc = proc.poll()
                if rc is not None:
                    self._reader.join(2)
                    tail = self.log_tail(15)
                    self._release()
                    self.state, self.last_error = "failed", f"exit code {rc}"
                    raise CoreError(f"Xray exited immediately (code {rc}):\n{tail}")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                        break
                except OSError:
                    if time.time() > deadline:
                        self._kill(proc)
                        self._release()
                        self.state, self.last_error = "failed", "timeout"
                        raise CoreError("Xray did not become ready in time")
                    time.sleep(0.2)
            self.state, self.started_at = "running", time.time()
            self.log(f"xray: running pid={proc.pid}")
