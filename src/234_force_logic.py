# ---------------------------------------------------------------------------
# FC1-FC3: «اتصال به هر قیمتی» — منطق خالص (بدون UI و بدون هسته)
# نامزد = {"kind": direct|account|chain|temp, "hops": [id...], "ref": id/chain-id/"", "warns": [...]}
# زنجیره‌ی temp فقط در حافظه است و هرگز اینجا ذخیره نمی‌شود.
# ---------------------------------------------------------------------------
FORCE_KINDS = ("mine", "chains", "auto", "free", "opera", "hola", "psiphon", "tor", "vpngate")    # تیک‌های پنجره
FORCE_DEFAULT_KINDS = ("mine", "chains", "auto", "free", "opera", "hola")
# سقف «هم‌زمان در یک دور» (نه سقف کل): هسته‌ی جدا دارند یا سرویس مسدود می‌کند
FORCE_BATCH_LIMITS = {"psiphon": 3, "tor": 2, "hola": 3, "openvpn": 4}
FORCE_FILTER_MARKS = ("10.10.34.3",)          # صفحه‌ی فیلتر (10.10.34.34 تا 36)
FORCE_CAPTCHA_MARKS = ("cf-chl", "challenge-platform", "captcha")
FORCE_FREE_SUBS = (           # RQ12: منبع‌های رایگان تأییدشده‌ی کاربر (2026-12-30)
    "https://raw.githubusercontent.com/badwahaha/vless-collector/main/sub.txt",
    "https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/filtered/subs/vless.txt",
    "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/v2ray-base64.txt",
    "https://raw.githubusercontent.com/o6ash/wg-sub/main/subscription.txt",
    "https://raw.githubusercontent.com/SaintBanana/Warp/main/output/raw.txt",
    "https://raw.githubusercontent.com/Mosifree/-FREE2CONFIG/main/Reality",
    "https://raw.githubusercontent.com/MohammadBahemmat/V2ray-Collector/main/servers/vless_servers.txt",
    "https://raw.githubusercontent.com/teknovpnhub/v2ray-subscription/main/servers.txt",
    "https://raw.githubusercontent.com/ShatakVPN/ConfigForge-V2Ray/main/configs/ir/vless.txt",
    "https://raw.githubusercontent.com/mohamadfg-dev/telegram-v2ray-configs-collector/main/category/vless.txt",
    "https://raw.githubusercontent.com/itsyebekhe/PSG/main/lite/subscriptions/xray/reality",
    "https://raw.githubusercontent.com/MahanKenway/Freedom-V2Ray/main/configs/vless.txt",
    "https://raw.githubusercontent.com/MahanKenway/Pusheen-V2Ray/main/configs/vless.txt")
FORCE_BUNDLED_FIRST = 3       # از هر سرویس Opera/Hola چند منطقه زود امتحان شود (همه با هم = خطر مسدودی موقت)


def force_target(text):
    """ورودی کاربر -> (url, دامنه). خالی = ("", "") یعنی حالت بدون سایت (FC12). نشانی نامعتبر = ValueError."""
    t = str(text or "").strip()
    if not t:
        return "", ""
    if "://" not in t:
        t = "https://" + t
    bad = ValueError("Enter a site address such as example.com")
    try:
        parts = urllib.parse.urlsplit(t)
        host = (parts.hostname or "").rstrip(".")
        ascii_host = host.encode("idna").decode("ascii")
    except (ValueError, UnicodeError):
        raise bad from None
    labels = ascii_host.split(".")
    if (parts.scheme not in ("http", "https") or len(labels) < 2 or len(ascii_host) > 253
            or not all(re.fullmatch(r"[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?", x) for x in labels)):
        raise bad
    return f"https://{ascii_host.lower()}/", ascii_host.lower()


def _force_cand(kind, hops, ref="", warns=()):
    return {"kind": kind, "hops": list(hops), "ref": ref, "warns": list(warns)}


