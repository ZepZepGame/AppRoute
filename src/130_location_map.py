# ---------- فاز 9T (T2): لوکیشن اکانت‌ها (مخفف کشور + مختصات برای نقشه) ----------
# کد کشور -> (نام، عرض، طول) مرکز تقریبی کشور (فقط برای نقشه؛ وقتی IP خروج مختصات واقعی داشت همان استفاده می‌شه).
_CC_DATA = (
    "AD:Andorra:42.5:1.5|AE:United Arab Emirates:24.3:54.4|AF:Afghanistan:33.9:67.7|AL:Albania:41.2:20.2|"
    "AM:Armenia:40.1:45.0|AR:Argentina:-34.6:-64.0|AT:Austria:47.5:14.5|AU:Australia:-25.7:134.5|"
    "AZ:Azerbaijan:40.4:47.7|BA:Bosnia and Herzegovina:44.2:17.8|BD:Bangladesh:23.7:90.4|BE:Belgium:50.6:4.7|"
    "BG:Bulgaria:42.7:25.5|BH:Bahrain:26.0:50.5|BR:Brazil:-10.8:-52.9|BY:Belarus:53.7:27.9|CA:Canada:56.1:-106.3|"
    "CH:Switzerland:46.8:8.2|CL:Chile:-35.7:-71.5|CN:China:35.9:104.2|CO:Colombia:4.6:-74.3|CR:Costa Rica:9.7:-83.8|"
    "CY:Cyprus:35.1:33.4|CZ:Czechia:49.8:15.5|DE:Germany:51.2:10.4|DK:Denmark:56.3:9.5|DZ:Algeria:28.0:1.7|"
    "EC:Ecuador:-1.8:-78.2|EE:Estonia:58.6:25.0|EG:Egypt:26.8:30.8|ES:Spain:40.5:-3.7|FI:Finland:61.9:25.7|"
    "FR:France:46.2:2.2|GB:United Kingdom:54.0:-2.0|GE:Georgia:42.3:43.4|GR:Greece:39.1:21.8|HK:Hong Kong:22.3:114.2|"
    "HR:Croatia:45.1:15.2|HU:Hungary:47.2:19.5|ID:Indonesia:-0.8:113.9|IE:Ireland:53.4:-8.2|IL:Israel:31.0:34.9|"
    "IN:India:20.6:79.0|IQ:Iraq:33.2:43.7|IR:Iran:32.4:53.7|IS:Iceland:64.9:-19.0|IT:Italy:41.9:12.6|"
    "JO:Jordan:30.6:36.2|JP:Japan:36.2:138.3|KE:Kenya:0.0:37.9|KG:Kyrgyzstan:41.2:74.8|KH:Cambodia:12.6:105.0|"
    "KR:South Korea:35.9:127.8|KW:Kuwait:29.3:47.5|KZ:Kazakhstan:48.0:66.9|LB:Lebanon:33.9:35.9|"
    "LI:Liechtenstein:47.2:9.6|LT:Lithuania:55.2:23.9|LU:Luxembourg:49.8:6.1|LV:Latvia:56.9:24.6|"
    "MA:Morocco:31.8:-7.1|MD:Moldova:47.4:28.4|ME:Montenegro:42.7:19.4|MK:North Macedonia:41.6:21.7|"
    "MX:Mexico:23.6:-102.6|MY:Malaysia:4.2:102.0|NG:Nigeria:9.1:8.7|NL:Netherlands:52.1:5.3|NO:Norway:60.5:8.5|"
    "NP:Nepal:28.4:84.1|NZ:New Zealand:-40.9:174.9|OM:Oman:21.5:55.9|PA:Panama:8.5:-80.8|PE:Peru:-9.2:-75.0|"
    "PH:Philippines:12.9:121.8|PK:Pakistan:30.4:69.3|PL:Poland:51.9:19.1|PT:Portugal:39.4:-8.2|QA:Qatar:25.4:51.2|"
    "RO:Romania:45.9:25.0|RS:Serbia:44.0:21.0|RU:Russia:61.5:105.3|SA:Saudi Arabia:23.9:45.1|SE:Sweden:60.1:18.6|"
    "SG:Singapore:1.35:103.8|SI:Slovenia:46.2:15.0|SK:Slovakia:48.7:19.7|TH:Thailand:15.9:101.0|"
    "TJ:Tajikistan:38.9:71.3|TM:Turkmenistan:39.0:59.6|TN:Tunisia:33.9:9.5|TR:Turkey:39.0:35.2|TW:Taiwan:23.7:121.0|"
    "UA:Ukraine:48.4:31.2|US:United States:39.8:-98.6|UY:Uruguay:-32.5:-55.8|UZ:Uzbekistan:41.4:64.6|"
    "VE:Venezuela:6.4:-66.6|VN:Vietnam:14.1:108.3|ZA:South Africa:-30.6:22.9")
