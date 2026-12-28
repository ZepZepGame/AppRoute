# ---------------------------------------------------------------------------
# فاز 5: ژنراتور کانفیگ sing-box (فرمت 1.14.x؛ با `sing-box check` تایید شده)
# توابع اینجا خالص‌ان (بدون UI/شبکه/فایل؛ فقط dict می‌سازن) و توی sandbox قابل تستن.
# ---------------------------------------------------------------------------
TUN_NAME = "SMTun"
RULESET_VERSION = 5            # حداکثر نسخه‌ی rule-set منبع در 1.14.4
MANUAL_TAG = "manual"
NEVER_PATTERN = "^__sm_never_matches__$"
ROUTING_DEFAULTS = {"bypass_lan": True, "rules": [], "rule_sets": [], "dns_remote": "https://1.1.1.1/dns-query",
                    "dns_local": "system", "domain_strategy": ""}
TUN_DEFAULTS = {"tun_stack": "mixed", "tun_mtu": 9000, "tun_strict_route": True, "tun_ipv6": True, "tun_udp": True, "allow_lan": False}
CUSTOM_RULE_FIELDS = {"domain": "domain", "domain_suffix": "domain_suffix", "domain_keyword": "domain_keyword",
                      "domain_regex": "domain_regex", "ip_cidr": "ip_cidr", "port": "port", "rule_set": "rule_set"}
LOCAL_DNS_SUFFIXES = ["local", "lan", "localhost", "home.arpa"]
# --- 7.12: Routing & DNS ---
DNS_STRATEGIES = ("", "prefer_ipv4", "ipv4_only", "prefer_ipv6", "ipv6_only")
DNS_STRATEGY_LABELS = {"": "Default (ipv4_only when TUN IPv6 is off)", "prefer_ipv4": "prefer_ipv4", "ipv4_only": "ipv4_only",
                       "prefer_ipv6": "prefer_ipv6", "ipv6_only": "ipv6_only"}
DNS_REMOTE_PRESETS = ("https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query", "https://9.9.9.9/dns-query",
                      "https://94.140.14.14/dns-query", "tls://1.1.1.1", "tls://8.8.8.8")
DNS_LOCAL_PRESETS = ("system", "udp://1.1.1.1", "udp://8.8.8.8", "udp://9.9.9.9", "https://1.1.1.1/dns-query")
CUSTOM_RULE_ACTIONS = ("proxy", "direct", "block")
RULE_SCOPES = ("tunneled", "apps", "all", "account")      # اعمال روی: برنامه‌های تونل‌شده (پیش‌فرض) / برنامه‌های انتخابی / کل سیستم
RULE_SET_FORMATS = ("binary", "source")
RULE_TYPE_HELP = {"domain": "دامنه‌ی دقیق، مثلا example.com",
                  "domain_suffix": "پسوند دامنه (زیردامنه‌ها هم)، مثلا example.com یا *.example.com",
                  "domain_keyword": "هر دامنه‌ای که این کلمه توش باشه",
                  "domain_regex": "regex روی دامنه (کاما مجاز نیست؛ چند مورد = هر خط یکی)",
                  "ip_cidr": "IP یا CIDR، مثلا 8.8.8.8 یا 10.0.0.0/8",
                  "port": "شماره‌ی پورت‌ها، مثلا 443, 80",
                  "rule_set": "tag یک rule-set از تب Rule sets"}
# preset ایران = direct؛ rule-setهای رسمی SagerNet (تایید شده با دانلود مستقیم؛ فقط با تایید کاربر اضافه می‌شن)
RULE_SET_PRESETS = {
    "Iran (direct)": {
        "rule_sets": [{"tag": "geoip-ir", "format": "binary",
                       "url": "https://raw.githubusercontent.com/SagerNet/sing-geoip/rule-set/geoip-ir.srs"},
                      {"tag": "geosite-category-ir", "format": "binary",
                       "url": "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite-category-ir.srs"}],
        "rules": [{"type": "rule_set", "value": "geosite-category-ir", "action": "direct"},
                  {"type": "rule_set", "value": "geoip-ir", "action": "direct"}]}}
