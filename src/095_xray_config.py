# ---------------------------------------------------------------------------
# فاز XR: انتخاب هسته و ساخت کانفیگ Xray (توابع خالص، بدون I/O؛ فرمت Xray 26.12.22 با `xray run -test`)
# برنامه -> sing-box -> socks روی 127.0.0.1 -> xray -> سرور
# ---------------------------------------------------------------------------
CORE_CHOICES = ("auto", "singbox", "xray")
XRAY_PROTOCOLS = ("vless", "vmess", "trojan", "shadowsocks")
XRAY_ONLY_NETWORKS = ("xhttp", "kcp")
XRAY_NETWORKS = {"tcp": "raw", "ws": "ws", "grpc": "grpc", "httpupgrade": "httpupgrade", "xhttp": "xhttp", "kcp": "kcp"}
XRAY_NEEDED_TEXT = "Xray core needed (Tunnel tab > Core)"


def xray_required(a):
    """چیزی که sing-box رسمی ندارد: xhttp، kcp، VLESS encryption."""
    return a["network"] in XRAY_ONLY_NETWORKS or (a["protocol"] == "vless" and bool(a["extra"].get("encryption")))


def resolve_core(a, xray_ready):
    """-> "singbox" | "xray". اگر فقط Xray می‌تواند و نصب نیست = UnsupportedAccount با پیام روشن."""
    raw = a["extra"].get("outbound_json")
    if (isinstance(raw, dict) and raw.get("type")) or a["protocol"] not in XRAY_PROTOCOLS:
        return "singbox"
    choice = a.get("core") or "auto"
    if choice == "singbox":
        return "singbox"                          # انتخاب دستی کاربر اولویت دارد
    if choice == "xray" or xray_required(a):
        if not xray_ready:
            raise UnsupportedAccount(fa_text(XRAY_NEEDED_TEXT))
        return "xray"
    learned = a.get("core_learned")              # 7.3: هسته‌ای که بعد از خطای Reality جواب داده
    if learned == "singbox" or (learned == "xray" and xray_ready):
        return learned
    if (xray_ready and a["tls"] == "reality" and a["network"] in ("tcp", "grpc") and a["headerType"] in ("", "none")
            and not a["allowInsecure"]):
        return "xray"
    return "singbox"


def core_pref_apply(a, pref, xray_ready):
    """انتخاب کلی هسته (کومبوی تب تونل). انتخاب دستی خود اکانت مقدم است؛ اگر هسته‌ی خواسته نتواند، اکانت دست نمی‌خورد."""
    if pref not in ("singbox", "xray") or (a.get("core") or "auto") != "auto":
        return a
    if pref == "xray" and (not xray_ready or a["network"] not in XRAY_NETWORKS or a["allowInsecure"]):
        return a
    if pref == "singbox" and xray_required(a):
        return a
    return dict(a, core=pref)


def core_flip(a, xray_ready, error_text):
    """7.3: تست ناموفق -> نام هسته‌ی دیگر برای یک بار امتحان (اگر آن هسته هم می‌تواند)؛ وگرنه ""."""
    raw = a["extra"].get("outbound_json")
    if (a["protocol"] not in XRAY_PROTOCOLS or (isinstance(raw, dict) and raw.get("type"))
            or xray_required(a) or not xray_ready):
        return ""
    if resolve_core(a, xray_ready) == "xray":
        return "singbox"
    return "" if a["allowInsecure"] else "xray"          # Xray اتصال ناامن را قبول نمی‌کند