COUNTRIES = {}
for _e in _CC_DATA.split("|"):
    _cc, _nm, _la, _lo = _e.split(":")
    COUNTRIES[_cc] = (_nm, float(_la), float(_lo))
_ALIAS_EXTRA = {
    "usa": "US", "america": "US", "uk": "GB", "england": "GB", "britain": "GB", "uae": "AE", "emirates": "AE",
    "holland": "NL", "turkiye": "TR", "t\u00fcrkiye": "TR", "korea": "KR", "czech republic": "CZ", "deutschland": "DE",
    "\u0622\u0644\u0645\u0627\u0646": "DE", "\u0647\u0644\u0646\u062f": "NL", "\u0622\u0645\u0631\u06cc\u06a9\u0627": "US", "\u062a\u0631\u06a9\u06cc\u0647": "TR", "\u0641\u0631\u0627\u0646\u0633\u0647": "FR",
    "\u0627\u0646\u06af\u0644\u06cc\u0633": "GB", "\u0628\u0631\u06cc\u062a\u0627\u0646\u06cc\u0627": "GB", "\u06a9\u0627\u0646\u0627\u062f\u0627": "CA", "\u0633\u0648\u0626\u062f": "SE", "\u0641\u0646\u0644\u0627\u0646\u062f": "FI",
    "\u0698\u0627\u067e\u0646": "JP", "\u0633\u0646\u06af\u0627\u067e\u0648\u0631": "SG", "\u0627\u0645\u0627\u0631\u0627\u062a": "AE", "\u0627\u06cc\u0631\u0627\u0646": "IR", "\u0631\u0648\u0633\u06cc\u0647": "RU",
    "\u0627\u06cc\u062a\u0627\u0644\u06cc\u0627": "IT", "\u0627\u0633\u067e\u0627\u0646\u06cc\u0627": "ES", "\u0647\u0646\u06af \u06a9\u0646\u06af": "HK", "\u0633\u0648\u0626\u06cc\u0633": "CH", "\u0644\u0647\u0633\u062a\u0627\u0646": "PL",
    "\u0627\u0648\u06a9\u0631\u0627\u06cc\u0646": "UA", "\u0631\u0648\u0645\u0627\u0646\u06cc": "RO", "\u0627\u0633\u062a\u0631\u0627\u0644\u06cc\u0627": "AU", "\u0647\u0646\u062f": "IN", "\u0627\u0631\u0645\u0646\u0633\u062a\u0627\u0646": "AM"}
COUNTRY_ALIASES = sorted(
    [(v[0].lower(), k) for k, v in COUNTRIES.items()] + list(_ALIAS_EXTRA.items()), key=lambda x: -len(x[0]))
GEO_HOST = "ipwho.is"

# T3.1: مرز کشورها برای Tunnel > Map. منبع: Natural Earth 110m (دامنه‌ی عمومی) از بسته‌ی world-atlas 2.0.2 (ISC)؛
# ساده‌شده (Douglas-Peucker، 0.4 درجه) و برش‌خورده در خط تاریخ. قالب: varint(تعداد نقطه) + جفت (dx,dy) zigzag با دقت 0.1 درجه؛ zlib+base64.
WORLD_SHA = "91edb83888d26aba"
WORLD_BLOB = (
    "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"
)


def world_rings(path=None):
    """T3.1: -> [[[lon, lat], ...], ...]. sm_data/world.json (اگر کاربر گذاشته باشد) اولویت دارد، بعد بلوب داخل کد. خطا = []."""
    if path:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and data:
                return data
        except (OSError, ValueError):
            pass
    try:
        blob = "".join(WORLD_BLOB)
        if hashlib.sha256(blob.encode("ascii")).hexdigest()[:16] != WORLD_SHA:
            return []
        raw = zlib.decompress(base64.b64decode(blob))
    except (ValueError, zlib.error):
        return []
    pos, rings = 0, []

    def rd():
        nonlocal pos
        n = shift = 0
        while True:
            c = raw[pos]
            pos += 1
            n |= (c & 0x7F) << shift
            if not c & 0x80:
                return n
            shift += 7
    try:
        while pos < len(raw):
            cnt, x, y, ring = rd(), 0, 0, []
            for _ in range(cnt):
                dx, dy = rd(), rd()
                x += (dx >> 1) ^ -(dx & 1)
                y += (dy >> 1) ^ -(dy & 1)
                ring.append([x / 10, y / 10])
            rings.append(ring)
    except IndexError:
        return []
    return rings


