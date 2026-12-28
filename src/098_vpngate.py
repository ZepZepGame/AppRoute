# ---------------------------------------------------------------------------
# VPN Gate + OpenVPN با کلاینت داخلی sing-box (OV2؛ از 1.14)
# برنامه -> sing-box (endpoint نوع openvpn-client، system=false) -> سرور
# بدون openvpn.exe، درایور و کارت شبکه؛ مسیر ویندوز عوض نمی‌شود. قطع سرور = خطا (هرگز direct).
# از فایل فقط فیلدهای allowlist برداشته می‌شود؛ دستورهای اجرایی دور ریخته می‌شوند.
# ---------------------------------------------------------------------------
VPNGATE_URLS = ("https://www.vpngate.net/api/iphone/", "http://www.vpngate.net/api/iphone/")
VPNGATE_GROUP = "VPN Gate"
VPNGATE_MAX = 40                  # بهترین‌ها بر اساس Score
OVPN_MAX_LIVE = 3                 # سقف سرورهای اوپن‌وی‌پی‌ان در هر گروه
OVPN_TEST_WAIT_S = 20
OVPN_TEST_URL = "http://www.gstatic.com/generate_204"
OVPN_BLOCKS = ("ca", "cert", "key", "tls-auth", "tls-crypt", "tls-crypt-v2")
OVPN_CIPHERS = r"AES-(128|192|256)-(GCM|CBC)|CHACHA20-POLY1305|BF-CBC"
_OVPN_BODY = re.compile(r"[A-Za-z0-9+/=\-\s:#,.()]*")
_OVPN_HOST = re.compile(r"[A-Za-z0-9._:-]{1,253}")


def ovpn_limit(data):
    """VG7: سقف گروه (۱ تا ۱۰)."""
    try:
        n = int((data.get("settings") or {}).get("ovpn_max_live") or OVPN_MAX_LIVE)
    except (TypeError, ValueError):
        n = OVPN_MAX_LIVE
    return min(10, max(1, n))


def _ovpn_proto(word):
    return "tcp" if str(word).lower().startswith("tcp") else "udp"


def ovpn_sanitize(text, public_only=True):
    """متن .ovpn -> dict تمیز. ValueError اگر نامعتبر. public_only (VPN Gate): فقط IPv4 عمومی."""
    out = {"blocks": {}}
    name, body, remotes, port = "", [], [], "1194"
    for raw in str(text).splitlines():
        line = raw.strip()
        if name:
            if line == f"</{name}>":
                data = "\n".join(body)
                if name in OVPN_BLOCKS:
                    if not _OVPN_BODY.fullmatch(data):
                        raise ValueError("bad inline block")
                    out["blocks"][name] = data
                name, body = "", []
            elif not line.startswith("<"):
                body.append(line)
            else:
                raise ValueError("bad inline block")
            continue
        if not line or line[0] in "#;":
            continue
        if line[0] == "<":
            tag = line[1:-1]
            if tag in OVPN_BLOCKS or tag == "auth-user-pass":
                name = tag
                if tag == "auth-user-pass":
                    out["userpass"] = True
            continue                                  # <connection> و مانند آن: خط‌های داخلش عادی خوانده می‌شوند
        parts = line.split()
        key, arg = parts[0], (parts[1] if len(parts) > 1 else "")
        if key == "remote" and arg:
            remotes.append(parts[1:4])
        elif key == "port" and arg.isdigit():
            port = arg
        elif key == "proto":
            out["proto"] = _ovpn_proto(arg)
        elif key in ("cipher", "data-ciphers-fallback") and re.fullmatch(OVPN_CIPHERS, arg.upper()):
            out["cipher"] = arg.upper()
        elif key in ("data-ciphers", "ncp-ciphers"):
            out["data_ciphers"] = [c for c in arg.upper().split(":") if re.fullmatch(OVPN_CIPHERS, c)]
        elif key == "auth" and re.fullmatch(r"(?i)SHA(1|224|256|384|512)|MD5", arg):
            out["auth"] = arg.upper()
        elif key == "key-direction" and arg in ("0", "1"):
            out["key-direction"] = arg
        elif key == "tls-auth" and len(parts) > 2 and parts[2] in ("0", "1"):
            out["key-direction"] = parts[2]
        elif key == "auth-user-pass":
            out["userpass"] = True
        elif key == "remote-cert-tls" and arg in ("server", "client"):
            out["eku"] = arg
        elif key == "ns-cert-type" and arg == "server":
            out["ns"] = arg
        elif key == "verify-x509-name":
            m = re.fullmatch(r'verify-x509-name\s+(?:"([^"]*)"|\'([^\']*)\'|(\S+))(?:\s+(subject|name|name-prefix))?', line)
            if not m:
                raise ValueError("bad verify-x509-name")          # بررسی هویت سرور بی‌صدا حذف نشود
            out["x509"] = [m.group(1) or m.group(2) or m.group(3), m.group(4) or "subject"]
        elif key == "comp-lzo":
            out["comp_lzo"] = arg if arg in ("yes", "no", "adaptive") else "adaptive"
        elif key == "compress":
            out["compress"] = arg if arg in ("lz4", "lz4-v2", "stub", "stub-v2") else "stub"
    for r in remotes[:8]:
        host, p = r[0], r[1] if len(r) > 1 else port
        if not _OVPN_HOST.fullmatch(host) or not p.isdigit() or not 0 < int(p) < 65536:
            raise ValueError("bad remote")
        if public_only:
            ip = ipaddress.ip_address(host)
            if ip.version != 4 or not ip.is_global:
                raise ValueError("bad remote")
        proto = _ovpn_proto(r[2]) if len(r) > 2 else out.get("proto", "udp")
        out.setdefault("remotes", []).append([host, int(p), proto])
    if name or "remotes" not in out or "ca" not in out["blocks"]:
        raise ValueError("incomplete config")
    out["address"], out["port"], out["proto"] = out["remotes"][0]
    return out