ROUTING_EXPORT_KEYS = ("bypass_lan", "domain_strategy", "dns_remote", "dns_local", "rules", "rule_sets")


class ConfigError(ValueError):
    """کانفیگ ساخته نمی‌شه (اکانت نامعتبر/پشتیبانی نشده/نبودن اکانت)."""


class UnsupportedAccount(ConfigError):
    pass


def acct_tag(a):
    return "acct-" + str(a["id"])


# 7.8: گروه Auto (fastest) = outbound از نوع urltest. ref = "auto-<id>" (بدون ":" چون توی اسم فایل rule-set میاد)
GROUP_PREFIX = "auto-"
GROUP_DEFAULTS = {"url": "https://www.gstatic.com/generate_204", "interval_s": 180, "tolerance_ms": 50}


def group_ref(g):
    return GROUP_PREFIX + str(g["id"])


def find_group(data, ref):
    return next((g for g in data.get("groups") or [] if isinstance(g, dict) and g.get("id") and group_ref(g) == ref), None)


GROUP_POOL_MAX = 100


def ovpn_cap(data, members, alive_only=False):
    """سقف VG7: فقط سریع‌ترین سرورهای openvpn تا سقف در گروه می‌مانند."""
    def ms(a):
        return a.get("delay_ms") or 0
    ov = [a for a in members if a.get("protocol") == "openvpn" and (ms(a) > 0 or not alive_only)]
    ov.sort(key=lambda a: (ms(a) <= 0, ms(a)))
    keep = {a["id"] for a in ov[:ovpn_limit(data)]}
    return [a for a in members if a.get("protocol") != "openvpn" or a["id"] in keep]


def group_members(data, g):
    """members (لیست id) اگه پر باشه؛ وگرنه source (اسم ساب/گروه)؛ source خالی = همه‌ی اکانت‌ها."""
    accts = data.get("accounts") or []
    ids = g.get("members") or []
    if ids:
        ids = set(ids)
        return ovpn_cap(data, [a for a in accts if a["id"] in ids])
    src = g.get("source") or ""
    if not src:
        return ovpn_cap(data, accts, alive_only=True)     # VG6b: «همه» سرورهای VPN Gate تست‌شده و سالم را هم دارد
    subs = {s["id"]: s["name"] for s in data.get("subs") or []}
    return ovpn_cap(data, [a for a in accts if (subs.get(a.get("sub_id")) or a.get("group") or "") == src])


def group_mode(g):
    """9C.7: "failover" (primary + پشتیبان‌ها، selector) | "auto" (best ping، urltest؛ پیش‌فرض و فایل قدیمی)."""
    return "failover" if isinstance(g, dict) and g.get("mode") == "failover" else "auto"


def group_pool(data, g):
    """ids اعضای گروه؛ برای failover اکانت primary (اگر عضو باشد) اول می‌آید. گروه بزرگ = فقط GROUP_POOL_MAX تای بهتر."""
    members = group_members(data, g)
    ids = [a["id"] for a in members]
    if len(ids) > GROUP_POOL_MAX:           # هزاران outbound هسته را قفل می‌کند: سالم‌های سریع‌تر، بعد تست‌نشده
        def rank(a):
            d = a.get("delay_ms") or 0
            return (0, d) if d > 0 else (2 if a.get("last_test") else 1, 0)
        keep = {a["id"] for a in sorted(members, key=rank)[:GROUP_POOL_MAX]} | {g.get("primary")}
        ids = [i for i in ids if i in keep]
    p = g.get("primary")
    if p in ids:
        ids.remove(p)
        ids.insert(0, p)
    return ids


def group_outbound(g, member_tags, primary_tag=None):
    if group_mode(g) == "failover":      # سوییچ بدون ری‌استارت با Clash API (PUT /proxies/<group>)
        return {"type": "selector", "tag": group_ref(g), "outbounds": member_tags,
                "default": primary_tag if primary_tag in member_tags else member_tags[0],
                "interrupt_exist_connections": True}
    interval = min(1800, max(10, int(g.get("interval_s") or GROUP_DEFAULTS["interval_s"])))   # <= idle_timeout پیش‌فرض (30m)
    tol = min(10000, max(0, int(g.get("tolerance_ms", GROUP_DEFAULTS["tolerance_ms"]))))
    return {"type": "urltest", "tag": group_ref(g), "outbounds": member_tags, "url": g.get("url") or GROUP_DEFAULTS["url"],
            "interval": f"{interval}s", "tolerance": tol}


