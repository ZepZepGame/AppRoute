# ===========================================================================
# فاز 3: مدل اکانت‌های تونل، پارسر/ژنراتور لینک اشتراک، ایمپورت، سابسکریپشن
# (همه‌ی این بخش بدون UI است و جدا قابل تست است)
# ===========================================================================
SUB_UA = "v2rayN/6.60"
TUNNEL_PROTOCOLS = ("vmess", "vless", "trojan", "shadowsocks", "hysteria2", "tuic", "wireguard", "socks", "http")
TUNNEL_NETWORKS = ("tcp", "ws", "grpc", "h2", "httpupgrade", "xhttp", "quic", "kcp")

ACCOUNT_DEFAULTS = {
    "name": "", "protocol": "vless", "address": "", "port": 443, "uuid": "", "password": "", "username": "",
    "method": "", "flow": "", "alterId": 0, "network": "tcp", "headerType": "none", "host": "", "path": "",
    "serviceName": "", "tls": "none", "sni": "", "alpn": "", "fp": "", "allowInsecure": False,
    "pbk": "", "sid": "", "spx": "", "extra": {}, "sub_id": "", "group": "", "notes": "",
    "delay_ms": None, "ping_ms": None, "last_test": 0, "speed_down": None, "speed_up": None, "exit_ip": "", "country": "",
    "isp": "", "dns_info": "", "test_kind": "", "geo": {}, "core": "auto"}
_ACCOUNT_STR = ("name", "protocol", "address", "uuid", "password", "username", "method", "flow", "network",
                "headerType", "host", "path", "serviceName", "tls", "sni", "alpn", "fp", "pbk", "sid", "spx",
                "sub_id", "group", "notes", "exit_ip", "country", "isp", "dns_info", "test_kind")


def normalize_account(a):
    """همه‌ی کلیدها رو با نوع درست پر می‌کنه (فایل قدیمی/خراب هم بیاد مشکلی نیست)."""
    for k, v in ACCOUNT_DEFAULTS.items():
        if k not in a:
            a[k] = dict(v) if isinstance(v, dict) else v
    for k in _ACCOUNT_STR:
        a[k] = "" if a[k] is None else str(a[k])
    if a["protocol"] not in TUNNEL_PROTOCOLS:
        a["protocol"] = "vless"
    try:
        a["port"] = int(a["port"])
    except (TypeError, ValueError):
        a["port"] = 0
    try:
        a["alterId"] = int(a["alterId"] or 0)
    except (TypeError, ValueError):
        a["alterId"] = 0
    a["allowInsecure"] = bool(a["allowInsecure"])
    a["core"] = "auto"                  # هسته همیشه خودکار انتخاب می‌شود (خواسته‌ی کاربر؛ فیلدی در UI ندارد)
    if not isinstance(a["extra"], dict):
        a["extra"] = {}
    if not isinstance(a["geo"], dict):
        a["geo"] = {}
    if a["network"] not in TUNNEL_NETWORKS:
        a["network"] = "tcp"
    if a["tls"] not in ("none", "tls", "reality"):
        a["tls"] = "none"
    if not a.get("id"):
        a["id"] = uuid.uuid4().hex[:12]
    return a


def new_account(**kw):
    a = {k: (dict(v) if isinstance(v, dict) else v) for k, v in ACCOUNT_DEFAULTS.items()}
    a["id"] = uuid.uuid4().hex[:12]
    a.update(kw)
    return normalize_account(a)


def account_key(a):
    """کلید تشخیص تکراری: protocol+address+port+id/password+network+path"""
    secret = a.get("uuid") or a.get("password") or a.get("extra", {}).get("secretKey", "")
    return (a.get("protocol"), (a.get("address") or "").lower(), int(a.get("port") or 0), secret,
            a.get("network"), a.get("path") or a.get("serviceName") or "")


def b64decode_text(s):
    s = re.sub(r"\s+", "", s or "").replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    return base64.b64decode(s).decode("utf-8", "replace")


def b64url_nopad(text):
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode().rstrip("=")


def _truthy(v):
    return str(v or "").strip().lower() in ("1", "true", "yes", "on")


