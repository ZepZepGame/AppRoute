# ---------------------------------------------------------------------------
# 7.6: Speed test (دانلود / آپلود از طریق HTTP proxy لوکال هسته‌ی تست؛ سلکتور proxy-select روی اکانت می‌ره)
# ---------------------------------------------------------------------------
class TestCancelled(Exception):
    pass


class _UpStop(Exception):
    pass


def proxy_opener(port):
    """opener که همه‌ی درخواست‌ها رو از HTTP proxy لوکال (mixed inbound هسته) رد می‌کنه."""
    p = f"http://127.0.0.1:{int(port)}"
    return urllib.request.build_opener(urllib.request.ProxyHandler({"http": p, "https": p}))


def speed_download(port, url, max_s, max_bytes, cancel=None, on_progress=None):
    """دانلود از طریق proxy لوکال تا max_s ثانیه یا max_bytes. زمان از رسیدن هدر شروع می‌شه (handshake/TLS حساب نمی‌شه).
    on_progress(bytes, secs) هر ~0.25s از همین thread. -> {mbps, bytes, secs}. خطا = OSError/CoreError، لغو = TestCancelled."""
    req = urllib.request.Request(url, headers={"User-Agent": SUB_UA, "Cache-Control": "no-cache", "Accept-Encoding": "identity"})
    total, last = 0, 0.0
    with proxy_opener(port).open(req, timeout=15) as r:
        t0 = time.perf_counter()
        while True:
            if cancel is not None and cancel.is_set():
                raise TestCancelled()
            chunk = r.read(65536)
            if not chunk:
                break
            total += len(chunk)
            el = time.perf_counter() - t0
            if on_progress and el - last >= 0.25:
                last = el
                on_progress(total, el)
            if el >= max_s or total >= max_bytes:
                break
    el = max(time.perf_counter() - t0, 0.05)
    if total <= 0:
        raise CoreError("no data received")
    return {"mbps": total * 8 / el / 1e6, "bytes": total, "secs": el}


class _UpBody:
    """بدنه‌ی آپلود (file-like): بایت تصادفی تا size یا max_s. وقتی زمان تموم شد با _UpStop قطع می‌کنه (سرور بدنه‌ی نصفه نمی‌خواد)."""

    def __init__(self, size, max_s, cancel=None, on_progress=None):
        self.size, self.max_s, self.cancel, self.on_progress = int(size), float(max_s), cancel, on_progress
        self.sent, self.t0, self.t1, self._last = 0, None, None, 0.0
        self.block = os.urandom(65536)

    def read(self, n=-1):
        now = time.perf_counter()
        if self.t0 is None:
            self.t0 = now
        self.t1 = now
        if self.cancel is not None and self.cancel.is_set():
            raise TestCancelled()
        if self.sent >= self.size:
            return b""
        el = now - self.t0
        if el >= self.max_s:
            raise _UpStop()
        n = len(self.block) if (n is None or n < 0) else min(int(n), len(self.block))
        n = max(1, min(n, self.size - self.sent))
        self.sent += n
        if self.on_progress and el - self._last >= 0.25:
            self._last = el
            self.on_progress(self.sent, el)
        return self.block[:n]

    def elapsed(self):
        return max((self.t1 or 0) - (self.t0 or 0), 0.05)