def _ovpn_pem(block):
    """بلوک داخلی -> خط‌ها از BEGIN (توضیح‌های قبلش حذف می‌شود)."""
    lines = [ln for ln in str(block).splitlines() if ln and not ln.startswith("#")]
    start = next((i for i, ln in enumerate(lines) if ln.startswith("-----BEGIN")), 0)
    return lines[start:]


def ovpn_endpoint(c, tag):
    """config تمیز -> endpoint نوع openvpn-client. ValueError اگر رمز لازم است و نیست."""
    b = c.get("blocks") or {}
    if "ca" not in b:
        raise ValueError(fa_text("The OpenVPN config is missing"))
    tls = {"certificate": _ovpn_pem(b["ca"]), "remote_certificate_tls": c.get("eku") or "none"}
    if "cert" in b and "key" in b:
        tls["client_certificate"], tls["client_key"] = _ovpn_pem(b["cert"]), _ovpn_pem(b["key"])
    if c.get("ns"):
        tls["ns_certificate_type"] = c["ns"]
    if c.get("x509"):
        tls["server_name"], tls["server_name_type"] = c["x509"]
    for block, kind in (("tls-crypt-v2", "tls_crypt_v2"), ("tls-crypt", "tls_crypt"), ("tls-auth", "tls_auth")):
        if block in b:
            tls["control_wrap"] = {"type": kind, "key": _ovpn_pem(b[block])}
            if kind == "tls_auth" and c.get("key-direction"):
                tls["control_wrap"]["direction"] = "server" if c["key-direction"] == "0" else "client"
            break
    remotes = c.get("remotes") or [[c["address"], int(c["port"]), c.get("proto", "udp")]]
    out = {"type": "openvpn-client", "tag": tag, "system": False, "tls": tls,
           "servers": [{"server": h, "server_port": int(p), "network": n} for h, p, n in remotes]}
    cipher = c.get("cipher") or ("" if c.get("data_ciphers") else "AES-128-CBC")
    ciphers = ["AES-256-GCM", "AES-128-GCM", "CHACHA20-POLY1305"] + list(c.get("data_ciphers") or [])
    out["data_ciphers"] = list(dict.fromkeys(ciphers + ([cipher] if cipher else [])))
    if cipher:
        out["data_ciphers_fallback"] = cipher
    if c.get("auth"):
        out["auth"] = c["auth"]
    if c.get("comp_lzo"):
        out["compression_lzo"] = c["comp_lzo"]
    if c.get("compress"):
        out["compression"] = c["compress"]
    if c.get("comp_lzo") not in (None, "no") or str(c.get("compress", "")).startswith("lz4"):
        out["allow_compression"] = "asym"
    if c.get("userpass"):
        user, _, password = (unprotect_secret(c.get("secret")) if c.get("secret") else "").partition("\n")
        if not user or not password:
            raise ValueError(fa_text("The OpenVPN user name or password is missing"))
        out["username"], out["password"] = user, password
    return out


