# ---------- M4: شورتکات خاص (قالب برنامه‌های معروف)؛ همه‌ی توابع این‌جا بدون UI هستند ----------
SPECIAL_EXES = {      # نام exe (lowercase) -> (نوع قالب، عنوان)
    "chrome.exe": ("chromium", "Google Chrome"), "msedge.exe": ("chromium", "Microsoft Edge"),
    "brave.exe": ("chromium", "Brave"), "vivaldi.exe": ("chromium", "Vivaldi"),
    "firefox.exe": ("firefox", "Firefox"), "telegram.exe": ("telegram", "Telegram Desktop"),
    "code.exe": ("vscode", "VS Code"), "wt.exe": ("wt", "Windows Terminal"),
    "notepad++.exe": ("notepadpp", "Notepad++")}
SPECIAL_TITLES = {"chromium": "Chromium browser", "firefox": "Firefox", "telegram": "Telegram Desktop",
                  "vscode": "VS Code", "wt": "Windows Terminal", "notepadpp": "Notepad++",
                  "generic": "Generic program"}
# فیلدهای هر قالب: (کلید, برچسب, نوع: profile|text|check|dir|file)
SPECIAL_FIELDS = {
    "chromium": [("profile", "Profile", "profile"), ("url", "Open URL", "text"),
                 ("app_mode", "App mode (window without tabs, needs URL)", "check"),
                 ("new_window", "New window", "check"), ("incognito", "Incognito / InPrivate", "check"),
                 ("user_data_dir", "Separate User Data dir (optional; empty = your normal browser profile)", "dir")],
    "firefox": [("profile", "Profile", "profile"), ("url", "Open URL", "text"),
                ("private", "Private window", "check"), ("no_remote", "Run separate instance (-no-remote)", "check")],
    "telegram": [("workdir", "Data folder (-workdir)", "dir"), ("many", "Allow many instances (-many)", "check")],
    "vscode": [("folder", "Folder / workspace", "dir"), ("profile", "Profile name", "text"),
               ("user_data_dir", "User data dir (optional; empty = automatic isolated settings)", "dir"), ("new_window", "New window", "check")],
    "wt": [("profile", "Terminal profile name", "text"), ("startdir", "Start directory", "dir")],
    "notepadpp": [("file", "Open file", "file"), ("multi", "Allow multiple instances", "check")],
    "generic": [("start_in", "Start in", "dir")],
}


FA_UI.setdefault("Separate User Data dir (optional; empty = your normal browser profile)",
                 "پوشه‌ی داده‌ی جدا (اختیاری؛ خالی = پروفایل معمولی مرورگر)")
SPECIAL_EXES.update({k + ".exe": v for k, v in {
    "opera": ("chromium", "Opera"), "steam": ("steam", "Steam"), "unity": ("unity", "Unity Editor"),
    "obs64": ("obs", "OBS Studio"), "explorer": ("explorer", "Explorer"), "cmd": ("cmd", "Command Prompt"),
    "powershell": ("powershell", "PowerShell"), "pwsh": ("powershell", "PowerShell 7"),
    "claude": ("claude", "Claude Desktop"), "claude-desktop": ("claude", "Claude Desktop")}.items()})
SPECIAL_TITLES.update({"steam": "Steam", "unity": "Unity Editor", "obs": "OBS Studio", "explorer": "Explorer",
                       "cmd": "Command Prompt", "powershell": "PowerShell", "claude": "Claude Desktop"})
SPECIAL_FIELDS.update({
    "claude": [("account", "Account name (own login + own data folder)", "text"),
               ("user_data_dir", "Data folder (--user-data-dir)", "dir")],
    "steam": [("appid", "Game App ID (-applaunch)", "text")],
    "unity": [("project", "Project folder", "dir")],
    "obs": [("profile", "OBS profile name", "text"), ("collection", "Scene collection", "text")],
    "explorer": [("folder", "Folder to open", "dir")],
    "cmd": [("command", "Command (/k)", "text"), ("start_in", "Start in", "dir")],
    "powershell": [("command", "Command", "text"), ("start_in", "Start in", "dir")],
})
SHARED_EXE_KINDS = ("chromium", "firefox", "telegram", "claude")   # چند پروفایل/اکانت، یک exe
USER_ARGS, USER_APPS = {}, []      # قالب‌های کاربر از special_templates.json