def _split_hostport(s):
    s = s.strip()
    if s.startswith("["):
        j = s.find("]")
        if j < 0:
            raise ValueError(fa_text('Incomplete IPv6 address'))
        host, rest = s[1:j], s[j + 1:]
        port = rest[1:] if rest.startswith(":") else ""
    elif ":" in s:
        host, _, port = s.rpartition(":")
    else:
        host, port = s, ""
    if not host:
        raise ValueError(fa_text('Server address is empty'))
    if not port.isdigit() or not 0 < int(port) < 65536:
        raise ValueError(fa_text('Invalid port: {0}').format(repr(port)))
    return host, int(port)


def _parse_authority(rest):
    """user@host:port/path?query  ->  (user, host, port, {query})"""
    q = ""
    if "?" in rest:
        rest, q = rest.split("?", 1)
    rest = rest.split("/", 1)[0]
    user = ""
    if "@" in rest:
        user, rest = rest.rsplit("@", 1)
    host, port = _split_hostport(rest)
    qs = {k: v[0] for k, v in urllib.parse.parse_qs(q, keep_blank_values=True).items()}
    return user, host, port, qs


def _fmt_host(host):
    return f"[{host}]" if ":" in host and not host.startswith("[") else host


_NET_ALIASES = {"http": "h2", "gun": "grpc", "raw": "tcp", "mkcp": "kcp", "splithttp": "xhttp", "": "tcp"}


def _apply_stream(a, qs, default_tls="none"):
    net = _NET_ALIASES.get((qs.get("type") or "tcp").lower(), (qs.get("type") or "tcp").lower())
    a["network"] = net if net in TUNNEL_NETWORKS else "tcp"
    sec = (qs.get("security") or default_tls).lower()
    a["tls"] = "tls" if sec == "xtls" else (sec if sec in ("tls", "reality") else "none")
    a["host"] = qs.get("host", "")
    a["path"] = qs.get("path", "")
    a["serviceName"] = qs.get("serviceName") or qs.get("servicename") or ""
    a["headerType"] = qs.get("headerType") or "none"
    a["sni"] = qs.get("sni") or qs.get("peer") or ""
    a["alpn"] = qs.get("alpn", "")
    a["fp"] = qs.get("fp", "")
    a["allowInsecure"] = _truthy(qs.get("allowInsecure", qs.get("insecure", "0")))
    a["pbk"], a["sid"], a["spx"] = qs.get("pbk", ""), qs.get("sid", ""), qs.get("spx", "")
    a["flow"] = qs.get("flow", "")
    for k in ("mode", "seed", "extra", "authority", "encryption"):
        if qs.get(k) and not (k == "encryption" and qs[k] == "none"):
            a["extra"][k] = qs[k]


def _stream_query(a):
    q = {}
    q["type"] = a["network"]
    if a["tls"] != "none":
        q["security"] = a["tls"]
    elif a["protocol"] == "trojan":
        q["security"] = "none"
    for k_q, k_a in (("sni", "sni"), ("fp", "fp"), ("alpn", "alpn"), ("pbk", "pbk"), ("sid", "sid"), ("spx", "spx"),
                     ("flow", "flow"), ("host", "host"), ("path", "path"), ("serviceName", "serviceName")):
        if a.get(k_a):
            q[k_q] = a[k_a]
    if a["headerType"] and a["headerType"] != "none":
        q["headerType"] = a["headerType"]
    if a["allowInsecure"]:
        q["allowInsecure"] = "1"
    for k in ("mode", "seed", "extra", "authority", "encryption"):
        if a["extra"].get(k):
            q[k] = a["extra"][k]
    return q


def _finish(a, name):
    a["name"] = (name or "").strip() or f"{a['protocol']}-{a['address']}:{a['port']}"
    return normalize_account(a)


