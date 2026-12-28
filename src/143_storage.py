# ---------------------------------------------------------------------------
# ST10: فضای ذخیره (توابع خالص/بدون UI): اندازه‌گیری، پاک‌کردن کش و دانلودها، پوشه‌های بی‌صاحب
# فقط کش (دوباره ساخته می‌شود) خودکار پاک می‌شود؛ لاگین‌ها و تنظیمات دست نمی‌خورند.
# ---------------------------------------------------------------------------
STORAGE_CACHE_DIRS = {"cache", "code cache", "gpucache", "dawncache", "dawnwebgpucache", "dawngraphitecache",
                      "graphitedawncache", "grshadercache", "shadercache", "crashpad", "media cache",
                      "component_crx_cache", "extensions_crx_cache", "cachestorage", "scriptcache",
                      "cacheddata", "cachedextensionvsixs", "optguideondevicemodel", "optimization_guide_model_store"}
STORAGE_AUTO_CHOICES = (("Off", 0), ("500 MB", 500), ("1 GB", 1024), ("2 GB", 2048))


def _st_is_link(entry):
    """symlink یا junction ویندوز: هرگز دنبال نمی‌شود."""
    if entry.is_symlink():
        return True
    return bool(getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400)


def storage_size(path):
    """حجم پوشه به بایت؛ فایل ناخوانا رد می‌شود."""
    total, stack = 0, [path]
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for e in entries:
                    try:
                        if _st_is_link(e):
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def _st_subdirs(path):
    try:
        with os.scandir(path) as entries:
            return [e.path for e in entries if e.is_dir(follow_symlinks=False) and not _st_is_link(e)]
    except OSError:
        return []


def storage_cache_dirs(root):
    """پوشه‌های کش داخل یک پروفایل (بدون رفتن به داخل خود آن‌ها)."""
    out, stack = [], [root]
    while stack:
        for d in _st_subdirs(stack.pop()):
            (out if os.path.basename(d).lower() in STORAGE_CACHE_DIRS else stack).append(d)
    return out


def storage_in_use(path):
    """ویندوز پوشه‌ای را که فایل بازی دارد تغییر نام نمی‌دهد؛ یعنی مرورگرش باز است."""
    probe = path + ".inuse-check"
    try:
        os.rename(path, probe)
    except OSError:
        return True
    try:
        os.rename(probe, path)
    except OSError:
        return True
    return False


def storage_profiles(sm_dir):
    """پوشه‌های پروفایلی که کش دارند."""
    return _st_subdirs(os.path.join(sm_dir, "isolated")) + [
        d for d in _st_subdirs(os.path.join(sm_dir, "ytfront")) if os.path.basename(d).startswith("browser")]


def storage_downloads(core_dir, now=None):
    """فایل‌های دانلود/نصب باقی‌مانده. فایل 10 دقیقه‌ی اخیر (شاید دانلود در جریان) دست نمی‌خورد."""
    now = now or time.time()
    out = []
    for sub in ("dl", "new", os.path.join("xray", "new")):
        for root, _dirs, files in os.walk(os.path.join(core_dir, sub)):
            for name in files:
                p = os.path.join(root, name)
                try:
                    if now - os.path.getmtime(p) > 600:
                        out.append(p)
                except OSError:
                    pass
    return out


def storage_orphans(sm_dir, items):
    """پوشه‌های isolated/clones که هیچ شورتکاتی استفاده‌شان نمی‌کند. لیست خالی = هیچ (شاید فایل لود نشده)."""
    if not items:
        return []
    ids = {str(it.get("id")) for it in items}
    cloned = {str(it.get("id")) for it in items if it.get("clone")}
    text = json.dumps(items, ensure_ascii=False, default=str).replace("\\\\", "/").lower()
    out = []
    for kind, used in (("isolated", ids), ("clones", cloned)):
        for d in _st_subdirs(os.path.join(sm_dir, kind)):
            name = os.path.basename(d)
            # تکثیرشده‌ی یک شورتکات ممکن است هنوز به پوشه‌ی شورتکات اصلی اشاره کند
            if name not in used and f"{kind}/{name}".lower() not in text:
                out.append(d)
    return out


def storage_report(data_root_dir, sm_dir, core_dir, items):
    """-> {total, cache, downloads, profiles, orphans, orphan_dirs} به بایت."""
    cache = sum(storage_size(c) for p in storage_profiles(sm_dir) for c in storage_cache_dirs(p))
    down = 0
    for p in storage_downloads(core_dir):
        try:
            down += os.path.getsize(p)
        except OSError:
            pass
    orphan_dirs = storage_orphans(sm_dir, items)
    profiles = sum(storage_size(os.path.join(sm_dir, k)) for k in ("isolated", "clones", "ytfront"))
    return {"total": storage_size(data_root_dir), "cache": cache, "downloads": down, "profiles": profiles,
            "orphans": sum(storage_size(d) for d in orphan_dirs), "orphan_dirs": orphan_dirs}


def storage_clean_cache(sm_dir, core_dir):
    """کش پروفایل‌های بسته + دانلودهای قدیمی. -> (بایت آزادشده, تعداد پروفایل بازِ ردشده)"""
    freed = busy = 0
    for profile in storage_profiles(sm_dir):
        caches = storage_cache_dirs(profile)
        if not caches:
            continue
        if storage_in_use(profile):
            busy += 1
            continue
        for c in caches:
            before = storage_size(c)
            shutil.rmtree(c, ignore_errors=True)
            freed += before - storage_size(c)
    for p in storage_downloads(core_dir):
        try:
            size = os.path.getsize(p)
            os.remove(p)
            freed += size
        except OSError:
            pass
    return freed, busy


def storage_remove_dirs(dirs):
    """-> (بایت آزادشده, تعداد ردشده چون باز است)"""
    freed = busy = 0
    for d in dirs:
        if storage_in_use(d):
            busy += 1
            continue
        before = storage_size(d)
        shutil.rmtree(d, ignore_errors=True)
        freed += before - storage_size(d)
    return freed, busy


