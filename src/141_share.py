# ---------- SH1/SH4: خروجی اکانت، اشتراک، زنجیره، گروه و شورتکات مرورگر برای سیستم دیگر (.arshare) ----------
SHARE_EXT = ".arshare"
SHARE_MAGIC = b"ARSHARE2"
SHARE_APP_KEY = b"AppRoute-share-v2"      # پنهان‌سازی است نه امنیت: فایل فقط با خود برنامه باز می‌شود (خواست کاربر)
SHARE_MAX = 8 * 1024 * 1024
SHARE_RAW_MAX = 64 * 1024 * 1024
SUB_PREFIX = "sub-"
SHARE_FIELDS = ("id", "name", "protocol", "address", "port", "uuid", "password", "username", "method", "flow",
                "alterId", "network", "headerType", "host", "path", "serviceName", "tls", "sni", "alpn", "fp",
                "allowInsecure", "pbk", "sid", "spx", "extra", "geo", "group")      # نتیجه‌ی تست و یادداشت فرستاده نمی‌شود
SHARE_SUB_FIELDS = ("id", "name", "url", "enabled", "ua", "filter", "exclude", "interval_min", "via", "mode",
                    "used", "total", "expire", "reserve")
SHARE_GROUP_FIELDS = ("id", "name", "source", "members", "primary", "mode", "interval_s", "tolerance_ms", "url")
SHARE_BROWSERS = ("chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "opera.exe", "firefox.exe")
SHARE_FLAGS = ("new_window", "incognito", "private", "app_mode", "no_remote")


def share_web_url(url):
    """فقط http/https بدون فاصله و کوتیشن؛ وگرنه "" (متن فایل هیچ‌وقت آرگومان مرورگر نمی‌شود)."""
    url = str(url or "").strip()
    return url if re.match(r"(?i)^https?://[^\s\"']+$", url) else ""


def share_shortcut_opts(opts):
    """گزینه‌های قابل انتقال یک شورتکات مرورگر؛ پروفایل، پوشه و آرگومان آزاد منتقل نمی‌شود."""
    opts = opts if isinstance(opts, dict) else {}
    out = {k: True for k in SHARE_FLAGS if opts.get(k)}
    url = share_web_url(opts.get("url"))
    if url:
        out["url"] = url
    return out


def share_collect(data, refs, shortcuts=(), auto_all_id=""):
    """refs = id اکانت، chain-<id>، auto-<id> یا sub-<id>. shortcuts = [{name, browser, opts, tunnel}].
    -> (بسته, ردشده‌ها[(نام, دلیل)]). هرچه تونل یک شورتکات یا حلقه‌ی زنجیره لازم دارد خودکار همراهش می‌آید."""
    by_id = {a["id"]: a for a in data.get("accounts") or []}
    all_subs = {s["id"]: s for s in data.get("subs") or []}
    skipped, want = [], []
    chains, groups, subs = {}, {}, {}

    def source_of(a):
        s = all_subs.get(a.get("sub_id"))
        return (s["name"] if s else a.get("group")) or ""

    def add(ref):
        ref = str(ref)
        if ref in by_id:
            want.append(ref)
        elif ref.startswith(SUB_PREFIX) and ref[len(SUB_PREFIX):] in all_subs:
            sid = ref[len(SUB_PREFIX):]
            subs[sid] = all_subs[sid]
            want.extend(a["id"] for a in by_id.values() if a.get("sub_id") == sid)
        elif ref.startswith(CHAIN_PREFIX) and ref not in chains:
            c = find_chain(data, ref)
            if not c:
                return
            hops = list(c.get("hops") or [])
            err = chain_check(hops, by_id)[0]
            if err:
                skipped.append((c.get("name") or "Chain", err))
                return
            chains[ref] = {"id": c["id"], "name": c.get("name") or "Chain", "hops": hops}
            want.extend(hops)
        elif ref.startswith(GROUP_PREFIX) and ref not in groups:
            g = find_group(data, ref)
            if not g:
                return
            groups[ref] = g
            members, src = set(g.get("members") or []), g.get("source") or ""
            for a in by_id.values():
                if (a["id"] in members) if members else (not src or source_of(a) == src):
                    want.append(a["id"])

    for ref in refs:
        add(ref)
    cuts = []
    for sc in shortcuts:
        tunnel = str(sc.get("tunnel") or "")
        add(tunnel)
        cuts.append({"desktop": bool(sc.get("desktop")), "sid": str(sc.get("sid") or ""), "name": str(sc.get("name") or ""), "browser": str(sc.get("browser") or "").lower(),
                     "opts": share_shortcut_opts(sc.get("opts")), "tunnel": tunnel})

    accts = []
    for aid in dict.fromkeys(want):
        a = by_id[aid]
        extra = dict(a.get("extra") or {})
        if a["protocol"] == "psiphon":          # DPAPI فقط روی همین ویندوز باز می‌شود؛ مقصد دوباره رمزش می‌کند
            secret = extra.pop("psiphon_secret", "")
            plain = unprotect_secret(secret) if secret else ""
            if not plain:
                skipped.append((a.get("name") or "Psiphon", "The Psiphon config could not be read"))
                continue
            extra["psiphon_plain"] = plain
        if a["protocol"] == "openvpn":
            conf = dict(extra.get("ovpn") or {})
            if conf.get("secret"):              # DPAPI فقط روی همین ویندوز باز می‌شود
                plain = unprotect_secret(conf.pop("secret"))
                if not plain:
                    skipped.append((a.get("name") or "OpenVPN", "The saved password could not be read"))
                    continue
                conf["secret_plain"] = plain
            extra["ovpn"] = conf
        item = {k: a[k] for k in SHARE_FIELDS if k in a}
        item["extra"] = extra
        item["sub"] = a.get("sub_id") if a.get("sub_id") in subs else ""
        accts.append(item)
    ids = {a["id"] for a in accts}

    sub_names = {s["name"] for s in subs.values()}
    out_groups = []
    for ref, g in groups.items():
        item = {k: g[k] for k in SHARE_GROUP_FIELDS if k in g}
        item["auto_all"] = bool(auto_all_id) and str(g["id"]) == str(auto_all_id)
        src = g.get("source") or ""
        if g.get("members"):
            item["members"] = [m for m in g["members"] if m in ids]
        elif src and src not in sub_names:      # منبعی که همراه فایل نیست: اعضا صریح فرستاده می‌شوند
            item["members"] = [a["id"] for a in by_id.values() if source_of(a) == src and a["id"] in ids]
            item["source"] = ""
        out_groups.append(item)

    sub_list = []
    for s in subs.values():
        item = {k: s[k] for k in SHARE_SUB_FIELDS if k in s}
        via = str(item.get("via") or "direct")
        if via.startswith("account:") and via[8:] not in ids:
            item["via"] = "direct"
        sub_list.append(item)

    chain_list = [c for c in chains.values() if all(h in ids for h in c["hops"])]
    good = ({ref for ref in groups} | {CHAIN_PREFIX + str(c["id"]) for c in chain_list} | ids | {"", "off"})
    for sc in cuts:
        if sc["tunnel"] not in good:
            skipped.append((sc["name"], "The tunnel of this shortcut cannot be shared"))
    cuts = [sc for sc in cuts if sc["tunnel"] in good]
    bundle = {"accounts": accts, "subs": sub_list, "chains": chain_list, "groups": out_groups, "shortcuts": cuts}
    return json.loads(json.dumps(bundle)), skipped


def _share_mask(data, nonce):
    stream = hashlib.shake_256(SHARE_APP_KEY + nonce).digest(len(data))
    return (int.from_bytes(data, "big") ^ int.from_bytes(stream, "big")).to_bytes(len(data), "big")


def share_build(bundle, password=""):
    """-> bytes. قالب: MAGIC + پرچم رمز + nonce(16) + بدنه‌ی فشرده‌ی پنهان‌شده (با رمز: دوباره AES-256-GCM)."""
    import zlib
    nonce = os.urandom(16)
    body = _share_mask(zlib.compress(json.dumps(bundle, ensure_ascii=False).encode("utf-8"), 9), nonce)
    if password:
        body = backup_encrypt(body, password)
    return SHARE_MAGIC + (b"\x01" if password else b"\x00") + nonce + body


def share_is(blob):
    return blob[:len(SHARE_MAGIC)] == SHARE_MAGIC


def share_parse(blob, password=""):
    """-> بسته‌ی بررسی‌شده. رمز لازم = BackupNeedsPassword؛ فایل نامعتبر = BackupError."""
    import zlib
    bad = BackupError(fa_text("This file is not a valid AppRoute share file"))
    n = len(SHARE_MAGIC)
    if len(blob) > SHARE_MAX or not share_is(blob) or len(blob) < n + 18:
        raise bad
    flag, nonce, body = blob[n:n + 1], blob[n + 1:n + 17], blob[n + 17:]
    if flag == b"\x01":
        if not password:
            raise BackupNeedsPassword(fa_text("This file needs a password"))
        body = backup_decrypt(body, password)
    try:
        unzip = zlib.decompressobj()
        raw = unzip.decompress(_share_mask(body, nonce), SHARE_RAW_MAX)
        if unzip.unconsumed_tail:
            raise bad
        d = json.loads(raw.decode("utf-8"))
        accts, ids = [], set()
        for a in d.get("accounts") or []:
            if a.get("protocol") not in TUNNEL_PROTOCOLS:
                continue
            item = normalize_account({k: a[k] for k in SHARE_FIELDS if k in a})
            if item["id"] in ids:
                raise bad
            ids.add(item["id"])
            item["sub"] = str(a.get("sub") or "")
            accts.append(item)
        subs = []
        for s in d.get("subs") or []:
            item = {k: s[k] for k in SHARE_SUB_FIELDS if k in s}
            item["id"], item["url"] = str(item["id"]), share_web_url(item.get("url"))
            item["name"] = str(item.get("name") or "Subscription")[:80]
            subs.append(item)
        chains = [{"id": str(c["id"]), "name": str(c.get("name") or "Chain")[:80], "hops": [str(h) for h in c["hops"]]}
                  for c in d.get("chains") or []]
        groups = []
        for g in d.get("groups") or []:
            item = {k: g[k] for k in SHARE_GROUP_FIELDS if k in g}
            item["id"], item["name"] = str(item["id"]), str(item.get("name") or "Auto")[:80]
            item["members"] = [str(m) for m in item.get("members") or []]
            item["auto_all"] = bool(g.get("auto_all"))
            groups.append(item)
        cuts = []
        for c in d.get("shortcuts") or []:
            browser = str(c.get("browser") or "").lower()
            if browser in SHARE_BROWSERS:
                cuts.append({"desktop": bool(c.get("desktop")), "sid": str(c.get("sid") or "")[:80], "name": str(c.get("name") or "")[:80], "browser": browser,
                             "opts": share_shortcut_opts(c.get("opts")), "tunnel": str(c.get("tunnel") or "")})
    except BackupError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, zlib.error):
        raise bad
    if not (accts or subs or cuts):
        raise bad
    return {"accounts": accts, "subs": subs, "groups": groups, "shortcuts": cuts,
            "chains": [c for c in chains if all(h in ids for h in c["hops"])]}