def _alpn_list(s):
    return [x for x in re.split(r"[,\s]+", s or "") if x]


def _regex_escape(s):
    return re.sub(r"([\\.+*?()|\[\]{}^$])", r"\\\1", s)


def exe_to_regex(path):
    """مسیر کامل یه exe -> regex بدون حساسیت به بزرگ/کوچیک (process_path_regex)."""
    return "(?i)^" + _regex_escape(path.replace("/", "\\")) + "$"


def dir_to_regex(d):
    """پوشه‌ی برنامه -> regex که هر چی زیرشه رو می‌گیره."""
    return "(?i)^" + _regex_escape(d.replace("/", "\\").rstrip("\\")) + r"\\.*"


def app_patterns(app):
    """لیست regex های process_path یه آیتم: paths (exe)، dirs (پوشه)، regex (خام)."""
    out = [exe_to_regex(p) for p in app.get("paths", []) if p]
    out += [dir_to_regex(d) for d in app.get("dirs", []) if d]
    out += [r for r in app.get("regex", []) if r]
    seen, res = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            res.append(x)
    return res


def _tls_block(a):
    if a["tls"] == "none":
        return None
    t = {"enabled": True}
    sni = a["sni"] or (a["host"] if a["network"] in ("ws", "httpupgrade", "h2") else "")
    if sni:
        t["server_name"] = sni
    if a["allowInsecure"]:
        t["insecure"] = True
    al = _alpn_list(a["alpn"])
    if al:
        t["alpn"] = al
    fp = str(a["fp"] or "").lower()          # مقدارهای خاص Xray (مثل unsafe) را sing-box ندارد
    if fp not in ("chrome", "firefox", "edge", "safari", "360", "qq", "ios", "android", "random", "randomized"):
        fp = ""
    if a["tls"] == "reality":
        if not a["pbk"]:
            raise UnsupportedAccount(fa_text('Reality without public key (pbk)'))
        t["utls"] = {"enabled": True, "fingerprint": fp or "chrome"}
        t["reality"] = {"enabled": True, "public_key": a["pbk"], "short_id": a["sid"]}
    elif fp:
        t["utls"] = {"enabled": True, "fingerprint": fp}
    return t


def _transport_block(a):
    net, host, path = a["network"], a["host"], a["path"]
    if net == "tcp":
        if a["headerType"] == "http":
            t = {"type": "http", "path": path or "/"}
            if host:
                t["host"] = [h.strip() for h in host.split(",") if h.strip()]
            return t
        return None
    if net == "ws":
        t = {"type": "ws", "path": path or "/"}
        m = re.search(r"[?&]ed=(\d+)", t["path"])
        if m:
            t["max_early_data"] = int(m.group(1))
            t["early_data_header_name"] = "Sec-WebSocket-Protocol"
            t["path"] = re.sub(r"[?&]ed=\d+", "", t["path"]) or "/"
        if host:
            t["headers"] = {"Host": host}
        return t
    if net == "grpc":
        return {"type": "grpc", "service_name": a["serviceName"] or path.strip("/")}
    if net == "h2":
        t = {"type": "http", "path": path or "/"}
        if host:
            t["host"] = [h.strip() for h in host.split(",") if h.strip()]
        return t
    if net == "httpupgrade":
        t = {"type": "httpupgrade", "path": path or "/"}
        if host:
            t["host"] = host
        return t
    if net == "quic":
        return {"type": "quic"}
    raise UnsupportedAccount(fa_text("transport '{0}' is not supported by the official sing-box core").format(net))


