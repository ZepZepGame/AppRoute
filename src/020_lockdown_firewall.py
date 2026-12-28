# ---------- Lockdown (9L): netsh + بازگردانی اینترنت ----------
LD_PREFIX = "SMLockdown-"
LD_PREV = os.path.join(SM_DIR, "lockdown_prev.json")
LD_CMD = os.path.join(SM_DIR, "unlock.cmd")
LD_PROFILES = {"domainprofile": "DomainProfile", "privateprofile": "StandardProfile",
               "publicprofile": "PublicProfile"}
LD_RULES = ("core", "xray", "psiphon", "tun4", "tun6", "lan4", "lan6")
LD_OLD_RULES = ("openvpn",)          # فقط برای پاک کردن قانون‌های نسخه‌ی قبل


def lockdown_allow_rules(core_exe, xray_exe=None):
    """آرگومان‌های «netsh advfirewall ...» برای قانون‌های Allow: هسته، مبدأ TUN، و LAN."""
    lan4 = ",".join(LOCAL_V4 + ("224.0.0.0/4", "255.255.255.255/32"))
    if xray_exe is None:                  # فاز XR: Xray کنار sing-box (اگر بعدا نصب شود هم قانون آماده است)
        xray_exe = os.path.join(os.path.dirname(core_exe), "xray", "xray.exe")
    specs = (("core", f"program={core_exe}"), ("xray", f"program={xray_exe}"),
             ("psiphon", "program=" + os.path.join(os.path.dirname(core_exe), "psiphon", "psiphon-tunnel-core.exe")),
             ("tun4", "localip=172.19.0.0/30"),
             ("tun6", "localip=fdfe:dcba:9876::/126"), ("lan4", f"remoteip={lan4}"),
             ("lan6", "remoteip=fe80::/10,fc00::/7,ff00::/8"))
    return [["firewall", "add", "rule", f"name={LD_PREFIX}{n}", "dir=out", "action=allow", "enable=yes",
             "profile=any", arg] for n, arg in specs]


def lockdown_policy_cmd(profile, policy):
    return ["set", profile, "firewallpolicy", policy]


def run_advfirewall(args):
    try:
        r = subprocess.run(["netsh", "advfirewall", *args], capture_output=True, text=True, errors="replace",
                           stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=30)
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except Exception as e:
        return 1, str(e)


def read_firewall_policy():
    """سیاست فعلی هر پروفایل از رجیستری (خروجی netsh ترجمه می‌شه و قابل اتکا نیست). خطا = OSError."""
    import winreg
    base = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
    out = {}
    for name, key in LD_PROFILES.items():
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + key) as k:
            def val(v, default):
                try:
                    return winreg.QueryValueEx(k, v)[0]
                except FileNotFoundError:
                    return default
            inb = "blockinbound" if val("DefaultInboundAction", 1) else "allowinbound"
            if val("DoNotAllowExceptions", 0):
                inb = "blockinboundalways"
            outb = "blockoutbound" if val("DefaultOutboundAction", 0) else "allowoutbound"
            out[name] = f"{inb},{outb}"
    return out


def lockdown_prev_policy():
    """عکس ذخیره‌شده؛ نبود/خراب = پیش‌فرض ویندوز (اینترنت باز)."""
    d = atomic_read_json(LD_PREV, {})
    d = d if isinstance(d, dict) else {}
    ok = re.compile(r"^(blockinbound|allowinbound|blockinboundalways),(allowoutbound|blockoutbound)$")
    return {p: d[p] if ok.match(str(d.get(p, ""))) else "blockinbound,allowoutbound" for p in LD_PROFILES}