def share_apply(store, bundle, auto_all_id=""):
    """چیزی حذف نمی‌شود. اکانتی که قبلا از همین فرستنده آمده (شناسه‌ی ثابت) تازه می‌شود.
    -> (آمار, refmap: ارجاع تونل داخل فایل -> ارجاع همین سیستم)"""
    stat = {"accounts": 0, "dup": 0, "subs": 0, "chains": 0, "groups": 0, "failed": 0, "updated": 0}
    idmap, submap, refmap = {}, {}, {"": "", "off": "off"}
    with store.lock:
        for src in bundle["subs"]:
            old = next((s for s in store.data["subs"] if src["url"] and s["url"] == src["url"]), None)
            if old is None:
                kw = {k: v for k, v in src.items() if k not in ("id", "name", "url")}
                old = store.add_sub(src["name"], src["url"], **kw)
                stat["subs"] += 1
            submap[src["id"]] = old["id"]
        have = {account_key(a): a["id"] for a in store.accounts}
        used = {a["id"] for a in store.accounts}
        by_id = {a["id"]: a for a in store.accounts}
        known = store.data.setdefault("share_ids", {})     # id فرستنده -> id همین سیستم
        for src in bundle["accounts"]:
            a = json.loads(json.dumps(src))
            old, sub = a["id"], a.pop("sub", "")
            if a["protocol"] == "openvpn":
                conf = (a.get("extra") or {}).get("ovpn")
                if not isinstance(conf, dict):
                    stat["failed"] += 1
                    continue
                conf.pop("secret", None)
                plain = conf.pop("secret_plain", "")
                try:                            # رمز دوباره با DPAPI همین سیستم محافظت می‌شود
                    if plain:
                        conf["secret"] = protect_secret(str(plain))
                except OSError:
                    stat["failed"] += 1
                    continue
            if a["protocol"] == "psiphon":
                extra = a.get("extra") or {}
                extra.pop("psiphon_secret", None)
                plain = str(extra.pop("psiphon_plain", ""))
                try:
                    psiphon_parse_config(plain)
                    extra["psiphon_secret"] = protect_secret(plain)
                except (OSError, ValueError):
                    stat["failed"] += 1
                    continue
            key = account_key(a)
            mine = by_id.get(known.get(old, old))
            if mine is not None:                # همان مورد قبلی: سرور/رمز/نام تازه؛ نتیجه‌ی تست و گروه می‌ماند
                a = normalize_account(a)
                changed = account_key(mine) != key or mine.get("name") != a.get("name")
                mine.update({k: a[k] for k in SHARE_FIELDS if k in a and k not in ("id", "group", "geo")})
                idmap[old] = known[old] = mine["id"]
                have[key] = mine["id"]
                stat["updated" if changed else "dup"] += 1
                continue
            if key in have:
                idmap[old] = known[old] = have[key]
                stat["dup"] += 1
                continue
            if a["id"] in used:
                a["id"] = uuid.uuid4().hex[:12]
            a["sub_id"] = submap.get(sub, "")
            a = normalize_account(a)
            store.accounts.append(a)
            used.add(a["id"])
            by_id[a["id"]] = a
            have[key] = idmap[old] = known[old] = a["id"]
            stat["accounts"] += 1
        refmap.update(idmap)
        store.hold_reserved()           # اشتراک «ذخیره برای بعد»: اکانت تازه وارد لیست نشود
        for s in store.data["subs"]:
            if s["id"] in submap.values():
                via = str(s.get("via") or "direct")
                if via.startswith("account:"):
                    s["via"] = "account:" + idmap[via[8:]] if via[8:] in idmap else "direct"
                s["count"] = sum(1 for a in store.accounts if a["sub_id"] == s["id"])
        for c in bundle["chains"]:
            hops = [idmap.get(h) for h in c["hops"]]
            if None in hops:
                stat["failed"] += 1
                continue
            new = next((x for x in store.data.get("chains") or [] if x.get("hops") == hops), None)
            if new is None:
                new = store.add_chain(c["name"], hops)[0]
                if new is None:
                    stat["failed"] += 1
                    continue
                stat["chains"] += 1
            refmap[CHAIN_PREFIX + c["id"]] = chain_ref(new)
        groups = store.data.setdefault("groups", [])
        for g in bundle["groups"]:
            item = {k: v for k, v in g.items() if k != "auto_all"}
            old_ref = group_ref(item)
            if g["auto_all"] and auto_all_id:          # «بهترین خودکار» همین سیستم
                refmap[old_ref] = group_ref({"id": auto_all_id})
                continue
            item["members"] = [idmap[m] for m in item["members"] if m in idmap]
            if g["members"] and not item["members"]:
                stat["failed"] += 1
                continue
            item["primary"] = idmap.get(item.get("primary"), "")
            fixed = str(item["id"]) if str(item["id"]).startswith("fb-") else ""      # SH8: گروه جایگزین شناسه‌ی ثابت دارد
            old_fb = next((x for x in groups if fixed and x.get("id") == fixed), None)
            if old_fb is not None:
                old_fb.update(item)
                refmap[old_ref] = group_ref(old_fb)
                continue
            same = next((x for x in groups if x.get("name") == item["name"]
                         and set(x.get("members") or []) == set(item["members"])
                         and (x.get("source") or "") == (item.get("source") or "")), None)
            if same is None:
                item["id"] = fixed or uuid.uuid4().hex[:12]
                groups.append(item)
                stat["groups"] += 1
                same = item
            refmap[old_ref] = group_ref(same)
    return stat, refmap