def ovpn_test_config(conf, port):
    return {"log": {"level": "error"},
            "dns": {"servers": [{"type": "local", "tag": "dns-local"}]},
            "inbounds": [{"type": "mixed", "tag": "in", "listen": "127.0.0.1", "listen_port": port}],
            "endpoints": [ovpn_endpoint(conf, "ovpn")],
            "route": {"final": "ovpn", "default_domain_resolver": "dns-local", "auto_detect_interface": True}}


def _ovpn_core():
    return os.path.join(CORE_DIR, CORE_EXE)


def ovpn_check(conf):
    """هسته این config را قبول می‌کند؟ (یک فایل خراب نباید کل اتصال را از کار بیندازد)."""
    exe = _ovpn_core()
    if not os.path.isfile(exe):
        return True
    path = os.path.join(ensure_dir(os.path.join(CORE_DIR, "openvpn")), "check.json")
    try:
        atomic_write_json(path, ovpn_test_config(conf, 2080), backup=False)
        return subprocess.run([exe, "check", "-c", path], capture_output=True, timeout=30,
                              stdin=subprocess.DEVNULL, creationflags=NO_WINDOW).returncode == 0
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def vpngate_parse(text):
    """CSV رسمی -> لیست {ip, cc, score, config} به ترتیب Score؛ ردیف خراب رد می‌شود."""
    rows = [ln for ln in str(text).splitlines() if ln and not ln.startswith("*")]
    if not rows or not rows[0].startswith("#"):
        raise ValueError("not a VPN Gate list")
    head = rows[0][1:].split(",")
    need = [head.index(k) for k in ("IP", "Score", "CountryShort", "OpenVPN_ConfigData_Base64")]
    out = []
    for row in csv.reader(rows[1:]):
        try:
            ip, score, cc, b64 = (row[i] for i in need)
            cfg = ovpn_sanitize(base64.b64decode(b64, validate=True).decode("utf-8", "replace"))
            cc = cc.upper() if re.fullmatch(r"[A-Za-z]{2}", cc) else ""
            out.append({"ip": cfg["address"], "cc": cc, "score": int(score or 0), "config": cfg})
        except (ValueError, IndexError):
            continue
    out.sort(key=lambda r: -r["score"])
    return out


def vpngate_accounts(rows):
    return [new_account(protocol="openvpn", name=f"VPN Gate {r['cc']} {r['ip']}".replace("  ", " "),
                        address=r["ip"], port=r["config"]["port"], group=VPNGATE_GROUP, country=r["cc"],
                        extra={"ovpn": r["config"]}) for r in rows[:VPNGATE_MAX]]


def vpngate_fetch(proxy_url=None):
    """دانلود و parse؛ لیست سالم ذخیره می‌شود. -> rows."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy_url, "https": proxy_url} if proxy_url else {}))
    last = None
    for url in VPNGATE_URLS:
        try:
            with opener.open(urllib.request.Request(url, headers={"User-Agent": "AppRoute"}), timeout=25) as r:
                rows = vpngate_parse(r.read(30000000).decode("utf-8", "replace"))
            if rows:
                ensure_dir(SM_DIR)
                atomic_write_json(os.path.join(SM_DIR, "vpngate.json"), rows[:VPNGATE_MAX], backup=False)
                return rows
        except (OSError, ValueError, http.client.HTTPException) as e:
            last = e
    raise ValueError(type(last).__name__ if last else "empty list")


def ovpn_probe(conf, key, cancel=None):
    """تست واقعی: sing-box موقت + یک درخواست از داخل تونل. -> میلی‌ثانیه، یا -1."""
    exe = _ovpn_core()
    if not os.path.isfile(exe):
        return -1
    path = os.path.join(ensure_dir(os.path.join(CORE_DIR, "openvpn")),
                        f"test-{re.sub(r'[^0-9A-Za-z]', '', key)}.json")
    proc = None
    try:
        port = free_port()
        atomic_write_json(path, ovpn_test_config(conf, port), backup=False)
        start = time.time()
        proc = subprocess.Popen([exe, "run", "-c", path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        url = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": url}))
        while proc.poll() is None and time.time() - start < OVPN_TEST_WAIT_S:
            if cancel is not None and cancel.is_set():
                break
            time.sleep(0.5)                       # تا دست‌دادن تمام نشود هسته درخواست را رد می‌کند
            try:
                with opener.open(OVPN_TEST_URL, timeout=5) as r:
                    if r.status == 204:
                        return max(1, int((time.time() - start) * 1000))
            except (OSError, http.client.HTTPException):
                pass
        return -1
    except (OSError, ValueError, KeyError, TypeError):
        return -1
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
        try:
            os.remove(path)
        except OSError:
            pass
