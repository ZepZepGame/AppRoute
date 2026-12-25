# ---------- 9C.13: آپدیت و گزارش خطا (منطق بدون UI؛ بی‌صدا تا آدرس داده نشود) ----------
UPDATE_URL_DEFAULT = "https://github.com/ZepZepGame/AppRoute/releases/latest/download/update.json"
UPDATE_DEFAULTS = {"update_url": UPDATE_URL_DEFAULT, "report_url": "", "update_check_days": 1, "update_last_check": 0,
                   "update_skip": "", "report_opt_in": False}
DEFAULT_SETTINGS.update(UPDATE_DEFAULTS)
REPORT_DIR_NAME = "reports"
REPORT_MAX_QUEUE = 20
REPORT_MAX_TEXT = 12000
UPDATE_MAX_BYTES = 200 * 1024 * 1024
REPORT_HOOK = None                      # App وقتی opt-in روشنه تنظیمش می‌کند: REPORT_HOOK(متن_ماسک‌شده)


def version_tuple(v):
    """'2.0.1' -> (2,0,1)؛ بخش غیرعددی = 0 (مثل 2.0-beta -> (2,0,0))."""
    out = []
    for part in str(v or "").strip().lstrip("vV").split("."):
        m = re.match(r"\d+", part)
        out.append(int(m.group()) if m else 0)
    while len(out) < 3:
        out.append(0)
    return tuple(out)


def version_newer(a, b):
    return version_tuple(a) > version_tuple(b)


def update_manifest_parse(text):
    """JSON {version, notes, url, sha256, min_version} -> dict تمیز؛ ValueError با پیام فارسی."""
    try:
        m = json.loads(text)
    except (TypeError, ValueError):
        raise ValueError(fa_text('manifest is not JSON'))
    if not isinstance(m, dict):
        raise ValueError(fa_text('manifest must be a JSON object'))
    ver = str(m.get("version") or "").strip()
    url = str(m.get("url") or "").strip()
    sha = str(m.get("sha256") or "").strip().lower()
    if not re.fullmatch(r"v?\d+(\.\d+){0,3}([-+][\w.]+)?", ver):
        raise ValueError(fa_text('Invalid version'))
    if not url.lower().startswith("https://"):
        raise ValueError(fa_text('url must be https'))
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError(fa_text('sha256 must be 64 hex digits'))
    minv = str(m.get("min_version") or "").strip()
    return {"version": ver, "notes": str(m.get("notes") or "")[:4000], "url": url, "sha256": sha, "min_version": minv}


def update_due(last, now, days, url):
    """بدون آدرس هیچ‌وقت؛ با آدرس هر days روز. days<=0 = فقط دستی."""
    try:
        days = float(days)
    except (TypeError, ValueError):
        return False
    return bool(url) and days > 0 and now - float(last or 0) >= days * 86400


def update_status(manifest, cur, skip=""):
    """-> 'newer' | 'current' | 'skipped' | 'too_old' (نسخه‌ی فعلی از min_version قدیمی‌تر: باید دستی نصب شود)."""
    if not version_newer(manifest["version"], cur):
        return "current"
    if manifest.get("min_version") and version_newer(manifest["min_version"], cur):
        return "too_old"
    if skip and version_tuple(skip) == version_tuple(manifest["version"]):
        return "skipped"
    return "newer"


def update_download(url, dest, sha256, timeout=30, max_bytes=UPDATE_MAX_BYTES, progress=None, opener=None):
    """https -> فایل موقت -> بررسی sha256 -> rename به dest. هر خطا/اختلاف hash = فایل پاک و ValueError/OSError."""
    if not str(url).lower().startswith("https://"):
        raise ValueError(fa_text('https only'))
    ensure_dir(os.path.dirname(dest) or ".")
    tmp = dest + ".part"
    h = hashlib.sha256()
    n = 0
    op = opener or urllib.request.build_opener()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AppRoute/" + APP_VERSION})
        with op.open(req, timeout=timeout) as r, open(tmp, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 18), b""):
                n += len(chunk)
                if n > max_bytes:
                    raise ValueError(fa_text('The update file is too large'))
                h.update(chunk)
                f.write(chunk)
                if progress:
                    progress(n)
        if h.hexdigest() != str(sha256).lower():
            raise ValueError(fa_text("The downloaded file's sha256 does not match the manifest; not installed"))
        os.replace(tmp, dest)
        return dest
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def update_backup(cur_path, bak_dir, version):
    """نسخه‌ی فعلی را برای Rollback کپی می‌کند. -> مسیر بک‌آپ."""
    ensure_dir(bak_dir)
    dst = os.path.join(bak_dir, f"{version}-{os.path.basename(cur_path)}")
    shutil.copy2(cur_path, dst)
    return dst