_CC_CACHE = {}


def cc_from_name(name):
    """نتیجه‌ی حدس کشور کش می‌شود (با هزاران اکانت، تکرار regex جدول را قفل می‌کرد)."""
    try:
        return _CC_CACHE[name]
    except KeyError:
        if len(_CC_CACHE) > 100000:
            _CC_CACHE.clear()
        cc = _CC_CACHE[name] = _cc_guess(name)
        return cc


def _cc_guess(name):
    """حدس کشور از نام اکانت: پرچم ایموجی، نام کشور (انگلیسی/فارسی)، یا مخفف دوحرفی بزرگ (DE). نامعلوم = ""."""
    s = str(name or "")
    for f in re.findall("[\U0001F1E6-\U0001F1FF]{2}", s):
        cc = "".join(chr(ord(c) - 0x1F1E6 + 65) for c in f)
        if cc in COUNTRIES:
            return cc
    low = s.lower()
    for alias, cc in COUNTRY_ALIASES:
        if alias.isascii():
            if re.search(r"(?<![a-z])" + re.escape(alias) + r"(?![a-z])", low):
                return cc
        elif alias in s:
            return cc
    for tok in re.findall(r"(?<![A-Za-z])[A-Z]{2}(?![A-Za-z])", s):
        if tok in COUNTRIES:
            return tok
    return ""


def account_geo(a):
    """-> {cc, lat, lon, src} یا None. اولویت: manual > exit (تست Info) > server (Detect) > name (حدس از نام)."""
    g = a.get("geo") if isinstance(a.get("geo"), dict) else {}

    def fill(cc, src, lat=None, lon=None):
        info = COUNTRIES[cc]
        return {"cc": cc, "lat": info[1] if lat is None else lat, "lon": info[2] if lon is None else lon, "src": src}
    gcc = str(g.get("cc") or "").upper()
    # OH7: نام منطقه‌ی Opera (EU/AS/AM) کد کشور نیست؛ فقط دستی یا نتیجه‌ی تست خروجی معتبر است
    if (a.get("protocol") == "opera" and not a.get("country")
            and g.get("src") not in ("manual", "exit")):
        return None
    if gcc in COUNTRIES and g.get("src") == "manual":
        return fill(gcc, "manual", g.get("lat"), g.get("lon"))
    country = str(a.get("country") or "").strip().upper()
    if gcc in COUNTRIES and g.get("src") == "exit":
        return fill(gcc, "exit", g.get("lat"), g.get("lon"))
    if country in COUNTRIES:
        same = gcc == country
        return fill(country, "exit", g.get("lat") if same else None, g.get("lon") if same else None)
    if gcc in COUNTRIES and g.get("src") == "server":
        return fill(gcc, "server", g.get("lat"), g.get("lon"))
    cc = cc_from_name(a.get("name"))
    return fill(cc, "name") if cc else None