def speed_upload(port, url, size, max_s, cancel=None, on_progress=None):
    """آپلود از طریق proxy لوکال (تخمین: بایت‌های تحویل‌شده به سوکت / زمان؛ بافر کرنل کمی خوش‌بینانه‌ش می‌کنه).
    -> {mbps, bytes, secs}. اگه سرور قبل از ارسال بدنه ردش کنه خطاست."""
    body = _UpBody(size, max_s, cancel, on_progress)
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"User-Agent": SUB_UA, "Content-Length": str(int(size)),
                                          "Content-Type": "application/octet-stream"})
    done, t_end = False, None
    try:
        with proxy_opener(port).open(req, timeout=20) as r:
            r.read(2000)
        done, t_end = body.sent >= body.size, time.perf_counter()      # سرور بعد از گرفتن کل بدنه جواب داده: زمان دقیق (نه تخمین بافر)
    except _UpStop:
        pass                                                           # وقت تموم شد: تخمین از بایت‌های تحویل‌شده
    if body.sent <= 0:
        raise CoreError("no data sent")
    secs = max(t_end - body.t0, 0.05) if done else body.elapsed()
    return {"mbps": body.sent * 8 / secs / 1e6, "bytes": body.sent, "secs": secs}


def speed_fail_text(exc):
    """علت کوتاه شکست Speed test (برای وضعیت/لاگ)."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            return "Timeout"
        if "tunnel connection failed" in str(exc.reason).lower():
            return "Tunnel failed"
    if isinstance(exc, CoreError) and not isinstance(exc, UnsupportedAccount):
        return str(exc)[:40]
    return test_fail_text(exc)


# ---------------------------------------------------------------------------
# 7.7: Info test (IP خروجی / کشور / ISP + DNS سرور خروجی) از HTTP proxy لوکال هسته‌ی تست
# ---------------------------------------------------------------------------
def proxy_json(port, url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": SUB_UA, "Cache-Control": "no-cache", "Accept": "application/json"})
    with proxy_opener(port).open(req, timeout=timeout) as r:
        raw = r.read(65536)
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        raise CoreError("bad JSON")
    if not isinstance(data, dict):
        raise CoreError("bad JSON")
    return data


def parse_ip_info(data):
    """فرمت‌های ipwho.is / ipinfo.io / ip-api.com / ipapi.co -> {ip, country (کد), country_name, isp}."""
    if data.get("success") is False or data.get("status") == "fail" or data.get("error"):
        raise CoreError(str(data.get("message") or data.get("reason") or "API error")[:40])
    ip = str(data.get("ip") or data.get("query") or "").strip()
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        raise CoreError("no IP in response")
    conn = data.get("connection") if isinstance(data.get("connection"), dict) else {}
    name = str(data.get("country_name") or data.get("country") or "").strip()
    code = str(data.get("country_code") or data.get("countryCode") or "").strip()
    isp = str(conn.get("isp") or conn.get("org") or data.get("isp") or data.get("org") or "").strip()

    def num(*vals):
        for v in vals:
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            if -180 <= f <= 180:
                return f
        return None
    lat = lon = None
    loc = str(data.get("loc") or "")                                 # ipinfo.io: "lat,lon"
    if "," in loc:
        lat, lon = num(loc.split(",")[0]), num(loc.split(",")[1])
    lat = num(data.get("latitude"), data.get("lat")) if lat is None else lat
    lon = num(data.get("longitude"), data.get("lon")) if lon is None else lon
    if lat is None or lon is None or abs(lat) > 90:
        lat = lon = None
    return {"ip": ip, "country": (code or name)[:40], "country_name": name if len(name) > 2 else "", "isp": isp[:80],
            "lat": lat, "lon": lon}


def dns_verdict(country_name, geo):
    """geo مثل 'Netherlands - Google'. کشور متفاوت = هشدار (با DNSهای anycast الزاما نشت نیست)."""
    if not geo:
        return ""
    dns_country = geo.split(" - ")[0].strip()
    if not country_name or not dns_country:
        return geo
    return ("✓ " if dns_country.lower() == country_name.lower() else "≠ ") + geo


def info_lookup(port, url, check_dns=True, cancel=None):
    info = parse_ip_info(proxy_json(port, url))
    info["dns_info"] = ""
    if check_dns:
        if cancel is not None and cancel.is_set():
            raise TestCancelled()
        try:
            data = proxy_json(port, f"http://{uuid.uuid4().hex}.{DNS_CHECK_HOST}/json")
            dns = data.get("dns") if isinstance(data.get("dns"), dict) else {}
            info["dns_info"] = dns_verdict(info["country_name"], str(dns.get("geo") or "")[:80]) or "?"
        except (OSError, CoreError):
            info["dns_info"] = "?"            # تست DNS اختیاریه: شکستش IP/کشور رو خراب نمی‌کنه
    return info


# 7.10 / 7.11: کمکی‌های نمای اتصال‌ها و لاگ
LOG_RANK = {"debug": 0, "info": 1, "warn": 2, "error": 3}
_RE_LOG_LEVEL = re.compile(r"\b(TRACE|DEBUG|INFO|WARN|ERROR|FATAL|PANIC)\b")


def log_level_of(line):
    m = _RE_LOG_LEVEL.search(line)
    word = m.group(1) if m else "INFO"
    return {"TRACE": "debug", "DEBUG": "debug", "INFO": "info", "WARN": "warn"}.get(word, "error")


def fmt_bytes(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.2f} GB"


def conn_age(start, now=None):
    """start مثل 2026-12-17T10:00:00.123456789+03:30 -> مدت تا الان (H:MM:SS / M:SS)."""
    m = re.match(r"(\d+)-(\d+)-(\d+)T(\d+):(\d+):(\d+)(?:\.\d+)?(Z|[+-]\d\d:\d\d)?$", str(start or ""))
    if not m:
        return ""
    t = calendar.timegm(tuple(int(x) for x in m.groups()[:6]) + (0, 0, 0))
    z = m.group(7)
    if z and z != "Z":
        t -= (1 if z[0] == "+" else -1) * (int(z[1:3]) * 3600 + int(z[4:6]) * 60)
    sec = max(0, int((now or time.time()) - t))
    h, rem = divmod(sec, 3600)
    return f"{h}:{rem // 60:02d}:{rem % 60:02d}" if h else f"{rem // 60}:{rem % 60:02d}"


# ---------- فاز 9T (T1): Diagnose tunnel + تست end-to-end واقعی ----------
# چرا: Delay/Ping فقط خود outbound رو از راه هسته می‌سنجه؛ مسیر TUN و DNS و قانون‌های برنامه رو نه.
DIAG_FILE = os.path.join(LOGS_DIR, "tunnel_diag.txt")
CF_TRACE = "https://1.1.1.1/cdn-cgi/trace"                 # IP ثابت: بدون DNS
NAME_PROBE = "https://cp.cloudflare.com/generate_204"      # با اسم: DNS هم لازمه


def direct_opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def parse_cf_trace(text):
    d = {}
    for line in str(text or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return d


def http_probe(opener, url, timeout=8):
    """-> (ok, توضیح کوتاه، بدنه‌ی کوتاه). هیچ‌وقت exception نمی‌ده."""
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AppRoute-diag"})
        with opener.open(req, timeout=timeout) as r:
            body = r.read(2048).decode("utf-8", "replace")
            return r.status in (200, 204), f"HTTP {r.status} {int((time.perf_counter() - t0) * 1000)}ms", body
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}", ""
    except Exception as e:
        return False, f"{type(e).__name__}: {mask_secret(str(e))[:120]}", ""


def tunnel_e2e_check(mixed_port, probe=http_probe):
    """T1.4: تست واقعی -> [(status, key, text)] با کلیدهای proxy_ip / proxy_name / tun_ip / tun_name.
    proxy_*: از mixed-in هسته (اکانت انتخاب‌شده)؛ tun_*: از خود این پروسس (برنامه‌ی «ناشناس»: بدون پروکسی، از TUN)."""
    po, do = proxy_opener(mixed_port), direct_opener()
    res = []
    for key, opener, url, label in (
            ("proxy_ip", po, CF_TRACE, "Via account, IP literal (no DNS)"),
            ("proxy_name", po, NAME_PROBE, "Via account, by name (remote DNS)"),
            ("tun_ip", do, CF_TRACE, "Through TUN, IP literal (this app = unlisted)"),
            ("tun_name", do, NAME_PROBE, "Through TUN, by name (system DNS)")):
        ok, why, body = probe(opener, url)
        tr = parse_cf_trace(body) if ok else {}
        extra = f"  exit={tr.get('ip', '?')} {tr.get('loc', '')}" if tr.get("ip") else ""
        res.append((ok, key, f"{label}: {why}{extra}"))
    return res


def _conn_start_ts(start):
    m = re.match(r"(\d+)-(\d+)-(\d+)T(\d+):(\d+):(\d+)(?:\.\d+)?(Z|[+-]\d\d:\d\d)?$", str(start or ""))
    if not m:
        return None
    t = calendar.timegm(tuple(int(x) for x in m.groups()[:6]) + (0, 0, 0))
    z = m.group(7)
    if z and z != "Z":
        t -= (1 if z[0] == "+" else -1) * (int(z[1:3]) * 3600 + int(z[4:6]) * 60)
    return t


def stalled_conns(conns, entries, owned, now=None, min_age=8):
    """اتصال‌های این برنامه که از تونل می‌رن ولی بعد از min_age ثانیه هیچ بایتی دانلود نکردن. -> (stalled, total)"""
    n = tot = 0
    for c in conns or []:
        meta = c.get("metadata") or {}
        path = str(meta.get("processPath") or "")
        if not path or not (path_match(entries, path) or os.path.normcase(path) in owned):
            continue
        if not any(str(t).startswith("acct-") or t == MANUAL_TAG for t in (c.get("chains") or [])):
            continue
        tot += 1
        ts = _conn_start_ts(c.get("start"))
        if ts and (now or time.time()) - ts >= min_age and int(c.get("download") or 0) == 0:
            n += 1
    return n, tot


def tunnel_diag_run(env):
    """blocking؛ توی thread صدا بزن. env (همه اختیاری جز core_state): admin, core_ver, core_state, last_error, wintun,
    lockdown, tun_probe()->(ok,txt), firewall()->[(st,txt)], clash, tag, mixed_port, probe, resolve()->(ok,txt),
    apps=[(name, entries, owned)], ring=[خطوط لاگ هسته], cfg_check()->(ok,txt). -> [(status, key, text)]"""
    out = []

    def add(st, key, text):
        out.append((st, key, text))
    add(None, "env", f"Admin={env.get('admin')}  core={env.get('core_ver') or '?'}  state={env.get('core_state')}  "
                     f"wintun.dll={'yes' if env.get('wintun') else 'no'}  lockdown={'ON' if env.get('lockdown') else 'OFF'}")
    running = env.get("core_state") == "running"
    add(running, "core", "Core process is running" if running else
        f"Core is NOT running ({env.get('core_state')}) {mask_secret(str(env.get('last_error') or ''))[:150]}")
    if not running:
        return out
    if env.get("tun_probe"):
        ok, txt = env["tun_probe"]()
        add(ok, "tun", txt)
    if env.get("firewall"):
        for st, txt in env["firewall"]():
            add(st, "fw", txt)
    clash, tag = env.get("clash"), env.get("tag")
    if clash and tag:
        try:
            ms = clash.delay(tag)
            add(ms > 0, "delay", f"Account outbound delay ({tag}): {ms} ms  (this only tests the outbound itself)")
        except CoreError as e:
            add(False, "delay", f"Account outbound delay ({tag}): {mask_secret(str(e))[:150]}")
    else:
        add(None, "delay", "No account outbound to test (proxy-select = direct)")
    out += tunnel_e2e_check(env.get("mixed_port") or 0, env.get("probe") or http_probe)
    if env.get("resolve"):
        ok, txt = env["resolve"]()
        add(ok, "dns", txt)
    conns = []
    if clash:
        try:
            conns = clash.connections().get("connections") or []
        except CoreError as e:
            add(None, "conns", f"/connections failed: {mask_secret(str(e))[:100]}")
    for name, ents, owned in env.get("apps") or []:
        rows, cnt = classify_tunnel_conns(conns, ents, owned)
        st_n, st_tot = stalled_conns(conns, ents, owned)
        bad = bool(cnt["leak"]) or (st_tot > 0 and st_n >= max(1, st_tot // 2))
        add(False if bad else (True if rows else None), "app",
            f"Program '{name}': connections={len(rows)} tunnel={cnt['tunnel']} local={cnt['local']} "
            f"LEAK={cnt['leak']} blocked={cnt['blocked']} stalled(no download)={st_n}/{st_tot}")
    errs = [ln for ln in (env.get("ring") or []) if log_level_of(ln) in ("warn", "error")][-12:]
    if errs:
        add(None, "log", "Core warnings/errors (last 12):\n" + "\n".join(mask_secret(x)[:300] for x in errs))
    if env.get("cfg_check"):
        ok, txt = env["cfg_check"]()
        add(ok, "cfg", txt)
    return out


def tunnel_diag_verdict(results):
    """اولین لایه‌ی شکست‌خورده -> توضیح فارسی. (R9: فقط علت‌هایی که از خود تست‌ها نتیجه می‌شن.)"""
    st = {}
    for s, k, _t in results:
        st[k] = s if k not in st or s is False else st[k]
    if st.get("core") is False:
        return fa_text("The core is off: it normally starts only while a tunneled program is Running (or Lockdown/Guard is on). First Start a tunneled program.")
    if st.get("tun") is False:
        return fa_text("The TUN interface or its route is missing: check Administrator, wintun.dll next to sing-box.exe, an address clash on 172.19.0.0/30 with another VPN/network, and the core log.")
    if st.get("fw") is False:
        return fa_text("The firewall or an Allow rule is incomplete: the SMLockdown rules (core/TUN) or the Block policy are wrong; run Tools > Lockdown > Restore internet and turn it on again.")
    if st.get("delay") is False:
        return fa_text("The account itself does not answer the core (server/protocol/key). This is not a tunnel problem: change the account or check its settings.")
    if st.get("proxy_ip") is False:
        return fa_text("Delay passes but no data goes through the account (handshake opens, real traffic does not): check protocol/Reality/SNI/server or filtering of this account.")
    if st.get("proxy_name") is False:
        return fa_text("The account works by IP but not by domain name: the account's remote DNS (dns_remote in Routing & DNS) is not working.")
    if st.get("tun_ip") is False:
        return fa_text("The account works but normal traffic does not pass through TUN: check auto_route/strict_route, a clash with another VPN or system proxy, or the firewall (MTU/stack are in Core settings).")
    if st.get("tun_name") is False:
        return fa_text("It works by IP but not by domain name: DNS through TUN is not working (hijack-dns / dns-local / firewall).")
    if st.get("dns") is False:
        return fa_text("Domain name resolution fails on this system (no answer, or a virtual/private address).")
    if st.get("app") is False:
        return fa_text("Connections of a listed program either leak directly or reach the tunnel but download nothing: the account's path to those destinations has a problem.")
    if st.get("cfg") is False:
        return fa_text("The core config failed sing-box check; details are at the bottom of the report.")
    if "app" in st and st["app"] is None:
        return fa_text("All tunnel layers are healthy but the listed program has no connection: it was not matched (exe path/regex), used no network, or uses its own proxy/QUIC.")
    return fa_text("All tested layers are healthy. If the program still has no internet, the cause is inside the program (its own proxy, QUIC/UDP, or a dependency on Windows services).")


def tunnel_diag_report(results):
    mark = {True: "PASS", False: "FAIL", None: "INFO"}
    lines = [f"[{fa_text(mark[s])}] {t}" for s, _k, t in results]
    return lines, sum(1 for s, _k, _t in results if s is False)