def update_apply_cmd(cur_path, new_path, pid, restart_cmd):
    """متن apply.cmd: صبر تا بسته شدن پروسس -> جایگزینی -> اجرای دوباره. (فقط ویندوز؛ نسخه‌ی قبلی در بک‌آپ است)"""
    q = lambda s: '"' + str(s).replace('"', "") + '"'
    return ("@echo off\r\n"
            f":wait\r\ntasklist /FI \"PID eq {int(pid)}\" 2>NUL | find \"{int(pid)}\" >NUL\r\n"
            "if not errorlevel 1 (timeout /t 1 /nobreak >NUL & goto wait)\r\n"
            f"move /Y {q(new_path)} {q(cur_path)} >NUL\r\n"
            f"if errorlevel 1 exit /b 1\r\n"
            f"start \"\" {restart_cmd}\r\n"
            "del \"%~f0\"\r\n")


def report_scrub(text):
    """ماسک اسرار + مسیر کاربر ویندوز + IPv4 + توکن‌های طولانی hex/base64."""
    s = mask_secret(text)
    s = re.sub(r"(?i)([A-Z]:\\Users\\)[^\\/\s\"']+", r"\1<user>", s)
    s = re.sub(r"(?i)(/home/|/Users/)[^/\s\"']+", r"\1<user>", s)
    s = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<ip>", s)
    s = re.sub(r"\b[0-9a-fA-F]{32,}\b", "<hex>", s)
    return s


def report_build(exc_text, version, extra=None):
    return {"v": 1, "app": "AppRoute", "version": str(version), "ts": int(time.time()),
            "platform": platform.system() + " " + platform.release(),
            "text": report_scrub(exc_text)[-REPORT_MAX_TEXT:], "extra": report_scrub(json.dumps(extra or {}, ensure_ascii=False))}


def report_preview(rep):
    return json.dumps(rep, ensure_ascii=False, indent=2)


def report_dir(base=None):
    return os.path.join(base or SM_DIR, REPORT_DIR_NAME)


def report_queue_add(rep, base=None):
    d = report_dir(base)
    ensure_dir(d)
    name = f"{int(rep.get('ts') or time.time())}-{secrets.token_hex(3)}.json"
    atomic_write_json(os.path.join(d, name), rep)
    files = sorted(f for f in os.listdir(d) if f.endswith(".json"))
    for old in files[:-REPORT_MAX_QUEUE]:
        try:
            os.remove(os.path.join(d, old))
        except OSError:
            pass
    return name


def report_queue_list(base=None):
    d = report_dir(base)
    try:
        return sorted(f for f in os.listdir(d) if f.endswith(".json"))
    except OSError:
        return []


def report_send(url, rep, timeout=15, opener=None):
    """POST json. هر وضعیت غیر 2xx یا خطای شبکه = استثنا (گزارش در صف می‌ماند)."""
    if not re.match(r"(?i)https?://", url or ""):
        raise ValueError(fa_text('Invalid report_url'))
    op = opener or urllib.request.build_opener()
    req = urllib.request.Request(url, data=json.dumps(rep, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "AppRoute/" + APP_VERSION})
    with op.open(req, timeout=timeout) as r:
        if not 200 <= r.status < 300:
            raise OSError(f"HTTP {r.status}")


def report_flush(url, base=None, sender=None):
    """صف را می‌فرستد؛ فرستاده‌شده پاک می‌شود، اولین خطا متوقف می‌کند. -> (sent, left)."""
    sender = sender or report_send
    d = report_dir(base)
    sent = 0
    for name in report_queue_list(base):
        p = os.path.join(d, name)
        rep = atomic_read_json(p, None)
        if not isinstance(rep, dict):
            try:
                os.remove(p)
            except OSError:
                pass
            continue
        try:
            sender(url, rep)
        except Exception:
            break
        try:
            os.remove(p)
        except OSError:
            pass
        sent += 1
    return sent, len(report_queue_list(base))
