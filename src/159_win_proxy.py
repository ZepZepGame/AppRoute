
# ---------- P6: System proxy ویندوز (WinINET رجیستری + WinHTTP + PAC) ----------
WINPROXY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
WINPROXY_BYPASS = ("localhost;127.*;10.*;" + ";".join(f"172.{i}.*" for i in range(16, 32)) + ";192.168.*;169.254.*;<local>")
SYSPROXY_MODES = ("off", "proxy", "pac")                    # مقدار settings["sysproxy"]
SYSPROXY_LABELS = ("Off", "System proxy", "PAC")            # متن کومبوباکس (R7: دکمه/منو انگلیسی)


class WinReg:
    """دسترسی به HKCU\\...\\Internet Settings. برای تست واحد می‌شه MemReg داد."""

    def get(self, name):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINPROXY_KEY) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None

    def set(self, name, value):
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINPROXY_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if isinstance(value, int):
                winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))
            else:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, str(value))

    def delete(self, name):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINPROXY_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
        except OSError:
            pass


class MemReg:
    """رجیستری ساختگی (دیکشنری) برای تست واحد."""

    def __init__(self, **values):
        self.v = dict(values)

    def get(self, name):
        return self.v.get(name)

    def set(self, name, value):
        self.v[name] = value

    def delete(self, name):
        self.v.pop(name, None)


def win_proxy_get(reg=None):
    """-> {"enable": 0/1, "server": str, "bypass": str, "pac": str}"""
    reg = reg or WinReg()
    try:
        enable = int(reg.get("ProxyEnable") or 0)
    except (TypeError, ValueError):
        enable = 0
    return {"enable": 1 if enable else 0, "server": str(reg.get("ProxyServer") or ""),
            "bypass": str(reg.get("ProxyOverride") or ""), "pac": str(reg.get("AutoConfigURL") or "")}


def win_proxy_set(host, port, bypass=WINPROXY_BYPASS, reg=None):
    """پروکسی دستی (HTTP/mixed) روی host:port؛ PAC قبلی برداشته می‌شه."""
    reg = reg or WinReg()
    port = int(port)
    host = str(host or "").strip()
    if not (1 <= port <= 65535) or not host or any(c in host for c in ";= \t\r\n"):
        raise ValueError(fa_text('Invalid host/port'))
    reg.set("ProxyServer", f"{host}:{port}")
    reg.set("ProxyOverride", bypass or WINPROXY_BYPASS)
    reg.delete("AutoConfigURL")
    reg.set("ProxyEnable", 1)


def win_proxy_pac_set(url, reg=None):
    """حالت PAC: AutoConfigURL، پروکسی دستی خاموش."""
    reg = reg or WinReg()
    url = str(url or "").strip()
    if not url:
        raise ValueError(fa_text('PAC address is empty'))
    reg.set("ProxyEnable", 0)
    reg.set("AutoConfigURL", url)


def win_proxy_clear(reg=None):
    reg = reg or WinReg()
    reg.set("ProxyEnable", 0)
    reg.delete("ProxyServer")
    reg.delete("AutoConfigURL")


def win_proxy_restore(prev, reg=None):
    """حالت قبلی (خروجی win_proxy_get) رو برمی‌گردونه."""
    reg = reg or WinReg()
    for name, key in (("ProxyServer", "server"), ("ProxyOverride", "bypass"), ("AutoConfigURL", "pac")):
        if prev.get(key):
            reg.set(name, prev[key])
        else:
            reg.delete(name)
    reg.set("ProxyEnable", 1 if prev.get("enable") else 0)


def win_proxy_refresh():
    """به برنامه‌های WinINET خبر می‌ده تنظیمات عوض شد."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        wi = ctypes.windll.wininet
        ok = bool(wi.InternetSetOptionW(None, 39, None, 0))     # INTERNET_OPTION_SETTINGS_CHANGED
        wi.InternetSetOptionW(None, 37, None, 0)                # INTERNET_OPTION_REFRESH
        return ok
    except Exception:
        return False


def winhttp_proxy(host=None, port=None, bypass=WINPROXY_BYPASS):
    """WinHTTP (netsh): با host/port ست می‌کنه، بدون اون reset. -> (ok, خروجی). نیاز به Administrator."""
    if not IS_WIN:
        return False, "not windows"
    if host:
        cmd = ["netsh", "winhttp", "set", "proxy", f"proxy-server={host}:{int(port)}", f"bypass-list={bypass}"]
    else:
        cmd = ["netsh", "winhttp", "reset", "proxy"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW)
        return r.returncode == 0, (r.stdout or r.stderr or "").strip()[:200]
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)


def pac_text(host, port):
    """فایل PAC: لوکال/LAN مستقیم، بقیه از پروکسی محلی (اگه هسته نبود DIRECT)."""
    pats = ["127.*", "10.*", "192.168.*", "169.254.*"] + [f"172.{i}.*" for i in range(16, 32)]
    cond = " || ".join(f'shExpMatch(host, "{p}")' for p in pats)
    return ("function FindProxyForURL(url, host) {\n"
            f'  if (isPlainHostName(host) || host == "localhost" || {cond}) return "DIRECT";\n'
            f'  return "PROXY {host}:{int(port)}; DIRECT";\n}}\n')