def load_special_templates(path):
    """{"app.exe": {"title", "path", "fields": [{"key", "label", "type", "arg": "--x={}"}]}}؛ خطا = قالب‌های داخلی."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
        USER_APPS.clear()
        for exe, t in data.items():
            exe, kind = exe.lower(), "user:" + exe.lower()
            fields = [(str(x["key"]), str(x.get("label") or x["key"]),
                       x.get("type") if x.get("type") in ("check", "dir", "file") else "text", str(x.get("arg") or "{}"))
                      for x in t.get("fields", [])]
            title = str(t.get("title") or exe)
            SPECIAL_EXES[exe], SPECIAL_TITLES[kind] = (kind, title), title
            SPECIAL_FIELDS[kind] = [x[:3] for x in fields]
            USER_ARGS[kind] = [(x[0], x[3]) for x in fields]
            if t.get("path"):
                USER_APPS.append((title, os.path.expandvars(str(t["path"]))))
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass


def _base(p):
    """نام فایل از مسیر با \\ یا / (مستقل از سیستم‌عامل تا تست واحد هم معنی داشته باشد)."""
    return re.split(r"[\\/]", str(p or "").strip().strip('"'))[-1]


def special_kind(exe):
    """نوع قالب بر اساس نام exe؛ ناشناس = generic."""
    return SPECIAL_EXES.get(_base(exe).lower(), ("generic", ""))[0]


def special_title(exe):
    name = _base(exe).lower()
    return SPECIAL_EXES.get(name, ("generic", os.path.splitext(name)[0] or "Program"))[1]


def parse_chromium_profiles(text):
    """[(پوشه‌ی پروفایل, نام نمایشی)] از متن فایل Local State (profile.info_cache)؛ خطا = []."""
    try:
        cache = (json.loads(text).get("profile") or {}).get("info_cache") or {}
    except (ValueError, AttributeError):
        return []
    out = []
    for d, v in cache.items():
        v = v if isinstance(v, dict) else {}
        nm = str(v.get("name") or d)
        mail = str(v.get("user_name") or "")
        out.append((str(d), f"{nm} ({mail})" if mail and mail != nm else nm))

    def key(p):
        m = re.search(r"(\d+)$", p[0])
        return (0 if p[0] == "Default" else 1, int(m.group(1)) if m else 0, p[0].lower())

    return sorted(out, key=key)


def parse_firefox_profiles(text):
    """نام پروفایل‌های Firefox از متن profiles.ini؛ خطا = []."""
    import configparser
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cp.read_string(text)
    except configparser.Error:
        return []
    return [cp[s]["Name"] for s in cp.sections() if s.lower().startswith("profile") and cp[s].get("Name")]


def special_profiles(exe):
    """پروفایل‌های نصب‌شده برای مرورگرها: [(مقدار واقعی, برچسب)]؛ فقط خواندن فایل، خطا = []."""
    name = _base(exe).lower()
    la, ra = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    udd = {"chrome.exe": (la, "Google", "Chrome"), "msedge.exe": (la, "Microsoft", "Edge"),
           "brave.exe": (la, "BraveSoftware", "Brave-Browser"), "vivaldi.exe": (la, "Vivaldi")}.get(name)
    try:
        if udd and udd[0]:
            path = os.path.join(*udd, "User Data", "Local State")
            with open(path, encoding="utf-8") as f:
                return [(d, lbl) for d, lbl in parse_chromium_profiles(f.read())]
        if name == "firefox.exe" and ra:
            with open(os.path.join(ra, "Mozilla", "Firefox", "profiles.ini"), encoding="utf-8") as f:
                return [(n, n) for n in parse_firefox_profiles(f.read())]
    except OSError:
        pass
    return []


# ---------- U20: پروفایل ایزوله‌ی خودکار (بدون ساخت پوشه توسط کاربر) و پروکسی Firefox ----------
CHROMIUM_SKIP_DIRS = {"cache", "code cache", "gpucache", "dawncache", "grshadercache", "shadercache", "crashpad",
                      "media cache", "component_crx_cache", "cachestorage", "scriptcache"}
CHROMIUM_SKIP_FILES = {"lock", "singletonlock", "singletoncookie", "singletonsocket"}
SM_JS_BEGIN, SM_JS_END = "// SM-BEGIN (Shortcut Manager proxy; do not edit)", "// SM-END"


def chromium_root(exe):
    """پوشه‌ی User Data پیش‌فرض مرورگر (Opera ساختار متفاوت دارد → خالی). خطا = ""."""
    la = os.environ.get("LOCALAPPDATA", "")
    m = {"chrome.exe": (la, "Google", "Chrome"), "msedge.exe": (la, "Microsoft", "Edge"),
         "brave.exe": (la, "BraveSoftware", "Brave-Browser"), "vivaldi.exe": (la, "Vivaldi")}.get(_base(exe).lower())
    return os.path.join(*m, "User Data") if m and m[0] else ""


def _copy_tree(src, dst, skip_dirs, skip_files, stat):
    os.makedirs(dst, exist_ok=True)
    for e in os.scandir(src):
        try:
            if e.is_dir(follow_symlinks=False):
                if e.name.lower() not in skip_dirs:
                    _copy_tree(e.path, os.path.join(dst, e.name), skip_dirs, skip_files, stat)
            elif e.name.lower() not in skip_files:
                shutil.copy2(e.path, os.path.join(dst, e.name))
                stat[0] += 1
        except OSError:
            stat[1] += 1                 # فایل قفل‌شده (مرورگر باز بود)


def clone_chromium_profile(src_root, profile, dst_root):
    """یک پروفایل Chromium (بدون کش) + Local State (با فهرست پروفایل‌های محدودشده) → (کپی‌شده, ردشده). خطا = OSError."""
    src = os.path.join(src_root, profile)
    if not os.path.isdir(src):
        raise OSError(f"profile folder not found: {src}")
    stat = [0, 0]
    _copy_tree(src, os.path.join(dst_root, profile), CHROMIUM_SKIP_DIRS, CHROMIUM_SKIP_FILES, stat)
    ls = os.path.join(src_root, "Local State")
    if os.path.isfile(ls):
        try:
            with open(ls, encoding="utf-8") as f:
                d = json.load(f)
            pr = d.setdefault("profile", {})
            pr["info_cache"] = {k: v for k, v in (pr.get("info_cache") or {}).items() if k == profile}
            pr["last_used"], pr["last_active_profiles"] = profile, [profile]
            pr["profiles_order"] = [profile]
            with open(os.path.join(dst_root, "Local State"), "w", encoding="utf-8") as f:
                json.dump(d, f)
            stat[0] += 1
        except (OSError, ValueError):
            try:
                shutil.copy2(ls, os.path.join(dst_root, "Local State"))
                stat[0] += 1
            except OSError:
                stat[1] += 1
    return stat[0], stat[1]


def clone_vscode_user(src_root, dst_root):
    """تنظیمات VS Code (settings/keybindings/snippets) به پوشه‌ی جدید. → (کپی‌شده, ردشده)"""
    stat = [0, 0]
    user = os.path.join(src_root, "User")
    os.makedirs(os.path.join(dst_root, "User"), exist_ok=True)
    for name in ("settings.json", "keybindings.json"):
        p = os.path.join(user, name)
        if os.path.isfile(p):
            try:
                shutil.copy2(p, os.path.join(dst_root, "User", name))
                stat[0] += 1
            except OSError:
                stat[1] += 1
    if os.path.isdir(os.path.join(user, "snippets")):
        _copy_tree(os.path.join(user, "snippets"), os.path.join(dst_root, "User", "snippets"), set(), set(), stat)
    return stat[0], stat[1]


CLONE_BUDGET = 1536 * 1048576


def clone_copy_size(src, hardlink, small=20 * 1048576, limit=CLONE_BUDGET):
    """TT4: حجم تقریبی کپی clone_app_tree (hardlink = هم‌درایو: فایل‌های بزرگ کپی نمی‌شوند). بعد از عبور از limit متوقف می‌شود."""
    total = 0
    for root, _dirs, files in os.walk(src):
        for name in files:
            try:
                size = os.path.getsize(os.path.join(root, name))
            except OSError:
                continue
            if hardlink and size >= small:
                continue
            total += size
            if total > limit:
                return total
    return total


def clone_app_tree(src, dst, copy_budget=CLONE_BUDGET, small=20 * 1048576):
    """U21: کپی پوشهٔ برنامه به dst تا مسیر exe منحصربه‌فرد شود. فایل بزرگ (>= small) hardlink (هم‌درایو، بدون مصرف دیسک)،
    وگرنه کپی (فایل‌های کوچک ممکن است config/دیتا باشند و نباید با اصل مشترک شوند). حد بودجهٔ کپیِ واقعی را رد کند؛
    خطا = OSError. -> (hardlink, copy, copied_bytes)"""
    st = [0, 0, 0]
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        out = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(out, exist_ok=True)
        for name in files:
            a, b = os.path.join(root, name), os.path.join(out, name)
            size = os.path.getsize(a)
            if size >= small:
                try:
                    os.link(a, b)
                    st[0] += 1
                    continue
                except OSError:
                    pass
            st[2] += size
            if st[2] > copy_budget:
                raise OSError(f"app folder too large to clone (> {copy_budget // 1048576} MB of copies)")
            shutil.copy2(a, b)
            st[1] += 1
    return tuple(st)


def firefox_profile_path(name, base=None):
    """مسیر پوشه‌ی پروفایل Firefox از profiles.ini (خطا/پیدا نشد = "")."""
    import configparser
    root = base or os.path.join(os.environ.get("APPDATA", ""), "Mozilla", "Firefox")
    try:
        with open(os.path.join(root, "profiles.ini"), encoding="utf-8") as f:
            text = f.read()
        cp = configparser.ConfigParser(strict=False, interpolation=None)
        cp.read_string(text)
    except (OSError, configparser.Error):
        return ""
    for s in cp.sections():
        if s.lower().startswith("profile") and cp[s].get("Name") == name and cp[s].get("Path"):
            p = cp[s]["Path"].replace("/", os.sep)
            return p if cp[s].get("IsRelative", "1") == "0" else os.path.join(root, p)
    return ""


def firefox_userjs_update(text, port):
    """user.js: بلاک پروکسی ما را جایگزی می‌کند. port=None: اگر بلاک قبلی بود به «System proxy» برمی‌گرداند، وگرنه دست نمی‌زند."""
    pat = re.compile(re.escape(SM_JS_BEGIN) + r".*?" + re.escape(SM_JS_END) + r"\r?\n?", re.S)
    had = bool(pat.search(text))
    text = pat.sub("", text)
    if port:
        lines = ['user_pref("network.proxy.type", 1);', 'user_pref("network.proxy.socks", "127.0.0.1");',
                 f'user_pref("network.proxy.socks_port", {int(port)});', 'user_pref("network.proxy.socks_version", 5);',
                 'user_pref("network.proxy.socks_remote_dns", true);',
                 'user_pref("network.proxy.no_proxies_on", "localhost, 127.0.0.1");',
                 'user_pref("media.peerconnection.ice.proxy_only_if_behind_proxy", true);',
                 'user_pref("media.peerconnection.ice.default_address_only", true);']
    elif had:
        lines = ['user_pref("network.proxy.type", 5);', 'user_pref("network.proxy.socks", "");',
                 'user_pref("network.proxy.socks_port", 0);']
    else:
        return text
    if text and not text.endswith("\n"):
        text += "\n"
    return text + SM_JS_BEGIN + "\n" + "\n".join(lines) + "\n" + SM_JS_END + "\n"


def claude_msix_exe():
    """مسیر Claude.exe نسخه‌ی MSIX/Store از Get-AppxPackage (نشد/غیر ویندوز = ""). فقط خواندن؛ نام مسیرها از مستندات نصب واقعی تایید نشده (Browse همیشه هست)."""
    if not IS_WIN:
        return ""
    try:
        out = subprocess.run(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                              "(Get-AppxPackage -Name '*Claude*' | Select-Object -First 1).InstallLocation"],
                             capture_output=True, text=True, timeout=8, creationflags=NO_WINDOW).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    for rel in ("app\\Claude.exe", "Claude.exe", "app\\claude.exe"):
        p = os.path.join(out, rel) if out else ""
        if p and os.path.isfile(p):
            return p
    return ""


def find_special_apps():
    """[(عنوان, مسیر exe)] برنامه‌های معروف نصب‌شده (App Paths + مسیرهای رایج)؛ فقط خواندن."""
    found, seen = [], set()
    env = os.environ.get
    pf, pf86, la, ra = env("PROGRAMFILES", ""), env("PROGRAMFILES(X86)", ""), env("LOCALAPPDATA", ""), env("APPDATA", "")
    common = {"chrome.exe": [(pf, "Google", "Chrome", "Application"), (pf86, "Google", "Chrome", "Application"),
                             (la, "Google", "Chrome", "Application")],
              "msedge.exe": [(pf86, "Microsoft", "Edge", "Application"), (pf, "Microsoft", "Edge", "Application")],
              "brave.exe": [(pf, "BraveSoftware", "Brave-Browser", "Application"),
                            (la, "BraveSoftware", "Brave-Browser", "Application")],
              "vivaldi.exe": [(la, "Vivaldi", "Application")],
              "firefox.exe": [(pf, "Mozilla Firefox"), (pf86, "Mozilla Firefox")],
              "telegram.exe": [(ra, "Telegram Desktop")],
              "code.exe": [(la, "Programs", "Microsoft VS Code"), (pf, "Microsoft VS Code")],
              "wt.exe": [(la, "Microsoft", "WindowsApps")],
              "notepad++.exe": [(pf, "Notepad++"), (pf86, "Notepad++")]}
    win = env("WINDIR", "")
    common.update({"opera.exe": [(la, "Programs", "Opera")], "steam.exe": [(pf86, "Steam")],
                   "obs64.exe": [(pf, "obs-studio", "bin", "64bit")], "explorer.exe": [(win,)],
                   "cmd.exe": [(win, "System32")], "pwsh.exe": [(pf, "PowerShell", "7")],
                   "powershell.exe": [(win, "System32", "WindowsPowerShell", "v1.0")],
                   "claude.exe": [(la, "AnthropicClaude"), (la, "Programs", "Claude"), (pf, "Claude")],
                   "claude-desktop.exe": [(la, "Microsoft", "WindowsApps")]})
    reg = {}
    if IS_WIN:
        try:
            import winreg
            for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                for exe in common:
                    try:
                        with winreg.OpenKey(root, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as k:
                            reg.setdefault(exe, str(winreg.QueryValueEx(k, "")[0]).strip('"'))
                    except OSError:
                        pass
        except ImportError:
            pass
    for exe, dirs in common.items():
        cands = ([reg[exe]] if exe in reg else []) + [os.path.join(*d, exe) for d in dirs if d[0]]
        for c in cands:
            if c and os.path.isfile(c) and os.path.normcase(c) not in seen:
                seen.add(os.path.normcase(c))
                found.append((SPECIAL_EXES[exe][1], os.path.normpath(c)))
                break
    if not any(t == "Claude Desktop" for t, _p in found):      # نسخه‌ی Store/MSIX مسیر ثابت ندارد
        msix = claude_msix_exe()
        if msix:
            found.append(("Claude Desktop", os.path.normpath(msix)))
    return found + [(t, os.path.normpath(p)) for t, p in USER_APPS if os.path.isfile(p)]


def build_special_args(kind, opts, exe=""):
    """رشته‌ی آرگومان‌ها بر اساس قالب و گزینه‌ها (کوتیشن مسیر/URL با فاصله و فارسی درست)."""
    o = {k: (v.strip() if isinstance(v, str) else v) for k, v in (opts or {}).items()}
    a = []
    if kind == "chromium":
        if o.get("profile"):
            a.append(f"--profile-directory={o['profile']}")
        if o.get("user_data_dir"):
            a.append(f"--user-data-dir={o['user_data_dir']}")
        if o.get("new_window"):
            a.append("--new-window")
        if o.get("incognito"):
            a.append("-inprivate" if _base(exe).lower() == "msedge.exe" else "--incognito")
        if o.get("url") and o.get("app_mode"):
            a.append(f"--app={o['url']}")
        elif o.get("url"):
            a.append(o["url"])
    elif kind == "firefox":
        if o.get("profile"):
            a += ["-P", o["profile"]]
        if o.get("no_remote"):
            a.append("-no-remote")
        if o.get("private"):
            a.append("-private-window")
        if o.get("url"):
            a.append(o["url"])
    elif kind == "telegram":
        if o.get("workdir"):
            a += ["-workdir", o["workdir"]]
        if o.get("many"):
            a.append("-many")
    elif kind == "vscode":
        if o.get("new_window"):
            a.append("-n")
        if o.get("profile"):
            a += ["--profile", o["profile"]]
        if o.get("user_data_dir"):
            a += ["--user-data-dir", o["user_data_dir"]]
        if o.get("folder"):
            a.append(o["folder"])
    elif kind == "wt":
        if o.get("profile"):
            a += ["-p", o["profile"]]
        if o.get("startdir"):
            a += ["-d", o["startdir"]]
    elif kind == "notepadpp":
        if o.get("multi"):
            a.append("-multiInst")
        if o.get("file"):
            a.append(o["file"])
    elif kind == "claude":      # Electron/Chromium: هر --user-data-dir = یک لاگین و یک پنجره‌ی جدا
        udd = o.get("user_data_dir")
        if not udd and o.get("account"):
            acct = re.sub(r'[\\/:*?"<>|\s]+', "_", str(o["account"])).strip("._") or "account"
            udd = os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), "ClaudeProfiles", acct)
        if udd:
            a.append(f"--user-data-dir={udd}")
    elif kind == "steam" and o.get("appid"):
        a += ["-applaunch", o["appid"]]
    elif kind == "unity" and o.get("project"):
        a += ["-projectPath", o["project"]]
    elif kind == "obs":
        for k in ("profile", "collection"):
            if o.get(k):
                a += ["--" + k, o[k]]
    elif kind == "explorer" and o.get("folder"):
        a.append(o["folder"])
    s = subprocess.list2cmdline(a)
    if kind in ("cmd", "powershell") and o.get("command"):     # دستور خام؛ کوتیشن دست کاربر است
        s = ("/k " if kind == "cmd" else "-NoExit -Command ") + o["command"]
    for key, arg in USER_ARGS.get(kind, []):
        val = o.get(key)
        if val:
            part = arg if val is True else arg.replace("{}", subprocess.list2cmdline([val]))
            s = (s + " " + part).strip()
    extra = str(o.get("extra") or "").strip()      # آرگومان آزادِ کاربر؛ همان که نوشته می‌شود
    return (s + " " + extra).strip()


def build_special_cmdline(exe, kind, opts):
    """(Target, Start in) برای یک آیتم عادی: '"exe" args'."""
    exe = str(exe or "").strip().strip('"')
    args = build_special_args(kind, opts, exe)
    start_in = str((opts or {}).get("start_in") or "").strip()
    return f'"{exe}"' + (" " + args if args else ""), start_in or os.path.dirname(exe)


def suggest_special_name(exe, kind, opts, profile_label=""):
    """نام پیشنهادی مثل «Chrome — Work»."""
    base = special_title(exe) or "Program"
    o = opts or {}
    tail = profile_label or o.get("profile") or ""
    if not tail and kind == "telegram" and o.get("workdir"):
        tail = _base(str(o["workdir"]).rstrip("\\/"))
    if not tail and kind == "claude":
        tail = str(o.get("account") or "").strip() or _base(str(o.get("user_data_dir") or "").rstrip("\\/"))
    if not tail and kind == "vscode" and o.get("folder"):
        tail = _base(str(o["folder"]).rstrip("\\/"))
    if not tail and kind == "chromium" and o.get("url"):
        tail = re.sub(r"^https?://(www\.)?", "", str(o["url"]))[:30]
    return f"{base} \u2014 {tail}" if tail else base


def set_priority(proc, flag):
    """اولویت پروسه‌ی ShellProc (Popen با creationflags ست می‌شه)."""
    h = getattr(proc, "_handle", None)
    if not flag or not h or not hasattr(proc, "k"):
        return
    try:
        import ctypes
        proc.k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        proc.k.SetPriorityClass(h, flag)
    except Exception:
        pass


def spawn_unelevated(cmd, cwd, env, flags, show):
    """اجرای cmd با توکن غیر-ادمینِ explorer (CreateProcessWithTokenW)؛ ShellProc برمی‌گردونه. خطا = OSError."""
    import ctypes
    from ctypes import wintypes as wt
    V = ctypes.c_void_p
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    u = ctypes.WinDLL("user32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)

    class SI(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR), ("lpTitle", wt.LPWSTR),
                    ("dwX", wt.DWORD), ("dwY", wt.DWORD), ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD),
                    ("dwXCountChars", wt.DWORD), ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD),
                    ("dwFlags", wt.DWORD), ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD),
                    ("lpReserved2", V), ("hStdInput", V), ("hStdOutput", V), ("hStdError", V)]

    class PI(ctypes.Structure):
        _fields_ = [("hProcess", V), ("hThread", V), ("dwProcessId", wt.DWORD), ("dwThreadId", wt.DWORD)]

    u.GetShellWindow.restype = V
    u.GetWindowThreadProcessId.argtypes = [V, ctypes.POINTER(wt.DWORD)]
    k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k.OpenProcess.restype = V
    k.CloseHandle.argtypes = [V]
    k.GetExitCodeProcess.argtypes = [V, ctypes.POINTER(ctypes.c_ulong)]
    k.QueryFullProcessImageNameW.argtypes = [V, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    a.OpenProcessToken.argtypes = [V, wt.DWORD, ctypes.POINTER(V)]
    a.DuplicateTokenEx.argtypes = [V, wt.DWORD, V, ctypes.c_int, ctypes.c_int, ctypes.POINTER(V)]
    a.CreateProcessWithTokenW.argtypes = [V, wt.DWORD, wt.LPCWSTR, wt.LPWSTR, wt.DWORD, V, wt.LPCWSTR, V, V]
    hwnd = u.GetShellWindow()
    if not hwnd:
        raise OSError("Explorer shell window not found (cannot get a normal-user token).")
    pid = wt.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    hp = k.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not hp:
        raise ctypes.WinError(ctypes.get_last_error())
    tok, prim = V(), V()
    try:
        if not a.OpenProcessToken(hp, 0x0002, ctypes.byref(tok)):          # TOKEN_DUPLICATE
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(hp)
    try:
        if not a.DuplicateTokenEx(tok, 0x02000000, None, 2, 1, ctypes.byref(prim)):   # MAXIMUM_ALLOWED, Impersonation, Primary
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(tok)
    blk = None
    if env:
        s = "".join(f"{n}={v}\0" for n, v in sorted(env.items(), key=lambda kv: kv[0].upper())) + "\0"
        blk = (ctypes.c_wchar * len(s))(*s)
    si = SI()
    si.cb = ctypes.sizeof(SI)
    si.lpDesktop = "winsta0\\default"
    if show != 1:
        si.dwFlags, si.wShowWindow = 1, show
    pi = PI()
    line = ctypes.create_unicode_buffer(cmd)
    try:
        ok = a.CreateProcessWithTokenW(prim, 0, None, line, (flags or 0) | 0x400,
                                       ctypes.cast(blk, V) if blk is not None else None, cwd,
                                       ctypes.cast(ctypes.byref(si), V), ctypes.cast(ctypes.byref(pi), V))
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(prim)
    k.CloseHandle(pi.hThread)
    buf = ctypes.create_unicode_buffer(1024)
    size = wt.DWORD(1024)
    image = buf.value if k.QueryFullProcessImageNameW(pi.hProcess, 0, buf, ctypes.byref(size)) else None
    return ShellProc(pi.hProcess, pi.dwProcessId, image, k)


def adv_launch(adv, cmd, cwd, env, link):
    """اجرای آیتم با گزینه‌های Advanced (فقط وقتی غیرپیش‌فرض‌اند). ShellProc/Popen؛ خطا = OSError."""
    prio, show = _ADV_PRIO[adv["priority"]], _ADV_SHOW[adv["window"]]
    is_link = link.lower().endswith((".lnk", ".url")) and os.path.isfile(link)
    if adv["run_as"] == "normal":
        if not IS_WIN:
            raise OSError("Run as Normal user is Windows only.")
        if is_link:
            raise OSError("Run as Normal user needs an exe Target (not .lnk/.url).")
        return spawn_unelevated(cmd, cwd, env, prio, show)
    elevate = IS_WIN and adv["run_as"] == "admin" and not is_admin()
    if IS_WIN and (elevate or (is_link and env is None)):
        if is_link:
            target, params = link, None
        else:
            target, params = split_target(cmd)
        proc = shell_start(target, cwd, show=show, verb="runas" if elevate else None, params=params)
        set_priority(proc, prio)
        return proc
    kw = {}
    if IS_WIN and show != 1:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= 1
        si.wShowWindow = show
        kw["startupinfo"] = si
    return subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=prio if IS_WIN else 0, **kw)


def parse_hhmm(text):
    """"H:MM" -> "HH:MM"؛ خالی = ""؛ نامعتبر = None."""
    text = (text or "").strip()
    if not text:
        return ""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def schedule_key(cfg, now):
    """اگه الان دقیقه‌ی زمان‌بندی‌شده‌ست یه کلید یکتا برمی‌گردونه، وگرنه None."""
    t = time.localtime(now)
    if not cfg["schedule"] or cfg["schedule"] != time.strftime("%H:%M", t):
        return None
    if cfg["days"] and t.tm_wday not in cfg["days"]:
        return None
    return time.strftime("%Y-%m-%d %H:%M", t)


class HistStore:
    """جدول sessions و cooldowns در stats.db. خطای دیتابیس هیچ‌وقت برنامه رو نمی‌ندازه."""

    def __init__(self, path, now=None):
        self.path = path
        cut = (now or time.time()) - HIST_KEEP_DAYS * 86400
        self._run("CREATE TABLE IF NOT EXISTS sessions(app TEXT, name TEXT, start REAL, stop REAL, reason TEXT)")
        self._run("CREATE TABLE IF NOT EXISTS cooldowns(app TEXT, name TEXT, start REAL, stop REAL)")
        self._run("DELETE FROM sessions WHERE stop < ?", (cut,))
        self._run("DELETE FROM cooldowns WHERE stop < ?", (cut,))

    def _run(self, sql, args=()):
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            db = sqlite3.connect(self.path, timeout=1)
            try:
                with db:
                    return db.execute(sql, args).fetchall()
            finally:
                db.close()
        except (sqlite3.Error, OSError):
            return []

    def session(self, app, name, start, stop, reason):
        self._run("INSERT INTO sessions VALUES(?,?,?,?,?)", (app, name, start, stop, reason))

    def cooldown(self, app, name, until, now):
        """until > now = شروع یا تغییر؛ غیر این = پایان کول‌داون باز."""
        open_row = self._run("SELECT rowid FROM cooldowns WHERE app=? AND stop>?", (app, now))
        if until > now:
            if open_row:
                self._run("UPDATE cooldowns SET stop=? WHERE rowid=?", (until, open_row[0][0]))
            else:
                self._run("INSERT INTO cooldowns VALUES(?,?,?,?)", (app, name, now, until))
        elif open_row:
            self._run("UPDATE cooldowns SET stop=? WHERE rowid=?", (now, open_row[0][0]))

    def rows(self, since):
        return (self._run("SELECT app,name,start,stop,reason FROM sessions WHERE stop>=? ORDER BY start", (since,)),
                self._run("SELECT app,name,start,stop FROM cooldowns WHERE start>=? ORDER BY start", (since,)))


def hist_summary(sessions, cooldowns, since):
    """-> ({app: {name,count,total,max,cooldowns}}, {روز: ثانیه})؛ نشست‌ها از since بریده می‌شن."""
    apps, days = {}, {}

    def row(app, name):
        r = apps.setdefault(app, {"name": name, "count": 0, "total": 0.0, "max": 0.0, "cooldowns": 0})
        r["name"] = name
        return r
    for app, name, start, stop, _reason in sessions:
        start = max(start, since)
        dur = max(0.0, stop - start)
        r = row(app, name)
        r["count"], r["total"], r["max"] = r["count"] + 1, r["total"] + dur, max(r["max"], dur)
        t = start
        while t < stop:               # تقسیم بین روزها
            lt = time.localtime(t)
            nxt = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + 1, 0, 0, 0, 0, 0, -1))
            key = time.strftime("%m-%d", lt)
            days[key] = days.get(key, 0.0) + min(stop, nxt) - t
            t = nxt
    for app, name, _start, _stop in cooldowns:
        row(app, name)["cooldowns"] += 1
    return apps, days


def fuzzy_score(query, text):
    """9C.9: حروف query به ترتیب در text؛ عدد کمتر = بهتر؛ None = نمی‌خوره."""
    q, t = "".join(query.casefold().split()), text.casefold()
    if q in t:
        return t.index(q)
    pos = -1
    for ch in q:
        pos = t.find(ch, pos + 1)
        if pos < 0:
            return None
    return 1000 + pos


# ---------------------------------------------------------------------------
# 9B: نماهای لیست برنامه‌ها (Table / Icon table / Icons)
# مدل همان Treeview است (ترتیب و انتخاب)؛ نمای Icons فقط یک نمای دیگر از همان است.
VIEW_MODES = (("table", "Table"), ("icontable", "Icon table"), ("icons", "Icons"))
ICON_PX = {"small": 32, "medium": 48, "large": 96}
TABLE_ICON_PX = {"small": 24, "medium": 32, "large": 48}
ICON_STEPS = 48
ICON_COLORS = ((66, 133, 244), (219, 68, 55), (15, 157, 88), (171, 71, 188), (0, 151, 167),
               (239, 108, 0), (93, 64, 55), (84, 110, 122))
_GLYPHS = {   # فونت 5x7 برای آیکون جایگزین (هر ردیف 5 بیت)
    "A": (14, 17, 17, 31, 17, 17, 17), "B": (30, 17, 17, 30, 17, 17, 30), "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30), "E": (31, 16, 16, 30, 16, 16, 31), "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15), "H": (17, 17, 17, 31, 17, 17, 17), "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12), "K": (17, 18, 20, 24, 20, 18, 17), "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17), "N": (17, 25, 21, 19, 17, 17, 17), "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16), "Q": (14, 17, 17, 17, 21, 18, 13), "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30), "T": (31, 4, 4, 4, 4, 4, 4), "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4), "W": (17, 17, 17, 21, 21, 21, 10), "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4), "Z": (31, 1, 2, 4, 8, 16, 31),
    "0": (14, 17, 19, 21, 25, 17, 14), "1": (4, 12, 4, 4, 4, 4, 14), "2": (14, 17, 1, 2, 4, 8, 31),
    "3": (31, 2, 4, 2, 1, 17, 14), "4": (2, 6, 10, 18, 31, 2, 2), "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (6, 8, 16, 30, 17, 17, 14), "7": (31, 1, 2, 4, 8, 8, 8), "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 2, 12),
}


def rgba_png(w, h, bgra):
    """PNG با شفافیت (رنگ نوع 6)."""
    import struct
    import zlib
    rgba = bytearray(bgra)
    rgba[0::4], rgba[2::4] = bgra[2::4], bgra[0::4]
    rows = b"".join(b"\0" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 3)) + chunk(b"IEND", b""))


def icon_color(name):
    return ICON_COLORS[hashlib.md5(str(name).encode("utf-8", "replace")).digest()[0] % len(ICON_COLORS)]


def fallback_bgra(size, name):
    """مربع گرد رنگ ثابت با حرف اول (فارسی/نامشخص: شکل پنجره)."""
    r, g, b = icon_color(name)
    px = bytearray(bytes((b, g, r, 255)) * (size * size))
    rad = max(2, size // 6)
    for y in range(rad):
        for x in range(rad):
            if (rad - x - 0.5) ** 2 + (rad - y - 0.5) ** 2 > rad * rad:
                for cx, cy in ((x, y), (size - 1 - x, y), (x, size - 1 - y), (size - 1 - x, size - 1 - y)):
                    px[(cy * size + cx) * 4 + 3] = 0

    def box(x0, y0, x1, y1):
        row = b"\xff\xff\xff\xff" * max(0, x1 - x0)
        for y in range(y0, y1):
            px[(y * size + x0) * 4:(y * size + x1) * 4] = row

    ch = next((c for c in str(name) if c.isalnum()), "")
    ch = ch.translate(_DIGITS).upper()
    glyph = _GLYPHS.get(ch)
    if glyph:
        k = max(1, size // 11)
        ox, oy = (size - 5 * k) // 2, (size - 7 * k) // 2
        for gy, bits in enumerate(glyph):
            for gx in range(5):
                if bits & (16 >> gx):
                    box(ox + gx * k, oy + gy * k, ox + (gx + 1) * k, oy + (gy + 1) * k)
    else:
        a, z, t = size // 4, size - size // 4, max(1, size // 16)
        box(a, a, z, a + 3 * t)
        for x0, y0, x1, y1 in ((a, a, a + t, z), (z - t, a, z, z), (a, z - t, z, z)):
            box(x0, y0, x1, y1)
    return bytes(px)


def cooldown_step(fraction):
    """کسر باقی‌مانده -> 0..ICON_STEPS (تا وقتی ذره‌ای مانده، صفر نشود)."""
    import math
    return max(0, min(ICON_STEPS, math.ceil(fraction * ICON_STEPS - 1e-9)))