def account_to_outbound(a, tag=None):
    """اکانت -> (dict, kind) که kind = 'outbound' یا 'endpoint' (wireguard).
    اگه کاربر extra['outbound_json'] (dict خام با type) گذاشته باشه همون اولویت داره. غیرقابل ساخت = UnsupportedAccount."""
    tag = tag or acct_tag(a)
    raw = a["extra"].get("outbound_json")
    if isinstance(raw, dict) and raw.get("type"):
        o = dict(raw)
        o["tag"] = tag
        return o, ("endpoint" if o["type"] == "wireguard" else "outbound")
    p = a["protocol"]
    if p == "openvpn":                      # OV3: کلاینت داخلی sing-box
        conf = a["extra"].get("ovpn")
        if not conf:
            raise UnsupportedAccount(fa_text("The OpenVPN config is missing"))
        try:
            return ovpn_endpoint(conf, tag), "endpoint"
        except (ValueError, KeyError, TypeError) as e:
            raise UnsupportedAccount(str(e))
    if not a["address"] or not (0 < a["port"] < 65536):
        raise UnsupportedAccount(fa_text('Invalid address/port'))
    o = {"type": p, "tag": tag, "server": a["address"], "server_port": a["port"]}
    ex = a["extra"]
    if p in ("vmess", "vless", "trojan"):
        if p == "trojan" and not a["password"]:
            raise UnsupportedAccount(fa_text('trojan without password'))
        if p != "trojan" and not a["uuid"]:
            raise UnsupportedAccount(fa_text('{0} without UUID').format(p))
        if p == "vless" and ex.get("encryption"):
            raise UnsupportedAccount(fa_text('vless encryption (post-quantum) is not supported by the official core'))
        tr = _transport_block(a)
        if p == "vmess":
            o.update({"uuid": a["uuid"], "security": a["method"] or "auto", "alter_id": a["alterId"],
                      "packet_encoding": "xudp"})
        elif p == "vless":
            o.update({"uuid": a["uuid"], "packet_encoding": "xudp"})
            if a["flow"]:
                if not a["flow"].startswith("xtls-rprx-vision"):
                    FA_UI.setdefault("flow '{0}' is not supported by the sing-box core", "حالت جریان این اکانت ({0}) در هسته‌ی سینگ‌باکس پشتیبانی نمی‌شود")
                    raise UnsupportedAccount(fa_text("flow '{0}' is not supported by the sing-box core").format(a["flow"]))
                o["flow"] = "xtls-rprx-vision"       # پسوند -udp443 مخصوص Xray است؛ sing-box آن را رد می‌کند
        else:
            o["password"] = a["password"]
        tls = _tls_block(a)
        if tls:
            if ex.get("fragment") == "record":
                tls["record_fragment"] = True
            elif _truthy(ex.get("fragment")):
                tls["fragment"] = True
            o["tls"] = tls
        if tr:
            o["transport"] = tr
    elif p == "shadowsocks":
        if not a["method"] or not a["password"]:
            raise UnsupportedAccount(fa_text('shadowsocks without method/password'))
        o.update({"method": a["method"], "password": a["password"]})
    elif p == "hysteria2":
        o["password"] = a["password"]
        tls = _tls_block(dict(a, tls="tls" if a["tls"] == "none" else a["tls"])) or {"enabled": True}
        o["tls"] = tls
        if ex.get("obfs"):
            o["obfs"] = {"type": ex["obfs"], "password": ex.get("obfs-password", "")}
        if ex.get("mport"):
            o["server_ports"] = [x.strip().replace("-", ":") for x in str(ex["mport"]).split(",") if x.strip()]
        for k_ex, k_o in (("up", "up_mbps"), ("down", "down_mbps")):
            m = re.match(r"\s*(\d+)", str(ex.get(k_ex, "")))
            if m:
                o[k_o] = int(m.group(1))
    elif p == "tuic":
        if not a["uuid"]:
            raise UnsupportedAccount(fa_text('tuic without UUID'))
        o.update({"uuid": a["uuid"], "password": a["password"]})
        o["tls"] = _tls_block(dict(a, tls="tls" if a["tls"] == "none" else a["tls"])) or {"enabled": True}
        if ex.get("congestion_control"):
            o["congestion_control"] = ex["congestion_control"]
        if ex.get("udp_relay_mode"):
            o["udp_relay_mode"] = ex["udp_relay_mode"]
    elif p == "wireguard":
        if not ex.get("secretKey") or not ex.get("publicKey") or not ex.get("address"):
            raise UnsupportedAccount(fa_text('Incomplete wireguard (secretKey/publicKey/address)'))
        peer = {"address": a["address"], "port": a["port"], "public_key": ex["publicKey"],
                "allowed_ips": ["0.0.0.0/0", "::/0"]}
        if ex.get("presharedKey"):
            peer["pre_shared_key"] = ex["presharedKey"]
        if ex.get("reserved"):
            peer["reserved"] = ex["reserved"]
        ep = {"type": "wireguard", "tag": tag, "address": list(ex["address"]), "private_key": ex["secretKey"],
              "peers": [peer]}
        if ex.get("mtu"):
            ep["mtu"] = int(ex["mtu"])
        return ep, "endpoint"
    elif p == "socks":
        o["version"] = "5"
        if a["username"]:
            o.update({"username": a["username"], "password": a["password"]})
    elif p == "http":
        if a["username"]:
            o.update({"username": a["username"], "password": a["password"]})
        tls = _tls_block(a)
        if tls:
            o["tls"] = tls
    else:
        raise UnsupportedAccount(fa_text('Protocol {0} is not supported').format(p))
    # mux اختیاری (سرور هم باید sing-box mux داشته باشه؛ با flow=vision سازگار نیست)
    mux = str(ex.get("mux") or "").lower()
    if p in ("vmess", "vless", "trojan", "shadowsocks") and not a["flow"] and (mux in ("h2mux", "smux", "yamux") or _truthy(mux)):
        o["multiplex"] = {"enabled": True, "protocol": mux if mux in ("h2mux", "smux", "yamux") else "h2mux"}
    return o, "outbound"