def write_unlock_cmd(policy):
    lines = ["@echo off", 'set "SMSELF=%~f0"', "net session >nul 2>&1", "if errorlevel 1 (",
             '  powershell -NoProfile -Command "Start-Process -FilePath $env:SMSELF -Verb RunAs"',
             "  exit /b", ")"]
    lines += ["netsh advfirewall " + " ".join(lockdown_policy_cmd(p, v)) for p, v in policy.items()]
    lines += [f"netsh advfirewall firewall delete rule name={LD_PREFIX}{n}" for n in LD_RULES + LD_OLD_RULES]
    lines += [f'move /y "%~dp0{os.path.basename(LD_PREV)}" "%~dp0{os.path.basename(LD_PREV)}.bak" >nul 2>&1',
              "echo Internet restored.", "pause"]
    ensure_dir(os.path.dirname(LD_CMD))
    with open(LD_CMD, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")


def lockdown_restore(run=None):
    """اول سیاست (اینترنت فوری برمی‌گرده)، بعد حذف قانون‌ها. خروجی: (ok, errors)."""
    run = run or run_advfirewall
    errors = []
    for prof, policy in lockdown_prev_policy().items():
        rc, out = run(lockdown_policy_cmd(prof, policy))
        if rc:
            errors.append(f"{prof}: {out[:200]}")
    for n in LD_RULES + LD_OLD_RULES:
        run(["firewall", "delete", "rule", f"name={LD_PREFIX}{n}"])      # نبودنِ قانون خطا نیست
    if not errors and os.path.exists(LD_PREV):
        try:
            os.replace(LD_PREV, LD_PREV + ".bak")
        except OSError:
            pass
    return not errors, errors


def lockdown_enable(core_exe, verify, run=None, read_policy=None):
    """ترتیب امن: عکس + unlock.cmd، قانون‌های Allow، policy=Block، خودآزمایی verify().
    هر خطا = برگشت کامل. خروجی: (ok, پیام)."""
    run = run or run_advfirewall
    if not os.path.isfile(core_exe):
        return False, "core is not installed"
    try:
        if not os.path.exists(LD_PREV):     # عکس قبلی رو با حالت قفل‌شده بازنویسی نکن
            atomic_write_json(LD_PREV, (read_policy or read_firewall_policy)(), backup=False)
        prev = lockdown_prev_policy()
        write_unlock_cmd(prev)
    except (OSError, ImportError) as e:
        return False, f"cannot save the current policy: {e}"
    try:
        for n in LD_RULES + LD_OLD_RULES:
            run(["firewall", "delete", "rule", f"name={LD_PREFIX}{n}"])
        cmds = lockdown_allow_rules(core_exe)
        cmds += [lockdown_policy_cmd(p, v.split(",")[0] + ",blockoutbound") for p, v in prev.items()]
        for args in cmds:
            rc, out = run(args)
            if rc:
                raise OSError(out[:200] or f"netsh exit {rc}")
        if not verify():
            raise OSError("tunnel self-test failed")
    except Exception as e:
        ok, errors = lockdown_restore(run)
        return False, f"{e}" + ("" if ok else f" | ROLLBACK FAILED, run {LD_CMD}: {errors}")
    return True, ""


def make_unlock_shortcut():
    """میان‌بر دسکتاپ برای unlock.cmd (مسیر از env میاد تا مسیر غیرانگلیسی خراب نشه)."""
    script = ("$d=[Environment]::GetFolderPath('Desktop');"
              "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Restore internet.lnk'));"
              "$s.TargetPath=$env:SMCMD;$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], env={**os.environ, "SMCMD": LD_CMD},
                   stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=30, check=True)


def unlock_from_cli():
    """--unlock: بدون UI اصلی؛ اینترنت رو برمی‌گردونه و lockdown رو خاموش ذخیره می‌کنه."""
    ok, errors = lockdown_restore()
    if ok:
        try:
            d = atomic_read_json(DATA_FILE, None)
            if isinstance(d, dict) and isinstance(d.get("settings"), dict):
                d["settings"]["lockdown"] = False
                atomic_write_json(DATA_FILE, d)
        except OSError as e:
            errors.append(str(e))
    msg = "Internet restored." if ok else "Restore failed (run as Administrator):\n" + "\n".join(errors)
    if IS_WIN:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, "Lockdown", 0)
    else:
        print(msg)
    return 0 if ok else 1


def canon_path(p):
    """مسیر با حروف بزرگ/کوچیک واقعی روی دیسک (تا تطبیق قانون‌های تونل روی مسیر پروسه‌ی واقعی بخوره)."""
    try:
        if os.path.exists(p):
            r = os.path.realpath(p)
            if r.startswith("\\\\?\\"):
                r = r[4:]
            return r
    except OSError:
        pass
    return p