def _xray_stream(a):
    net = a["network"]
    if net not in XRAY_NETWORKS:
        raise UnsupportedAccount(fa_text("transport '{0}' is not supported by the Xray core").format(net))
    st = {"network": XRAY_NETWORKS[net]}
    host, path, ex = a["host"], a["path"], a["extra"]
    if net == "tcp" and a["headerType"] == "http":
        req = {"path": [p.strip() for p in (path or "/").split(",") if p.strip()]}
        if host:
            req["headers"] = {"Host": [h.strip() for h in host.split(",") if h.strip()]}
        st["rawSettings"] = {"header": {"type": "http", "request": req}}
    elif net in ("ws", "httpupgrade"):
        t = {"path": path or "/"}
        if host:
            t["host"] = host
        st["wsSettings" if net == "ws" else "httpupgradeSettings"] = t
    elif net == "grpc":
        t = {"serviceName": a["serviceName"] or path.strip("/")}
        if ex.get("authority"):
            t["authority"] = ex["authority"]
        if ex.get("mode") == "multi":
            t["multiMode"] = True
        st["grpcSettings"] = t
    elif net == "xhttp":
        t = {"path": path or "/", "mode": ex.get("mode") or "auto"}
        if host:
            t["host"] = host
        more = ex.get("extra")
        if more:
            if isinstance(more, str):
                try:
                    more = json.loads(more)
                except ValueError:
                    raise UnsupportedAccount(fa_text("xhttp extra is not valid JSON"))
            t["extra"] = more
        st["xhttpSettings"] = t
    elif net == "kcp":
        # سرآیند mKCP در این نسخه به finalmask رفته؛ ترکیب header + seed تایید نشده، پس حدس نمی‌زنیم
        if a["headerType"] not in ("", "none"):
            raise UnsupportedAccount(fa_text("mKCP header obfuscation is not supported yet"))
        seed = ex.get("seed") or ""
        st["finalmask"] = {"udp": [{"type": "mkcp-legacy", "settings": {"value": seed} if seed else {}}]}
    if a["tls"] == "reality":
        if not a["pbk"]:
            raise UnsupportedAccount(fa_text('Reality without public key (pbk)'))
        r = {"serverName": a["sni"], "fingerprint": a["fp"] or "chrome", "publicKey": a["pbk"], "shortId": a["sid"]}
        if a["spx"]:
            r["spiderX"] = a["spx"] if a["spx"].startswith("/") else "/" + a["spx"]
        st["security"], st["realitySettings"] = "reality", r
    elif a["tls"] == "tls":
        if a["allowInsecure"]:
            raise UnsupportedAccount(fa_text("Xray no longer supports Allow insecure"))
        t = {}
        sni = a["sni"] or (host if net in ("ws", "httpupgrade", "xhttp") else "")
        if sni:
            t["serverName"] = sni
        al = _alpn_list(a["alpn"])
        if al:
            t["alpn"] = al
        if a["fp"]:
            t["fingerprint"] = a["fp"]
        st["security"], st["tlsSettings"] = "tls", t
    return st


def account_to_xray_outbound(a, tag):
    p = a["protocol"]
    if p not in XRAY_PROTOCOLS:
        raise UnsupportedAccount(fa_text('Protocol {0} is not supported').format(p))
    if not a["address"] or not (0 < a["port"] < 65536):
        raise UnsupportedAccount(fa_text('Invalid address/port'))
    s = {"address": a["address"], "port": a["port"]}
    # Xray اتصال بدون رمزنگاری به آدرس عمومی را رد می‌کند (و با آن کل کانفیگ را)
    if p in ("vless", "trojan") and a["tls"] == "none" and (a["extra"].get("encryption") or "none") == "none":
        try:
            public = ipaddress.ip_address(a["address"]).is_global
        except ValueError:
            public = False
        if public:
            raise UnsupportedAccount(fa_text("This account has no encryption; the server must use TLS or Reality"))
    if p in ("vless", "vmess"):
        if not a["uuid"]:
            raise UnsupportedAccount(fa_text('{0} without UUID').format(p))
        s["id"] = a["uuid"]
        if p == "vless":
            s["encryption"] = a["extra"].get("encryption") or "none"
            if a["flow"]:
                s["flow"] = a["flow"]
        else:
            s["security"] = a["method"] or "auto"
    else:
        if not a["password"]:
            raise UnsupportedAccount(fa_text('Password is empty.'))
        s["password"] = a["password"]
        if p == "shadowsocks":
            if not a["method"]:
                raise UnsupportedAccount(fa_text('shadowsocks without method/password'))
            s["method"] = a["method"]
    o = {"tag": tag, "protocol": p, "settings": s}
    if p != "shadowsocks":                        # مثل sing-box: shadowsocks ترنسپورت ندارد
        o["streamSettings"] = _xray_stream(a)
    return o


