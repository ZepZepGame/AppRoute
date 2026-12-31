# ---------- 9C.6: بک‌آپ zip (توابع بدون UI) ----------
BACKUP_NAMES = ("shortcuts.json", "tunnel.json", "ai.json")
BACKUP_KEEP_SETTINGS = ("lockdown", "lockdown_exit", "autostart")      # Restore این‌ها را عوض نمی‌کند
_BK_MAGIC = b"SMB1"
_BK_MAX_FILE = 60 * 1024 * 1024
_BK_SECRET_KEY = re.compile(r"(?i)pass|secret|token|api_?key|psk|private|auth|uuid|^user(name)?$")


class BackupError(ValueError):
    pass


class BackupNeedsPassword(BackupError):
    pass


class BackupBadPassword(BackupError):
    pass


def crypto_available():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        return True
    except ImportError:
        return False


def _bk_key(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200000, dklen=32)


def backup_encrypt(raw, password):
    """AES-256-GCM؛ کلید از رمز با PBKDF2-SHA256 (200k). قالب: SMB1 + salt(16) + nonce(12) + متن رمزشده."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise BackupError(fa_text('Encryption needs the cryptography library (pip install cryptography).'))
    salt, nonce = os.urandom(16), os.urandom(12)
    return _BK_MAGIC + salt + nonce + AESGCM(_bk_key(password, salt)).encrypt(nonce, raw, _BK_MAGIC)


def backup_decrypt(blob, password):
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise BackupError(fa_text('Opening this file needs the cryptography library (pip install cryptography).'))
    if len(blob) < 4 + 16 + 12 + 16 or blob[:4] != _BK_MAGIC:
        raise BackupError(fa_text('The encrypted file is damaged'))
    salt, nonce, body = blob[4:20], blob[20:32], blob[32:]
    try:
        return AESGCM(_bk_key(password, salt)).decrypt(nonce, body, _BK_MAGIC)
    except InvalidTag:
        raise BackupBadPassword(fa_text('Wrong password (or the file is damaged)'))


def backup_strip_secrets(name, data):
    """کپی بدون اسرار: uuid/password/username اکانت‌ها، لینک سابسکریپشن، پسورد پروکسی، API key."""
    d = json.loads(json.dumps(data, default=str))
    if not isinstance(d, dict):
        return d
    if name == "shortcuts.json":
        st = d.get("settings")
        if isinstance(st, dict):
            for k in ("proxy_user", "proxy_pass"):
                if k in st:
                    st[k] = ""
    elif name == "tunnel.json":
        held = [a for s in d.get("subs") or [] if isinstance(s, dict) for a in s.get("held") or []]
        for a in (d.get("accounts") or []) + held:       # ذخیره‌های «برای بعد» هم پاک می‌شوند
            if not isinstance(a, dict):
                continue
            for k in ("uuid", "password", "username"):
                if k in a:
                    a[k] = ""
            if isinstance(a.get("extra"), dict):
                for k in a["extra"]:
                    if _BK_SECRET_KEY.search(k):
                        a["extra"][k] = ""
        for s in d.get("subs") or []:
            if isinstance(s, dict):
                s["url"] = ""
                s.pop("psiphon", None)
        for blk in ("settings", "core"):
            if isinstance(d.get(blk), dict):
                for k, v in d[blk].items():
                    if isinstance(v, str) and _BK_SECRET_KEY.search(k):
                        d[blk][k] = ""
    elif name == "ai.json":
        for p in d.get("profiles") or []:
            if isinstance(p, dict) and "api_key" in p:
                p["api_key"] = ""
    return d


def backup_ai_reveal(data):
    """برای zip رمزنگاری‌شده: کلید DPAPI (فقط همین سیستم) → متن با پیشوند plain:؛ هنگام Restore دوباره محافظت می‌شود."""
    d = json.loads(json.dumps(data))
    for p in d.get("profiles") or []:
        if isinstance(p, dict) and p.get("api_key"):
            key = unprotect_secret(p["api_key"])
            p["api_key"] = "plain:" + key if key else ""
    return d


def backup_ai_restore(data):
    for p in data.get("profiles") or []:
        if isinstance(p, dict) and str(p.get("api_key", "")).startswith("plain:"):
            try:
                p["api_key"] = protect_secret(p["api_key"][6:])
            except OSError:
                p["api_key"] = ""
    return data


def backup_build_zip(files, password=None, stripped=False):
    """files: {نام: dict}؛ password خالی = همه‌چیز خام (صدا زننده اسرار را قبلش حذف می‌کند). -> bytes
    stripped=True فقط در manifest ثبت می‌شود تا هنگام Restore هشدار «بدون رمز» داده شود."""
    manifest = {"app": "AppRoute", "kind": "sm-backup", "version": 1,
                "created": time.strftime("%Y-%m-%d %H:%M:%S"), "encrypted": bool(password),
                "stripped": bool(stripped), "files": []}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in BACKUP_NAMES:
            if name not in files:
                continue
            raw = json.dumps(files[name], ensure_ascii=False, indent=2, default=str).encode("utf-8")
            arc = name + ".enc" if password else name
            z.writestr(arc, backup_encrypt(raw, password) if password else raw)
            manifest["files"].append(arc)
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return buf.getvalue()


def backup_read_zip(blob, password=None):
    """-> (manifest, {نام: dict}). نام‌ها فقط از لیست ثابت (نه مسیر داخل zip)؛ رمز لازم = BackupNeedsPassword."""
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        raise BackupError(fa_text('This file is not a zip'))
    with z:
        names = set(z.namelist())
        if "manifest.json" not in names:
            raise BackupError(fa_text('This file is not an AppRoute backup'))
        try:
            man = json.loads(z.read("manifest.json").decode("utf-8-sig"))
        except ValueError:
            raise BackupError(fa_text('The manifest is damaged'))
        if not isinstance(man, dict) or man.get("kind") != "sm-backup" or man.get("version") != 1:
            raise BackupError(fa_text('This file is not an AppRoute backup (or its version is unknown)'))
        out = {}
        for name in BACKUP_NAMES:
            for arc, enc in ((name, False), (name + ".enc", True)):
                if arc not in names:
                    continue
                if z.getinfo(arc).file_size > _BK_MAX_FILE:
                    raise BackupError(fa_text('{0} is too large').format(arc))
                raw = z.read(arc)
                if enc:
                    if not password:
                        raise BackupNeedsPassword(fa_text('This backup is encrypted'))
                    raw = backup_decrypt(raw, password)
                try:
                    out[name] = json.loads(raw.decode("utf-8-sig"))
                except ValueError:
                    raise BackupError(fa_text('{0} inside the backup is damaged').format(name))
                break
    if not out:
        raise BackupError(fa_text('The backup is empty'))
    return man, out


def backup_days(root):
    try:
        return sorted((d for d in os.listdir(root) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)
                       and os.path.isdir(os.path.join(root, d))), reverse=True)
    except OSError:
        return []


def backup_load_daily(root, day):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day or ""):
        raise BackupError(fa_text('Invalid day'))
    out = {}
    for name in BACKUP_NAMES:
        p = os.path.join(root, day, name)
        if os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8-sig") as f:
                    out[name] = dpapi_unwrap(json.load(f))      # 9C.11: tunnel.json رمزشده با DPAPI
            except (OSError, ValueError):
                raise BackupError(fa_text('{0} in the backup of {1} is damaged').format(name, day))
    if not out:
        raise BackupError(fa_text('This backup is empty'))
    return out


def backup_read_save(path):
    """Drop یک shortcuts.json: -> {"shortcuts.json": داده} اگر فایل داده‌ی برنامه است؛ None اگر فایل دیگری است
    (مثل قبل به لیست اضافه می‌شود)؛ BackupError اگر shortcuts*.json خراب/غیرقابل‌خواندن است."""
    name = os.path.basename(path).lower()
    if not name.endswith((".json", ".json.bak")):
        return None
    ours = name.startswith("shortcuts")
    try:
        if os.path.getsize(path) > _BK_MAX_FILE:
            raise BackupError(fa_text('The file is too large'))
        with open(path, "r", encoding="utf-8-sig") as f:
            data = dpapi_unwrap(json.load(f))
    except (OSError, ValueError, RecursionError) as e:
        if ours:
            raise BackupError(fa_text('The file could not be read or is damaged ({0})').format(type(e).__name__))
        return None
    new_format = (isinstance(data, dict) and isinstance(data.get("items"), list)
                  and isinstance(data.get("settings"), dict))
    old_format = (ours and isinstance(data, list) and bool(data)
                  and all(isinstance(i, dict) and "target" in i for i in data))
    if new_format or old_format:
        return {"shortcuts.json": data}
    if ours:
        raise BackupError(fa_text("This file does not look like the program's data"))
    return None


def _sc_parts(d):
    if isinstance(d, list):
        return {}, [i for i in d if isinstance(i, dict)]
    if isinstance(d, dict):
        items = d.get("items")
        return (d.get("settings") if isinstance(d.get("settings"), dict) else {},
                [i for i in items if isinstance(i, dict)] if isinstance(items, list) else [])
    return {}, []


def _acct_loose(a):
    return (a.get("protocol"), (a.get("address") or "").lower(), int(a.get("port") or 0), a.get("network"),
            a.get("path") or a.get("serviceName") or "")


def _acct_has_secret(a):
    return bool(a.get("uuid") or a.get("password") or (a.get("extra") or {}).get("secretKey"))


def _sub_sig(s):
    return s.get("url") or ("name:" + str(s.get("name") or ""))


def _group_sig(g):
    return g.get("id") or g.get("name") or json.dumps(g, sort_keys=True, default=str)


def backup_preview(cur, bak):
    """شمارش برای پیش‌نمایش: {کلید: (کل داخل بک‌آپ, جدید نسبت به الان)}؛ فقط برای فایل‌های موجود در بک‌آپ."""
    out = {}
    if "shortcuts.json" in bak:
        _, have = _sc_parts(cur.get("shortcuts.json"))
        _, new = _sc_parts(bak["shortcuts.json"])
        ids = {i.get("id") for i in have}
        sigs = {(str(i.get("target", "")).casefold(), str(i.get("name", "")).casefold()) for i in have}
        out["programs"] = (len(new), sum(1 for i in new if i.get("id") not in ids and
                                         (str(i.get("target", "")).casefold(), str(i.get("name", "")).casefold()) not in sigs))
    if "tunnel.json" in bak and isinstance(bak["tunnel.json"], dict):
        ct = cur.get("tunnel.json") if isinstance(cur.get("tunnel.json"), dict) else {}
        have = [normalize_account(dict(a)) for a in ct.get("accounts") or [] if isinstance(a, dict)]
        keys, loose = {account_key(a) for a in have}, {_acct_loose(a) for a in have}
        news = [normalize_account(dict(a)) for a in bak["tunnel.json"].get("accounts") or [] if isinstance(a, dict)]
        out["accounts"] = (len(news), sum(1 for a in news if not (account_key(a) in keys or
                                                                    (not _acct_has_secret(a) and _acct_loose(a) in loose))))
        hs = {_sub_sig(s) for s in ct.get("subs") or [] if isinstance(s, dict)}
        bs = [s for s in bak["tunnel.json"].get("subs") or [] if isinstance(s, dict)]
        out["subs"] = (len(bs), sum(1 for s in bs if _sub_sig(s) not in hs))
    if "ai.json" in bak and isinstance(bak["ai.json"], dict):
        ca = cur.get("ai.json") if isinstance(cur.get("ai.json"), dict) else {}
        hid = {p.get("id") for p in ca.get("profiles") or [] if isinstance(p, dict)}
        bp = [p for p in bak["ai.json"].get("profiles") or [] if isinstance(p, dict)]
        out["ai"] = (len(bp), sum(1 for p in bp if p.get("id") not in hid))
    return out


def backup_merge(cur, bak):
    """Merge: چیزی از موجود‌ها حذف/عوض نمی‌شود؛ فقط موارد جدید اضافه می‌شوند. ایدی اکانتِ تکراری به اکانت موجود
    نگاشت می‌شود تا برنامه‌های اضافه‌شده مسیر تونلشان را نگه دارند. -> {نام: داده‌ی کامل جدید}"""
    out, idmap = {}, {}
    if "tunnel.json" in bak and isinstance(bak["tunnel.json"], dict):
        t = json.loads(json.dumps(cur.get("tunnel.json") if isinstance(cur.get("tunnel.json"), dict)
                                  else TunnelStore.default_data()))
        b = bak["tunnel.json"]
        subs = t.setdefault("subs", [])
        sigs, sids = {_sub_sig(s) for s in subs}, {s.get("id") for s in subs}
        for s in b.get("subs") or []:
            if not isinstance(s, dict) or _sub_sig(s) in sigs:
                continue
            s = TunnelStore._norm_sub(json.loads(json.dumps(s)))
            if s["id"] in sids:
                s["id"] = uuid.uuid4().hex[:12]
            subs.append(s)
            sigs.add(_sub_sig(s))
            sids.add(s["id"])
        accts = t.setdefault("accounts", [])
        by_key = {account_key(a): a["id"] for a in accts}
        by_loose = {_acct_loose(a): a["id"] for a in accts}
        ids = {a.get("id") for a in accts}
        for a in b.get("accounts") or []:
            if not isinstance(a, dict):
                continue
            a = normalize_account(json.loads(json.dumps(a)))
            old_id = a["id"]
            hit = by_key.get(account_key(a)) or (None if _acct_has_secret(a) else by_loose.get(_acct_loose(a)))
            if hit:
                idmap[old_id] = hit
                continue
            if a["id"] in ids:
                a["id"] = uuid.uuid4().hex[:12]
            if a.get("sub_id") and a["sub_id"] not in sids:
                a["sub_id"] = ""
            accts.append(a)
            idmap[old_id] = a["id"]
            by_key[account_key(a)], by_loose[_acct_loose(a)] = a["id"], a["id"]
            ids.add(a["id"])
        groups = t.setdefault("groups", [])
        gsigs = {_group_sig(g) for g in groups if isinstance(g, dict)}
        for g in b.get("groups") or []:
            if isinstance(g, dict) and _group_sig(g) not in gsigs:
                groups.append(json.loads(json.dumps(g)))
                gsigs.add(_group_sig(g))
        chains = t.setdefault("chains", [])                  # CH1: حلقه‌ها به idهای جدید نگاشت می‌شوند
        have_chains = {c.get("id") for c in chains if isinstance(c, dict)}
        for c in b.get("chains") or []:
            if isinstance(c, dict) and c.get("id") and c["id"] not in have_chains:
                c = json.loads(json.dumps(c))
                c["hops"] = [idmap.get(h, h) for h in c.get("hops") or []]
                chains.append(c)
                have_chains.add(c["id"])
        out["tunnel.json"] = t
    if "shortcuts.json" in bak:
        st, items = _sc_parts(cur.get("shortcuts.json"))
        _, bitems = _sc_parts(bak["shortcuts.json"])
        merged = [json.loads(json.dumps(i, default=str)) for i in items]
        ids = {i.get("id") for i in merged}
        sigs = {(str(i.get("target", "")).casefold(), str(i.get("name", "")).casefold()) for i in merged}
        for i in bitems:
            sig = (str(i.get("target", "")).casefold(), str(i.get("name", "")).casefold())
            if i.get("id") in ids or sig in sigs:
                continue
            ni = normalize_item(json.loads(json.dumps(i)))
            for k in ("run_start", "cooldown_until", "cooldown_total"):
                ni[k] = 0
            ni["run_manual"], ni["fw"] = False, False
            if ni.get("tunnel") in idmap:
                ni["tunnel"] = idmap[ni["tunnel"]]
            merged.append(ni)
            ids.add(ni["id"])
            sigs.add(sig)
        out["shortcuts.json"] = {"version": 3, "settings": st, "items": merged}
    if "ai.json" in bak and isinstance(bak["ai.json"], dict):
        a = json.loads(json.dumps(cur.get("ai.json") if isinstance(cur.get("ai.json"), dict) else {}))
        profs = a.setdefault("profiles", [])
        pids = {p.get("id") for p in profs if isinstance(p, dict)}
        for p in bak["ai.json"].get("profiles") or []:
            if isinstance(p, dict) and p.get("id") and p["id"] not in pids:
                profs.append(json.loads(json.dumps(p)))
                pids.add(p["id"])
        out["ai.json"] = a
    return out


def backup_replace(cur, bak):
    """Replace: هر فایلِ موجود در بک‌آپ جایگزین می‌شود؛ تنظیمات حساس (Lockdown/اجرای خودکار با ویندوز) از نسخه‌ی فعلی می‌ماند."""
    out = {}
    if "shortcuts.json" in bak:
        cst, _ = _sc_parts(cur.get("shortcuts.json"))
        bst, bitems = _sc_parts(bak["shortcuts.json"])
        st = {k: v for k, v in bst.items() if k not in BACKUP_KEEP_SETTINGS}
        for k in BACKUP_KEEP_SETTINGS:
            if k in cst:
                st[k] = cst[k]
        items = []
        for i in bitems:
            ni = normalize_item(json.loads(json.dumps(i)))
            ni["run_start"], ni["run_manual"], ni["fw"] = 0, False, False
            items.append(ni)
        out["shortcuts.json"] = {"version": 3, "settings": st, "items": items}
    for name in ("tunnel.json", "ai.json"):
        if name in bak and isinstance(bak[name], dict):
            out[name] = json.loads(json.dumps(bak[name]))
    return out


def tunnel_backup_dump(data, app_settings):
    """7.14: کل تنظیمات تونل -> متن JSON (شامل رمزها/UUID ها)."""
    return json.dumps({"app": "AppRoute", "kind": "tunnel-backup", "version": 1,
                       "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                       "tunnel": {k: v for k, v in data.items() if k != "geo_me"},      # موقعیت شخصی بک‌آپ نمی‌شود
                       "settings": {k: app_settings.get(k) for k in ("ks_mode", "stop_idle")}},
                      ensure_ascii=False, indent=2)


def tunnel_backup_parse(text):
    """متن بک‌آپ -> (data تمیز, تنظیمات برنامه, یادداشت‌ها). فایل نامعتبر = ValueError. allow_lan هیچ‌وقت از فایل روشن نمی‌شه."""
    try:
        d = json.loads(text)
        if not isinstance(d, dict) or d.get("kind") != "tunnel-backup" or d.get("version") != 1:
            raise ValueError(fa_text('This file is not a tunnel backup'))
        raw = d.get("tunnel")
        if not isinstance(raw, dict) or not isinstance(raw.get("accounts"), list):
            raise ValueError(fa_text('The file has no account list'))
        data = TunnelStore.normalize(raw)
        data["routing"], notes = validate_routing(data["routing"])
        core = {k: v for k, v in data["core"].items() if k in CORE_DEFAULTS and k != "version"}
        ts = data["settings"]
        if ts.pop("allow_lan", False):
            notes.append(fa_text('Allow LAN stayed off (turn it on in Core settings if needed)'))
        form = {**CORE_DEFAULTS, **TUN_DEFAULTS, "ks_mode": "block", **core,
                **{k: ts[k] for k in TUN_DEFAULTS if k in ts}}
        if validate_core_settings(form)[0] is None:
            notes.append(fa_text('Core/TUN settings were invalid and were reset to default'))
            core = {}
            for k in TUN_DEFAULTS:
                ts.pop(k, None)
        data["core"] = core
        st = d.get("settings") if isinstance(d.get("settings"), dict) else {}
        app = {}
        if st.get("ks_mode") in ("block", "kill"):
            app["ks_mode"] = st["ks_mode"]
        if isinstance(st.get("stop_idle"), bool):
            app["stop_idle"] = st["stop_idle"]
    except (TypeError, AttributeError, KeyError, RecursionError) as e:
        raise ValueError(fa_text('Damaged file: {0}').format(type(e).__name__))
    return data, app, notes