def path_match(entries, path):
    """منطق appNames: بدون اسلش = اسم کامل exe | با اسلش = بخشی از مسیر کامل."""
    if not path:
        return False
    pl = path.lower().replace("/", "\\")
    name = pl.rsplit("\\", 1)[-1]
    for e in entries:
        el = e.lower().replace("/", "\\")
        if "\\" in el:
            if el in pl:
                return True
        elif name == el or name == el + ".exe":
            return True
    return False


def _conn_is_local(meta):
    """مقصد اتصال لوکال/LAN هست؟ (loopback / private / link-local / localhost / *.local / *.lan)"""
    host = str(meta.get("host") or "").lower().rstrip(".")
    if host and (host == "localhost" or host.endswith((".local", ".lan", ".localhost"))):
        return True
    for key in ("destinationIP", "host"):
        v = str(meta.get(key) or "")
        try:
            a = ipaddress.ip_address(v.strip("[]"))
        except ValueError:
            continue
        return a.is_private or a.is_loopback or a.is_link_local
    return False


# ---------- Verify lockdown (9L: S18) ----------
def adapter_ips(addrs):
    """از لیست آدرس‌های همین سیستم فقط آدرس کارت‌های واقعی: (v4, v6). TUN/loopback/link-local حذف."""
    tun = (ipaddress.ip_network("172.19.0.0/30"), ipaddress.ip_network("fdfe:dcba:9876::/126"))
    v4, v6 = [], []
    for a in addrs:
        try:
            ip = ipaddress.ip_address(a.split("%")[0])
        except ValueError:
            continue
        if ip.is_loopback or ip.is_link_local or ip.is_unspecified or any(ip in n for n in tun):
            continue
        if ip.version == 4:
            v4.append(str(ip))
        elif ip.is_global:
            v6.append(str(ip))
    return sorted(set(v4)), sorted(set(v6))


