# ---------- 9C.11: قفل اختیاری + رمزنگاری فایل تونل با DPAPI (منطق بدون UI) ----------
LOCK_DEFAULTS = {"lock_on": False, "lock_rec": None, "lock_idle_min": 10, "lock_on_start": True,
                 "lock_on_tray": True, "dpapi_secrets": False}
DEFAULT_SETTINGS.update(LOCK_DEFAULTS)
LOCK_ITERS = 300000
LOCK_MIN_LEN = 8
DPAPI_KEY = "__dpapi__"


def lock_make(password, iters=LOCK_ITERS):
    """رمز -> رکورد {v, iters, salt, hash} با pbkdf2-sha256 و salt تصادفی (خود رمز هیچ‌جا ذخیره نمی‌شود)."""
    salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, int(iters))
    return {"v": 1, "iters": int(iters), "salt": salt.hex(), "hash": h.hex()}


def lock_rec_ok(rec):
    try:
        return (isinstance(rec, dict) and 1000 <= int(rec["iters"]) <= 5000000
                and len(bytes.fromhex(rec["salt"])) >= 8 and len(bytes.fromhex(rec["hash"])) == 32)
    except (KeyError, TypeError, ValueError):
        return False


def lock_check(password, rec):
    if not lock_rec_ok(rec):
        return False
    import hmac
    h = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), bytes.fromhex(rec["salt"]), int(rec["iters"]))
    return hmac.compare_digest(h.hex(), str(rec["hash"]))


def lock_delay(fails):
    """ثانیه‌ی صبر بعد از fails رمز غلط پشت‌سرهم: سه بار اول آزاد، بعد 5، 10، 20 ... حداکثر 300."""
    return 0 if fails < 3 else min(300, 5 * 2 ** (fails - 3))


def lock_idle_due(last, now, minutes):
    try:
        minutes = int(minutes)
    except (TypeError, ValueError):
        return False
    return minutes > 0 and now - last >= minutes * 60


def lock_reset_cli(path=None):
    """--reset-lock (بدون UI): قفل را در shortcuts.json خاموش و رکورد رمز را پاک می‌کند. -> True اگر تغییری داده شد."""
    path = path or DATA_FILE
    data = atomic_read_json(path, None)
    st = data.get("settings") if isinstance(data, dict) else None
    if not isinstance(st, dict) or not (st.get("lock_on") or st.get("lock_rec")):
        return False
    st["lock_on"], st["lock_rec"] = False, None
    atomic_write_json(path, data)
    return True


def dpapi_wrap(obj):
    """dict -> {"__dpapi__": متن رمزشده}. خطای DPAPI = OSError (هیچ‌وقت بی‌صدا خام ذخیره نمی‌شود)."""
    return {DPAPI_KEY: protect_secret(json.dumps(obj, ensure_ascii=False, default=str)), "version": 1}


def dpapi_unwrap(raw):
    """wrapper نیست -> خودش؛ wrapper است -> محتوا. ValueError اگر با این کاربر ویندوز باز نشود/خراب باشد."""
    if not (isinstance(raw, dict) and DPAPI_KEY in raw):
        return raw
    text = unprotect_secret(raw[DPAPI_KEY])
    if not text:
        raise ValueError("dpapi")
    try:
        return json.loads(text)
    except ValueError:
        raise ValueError("dpapi")