def force_kind(a):
    """اکانت -> دسته‌ی تیک: psiphon|tor|hola|opera|vpngate|free|mine."""
    proto = a.get("protocol")
    if proto == "psiphon":
        return "psiphon"
    if proto == "opera":
        brand = str(a.get("path", "")).split(":")[0]
        return brand if brand in ("tor", "hola") else "opera"
    if a.get("group") == VPNGATE_GROUP:
        return "vpngate"
    return "free" if a.get("_free") else "mine"


def _force_tags(cand, by_id):
    """منابع محدودی که این نامزد لازم دارد -> {(دسته, id)}."""
    out = set()
    for h in cand["hops"]:
        a = by_id.get(h) or {}
        tag = "openvpn" if a.get("protocol") == "openvpn" else force_kind(a)
        if tag in FORCE_BATCH_LIMITS:
            out.add((tag, h))
    return out


def force_batches(cands, by_id, size):
    """نامزدها -> دورها (list). مستقیم تنها می‌آید؛ None دور را می‌بندد؛ مازاد سقف‌ها به دور بعد می‌رود."""
    held = []

    def fits(cand, used):
        need = used | _force_tags(cand, by_id)
        return all(sum(1 for t, _h in need if t == tag) <= max(most, len(cand["hops"]))
                   for tag, most in FORCE_BATCH_LIMITS.items())

    def fill():
        batch, used = [], set()
        for cand in list(held):
            if len(batch) < size and fits(cand, used):
                batch.append(cand)
                used |= _force_tags(cand, by_id)
                held.remove(cand)
        return batch, used

    batch, used = [], set()
    for cand in cands:
        if cand is not None and cand["kind"] == "direct":
            yield [cand]
            continue
        if cand is not None:
            if len(batch) < size and fits(cand, used):
                batch.append(cand)
                used |= _force_tags(cand, by_id)
            else:
                held.append(cand)
        if batch and (cand is None or len(batch) >= size or len(held) >= 100):
            yield batch
            batch, used = fill()
    while batch:
        yield batch
        batch, used = fill()


def force_account_order(accounts):
    """سالم‌ها (سریع‌تر اول)، بعد تست‌نشده‌ها، آخر مرده‌ها."""
    rank, brands, subs = {}, collections.Counter(), collections.Counter()
    for a in accounts:                          # RQ10: تست‌نشده‌ها: خود کاربر، چند Opera/Hola، رایگان‌ها، بقیه
        if a.get("protocol") == "opera":
            brand = str(a.get("path", "")).split(":")[0]
            brands[brand] += 1
            rank[a["id"]] = (1, 0) if brands[brand] <= FORCE_BUNDLED_FIRST else (3, 0)
        elif a.get("_free"):
            subs[a.get("sub_id")] += 1
            rank[a["id"]] = (2, subs[a.get("sub_id")])      # یکی‌درمیان از هر منبع
        else:
            rank[a["id"]] = (0, 0)

    def key(a):
        ms = a.get("delay_ms") or 0
        if ms > 0:
            return 0, ms, 0
        if is_dead(a):
            return 2, 0, 0
        return (1,) + rank[a["id"]]
    return sorted(accounts, key=key)