def probe_direct(src, dst, port, udp=False, timeout=4, sock=None):
    """اتصال با مبدأ کارت واقعی. -> (blocked, توضیح). blocked=False یعنی نشت."""
    fam = socket.AF_INET6 if ":" in src else socket.AF_INET
    try:
        with (sock or socket.socket)(fam, socket.SOCK_DGRAM if udp else socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.bind((src, 0))
            if udp:     # پرس‌وجوی DNS برای example.com (رکورد A)
                s.sendto(b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03com\x00\x00\x01\x00\x01",
                         (dst, port))
                s.recvfrom(512)
            else:
                s.connect((dst, port))
        return False, "connected"
    except socket.timeout:
        return True, "timeout"
    except OSError as e:
        code = getattr(e, "winerror", None) or e.errno
        return True, "blocked by firewall (10013)" if code == 10013 else f"error {code}"


def lockdown_checks(policy, v4, v6, free_ok, probe=probe_direct):
    """-> (lines, failed). policy = خروجی read_firewall_policy؛ free_ok() = درخواست عادی از همین برنامه."""
    res = []
    bad = [p for p, v in policy.items() if not v.endswith(",blockoutbound")]
    res.append((not bad, "Firewall outbound = Block" + (f" (open: {', '.join(bad)})" if bad else "")))
    if not v4:
        res.append((None, "Direct IPv4: no physical adapter address"))
    for src in v4:
        for name, dst, port, udp in (("TCP", "1.1.1.1", 443, False), ("DNS 53", "1.1.1.1", 53, True)):
            ok, why = probe(src, dst, port, udp=udp)
            res.append((ok, f"Direct {name} from {src}: {why}"))
    if not v6:
        res.append((None, "Direct IPv6: no global IPv6 address"))
    for src in v6:
        ok, why = probe(src, "2606:4700:4700::1111", 443)
        res.append((ok, f"Direct IPv6 TCP: {why}"))
    ok, why = free_ok()
    res.append((ok, f"Unlisted program (this app) reaches internet via TUN: {why}"))
    mark = {True: "PASS", False: "FAIL", None: "SKIP"}
    return [f"[{mark[o]}] {t}" for o, t in res], sum(1 for o, _ in res if o is False)


def free_internet_check():
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open("https://cp.cloudflare.com/generate_204", timeout=8) as r:
            return r.status in (200, 204), f"HTTP {r.status}"
    except Exception as e:
        return False, type(e).__name__


def classify_tunnel_conns(conns, entries, owned_paths):
    """6.8: اتصال‌های /connections هسته که مال این برنامه‌ان رو دسته‌بندی می‌کنه.
    entries = appNames-style (path_match)، owned_paths = مجموعه‌ی مسیرهای exe (normcase) پروسه‌های خودش.
    -> (rows, counts) ؛ هر row = dict(kind=tunnel|local|leak|blocked|other, text=...). kind=leak یعنی direct به مقصد غیرلوکال."""
    rows, counts = [], {"tunnel": 0, "local": 0, "leak": 0, "blocked": 0, "other": 0}
    for c in conns or []:
        meta = c.get("metadata") or {}
        path = str(meta.get("processPath") or "")
        if not path or not (path_match(entries, path) or os.path.normcase(path) in owned_paths):
            continue
        chains = [str(t) for t in (c.get("chains") or [])]
        proxied = any(t.startswith("acct-") or t == MANUAL_TAG for t in chains)
        if proxied:
            kind = "tunnel"
        elif any(t in ("block", "reject") for t in chains):
            kind = "blocked"
        elif "direct" in chains:
            kind = "local" if _conn_is_local(meta) else "leak"
        else:
            kind = "other"
        counts[kind] += 1
        dest = str(meta.get("host") or meta.get("destinationIP") or "?")
        text = (f"[{kind.upper()}] {meta.get('network', '?')} {dest}:{meta.get('destinationPort', '?')}"
                f"  via {' > '.join(chains) or '?'}  rule={c.get('rule') or '-'}"
                f"  proc={path.replace('/', chr(92)).rsplit(chr(92), 1)[-1]}")
        rows.append({"kind": kind, "text": text, "acct": next((t for t in chains if t.startswith("acct-")), "")})      # Y12: تگ اکانت
    rows.sort(key=lambda r: ("leak", "other", "blocked", "local", "tunnel").index(r["kind"]))
    return rows, counts


def test_proxy(kind, host, port, timeout=6, user="", pw=""):
    """(ok, پیام) -- فقط چک می‌کنه پروکسی جواب می‌ده و از نوع درست هست (SOCKS5 با یوزر/پسورد هم تست می‌شه)."""
    try:
        sock = socket.create_connection((host, int(port)), timeout=timeout)
    except OSError as e:
        return False, fa_text('Could not connect to {0}:{1}  ({2})').format(host, port, e)
    try:
        sock.settimeout(timeout)
        if kind == "socks5":
            sock.sendall(b"\x05\x02\x00\x02" if user else b"\x05\x01\x00")
            r = sock.recv(2)
            if len(r) == 2 and r[0] == 5:
                if r[1] == 0:
                    return True, fa_text('OK: SOCKS5 proxy responded')
                if r[1] == 2:
                    if not user:
                        return False, fa_text('SOCKS5 responded but needs a username/password (enter it in Proxy settings)')
                    u, p = user.encode("utf-8")[:255], (pw or "").encode("utf-8")[:255]
                    sock.sendall(b"\x01" + bytes([len(u)]) + u + bytes([len(p)]) + p)
                    r2 = sock.recv(2)
                    if r2 == b"\x01\x00":
                        return True, fa_text('OK: SOCKS5 proxy responded and the username/password are correct')
                    return False, fa_text('Wrong SOCKS5 username/password')
                return False, fa_text('SOCKS5 responded but its authentication method is not supported')
            return False, fa_text('The port is open but does not look like SOCKS5 (check the type)')
        sock.sendall(b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n")
        line = sock.recv(256).decode("latin-1", "replace").split("\r\n", 1)[0]
        if line.startswith("HTTP/") and " 200" in line:
            return True, fa_text('OK: HTTP proxy responded')
        if line.startswith("HTTP/") and " 407" in line:
            return False, fa_text('The HTTP proxy needs a username/password (not supported yet)')
        if line.startswith("HTTP/"):
            return False, fa_text('The proxy responded but refused: {0}').format(line)
        return False, fa_text('The port is open but does not look like an HTTP proxy (check the type)')
    except OSError as e:
        return False, fa_text('The proxy did not respond ({0})').format(e)
    finally:
        sock.close()