def manual_proxy_outbound(mp):
    """D4: پروکسی دستی فعلی (Proxy settings: type/host/port/user/pass) -> outbound با تگ manual."""
    kind = (mp.get("type") or "socks5").lower()
    o = {"type": "http" if kind.startswith("http") else "socks", "tag": MANUAL_TAG, "server": mp["host"],
         "server_port": int(mp["port"])}
    if o["type"] == "socks":
        o["version"] = "5"
    if mp.get("user"):
        o.update({"username": mp["user"], "password": mp.get("pass", "")})
    return o


def dns_server_from_url(url, tag, detour=None, resolver="dns-local"):
    """'https://1.1.1.1/dns-query' | 'tls://host' | 'udp://ip' | 'tcp://ip' -> سرور DNS فرمت جدید."""
    u = urllib.parse.urlparse(url if "://" in url else "udp://" + url)
    kind = {"https": "https", "tls": "tls", "udp": "udp", "tcp": "tcp", "quic": "quic", "h3": "h3"}.get(u.scheme)
    if not kind or not u.hostname:
        raise ConfigError(fa_text('Invalid DNS: {0}').format(url))
    s = {"type": kind, "tag": tag, "server": u.hostname}
    if u.port:
        s["server_port"] = u.port
    if kind in ("https", "h3"):
        s["path"] = u.path or "/dns-query"
    if detour:
        s["detour"] = detour
    try:
        ipaddress.ip_address(u.hostname)
    except ValueError:
        s["domain_resolver"] = resolver
    return s


def _ruleset_obj(patterns, matchers=None):
    """محتوای فایل rule-set (source). با matchers: هر نوع مچر AND با process_path_regex (دو منطق OR بین نوع‌ها)."""
    pats = patterns or [NEVER_PATTERN]
    rules = []
    if not matchers:
        rules.append({"process_path_regex": pats})
    else:
        for k, vals in matchers.items():
            if vals:
                rules.append({"process_path_regex": pats, k: vals})
        if not rules:
            rules.append({"process_path_regex": [NEVER_PATTERN]})
    return {"version": RULESET_VERSION, "rules": rules}