def parse_vmess(link):
    body = link[len("vmess://"):].strip()
    name_frag = ""
    if "#" in body:
        body, _, name_frag = body.partition("#")
        name_frag = urllib.parse.unquote(name_frag)
    d = None
    try:
        d = json.loads(b64decode_text(body))
    except ValueError:
        d = None
    if not isinstance(d, dict):                      # فرمت جدیدتر: vmess://uuid@host:port?query
        user, host, port, qs = _parse_authority(body)
        a = new_account(protocol="vmess", address=host, port=port, uuid=urllib.parse.unquote(user))
        a["method"] = qs.get("encryption") or qs.get("scy") or "auto"
        _apply_stream(a, qs)
        return _finish(a, name_frag)
    net = _NET_ALIASES.get(str(d.get("net") or "tcp").lower(), str(d.get("net") or "tcp").lower())
    a = new_account(protocol="vmess", address=str(d.get("add") or "").strip(), port=d.get("port") or 0,
                    uuid=str(d.get("id") or ""), alterId=d.get("aid") or 0, method=str(d.get("scy") or "auto"),
                    network=net, host=str(d.get("host") or ""), path=str(d.get("path") or ""),
                    tls="tls" if str(d.get("tls") or "").lower() == "tls" else "none",
                    sni=str(d.get("sni") or ""), fp=str(d.get("fp") or ""), alpn=str(d.get("alpn") or ""),
                    allowInsecure=_truthy(d.get("allowInsecure") or d.get("insecure")))
    typ = str(d.get("type") or "none")
    if net == "grpc":
        a["serviceName"], a["path"] = a["path"], ""
        if typ not in ("none", ""):
            a["extra"]["mode"] = typ
    else:
        a["headerType"] = typ or "none"
    if not a["address"] or not a["uuid"]:
        raise ValueError(fa_text('Incomplete vmess (add or id is empty)'))
    return _finish(a, str(d.get("ps") or name_frag))


def _std_link_parts(link):
    scheme, _, rest = link.partition("://")
    rest, _, frag = rest.partition("#")
    user, host, port, qs = _parse_authority(rest)
    return scheme.lower(), urllib.parse.unquote(user), host, port, qs, urllib.parse.unquote(frag)


def parse_vless(link):
    _s, user, host, port, qs, name = _std_link_parts(link)
    if not user:
        raise ValueError(fa_text('vless without UUID'))
    a = new_account(protocol="vless", address=host, port=port, uuid=user)
    _apply_stream(a, qs)
    return _finish(a, name)


def parse_trojan(link):
    _s, user, host, port, qs, name = _std_link_parts(link)
    if not user:
        raise ValueError(fa_text('trojan without password'))
    a = new_account(protocol="trojan", address=host, port=port, password=user)
    _apply_stream(a, qs, default_tls="tls")
    return _finish(a, name)


def parse_ss(link, warns=None):
    body = link[len("ss://"):].strip()
    body, _, frag = body.partition("#")
    name = urllib.parse.unquote(frag)
    main, _, q = body.partition("?")
    main = main.rstrip("/")
    plugin = ""
    if q:
        plugin = urllib.parse.parse_qs(q).get("plugin", [""])[0]
    if "@" in main:                                   # SIP002
        userinfo, _, hostport = main.rpartition("@")
        if ":" not in userinfo:
            userinfo = b64decode_text(userinfo)
        else:
            userinfo = urllib.parse.unquote(userinfo)
        method, _, password = userinfo.partition(":")
    else:                                             # قدیمی: base64(method:password@host:port)
        dec = b64decode_text(main)
        userinfo, _, hostport = dec.rpartition("@")
        method, _, password = userinfo.partition(":")
    if not method or not password:
        raise ValueError(fa_text('Incomplete shadowsocks (method/password)'))
    host, port = _split_hostport(hostport)
    a = new_account(protocol="shadowsocks", address=host, port=port, method=method, password=password)
    if plugin:
        a["extra"]["plugin"] = plugin
        if warns is not None:
            warns.append(fa_text('SIP003 plugin is not supported and was ignored: {0}').format(plugin.split(';')[0]))
    return _finish(a, name)


def parse_hysteria2(link):
    _s, user, host, port, qs, name = _std_link_parts(link)
    a = new_account(protocol="hysteria2", address=host, port=port, password=user, tls="tls",
                    sni=qs.get("sni", ""), alpn=qs.get("alpn", ""),
                    allowInsecure=_truthy(qs.get("insecure", qs.get("allowInsecure", "0"))))
    for k in ("obfs", "obfs-password", "pinSHA256", "mport", "up", "down"):
        if qs.get(k):
            a["extra"][k] = qs[k]
    return _finish(a, name)


