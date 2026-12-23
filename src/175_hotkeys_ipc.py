# ---------- 9C.9: میان‌بر سراسری، Hotkey هر برنامه، IPC محلی توکن‌دار، میان‌بر دسکتاپ (منطق بدون UI) ----------
HOTKEY_DEFAULTS = {"hk_show_on": True, "hk_show": "Ctrl+Alt+Space"}
DEFAULT_SETTINGS.update(HOTKEY_DEFAULTS)
HK_MODS = {"alt": 0x0001, "ctrl": 0x0002, "control": 0x0002, "shift": 0x0004, "win": 0x0008}
HK_KEYS = {"space": 0x20, "enter": 0x0D, "tab": 0x09, "esc": 0x1B, "insert": 0x2D, "delete": 0x2E, "home": 0x24,
           "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28}
HK_NOREPEAT = 0x4000
IPC_FILE = os.path.join(SM_DIR, "ipc.json")
IPC_CMDS = ("show", "start", "kill")


def parse_hotkey(text):
    """"Ctrl+Alt+Space" -> (mods, vk) | None. حداقل یکی از Ctrl/Alt/Win لازمه (فقط Shift تایپ عادی رو خراب می‌کنه)."""
    parts = [p.strip().lower() for p in str(text or "").split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods, key = 0, parts[-1]
    for p in parts[:-1]:
        if p not in HK_MODS:
            return None
        mods |= HK_MODS[p]
    if not mods & (0x0001 | 0x0002 | 0x0008):
        return None
    if len(key) == 1 and (key.isascii() and key.isalnum()):
        vk = ord(key.upper())
    elif re.fullmatch(r"f([1-9]|1\d|2[0-4])", key):
        vk = 0x70 + int(key[1:]) - 1
    elif key in HK_KEYS:
        vk = HK_KEYS[key]
    else:
        return None
    return mods, vk


def format_hotkey(mods, vk):
    names = [n for n, b in (("Ctrl", 2), ("Alt", 1), ("Shift", 4), ("Win", 8)) if mods & b]
    key = next((k.capitalize() if k not in ("pageup", "pagedown") else {"pageup": "PageUp", "pagedown": "PageDown"}[k]
                for k, v in HK_KEYS.items() if v == vk), None)
    if key is None:
        key = f"F{vk - 0x70 + 1}" if 0x70 <= vk <= 0x87 else chr(vk)
    return "+".join(names + [key])


def hotkey_validate(binds, reserved=()):
    """binds {key: متن} -> (parsed {key: (mods, vk)}, errors {key: متن خطا}). خالی نادیده؛ نامعتبر/تکراری/رزرو = خطا."""
    parsed, errs, seen = {}, {}, {}
    res = {(m & 0x000F, v) for m, v in reserved}
    for key, text in binds.items():
        if not str(text or "").strip():
            continue
        p = parse_hotkey(text)
        if not p:
            errs[key] = fa_text('Invalid shortcut (example: Ctrl+Alt+Space; at least one of Ctrl/Alt/Win)')
            continue
        norm = (p[0] & 0x000F, p[1])
        if norm in res:
            errs[key] = fa_text('This shortcut is reserved for another part of the program')
        elif norm in seen:
            errs[key] = fa_text('Duplicate (already used for another item)')
        else:
            seen[norm] = key
            parsed[key] = p
    return parsed, errs


class HotkeyManager:
    """چند میانبر سراسری با RegisterHotKey توی یک thread. apply() همه را از نو ثبت می‌کند و خطای هر کدام را برمی‌گرداند."""
    def __init__(self, on_fire):
        self.on_fire = on_fire
        self.thread, self.tid = None, 0

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def stop(self):
        if self.running() and self.tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)      # WM_QUIT
            self.thread.join(2)
        self.thread, self.tid = None, 0

    def apply(self, binds, reserved=()):
        """-> {key: "" یا متن خطا} برای همه‌ی کلیدهای غیرخالی."""
        self.stop()
        parsed, errs = hotkey_validate(binds, reserved)
        out = {k: errs.get(k, "") for k, t in binds.items() if str(t or "").strip()}
        if not parsed:
            return out
        if not IS_WIN:
            return {k: (e or fa_text('Windows only')) for k, e in out.items()}
        ready, res = threading.Event(), {}
        self.thread = threading.Thread(target=self._run, args=(parsed, ready, res), daemon=True)
        self.thread.start()
        if not ready.wait(3):
            return {k: (e or fa_text('The shortcut did not respond')) for k, e in out.items()}
        out.update(res)
        return out

    def _run(self, parsed, ready, res):
        try:
            import ctypes
            from ctypes import wintypes as wt
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            msg = wt.MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
            self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
            ids = {}
            for n, (key, (mods, vk)) in enumerate(parsed.items(), 1):
                if user32.RegisterHotKey(None, n, mods | HK_NOREPEAT, vk):
                    ids[n] = key
                else:
                    res[key] = fa_text('Another program holds this shortcut')
            ready.set()
            if not ids:
                return
            try:
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == 0x0312 and msg.wParam in ids:      # WM_HOTKEY
                        try:
                            self.on_fire(ids[msg.wParam])
                        except Exception:
                            pass
            finally:
                for n in ids:
                    user32.UnregisterHotKey(None, n)
        except Exception as e:
            for k in parsed:
                res.setdefault(k, f"{type(e).__name__}: {e}")
        finally:
            ready.set()


# ----- IPC محلی (فقط 127.0.0.1 + توکن تصادفی؛ فقط show/start/kill) -----
def cli_command(argv):
    """['--start', 'Name'] / ['--kill', 'Name'] / ['--show'] -> (cmd, arg) | None."""
    for i, a in enumerate(argv):
        if a == "--show":
            return "show", ""
        if a in ("--start", "--kill") and i + 1 < len(argv) and argv[i + 1].strip():
            return a[2:], argv[i + 1].strip()
    return None


def ipc_send(cmd, arg="", path=None, timeout=2.0):
    """به نسخه‌ی در حال اجرا دستور می‌دهد؛ True = قبول شد. نبودن نسخه/خطا = False."""
    if cmd not in IPC_CMDS:
        return False
    try:
        info = atomic_read_json(path or IPC_FILE, None)
        port, token = int(info["port"]), str(info["token"])
        with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
            s.settimeout(timeout)
            s.sendall((json.dumps({"token": token, "cmd": cmd, "arg": arg}) + "\n").encode("utf-8"))
            data = s.recv(1024)
        return bool(json.loads(data.decode("utf-8")).get("ok"))
    except Exception:
        return False


class IpcServer:
    """handler(cmd, arg) از thread سرور صدا زده می‌شود و باید فوری (thread-safe) برگردد."""
    def __init__(self, handler, path=None):
        self.handler, self.path = handler, path or IPC_FILE
        self.sock, self.thread, self.token, self.stopping = None, None, "", False

    def start(self):
        """-> "" یا متن خطا."""
        import hmac
        self._hmac = hmac
        try:
            self.token = secrets.token_hex(16)
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.bind(("127.0.0.1", 0))
            self.sock.listen(4)
            self.sock.settimeout(1.0)
            ensure_dir(os.path.dirname(self.path))
            atomic_write_json(self.path, {"port": self.sock.getsockname()[1], "token": self.token, "pid": os.getpid()})
        except OSError as e:
            self.sock = None
            return f"{type(e).__name__}: {e}"
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        return ""

    def stop(self):
        self.stopping = True
        try:
            if self.sock:
                self.sock.close()
            info = atomic_read_json(self.path, None)
            if isinstance(info, dict) and info.get("pid") == os.getpid():
                os.remove(self.path)
        except Exception:
            pass
        self.sock = None

    def handle_line(self, line):
        """یک درخواست JSON -> dict پاسخ (تست‌پذیر بدون سوکت)."""
        try:
            req = json.loads(line)
            ok_tok = self._hmac.compare_digest(str(req.get("token", "")), self.token)
            cmd, arg = req.get("cmd"), str(req.get("arg", ""))[:200]
        except Exception:
            return {"ok": False, "error": "bad request"}
        if not ok_tok:
            return {"ok": False, "error": "denied"}
        if cmd not in IPC_CMDS:
            return {"ok": False, "error": "unknown command"}
        try:
            self.handler(cmd, arg)
        except Exception:
            return {"ok": False, "error": "failed"}
        return {"ok": True}

    def _loop(self):
        while not self.stopping and self.sock:
            try:
                conn, _addr = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with conn:
                try:
                    conn.settimeout(2.0)
                    buf = b""
                    while b"\n" not in buf and len(buf) < 4096:
                        chunk = conn.recv(1024)
                        if not chunk:
                            break
                        buf += chunk
                    conn.sendall(json.dumps(self.handle_line(buf.split(b"\n")[0].decode("utf-8", "replace"))).encode("utf-8"))
                except OSError:
                    pass


def make_cli_shortcut(title, cmd, arg=""):
    """میان‌بر دسکتاپ که `--start/--kill NAME` یا `--show` رو اجرا می‌کند (اگه برنامه باز باشد با IPC، بدون UAC)."""
    if cmd not in IPC_CMDS:
        raise ValueError(cmd)
    exe = sys.executable
    extra = ["--show"] if cmd == "show" else [f"--{cmd}", arg]
    if getattr(sys, "frozen", False):
        args = subprocess.list2cmdline(extra)
    else:
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        args = self_args() + " " + subprocess.list2cmdline(extra)
    name = re.sub(r'[\\/:*?"<>|]', "_", title).strip()[:80] or "AppRoute"
    script = ("$d=[Environment]::GetFolderPath('Desktop');"
              "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d ($env:SMN + '.lnk')));"
              "$s.TargetPath=$env:SMT;$s.Arguments=$env:SMA;$s.WorkingDirectory=$env:SMW;$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script],
                   env={**os.environ, "SMN": name, "SMT": exe, "SMA": args, "SMW": APP_DIR},
                   stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=30, check=True)
    return name