def parse_direct_extra(text):
    """لیست استثناهای هر برنامه (IP / CIDR / دامنه / *.دامنه / :پورت / بازه‌ی پورت a-b) با کاما یا خط جدید
    -> dict matcherها: ip_cidr / domain / domain_suffix / port / port_range"""
    m = {"ip_cidr": [], "domain": [], "domain_suffix": [], "port": [], "port_range": []}
    items = text if isinstance(text, (list, tuple)) else re.split(r"[,\n;]+", text or "")
    for raw in items:
        s = str(raw).strip()
        if not s:
            continue
        if s.startswith(":") and s[1:].isdigit():
            m["port"].append(int(s[1:]))
            continue
        if re.fullmatch(r"\d{1,5}-\d{1,5}", s):
            m["port_range"].append(s.replace("-", ":"))
            continue
        try:
            m["ip_cidr"].append(str(ipaddress.ip_network(s, strict=False)))
            continue
        except ValueError:
            pass
        if s.startswith("*."):
            m["domain_suffix"].append(s[1:])
        elif s.startswith("."):
            m["domain_suffix"].append(s)
        elif re.fullmatch(r"[A-Za-z0-9._\-]+", s):
            m["domain"].append(s.lower())
    return {k: v for k, v in m.items() if v}


def _custom_rule_matcher(r):
    """یه قانون دلخواه routing -> dict مچر یا None (نامعتبر)."""
    k = CUSTOM_RULE_FIELDS.get(r.get("type"))
    vals = r.get("value")
    vals = [x.strip() for x in re.split(r"[,\n]+", vals) if x.strip()] if isinstance(vals, str) else list(vals or [])
    if not k or not vals:
        return None
    if k == "port":
        vals = [int(v) for v in vals if str(v).isdigit()]
        return {"port": vals} if vals else None
    return {k: vals}


def split_rule_values(v):
    """مقدار قانون (رشته با کاما/خط جدید یا لیست) -> لیست تمیز. همون منطق _custom_rule_matcher."""
    if isinstance(v, str):
        return [x.strip() for x in re.split(r"[,\n]+", v) if x.strip()]
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def validate_rule(r, rule_set_tags=None):
    """یه قانون دلخواه routing -> (قانون تمیز, None) یا (None, پیام خطا). rule_set_tags=None یعنی tag چک نشه."""
    if not isinstance(r, dict):
        return None, fa_text('Invalid rule')
    t = str(r.get("type", "")).strip()
    act = str(r.get("action", "proxy")).strip().lower()
    if t not in CUSTOM_RULE_FIELDS:
        return None, fa_text('Invalid rule type: {0}').format(t or fa_text('(empty)'))
    if act not in CUSTOM_RULE_ACTIONS:
        return None, fa_text('Invalid action: {0} (proxy / direct / block)').format(act)
    vals = split_rule_values(r.get("value"))
    if not vals:
        return None, fa_text('The value is empty')
    out = []
    for v in vals:
        if t == "ip_cidr":
            try:
                out.append(str(ipaddress.ip_network(v, strict=False)))
            except ValueError:
                return None, fa_text('Invalid IP/CIDR: {0}').format(v)
        elif t == "port":
            if not (v.isdigit() and 1 <= int(v) <= 65535):
                return None, fa_text('Invalid port: {0} (1 to 65535)').format(v)
            out.append(str(int(v)))
        elif t == "domain_regex":
            try:
                re.compile(v)
            except re.error as e:
                return None, fa_text('Invalid regex ({0}): {1}').format(v, e)
            out.append(v)
        elif t == "rule_set":
            if rule_set_tags is not None and v not in rule_set_tags:
                return None, fa_text('rule-set "{0}" is not defined (Rule sets tab)').format(v)
            out.append(v)
        else:                                                  # domain / domain_suffix / domain_keyword
            if re.search(r"\s", v) or len(v) > 253:
                return None, fa_text('Invalid domain/keyword: {0}').format(v)
            v = v.lower()
            if t == "domain_suffix":
                v = v[2:] if v.startswith("*.") else v.lstrip(".")
                if not v:
                    return None, fa_text('Domain suffix is empty')
            out.append(v)
    clean = {"type": t, "value": ", ".join(out), "action": act}
    scope = str(r.get("scope") or "tunneled").strip().lower()
    if scope not in RULE_SCOPES:
        return None, fa_text('Invalid rule scope: {0}').format(scope)
    if scope != "tunneled":                 # قانون قدیمی بدون این کلیدها می‌ماند
        clean["scope"] = scope
    if scope == "apps":                     # لیست خالی = قانون غیرفعال (حذف نمی‌شود و «کل سیستم» هم نمی‌شود)
        ids = r.get("apps")
        clean["apps"] = [str(x) for x in ids if str(x).strip()] if isinstance(ids, list) else []
    if scope == "account":                  # RA1: ترافیکِ همین اکانت‌ها (لیست خالی = غیرفعال)
        if act == "proxy":
            return None, fa_text('Account rules can only use block or direct')
        ids = r.get("accounts")
        clean["accounts"] = [str(x) for x in ids if str(x).strip()] if isinstance(ids, list) else []
    note = str(r.get("note", "")).strip()[:80]
    if note:
        clean["note"] = note
    return clean, None