def force_candidates(accounts, chains=(), direct=True, failed=None, kinds=None, max_hops=3, last=None):
    """generator به ترتیب FC1. failed = set زنده‌ی id اکانت‌هایی که تکی وصل نشدند؛ فراخواننده پرش می‌کند و
    چنین اکانتی دیگر حلقه‌ی اول هیچ زنجیره‌ای نمی‌شود (در حلقه‌ی 2 به بعد امتحان می‌شود، FC11).
    kinds = دسته‌های تیک‌خورده (FORCE_KINDS)؛ زنجیره‌ی ذخیره‌شده با "chains" و موقت با "auto". سقف تعداد ندارد."""
    failed = set() if failed is None else failed
    kinds = set(FORCE_DEFAULT_KINDS if kinds is None else kinds)
    by_id = {a["id"]: a for a in accounts}      # همه: حلقه‌ی زنجیره‌ی ذخیره‌شده لازم نیست تیک داشته باشد
    order = force_account_order([a for a in accounts if force_kind(a) in kinds])
    ids = [a["id"] for a in order]
    picked = set(ids)
    if "chains" not in kinds:
        chains = ()
    if "auto" not in kinds:
        max_hops = 1
    seen = set()

    def chain_cand(kind, hops, ref=""):
        key = tuple(hops)
        if key in seen:
            return None
        err, warns = chain_check(list(hops), by_id)
        if err or hops[0] in failed:
            return None
        seen.add(key)
        return _force_cand(kind, hops, ref, warns)

    if direct:
        yield _force_cand("direct", [])
    # FC14: اول آخرین راه موفق و زنجیره‌های ذخیره‌شده؛ None = «این دسته را جدا تست کن»
    pref = []
    hops = list((last or {}).get("hops") or [])
    if hops and all(h in picked for h in hops):
        if len(hops) == 1:
            seen.add((hops[0],))
            pref.append(_force_cand("account", hops, hops[0]))
        elif not any(list(c.get("hops") or []) == hops for c in chains or ()):
            pref.append(chain_cand("temp", hops))
    for c in chains or ():
        cand = c.get("id") and chain_cand("chain", c.get("hops") or [], chain_ref(c))
        if cand:
            pref.append(cand)
    pref = [c for c in pref if c]
    if pref:
        yield from pref
        yield None
    for i in ids:
        if (i,) not in seen:
            yield _force_cand("account", [i], i)
    # زنجیره‌ی موقت: حلقه‌ی اول فقط اکانتی که مرده نیست
    firsts = [i for i in ids if not is_dead(by_id[i])]
    if max_hops >= 2:
        for last in ids:                       # بیرون = مقصد؛ هر مقصد با چند واسطه‌ی سریع زود امتحان شود
            for first in firsts[:3]:
                cand = chain_cand("temp", [first, last])
                if cand:
                    yield cand
        for first in firsts[3:]:
            for last in ids:
                cand = chain_cand("temp", [first, last])
                if cand:
                    yield cand
    if max_hops >= 3:
        for first in firsts:
            for mid in ids:
                if first in failed:
                    break
                for last in ids:
                    cand = chain_cand("temp", [first, mid, last])
                    if cand:
                        yield cand


def force_classify(status=None, body="", final_url="", error=""):
    """FC3 -> (نتیجه, دلیل انگلیسی). نتیجه: ok | refused (سرور جواب داد ولی راه نداد؛ جستجو ادامه دارد) | fail."""
    if error:
        return "fail", error
    text = str(body or "").lower()
    if any(m in final_url or m in text for m in FORCE_FILTER_MARKS):
        return "fail", "Filtering page"
    if status == 451:
        return "fail", "Blocked for legal reasons (451)"
    if status in (403, 429) or (status == 503 and any(m in text for m in FORCE_CAPTCHA_MARKS)):
        return "refused", "The server answered but did not let us in"
    if status is None or status == 407 or status >= 500:
        return "fail", "No answer from the site"
    return "ok", ""


def force_probe(opener, url, timeout=10):
    """یک درخواست HTTPS واقعی از opener (پروکسی محلی هسته‌ی تست یا مستقیم) -> force_classify.
    بررسی گواهی TLS همان پیش‌فرض روشن است."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        try:
            r = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            r = e                                     # پاسخ 4xx/5xx هم پاسخ سرور است
        with r:
            return force_classify(r.getcode(), r.read(4096).decode("utf-8", "replace"), str(r.geturl()))
    except (OSError, ValueError, http.client.HTTPException) as e:
        why = getattr(e, "reason", e)
        if isinstance(why, ssl.SSLError):
            return force_classify(error="TLS error")
        if isinstance(why, (TimeoutError, socket.timeout)):
            return force_classify(error="Timed out")
        return force_classify(error="Connection failed")