def parse_tuic(link):
    _s, user, host, port, qs, name = _std_link_parts(link)
    uid, _, pw = user.partition(":")
    if not uid:
        raise ValueError(fa_text('tuic without UUID'))
    a = new_account(protocol="tuic", address=host, port=port, uuid=uid, password=pw, tls="tls",
                    sni=qs.get("sni", ""), alpn=qs.get("alpn", ""),
                    allowInsecure=_truthy(qs.get("allow_insecure", qs.get("allowInsecure", qs.get("insecure", "0")))))
    for k in ("congestion_control", "udp_relay_mode", "heartbeat", "disable_sni"):
        if qs.get(k):
            a["extra"][k] = qs[k]
    return _finish(a, name)


def parse_wireguard(link):
    _s, user, host, port, qs, name = _std_link_parts(link)
    pub = qs.get("publickey") or qs.get("publicKey") or qs.get("peer_public_key") or ""
    if not user or not pub:
        raise ValueError(fa_text('Incomplete wireguard (private/public key)'))
    a = new_account(protocol="wireguard", address=host, port=port)
    ex = a["extra"]
    ex["secretKey"], ex["publicKey"] = user, pub
    ex["address"] = [x.strip() for x in (qs.get("address") or "").split(",") if x.strip()]
    res = [x.strip() for x in (qs.get("reserved") or "").split(",") if x.strip()]
    if res:
        ex["reserved"] = [int(x) for x in res if x.lstrip("-").isdigit()]
    if qs.get("mtu", "").isdigit():
        ex["mtu"] = int(qs["mtu"])
    psk = qs.get("presharedkey") or qs.get("preSharedKey") or ""
    if psk:
        ex["presharedKey"] = psk
    return _finish(a, name)


def parse_socks_http(link):
    scheme, _, rest = link.partition("://")
    scheme = scheme.lower()
    rest, _, frag = rest.partition("#")
    name = urllib.parse.unquote(frag)
    user_raw = ""
    main = rest.split("?", 1)[0].rstrip("/")
    if "@" in main:
        user_raw = main.rsplit("@", 1)[0]
    user = urllib.parse.unquote(user_raw)
    if user_raw and ":" not in user_raw and scheme.startswith("socks"):     # v2rayN: socks://base64(user:pass)@host:port
        try:
            user = b64decode_text(user_raw)
        except ValueError:
            pass
    _u, host, port, _qs = _parse_authority(rest)
    uname, _, pw = user.partition(":")
    if scheme.startswith("socks"):
        a = new_account(protocol="socks", address=host, port=port, username=uname, password=pw)
    else:
        a = new_account(protocol="http", address=host, port=port, username=uname, password=pw,
                        tls="tls" if scheme == "https" else "none")
    return _finish(a, name)


_PARSERS = {"vmess": parse_vmess, "vless": parse_vless, "trojan": parse_trojan, "hysteria2": parse_hysteria2,
            "hy2": parse_hysteria2, "tuic": parse_tuic, "wireguard": parse_wireguard, "wg": parse_wireguard,
            "socks": parse_socks_http, "socks5": parse_socks_http, "socks5h": parse_socks_http,
            "http": parse_socks_http, "https": parse_socks_http}


def parse_link(link, warns=None):
    """یک لینک اشتراک -> account. خطا = ValueError با پیام قابل‌فهم (exception دیگه‌ای نمی‌ده)."""
    link = (link or "").strip()
    scheme = link.split("://", 1)[0].lower() if "://" in link else ""
    try:
        if scheme == "ss":
            return parse_ss(link, warns)
        if scheme == "ssr":
            raise ValueError(fa_text('ssr:// is not supported (obsolete protocol)'))
        fn = _PARSERS.get(scheme)
        if not fn:
            raise ValueError(fa_text('Unknown protocol: {0}').format(scheme or fa_text('(no ://)')))
        return fn(link)
    except ValueError:
        raise
    except Exception as e:                          # هر خطای دیگه هم فقط یه خطای قابل نمایش می‌شه
        raise ValueError(fa_text('Invalid link ({0})').format(type(e).__name__))