def validate_rule_set(rs):
    """تعریف rule-set دلخواه (remote) -> (تمیز, None) یا (None, خطا). فقط https."""
    if not isinstance(rs, dict):
        return None, fa_text('Invalid rule-set')
    tag = str(rs.get("tag", "")).strip()
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,48}", tag):
        return None, fa_text('tag may only have letters/digits/_/./- (max 48)')
    if tag.startswith(("apps-", "extra-")):
        return None, fa_text('tag "{0}" is reserved').format(tag)
    url = str(rs.get("url", "")).strip()
    if not re.fullmatch(r"https://[^\s]+", url, re.I):
        return None, fa_text('URL must be https://')
    fmt = str(rs.get("format") or ("source" if url.lower().split("?")[0].endswith(".json") else "binary")).lower()
    if fmt not in RULE_SET_FORMATS:
        return None, fa_text('format must be binary or source')
    return {"tag": tag, "url": url, "format": fmt}, None


def validate_routing(r):
    """routing کامل -> (clean, errors). مورد نامعتبر حذف و علتش توی errors میاد؛ کلیدهای ناشناخته حفظ می‌شن."""
    r = dict(r or {})
    out = dict(r)
    errs = []
    out["bypass_lan"] = bool(r.get("bypass_lan", ROUTING_DEFAULTS["bypass_lan"]))
    ds = r.get("domain_strategy") or ""
    if ds not in DNS_STRATEGIES:
        errs.append(fa_text('Invalid domain strategy: {0}').format(ds))
        ds = ""
    out["domain_strategy"] = ds
    for key in ("dns_remote", "dns_local"):
        v = str(r.get(key) or ROUTING_DEFAULTS[key]).strip()
        if key == "dns_local" and v.lower() == "system":
            v = "system"
        else:
            try:
                if v.lower() == "system":
                    raise ConfigError(fa_text('"system" is allowed only for local DNS'))
                dns_server_from_url(v, "t")
            except ConfigError as e:
                errs.append(f"{key}: {e}")
                v = ROUTING_DEFAULTS[key]
        out[key] = v
    sets, tags = [], set()
    for i, rs in enumerate(r.get("rule_sets") or [], 1):
        c, e = validate_rule_set(rs)
        if e:
            errs.append(f"rule-set #{i}: {e}")
        elif c["tag"] in tags:
            errs.append(fa_text('rule-set #{0}: tag "{1}" is duplicated').format(i, c['tag']))
        else:
            tags.add(c["tag"])
            sets.append(c)
    out["rule_sets"] = sets
    rules = []
    for i, rule in enumerate(r.get("rules") or [], 1):
        c, e = validate_rule(rule, tags)
        if e:
            errs.append(f"rule #{i}: {e}")
        else:
            rules.append(c)
    out["rules"] = rules
    return out, errs


def routing_to_json(r):
    return json.dumps({"sm_routing": 1, **{k: r[k] for k in ROUTING_EXPORT_KEYS if k in r}}, ensure_ascii=False, indent=2)


def routing_from_json(text):
    """متن JSON (آبجکت خروجی خودمون یا فقط لیست قانون‌ها) -> dict خام برای validate_routing. ValueError با پیام واضح."""
    try:
        d = json.loads(text)
    except ValueError as e:
        raise ValueError(fa_text('Invalid JSON: {0}').format(e))
    if isinstance(d, list):
        d = {"rules": d}
    if not isinstance(d, dict):
        raise ValueError(fa_text('The JSON must be an object or a list of rules'))
    return {k: d[k] for k in ROUTING_EXPORT_KEYS if k in d}