def _geo_fetch(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": SUB_UA, "Accept": "application/json"})
    with direct_opener().open(req, timeout=timeout) as r:
        raw = r.read(65536)
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        raise CoreError("bad JSON")
    if not isinstance(data, dict):
        raise CoreError("bad JSON")
    return data


def geo_lookup_server(host, timeout=8, fetch=None):
    """کشور/مختصات IP سرور اکانت (مستقیم، نه از تونل). آدرس سرور به سرویس بیرونی می‌ره -> فقط با تایید کاربر.
    خطا: OSError / CoreError / ValueError."""
    try:
        ip = str(ipaddress.ip_address(host))
    except ValueError:
        ip = socket.gethostbyname(host)
    if ipaddress.ip_address(ip).is_private or ipaddress.ip_address(ip).is_loopback:
        raise ValueError("private address")
    info = parse_ip_info((fetch or _geo_fetch)(f"https://{GEO_HOST}/{ip}", timeout))
    cc = info["country"].upper()
    if cc not in COUNTRIES:
        raise ValueError("unknown country")
    return {"cc": cc, "lat": info.get("lat"), "lon": info.get("lon"), "src": "server", "ts": int(time.time())}


# ---------- P4: موقعیت/IP واقعی خود سیستم روی نقشه (خروجی مستقیم، نه تونل) ----------
GEO_ME_TTL = 6 * 3600


def geo_me_path(lockdown, core_running, tunnel_all):
    """آیا این پروسس الان مسیر مستقیم (IP واقعی) دارد؟ -> (ok, پیام فارسی). بدون مسیر، نتیجه‌ی غلط (IP تونل) نشان نمی‌دهیم."""
    if tunnel_all and core_running:
        return False, fa_text('Tunnel entire system is on; there is no direct path to detect the real IP.')
    if lockdown and not core_running:
        return False, fa_text('Lockdown is on and the core is off; the direct path is blocked.')
    return True, ""


def ip_mask(ip):
    """IP کامل نباید روی دیسک/لاگ برود: 1.2.3.4 -> 1.2.x.x ؛ IPv6 -> دو گروه اول."""
    try:
        a = ipaddress.ip_address(str(ip))
    except ValueError:
        return ""
    if a.version == 4:
        p = str(a).split(".")
        return f"{p[0]}.{p[1]}.x.x"
    return ":".join(a.exploded.split(":")[:2]) + "::x"


def geo_me_parse(data, now=None):
    """پاسخ ipwho.is (بدون IP در URL) -> {cc, lat, lon, city, ip_mask, src, ts, ip}. «ip» فقط در حافظه می‌ماند.
    خطا: CoreError / ValueError."""
    info = parse_ip_info(data)
    ip = info["ip"]
    a = ipaddress.ip_address(ip)
    if a.is_private or a.is_loopback or a.is_link_local:
        raise ValueError("private address")
    cc = info["country"].upper()
    if cc not in COUNTRIES:
        raise ValueError("unknown country")
    lat, lon = info.get("lat"), info.get("lon")
    if lat is None or lon is None:
        lat, lon = COUNTRIES[cc][1], COUNTRIES[cc][2]
    city = str(data.get("city") or "").strip()[:60]
    return {"cc": cc, "lat": lat, "lon": lon, "city": city, "ip_mask": ip_mask(ip), "src": "me",
            "ts": int(now or time.time()), "ip": ip}


def geo_me_detect(fetch=None, timeout=8, now=None):
    """مستقیم (بدون پروکسی) از سرویس GEO_HOST می‌پرسد «من کجا هستم». فقط با رضایت کاربر صدا زده می‌شود."""
    return geo_me_parse((fetch or _geo_fetch)(f"https://{GEO_HOST}/", timeout), now)


def geo_me_fresh(cache, now, ttl=GEO_ME_TTL):
    try:
        return bool(cache) and cache.get("cc") in COUNTRIES and 0 <= now - float(cache.get("ts") or 0) < ttl
    except (TypeError, ValueError, AttributeError):
        return False


def geo_me_point(cache):
    """-> (lat, lon) یا None."""
    try:
        if cache and cache.get("cc") in COUNTRIES:
            lat, lon = cache.get("lat"), cache.get("lon")
            if lat is None or lon is None:
                return COUNTRIES[cache["cc"]][1], COUNTRIES[cache["cc"]][2]
            return float(lat), float(lon)
    except (TypeError, ValueError, AttributeError):
        pass
    return None


LOG_LEVELS = ("debug", "info", "warn", "error")
TUN_STACKS = ("mixed", "system", "gvisor")


def validate_core_settings(v):
    """مقدارهای فرم Core settings -> (dict تمیز, "") یا (None, پیام خطا)."""
    out = dict(v)
    for key, lo, hi, zero in (("tun_mtu", 576, 65535, False), ("clash_port", 1024, 65535, True),
                              ("mixed_port", 1024, 65535, True), ("max_restarts", 1, 100, False)):
        s = str(v.get(key, "")).strip()
        if zero and s in ("", "0"):
            out[key] = 0
            continue
        if not s.isdecimal() or not lo <= int(s) <= hi:
            return None, fa_text('{0}: a number from {1} to {2}').format(key, lo, hi) + (fa_text(' (or 0 = random)') if zero else "")
        out[key] = int(s)
    if out["clash_port"] and out["clash_port"] == out["mixed_port"]:
        return None, fa_text('clash_port and mixed_port must differ.')
    out["mirror"] = str(v.get("mirror", "")).strip()
    if out["mirror"] and not out["mirror"].lower().startswith("https://"):
        return None, fa_text('mirror must start with https://.')
    for key, allowed in (("log_level", LOG_LEVELS), ("tun_stack", TUN_STACKS), ("ks_mode", ("block", "kill"))):
        if out.get(key) not in allowed:
            return None, fa_text('{0}: invalid value').format(key)
    return out, ""


class History:
    """9C.4: Undo/Redo لیست (افزودن/حذف/ویرایش متن). مسیر تونل و قفل و تایمرها برنمی‌گردند."""
    KEYS = ("name", "target", "start_in", "notes", "tags", "icon")

    def __init__(self, limit=50):
        self.undo, self.redo, self.snap, self.limit = [], [], None, limit

    def sig(self, items):
        return json.dumps(sorted([i["id"]] + [i.get(k) for k in self.KEYS] for i in items), ensure_ascii=False)

    def record(self, items):
        if self.snap is not None and self.sig(items) != self.sig(self.snap):
            self.undo = (self.undo + [self.snap])[-self.limit:]
            self.redo = []
        self.snap = [json.loads(json.dumps(i)) for i in items]

    def plan(self, items, back):
        """(لیست جدید، حذف‌شونده‌ها، برگشته‌ها) یا None؛ چیزی را تغییر نمی‌دهد."""
        src = self.undo if back else self.redo
        if not src:
            return None
        old = {i["id"]: i for i in src[-1]}
        new = [i for i in items if i["id"] in old]
        have = {i["id"] for i in new}
        added = []
        for pos, i in enumerate(src[-1]):
            if i["id"] not in have:
                added.append(json.loads(json.dumps(i)))
                new.insert(pos, added[-1])
        return new, [i for i in items if i["id"] not in old], added

    def commit(self, new, back):
        src, dst = (self.undo, self.redo) if back else (self.redo, self.undo)
        old = {i["id"]: i for i in src.pop()}
        dst.append(self.snap)
        for i in new:
            i.update({k: old[i["id"]][k] for k in self.KEYS if k in old[i["id"]]})
        self.snap = [json.loads(json.dumps(i)) for i in new]


def normalize_item(it):
    """نرمال‌سازی یک آیتم برنامه (لود فایل، Import، Restore): فیلد جدید با setdefault؛ dict درجا اصلاح می‌شود."""
    it.setdefault("id", uuid.uuid4().hex)
    it.setdefault("name", "")
    it.setdefault("target", "")
    it.setdefault("start_in", "")
    it.setdefault("process", "")
    it.setdefault("notes", "")
    it.setdefault("cooldown_until", 0)
    it.setdefault("cooldown_total", 0)
    it.setdefault("strict", False)
    it.setdefault("lock_paths", [])
    it.setdefault("run_start", 0)
    it.setdefault("run_manual", False)
    it.setdefault("proxy", "")
    it.setdefault("fw", False)
    if not isinstance(it.setdefault("px_paths", []), list):
        it["px_paths"] = []
    if not isinstance(it.setdefault("px_ignore", []), list):      # X2: exeهای فرزندی که با Release از تونل این آیتم جدا شده‌اند
        it["px_ignore"] = []
    if it["proxy"] not in ("", "on", "off"):
        it["proxy"] = ""
    it.setdefault("tunnel", "")          # "" پیش‌فرض سراسری | id اکانت | "manual" | "off"
    it.setdefault("local_direct", True)
    it["also_proxy"] = bool(it.get("also_proxy", False))        # U28: علاوه بر تونل، پروکسی اختصاصی هم بده
    it.setdefault("direct_extra", "")
    if not isinstance(it.setdefault("icon", ""), str):   # 9B.4: "" = خودکار
        it["icon"] = ""
    if not isinstance(it.setdefault("tags", []), list):   # 9C.4
        it["tags"] = []
    it["tags"] = [str(t) for t in it["tags"]]
    if not isinstance(it.setdefault("hotkey", ""), str):    # 9C.9: Hotkey هر برنامه ("" = ندارد)
        it["hotkey"] = ""
    for k in ("added", "last_run"):                     # M2.1: زمان افزودن / آخرین Start
        if not isinstance(it.setdefault(k, 0), (int, float)):
            it[k] = 0
    if "special" in it and not isinstance(it["special"], dict):   # M4: شورتکات خاص
        it.pop("special")
    return it


def daily_backup(root, paths, keep=14, today=None):
    """9C.6: روزی یک کپی از فایل‌های تنظیمات در root\\YYYY-MM-DD؛ فقط keep روز آخر می‌مونه."""
    dest = os.path.join(root, today or time.strftime("%Y-%m-%d"))
    if os.path.isdir(dest):
        return None
    tmp = dest + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    for p in paths:
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(tmp, os.path.basename(p)))
    os.replace(tmp, dest)
    days = sorted(d for d in os.listdir(root) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d))
    for old in days[:-keep]:
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)
    return dest