def _xray_port(session, key):
    """پورت محلی ثابت برای هر کلید در طول یک session."""
    ports = session.setdefault("xray_ports", {})
    if key not in ports:
        used = set(ports.values()) | {session["clash_port"], session["mixed_port"]}
        port = free_port()
        while port in used:
            port = free_port()
        ports[key] = port
    return ports[key]


def xray_link(session, a, tag=None):
    """اکانت xray -> (outbound از نوع socks برای sing-box, outbound خام Xray). پورت برای هر session ثابت است؛
    رمز از محتوای outbound ساخته می‌شود تا با تغییر اکانت کانفیگ sing-box هم عوض شود (ری‌استارت هر دو هسته)."""
    key = tag or a["id"]                       # CH3: کپی حلقه‌ی زنجیره پورت جدای خودش را دارد
    tag = tag or acct_tag(a)
    xo = account_to_xray_outbound(a, tag)
    port = _xray_port(session, key)
    pw = hashlib.sha256((session["secret"] + json.dumps(xo, sort_keys=True)).encode("utf-8")).hexdigest()[:32]
    return {"type": "socks", "tag": tag, "server": "127.0.0.1", "server_port": port, "version": "5",
            "username": "sm", "password": pw}, xo


def xray_via(session, xo):
    """CH3: Xray این outbound را از ورودی محلی sing-box (حلقه‌ی قبل) وصل کند. dialerProxy را روی xo می‌گذارد.
    -> (inbound برای sing-box, outbound کمکی برای Xray)"""
    tag = "via-" + xo["tag"]
    port = _xray_port(session, tag)
    pw = hashlib.sha256((session["secret"] + tag).encode("utf-8")).hexdigest()[:32]
    st = dict(xo.get("streamSettings") or {})
    st["sockopt"] = dict(st.get("sockopt") or {}, dialerProxy=tag)
    xo["streamSettings"] = st
    return ({"type": "socks", "tag": tag, "listen": "127.0.0.1", "listen_port": port,
             "users": [{"username": "sm", "password": pw}]},
            {"tag": tag, "protocol": "socks", "settings": {"address": "127.0.0.1", "port": port, "user": "sm", "pass": pw}})


def build_xray_config(links, log_level="warning", extra=()):
    """links = [(socks outbound, xray outbound)] از xray_link. هر inbound فقط به outbound خودش؛ بقیه = block."""
    inbounds, outbounds, rules = [], [{"tag": "block", "protocol": "blackhole"}], []
    for so, xo in links:
        tag = xo["tag"]
        inbounds.append({"tag": "in-" + tag, "listen": "127.0.0.1", "port": so["server_port"], "protocol": "socks",
                         "settings": {"auth": "password", "udp": True,
                                      "accounts": [{"user": so["username"], "pass": so["password"]}]}})
        outbounds.append(xo)
        rules.append({"type": "field", "inboundTag": ["in-" + tag], "outboundTag": tag})
    outbounds += list(extra)                   # CH3: خروجی‌های dialerProxy
    return {"log": {"loglevel": log_level, "access": "none"}, "inbounds": inbounds, "outbounds": outbounds,
            "routing": {"domainStrategy": "AsIs", "rules": rules}}


def xray_sidecar(cfg_path):
    """مسیر کانفیگ Xray کنار کانفیگ sing-box (live.json -> live.xray.json)."""
    return os.path.splitext(cfg_path)[0] + ".xray.json"