def _q(d):
    return urllib.parse.urlencode(d, quote_via=urllib.parse.quote, safe="/,:")


def account_to_link(a):
    """account -> لینک اشتراک (رفت‌وبرگشت با parse_link)."""
    p, host, port = a["protocol"], _fmt_host(a["address"]), a["port"]
    tag = "#" + urllib.parse.quote(a["name"], safe="")
    qu = lambda x: urllib.parse.quote(x, safe="")
    if p == "vmess":
        d = {"v": "2", "ps": a["name"], "add": a["address"], "port": str(port), "id": a["uuid"],
             "aid": str(a["alterId"]), "scy": a["method"] or "auto", "net": a["network"],
             "type": a["extra"].get("mode", "gun") if a["network"] == "grpc" else a["headerType"],
             "host": a["host"], "path": a["serviceName"] if a["network"] == "grpc" else a["path"],
             "tls": "tls" if a["tls"] == "tls" else "", "sni": a["sni"], "alpn": a["alpn"], "fp": a["fp"]}
        if a["allowInsecure"]:
            d["allowInsecure"] = "1"
        return "vmess://" + base64.b64encode(json.dumps(d, ensure_ascii=False).encode("utf-8")).decode()
    if p == "vless":
        q = _stream_query(a)
        q.setdefault("encryption", "none")
        return f"vless://{qu(a['uuid'])}@{host}:{port}?{_q(q)}{tag}"
    if p == "trojan":
        return f"trojan://{qu(a['password'])}@{host}:{port}?{_q(_stream_query(a))}{tag}"
    if p == "shadowsocks":
        ui = b64url_nopad(f"{a['method']}:{a['password']}")
        plug = a["extra"].get("plugin")
        return f"ss://{ui}@{host}:{port}" + (f"/?{_q({'plugin': plug})}" if plug else "") + tag
    if p == "hysteria2":
        q = {k: v for k, v in (
            ("sni", a["sni"]), ("alpn", a["alpn"]), ("insecure", "1" if a["allowInsecure"] else ""),
            *[(k, a["extra"].get(k, "")) for k in ("obfs", "obfs-password", "pinSHA256", "mport", "up", "down")]) if v}
        return f"hysteria2://{qu(a['password'])}@{host}:{port}" + (f"?{_q(q)}" if q else "") + tag
    if p == "tuic":
        q = {k: v for k, v in (
            ("sni", a["sni"]), ("alpn", a["alpn"]), ("allow_insecure", "1" if a["allowInsecure"] else ""),
            *[(k, a["extra"].get(k, "")) for k in ("congestion_control", "udp_relay_mode", "heartbeat")]) if v}
        return f"tuic://{qu(a['uuid'])}:{qu(a['password'])}@{host}:{port}" + (f"?{_q(q)}" if q else "") + tag
    if p == "wireguard":
        ex = a["extra"]
        q = {"publickey": ex.get("publicKey", ""), "address": ",".join(ex.get("address", [])),
             "reserved": ",".join(str(x) for x in ex.get("reserved", [])),
             "mtu": str(ex["mtu"]) if ex.get("mtu") else "", "presharedkey": ex.get("presharedKey", "")}
        q = {k: v for k, v in q.items() if v}
        return f"wireguard://{qu(ex.get('secretKey', ''))}@{host}:{port}?{_q(q)}{tag}"
    if p == "socks":
        cred = (qu(a["username"]) + ":" + qu(a["password"]) + "@") if (a["username"] or a["password"]) else ""
        return f"socks5://{cred}{host}:{port}{tag}"
    cred = (qu(a["username"]) + ":" + qu(a["password"]) + "@") if (a["username"] or a["password"]) else ""
    return f"{'https' if a['tls'] == 'tls' else 'http'}://{cred}{host}:{port}{tag}"


_RE_SCHEME = re.compile(r"(?i)\b[a-z][a-z0-9+.\-]*://")


def parse_text_blob(text):
    """متن چندخطی/پیست‌شده (لینک‌ها، یا کل لیست در یک بلاک base64) -> (accounts, errors).
    errors = [(شماره‌خط, پیام)]. هرگز exception نمی‌ده."""
    text = (text or "").replace("\ufeff", "").strip()
    if text and "://" not in text:
        try:
            dec = b64decode_text(text)
            if "://" in dec:
                text = dec
        except ValueError:
            pass
    accts, errors = [], []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith(("#", "//", ";")):
            continue
        found = _RE_SCHEME.findall(line)
        toks = [line] if len(found) <= 1 else re.findall(r"(?i)[a-z][a-z0-9+.\-]*://\S+", line)
        for tok in toks:
            warns = []
            try:
                a = parse_link(tok, warns)
                if warns:
                    a["notes"] = "; ".join(warns)
                accts.append(a)
            except ValueError as e:
                errors.append((n, str(e)))
    return accts, errors


def parse_userinfo(header):
    """هدر Subscription-Userinfo: upload=..; download=..; total=..; expire=.."""
    out = {}
    for part in re.split(r"[;,]", header or ""):
        k, _, v = part.strip().partition("=")
        if k.lower() in ("upload", "download", "total", "expire") and v.strip().isdigit():
            out[k.lower()] = int(v.strip())
    return out


def fetch_url(url, ua=SUB_UA, timeout=20, proxy_url=None, max_bytes=8000000):
    """دانلود متن با urllib. proxy_url=None یعنی مستقیم؛ وگرنه http://127.0.0.1:port (از هسته). -> (text, headers)"""
    if not re.match(r"(?i)https?://", url or ""):
        raise ValueError(fa_text('The address must start with http:// or https://'))
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else {}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxies))
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    with opener.open(req, timeout=timeout) as r:
        raw = r.read(max_bytes + 1)
        headers = {k.lower(): v for k, v in r.headers.items()}
    if len(raw) > max_bytes:
        raise ValueError(fa_text('Subscription content is too large'))
    return raw.decode("utf-8-sig", "replace"), headers


def filter_accounts(accts, include="", exclude=""):
    """فیلتر regex روی اسم اکانت (regex نامعتبر = نادیده)."""
    def rx(p):
        try:
            return re.compile(p, re.I) if p else None
        except re.error:
            return None
    inc, exc = rx(include), rx(exclude)
    return [a for a in accts if (not inc or inc.search(a["name"])) and not (exc and exc.search(a["name"]))]


# ---------- ایمپورت از v2rayN ----------
_V2N_TYPES = {1: "vmess", 3: "shadowsocks", 4: "socks", 5: "vless", 6: "trojan", 7: "hysteria2", 8: "tuic",
              9: "wireguard", 10: "http"}


def v2rayn_item_to_account(raw):
    """یک ProfileItem (JSON یا ردیف sqlite) را به account تبدیل می‌کنه. کلیدها case-insensitive هستند."""
    L = {str(k).lower(): v for k, v in raw.items()}

    def s(k):
        v = L.get(k)
        return "" if v is None else str(v)
    try:
        ct = int(L.get("configtype") or 0)
    except (TypeError, ValueError):
        ct = 0
    proto = _V2N_TYPES.get(ct)
    if not proto:
        raise ValueError(fa_text('Config type {0} (Custom/unknown) is not supported').format(ct))
    if not s("address") or not str(L.get("port") or "").isdigit():
        raise ValueError(fa_text('Incomplete address/port'))
    a = new_account(protocol=proto, name=s("remarks"), address=s("address"), port=int(L["port"]))
    idv, sec = s("id"), s("security")
    if proto == "vmess":
        a.update(uuid=idv, method=sec or "auto", alterId=s("alterid") or 0)
    elif proto == "vless":
        a.update(uuid=idv, flow=s("flow"))
        if sec and sec != "none":
            a["extra"]["encryption"] = sec
    elif proto == "shadowsocks":
        a.update(password=idv, method=sec)
    elif proto in ("socks", "http"):
        a.update(password=idv, username=sec)
    elif proto == "tuic":
        a.update(uuid=idv, password=sec)
    elif proto == "wireguard":
        a["extra"].update(secretKey=idv, publicKey=s("publickey"))
    else:                                           # trojan / hysteria2
        a["password"] = idv
    net = _NET_ALIASES.get(s("network").lower(), s("network").lower())
    a["network"] = net if net in TUNNEL_NETWORKS else "tcp"
    a["headerType"] = s("headertype") or "none"
    a["host"] = s("requesthost")
    a["path"] = s("path")
    if a["network"] == "grpc":
        a["serviceName"], a["path"] = a["path"], ""
        if a["headerType"] not in ("none", ""):
            a["extra"]["mode"], a["headerType"] = a["headerType"], "none"
    st = s("streamsecurity").lower()
    a["tls"] = st if st in ("tls", "reality") else ("tls" if proto in ("trojan", "hysteria2", "tuic") else "none")
    a["sni"], a["alpn"], a["fp"] = s("sni"), s("alpn"), s("fingerprint")
    a["allowInsecure"] = _truthy(L.get("allowinsecure"))
    if a["tls"] == "reality":
        a["pbk"], a["sid"], a["spx"] = s("publickey"), s("shortid"), s("spiderx")
    a["sub_id"] = s("subid")
    return normalize_account(a)


def v2rayn_find(path):
    """مسیر (پوشه یا فایل) را به ('db'|'json', مسیر فایل) تبدیل می‌کنه. نبود = None."""
    if os.path.isfile(path):
        low = path.lower()
        return ("db" if low.endswith((".db", ".sqlite")) else "json"), path
    for rel, kind in (("guiConfigs\\guiNDB.db", "db"), ("guiNDB.db", "db"), ("guiConfigs\\guiNConfig.json", "json"),
                      ("guiNConfig.json", "json")):
        p = os.path.join(path, *rel.split("\\"))
        if os.path.isfile(p):
            return kind, p
    return None


def _v2rayn_read_db(dbpath):
    tmpd = tempfile.mkdtemp(prefix="sm_v2n_")              # کپی: اگه v2rayN باز باشه قفل نمی‌شه
    try:
        for suf in ("", "-wal", "-shm"):
            if os.path.exists(dbpath + suf):
                shutil.copy2(dbpath + suf, os.path.join(tmpd, "v.db" + suf))
        con = sqlite3.connect(os.path.join(tmpd, "v.db"))
        con.row_factory = sqlite3.Row
        try:
            prof = [dict(r) for r in con.execute("SELECT * FROM ProfileItem")]
            try:
                subs = [dict(r) for r in con.execute("SELECT * FROM SubItem")]
            except sqlite3.Error:
                subs = []
        finally:
            con.close()
        return prof, subs
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


def _v2rayn_read_json(jpath):
    with open(jpath, "r", encoding="utf-8-sig") as f:
        d = json.load(f)
    prof, subs = [], []
    if isinstance(d, dict):
        for k, v in d.items():
            if not isinstance(v, list) or not v or not isinstance(v[0], dict):
                continue
            keys = {str(x).lower() for x in v[0]}
            if "address" in keys and "port" in keys:
                prof = v
            elif "url" in keys and ("remarks" in keys or "id" in keys):
                subs = v
    return prof, subs


def import_v2rayn(path):
    """ایمپورت از پوشه/فایل v2rayN (guiNConfig.json یا guiNDB.db).
    خروجی: (accounts, subs, errors); subs = [{id, name, url, enabled, ua, filter}] و sub_id هر اکانت به id همان‌ها وصله."""
    found = v2rayn_find(path)
    if not found:
        raise ValueError(fa_text('guiNConfig.json or guiConfigs\\guiNDB.db was not found'))
    kind, p = found
    prof, subs_raw = _v2rayn_read_db(p) if kind == "db" else _v2rayn_read_json(p)
    accts, errors = [], []
    for i, raw in enumerate(prof, 1):
        try:
            accts.append(v2rayn_item_to_account(raw))
        except ValueError as e:
            errors.append((i, str(e)))
    subs = []
    for r in subs_raw:
        L = {str(k).lower(): v for k, v in r.items()}
        url = str(L.get("url") or "").strip()
        if not url:
            continue
        subs.append({"id": str(L.get("id") or uuid.uuid4().hex[:12]), "name": str(L.get("remarks") or "v2rayN sub"),
                     "url": url, "enabled": L.get("enabled") in (None, True, 1, "1", "true", "True"),
                     "ua": str(L.get("useragent") or ""), "filter": str(L.get("filter") or "")})
    return accts, subs, errors


