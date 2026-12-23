# ---------- 8.13: پر کردن فرم (معادل autofill.js با UI Automation) ----------
PROFILE_FIELDS = (("firstName", "نام"), ("lastName", "نام خانوادگی"), ("email", "ایمیل"), ("phone", "شماره موبایل"),
                  ("username", "نام کاربری"), ("nationalId", "کد ملی"), ("birthdate", "تاریخ تولد"), ("country", "کشور"),
                  ("state", "استان"), ("city", "شهر"), ("postalCode", "کد پستی"), ("company", "شرکت / سازمان"),
                  ("jobTitle", "سمت شغلی"), ("website", "وب‌سایت"), ("address", "آدرس کامل"))
_LATIN_DIGIT_KEYS = ("phone", "nationalId", "postalCode", "birthdate")
FILL_HOTKEY = (0x0001 | 0x0004 | 0x4000, 0x46)      # MOD_ALT | MOD_SHIFT | MOD_NOREPEAT + F
BROWSER_EXES = CHROMIUM_EXES | {"firefox.exe"}
# فیلدهای رمز، پرداخت، کد تأیید و جستجو هرگز پر نمی‌شن
_FILL_DENY = re.compile(r"passw|\bpin\b|\bcard|cvv|cvc|expir|iban|\botp\b|captcha|coupon|promo|search|"
                        r"رمز|کارت|شبا|کپچا|تخفیف|جستجو|کد تایید|کد امنیتی|کد فعال|نام پدر|نام مادر|father|mother")
# ترتیب مهمه: اولین قاعده‌ی جور شده برنده‌ست
_FILL_RULES = tuple((k, re.compile(p)) for k, p in (
    ("nationalId", r"national ?id|melli|کد ملی|شماره ملی|\bssn\b"),
    ("postalCode", r"postal|\bzip|post ?code|کد پستی"),
    ("email", r"e ?mail|ایمیل|پست الکترونیک"),
    ("phone", r"phone|mobile|\btel\b|\bcell|whatsapp|تلفن|موبایل|همراه|تماس"),
    ("username", r"user ?name|user ?id|\blogin\b|نام کاربری"),
    ("fullName", r"full ?name|your name|نام و نام خانوادگی|نام و فامیل|نام کامل|نام و نام"),
    ("lastName", r"last ?name|family ?name|surname|\blname\b|نام خانوادگی|فامیل"),
    ("company", r"company|organi[sz]ation|employer|شرکت|سازمان|محل کار"),
    ("jobTitle", r"\bjob\b|position|occupation|سمت|شغل"),
    ("firstName", r"first ?name|given ?name|forename|\bfname\b"),
    ("website", r"website|web site|\burl\b|homepage|سایت"),
    ("birthdate", r"birth|\bdob\b|\bbday\b|تولد"),
    ("state", r"\bstate\b|province|region|استان"),
    ("city", r"\bcity\b|\btown\b|شهر"),
    ("country", r"country|کشور"),
    ("address", r"address|street|نشانی|آدرس|خیابان")))
_FILL_GENERIC = ("name", "نام", "اسم", "نام شما", "first")


def fill_norm(text):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text or "")).lower()
    s = s.replace("ي", "ی").replace("ك", "ک").replace("ۀ", "ه")
    s = re.sub(r"[\u200c_\-.\[\]()*:：؟?]+", " ", s)
    return " ".join(s.split())


def parse_custom_fields(text):
    """هر خط: «کلمه۱، کلمه۲ = مقدار» -> [{"keys", "value"}]."""
    out = []
    for line in str(text or "").splitlines():
        keys, sep, value = line.partition("=")
        if sep and keys.strip() and value.strip():
            out.append({"keys": keys.strip(), "value": value.strip()})
    return out


def plan_fill(fields, profile):
    """fields: [{id, name, aid, help, label, value, combo, password}] -> [{id, value, wanted, label}].
    فقط فیلدهای خالی؛ رمز هیچ‌وقت. -> None یعنی پروفایل خالیه."""
    profile = profile if isinstance(profile, dict) else {}
    src = profile.get("fields") if isinstance(profile.get("fields"), dict) else {}
    values = {k: str(v).strip() for k, v in src.items() if str(v).strip()}
    for k in _LATIN_DIGIT_KEYS:
        if k in values:
            values[k] = values[k].translate(_DIGITS)
    full = " ".join(x for x in (values.get("firstName"), values.get("lastName")) if x)
    if full:
        values["fullName"] = full
    custom = []
    for c in profile.get("custom") or []:
        if isinstance(c, dict) and str(c.get("value") or "").strip():
            keys = [k for k in (fill_norm(x) for x in re.split("[,،]", str(c.get("keys") or ""))) if k]
            if keys:
                custom.append((keys, str(c["value"])))
    if not values and not custom:
        return None
    labels = dict(PROFILE_FIELDS, fullName="نام کامل")
    labels = {k: field_label(k, v) for k, v in labels.items()}

    typed = []
    for f in fields or []:
        if not isinstance(f, dict) or f.get("password"):
            continue
        current = str(f.get("value") or "").strip()
        if current and not (f.get("combo") and re.match(r"(?i)^(-|انتخاب|select|choose)", current)):
            continue
        parts = [p for p in (fill_norm(f.get(k)) for k in ("name", "aid", "help", "label")) if p]
        hay = " | ".join(parts)
        hit = next((v for keys, v in custom if any(k in hay for k in keys)), None)
        if hit is not None:
            typed.append((f, ("custom", hit), hay))
            continue
        if _FILL_DENY.search(hay):
            continue
        key = next((k for k, rx in _FILL_RULES if rx.search(hay)), None)
        if not key and any(p in _FILL_GENERIC for p in parts):
            key = "generic"
        if key:
            typed.append((f, key, hay))

    has_last = any(k == "lastName" for _, k, _ in typed)
    plan = []
    for f, key, hay in typed:
        if isinstance(key, tuple):
            value, label = key[1], fa_text('Custom')
        else:
            if key == "generic":
                key = "firstName" if has_last else "fullName"
            if key == "email" and values.get("username") and re.search(r"user ?name|نام کاربری", hay):
                key = "username"
            value, label = values.get(key), labels[key]
        if not value:
            continue
        wanted = [fill_norm(value)]
        if wanted[0] in ("ایران", "iran"):
            wanted = ["ایران", "iran", "islamic republic of iran"]
        plan.append({"id": f.get("id"), "value": value, "wanted": wanted, "label": label})
    return plan


FILL_SCRIPT = r'''
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase, System.Windows.Forms
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$A = [System.Windows.Automation.AutomationElement]
$VP = [System.Windows.Automation.ValuePattern]
$EP = [System.Windows.Automation.ExpandCollapsePattern]
$SP = [System.Windows.Automation.SelectionItemPattern]
$CT = [System.Windows.Automation.ControlType]
$Sub = [System.Windows.Automation.TreeScope]::Descendants
function Cond($t) { New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty, $t) }
function Norm($s) { (("$s".ToLower() -replace [char]0x064A, [char]0x06CC) -replace [char]0x0643, [char]0x06A9).Trim() }
function Val($e) { $p = $null; if ($e.TryGetCurrentPattern($VP::Pattern, [ref]$p)) { "$($p.Current.Value)" } else { '' } }
$els = @{}
while (($line = [Console]::In.ReadLine()) -ne $null) {
  $r = @{ id = 0; fields = @(); done = @() }
  try {
    $q = $line | ConvertFrom-Json
    $r.id = $q.id
    if ($q.op -eq 'scan') {
      $els = @{}
      $top = $A::FromHandle([IntPtr][long]$q.hwnd)
      $roots = @($top)
      if ($q.browser) { $roots = @($top.FindAll($Sub, (Cond $CT::Document))) }
      $cond = New-Object System.Windows.Automation.OrCondition((Cond $CT::Edit), (Cond $CT::ComboBox))
      $seen = @{}
      $n = 0
      foreach ($root in $roots) {
        foreach ($e in @($root.FindAll($Sub, $cond))) {
          try {
            $c = $e.Current
            $rid = ($e.GetRuntimeId() -join '.')
            if ($seen[$rid] -or $n -ge 200) { continue }
            $seen[$rid] = 1
            if ($c.IsPassword -or -not $c.IsEnabled -or $c.IsOffscreen) { continue }
            $p = $null
            if ($e.TryGetCurrentPattern($VP::Pattern, [ref]$p) -and $p.Current.IsReadOnly -and $c.ControlType -eq $CT::Edit) { continue }
            $label = ''
            if ($c.LabeledBy) { $label = $c.LabeledBy.Current.Name }
            $n++
            $els[$n] = $e
            $r.fields += @{ id = $n; name = $c.Name; aid = $c.AutomationId; help = $c.HelpText; label = $label
                            value = (Val $e); combo = ($c.ControlType -eq $CT::ComboBox); password = $false }
          } catch { }
        }
      }
    } elseif ($q.op -eq 'fill') {
      foreach ($it in @($q.items)) {
        try {
          $e = $els[[int]$it.id]
          if (-not $e -or $e.Current.IsPassword) { continue }
          $p = $null
          $ok = $false
          if ($e.TryGetCurrentPattern($VP::Pattern, [ref]$p) -and -not $p.Current.IsReadOnly) {
            try { $p.SetValue([string]$it.value); $ok = $true } catch { }
          }
          if (-not $ok -and $e.Current.ControlType -eq $CT::ComboBox) {
            $x = $null
            if ($e.TryGetCurrentPattern($EP::Pattern, [ref]$x)) {
              $x.Expand()
              Start-Sleep -Milliseconds 150
              foreach ($li in @($e.FindAll($Sub, (Cond $CT::ListItem)))) {
                $s = $null
                if ((@($it.wanted) -contains (Norm $li.Current.Name)) -and $li.TryGetCurrentPattern($SP::Pattern, [ref]$s)) {
                  $s.Select(); $ok = $true; break
                }
              }
              $x.Collapse()
            }
          } elseif (-not $ok) {
            $e.SetFocus()
            Start-Sleep -Milliseconds 80
            $f = $A::FocusedElement
            if (($f.GetRuntimeId() -join '.') -eq ($e.GetRuntimeId() -join '.') -and -not $f.Current.IsPassword -and -not (Val $f)) {
              [System.Windows.Forms.SendKeys]::SendWait(([string]$it.value -replace '[\r\n\t]+', ' ' -replace '([+^%~(){}\[\]])', '{$1}'))
              $ok = $true
            }
          }
          if ($ok) { $r.done += [int]$it.id }
        } catch { }
      }
    }
  } catch { }
  [Console]::Out.WriteLine(($r | ConvertTo-Json -Compress -Depth 4))
  [Console]::Out.Flush()
}
'''


def run_fill(server, hwnd, browser, profile, retry_wait=0.8):
    "-> (وضعیت, تعداد پرشده, برچسب‌ها). وضعیت: ok / empty / nofields / error. توی thread صدا بزن."
    if plan_fill([], profile) is None:
        return "empty", 0, []
    scan = None
    for attempt in range(2):      # مرورگرها درخت دسترسی‌پذیری رو با اولین درخواست می‌سازن
        scan = server.request({"op": "scan", "hwnd": int(hwnd or 0), "browser": bool(browser)}, 20)
        if scan is None:
            return "error", 0, []
        if scan.get("fields") or attempt:
            break
        time.sleep(retry_wait)
    fields = scan.get("fields") or []
    fields = [fields] if isinstance(fields, dict) else fields
    plan = plan_fill(fields, profile)
    if not plan:
        return "nofields", 0, []
    res = server.request({"op": "fill", "items": plan}, 30)
    if res is None:
        return "error", 0, []
    done = res.get("done") or []
    done = set(done if isinstance(done, list) else [done])
    return "ok", len(done), [x["label"] for x in plan if x["id"] in done]


class HotKey:
    "میانبر سراسری با RegisterHotKey توی thread خودش. on_fire باید فوری برگرده."
    def __init__(self, on_fire, mods=FILL_HOTKEY[0], vk=FILL_HOTKEY[1]):
        self.on_fire, self.mods, self.vk = on_fire, mods, vk
        self.thread, self.tid, self.error = None, 0, ""

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        "-> \"\" یا متن خطا."
        if not IS_WIN:
            return fa_text('Windows only')
        if self.running():
            return ""
        ready = threading.Event()
        self.error = ""
        self.thread = threading.Thread(target=self._run, args=(ready,), daemon=True)
        self.thread.start()
        if not ready.wait(3):
            return fa_text('The shortcut did not respond')
        return self.error

    def stop(self):
        if self.running() and self.tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)      # WM_QUIT
            self.thread.join(2)
        self.thread, self.tid = None, 0

    def _run(self, ready):
        try:
            import ctypes
            from ctypes import wintypes as wt
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            msg = wt.MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
            self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
            if not user32.RegisterHotKey(None, 1, self.mods, self.vk):
                self.error = fa_text('Alt+Shift+F is taken by another program')
                return
            ready.set()
            try:
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == 0x0312:      # WM_HOTKEY
                        self.on_fire()
            finally:
                user32.UnregisterHotKey(None, 1)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            ready.set()


def foreground_target():
    "-> (hwnd, مسیر exe) پنجره‌ی جلو؛ None اگه پنجره‌ی خودمونه یا چیزی نیست."
    if not IS_WIN:
        return None
    import ctypes
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.GetForegroundWindow.restype = wt.HWND
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    hwnd = user32.GetForegroundWindow()
    pid = wt.DWORD()
    if not hwnd:
        return None
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None
    exe = ""
    h = kernel32.OpenProcess(0x1000, False, pid.value)
    if h:
        buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            exe = buf.value
        kernel32.CloseHandle(h)
    return hwnd, exe


class ProfileDialog(tk.Toplevel):
    "پروفایل پر کردن فرم. on_save({fields, custom})."
    def __init__(self, master, profile, on_save):
        super().__init__(master)
        self.title("AI profile")
        self.transient(master)
        self.on_save = on_save
        profile = profile if isinstance(profile, dict) else {}
        box = ttk.Frame(self, padding=12)
        box.pack(fill="both", expand=True)
        box.columnconfigure(1, weight=1)
        self.vars = {}
        fields = profile.get("fields") or {}
        for r, (key, title) in enumerate(PROFILE_FIELDS):
            ttk.Label(box, text=field_label(key, title)).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=2)
            v = self.vars[key] = tk.StringVar(value=str(fields.get(key) or ""))
            ttk.Entry(box, textvariable=v, width=46).grid(row=r, column=1, sticky="ew", pady=2)
        r = len(PROFILE_FIELDS)
        ttk.Label(box, text=fa_text('Custom fields (one per line: label words = value). Do not put passwords or card data here.'),
                  wraplength=420, justify="right").grid(row=r, column=0, columnspan=2, sticky="e", pady=(10, 2))
        self.custom = tk.Text(box, width=46, height=5)
        self.custom.grid(row=r + 1, column=0, columnspan=2, sticky="nsew")
        self.custom.insert("1.0", "\n".join(f"{c.get('keys', '')} = {c.get('value', '')}"
                                            for c in profile.get("custom") or [] if isinstance(c, dict)))
        box.rowconfigure(r + 1, weight=1)
        bar = ttk.Frame(box)
        bar.grid(row=r + 2, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="right")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right", padx=(0, 4))
        self.bind("<Escape>", lambda e: self.destroy())

    def save(self):
        fields = {k: v.get().strip() for k, v in self.vars.items() if v.get().strip()}
        self.on_save({"fields": fields, "custom": parse_custom_fields(self.custom.get("1.0", "end"))})
        self.destroy()


# ---------- 8.8: عکس‌برداری ----------
SHOT_MAX = 1568


def fit_size(w, h, max_side=SHOT_MAX):
    k = min(1.0, max_side / max(w, h))
    return max(1, round(w * k)), max(1, round(h * k))


def bgra_to_rgb(bgra):
    rgb = bytearray(len(bgra) // 4 * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
    return bytes(rgb)


def crop_bgra(bgra, w, h, rect):
    """rect = (x, y, rw, rh) نسبت به عکس؛ به مرزها محدود می‌شه. -> (عرض, ارتفاع, بایت‌ها) یا None."""
    x, y, rw, rh = rect
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + rw), min(h, y + rh)
    if x1 <= x0 or y1 <= y0:
        return None
    rows = (bgra[(row * w + x0) * 4:(row * w + x1) * 4] for row in range(y0, y1))
    return x1 - x0, y1 - y0, b"".join(rows)


def png_bytes(w, h, bgra):
    import struct
    import zlib
    rgb = bgra_to_rgb(bgra)
    rows = b"".join(b"\0" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


class dpi_aware:
    """داخل این بلاک مختصات واقعی (پیکسل فیزیکی) است؛ فقط روی thread فعلی اثر داره."""
    def __enter__(self):
        self.old = None
        if IS_WIN:
            import ctypes
            try:
                f = ctypes.windll.user32.SetThreadDpiAwarenessContext
                f.restype, f.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
                self.old = f(ctypes.c_void_p(-4))      # PER_MONITOR_AWARE_V2
            except AttributeError:
                pass

    def __exit__(self, *exc):
        if self.old:
            import ctypes
            ctypes.windll.user32.SetThreadDpiAwarenessContext(self.old)


def _gdi_render(w, h, draw):
    """یه DIB 32 بیتی بالا-به-پایین می‌سازه، draw(gdi32, hdc, screen_dc) روش رسم می‌کنه و بایت‌ها رو برمی‌گردونه."""
    import ctypes
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32")
    gdi32 = ctypes.WinDLL("gdi32")
    for dll, name, res, args in (
            (user32, "GetDC", wt.HDC, [wt.HWND]), (user32, "ReleaseDC", ctypes.c_int, [wt.HWND, wt.HDC]),
            (gdi32, "CreateCompatibleDC", wt.HDC, [wt.HDC]), (gdi32, "DeleteDC", wt.BOOL, [wt.HDC]),
            (gdi32, "CreateDIBSection", wt.HBITMAP, [wt.HDC, ctypes.c_void_p, wt.UINT,
                                                     ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]),
            (gdi32, "SelectObject", wt.HGDIOBJ, [wt.HDC, wt.HGDIOBJ]), (gdi32, "DeleteObject", wt.BOOL, [wt.HGDIOBJ])):
        f = getattr(dll, name)
        f.restype, f.argtypes = res, args
    screen = user32.GetDC(None)
    hdc = gdi32.CreateCompatibleDC(screen)
    bmp = None
    try:
        head = _dib_header(w, h)
        bits = ctypes.c_void_p()
        bmp = gdi32.CreateDIBSection(hdc, head, 0, ctypes.byref(bits), None, 0)
        if not bmp:
            raise OSError("CreateDIBSection failed")
        old = gdi32.SelectObject(hdc, bmp)
        ok = draw(gdi32, hdc, screen)
        data = ctypes.string_at(bits, w * h * 4)
        gdi32.SelectObject(hdc, old)
        if not ok:
            raise OSError("screen capture failed")
        return data
    finally:
        if bmp:
            gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(hdc)
        user32.ReleaseDC(None, screen)


def _dib_header(w, h):
    import ctypes
    import struct
    return ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0))


def grab_screen():
    """کل دسکتاپ مجازی -> (x, y, w, h, bgra). باید داخل dpi_aware صدا زده بشه."""
    if not IS_WIN:
        raise OSError(fa_text('Windows only'))
    import ctypes
    from ctypes import wintypes as wt
    x, y, w, h = (ctypes.windll.user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))

    def draw(gdi32, hdc, screen):
        gdi32.BitBlt.argtypes = [wt.HDC] + [ctypes.c_int] * 4 + [wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
        return gdi32.BitBlt(hdc, 0, 0, w, h, screen, x, y, 0x40CC0020)      # SRCCOPY | CAPTUREBLT
    return x, y, w, h, _gdi_render(w, h, draw)


def scale_bgra(bgra, w, h, nw, nh):
    if (w, h) == (nw, nh):
        return bgra
    if not IS_WIN:      # فقط برای تست
        px = [(y * h // nh * w + x * w // nw) * 4 for y in range(nh) for x in range(nw)]
        return b"".join(bgra[i:i + 4] for i in px)
    import ctypes
    from ctypes import wintypes as wt

    def draw(gdi32, hdc, screen):
        gdi32.SetStretchBltMode(hdc, 4)      # HALFTONE
        gdi32.SetBrushOrgEx(hdc, 0, 0, None)
        gdi32.StretchDIBits.argtypes = [wt.HDC] + [ctypes.c_int] * 8 + [ctypes.c_char_p, ctypes.c_void_p,
                                                                       wt.UINT, wt.DWORD]
        return gdi32.StretchDIBits(hdc, 0, 0, nw, nh, 0, 0, w, h, bgra, _dib_header(w, h), 0, 0x00CC0020)
    return _gdi_render(nw, nh, draw)


def jpeg_bytes(w, h, bgra):
    """JPEG با GDI+. نشد -> None (و PNG استفاده می‌شه)."""
    if not IS_WIN:
        return None
    import ctypes
    path = os.path.join(tempfile.gettempdir(), f"sm_shot_{uuid.uuid4().hex}.jpg")
    try:
        gp = ctypes.WinDLL("gdiplus")

        class Startup(ctypes.Structure):
            _fields_ = [("version", ctypes.c_uint32), ("callback", ctypes.c_void_p),
                        ("a", ctypes.c_int), ("b", ctypes.c_int)]
        token, image = ctypes.c_void_p(), ctypes.c_void_p()
        if gp.GdiplusStartup(ctypes.byref(token), ctypes.byref(Startup(1, None, 0, 0)), None):
            return None
        try:
            clsid = ctypes.create_string_buffer(16)
            ctypes.windll.ole32.CLSIDFromString("{557CF401-1A04-11D3-9A73-0000F81EF32E}", clsid)
            if gp.GdipCreateBitmapFromScan0(w, h, w * 4, 0x22009, ctypes.c_char_p(bgra), ctypes.byref(image)):
                return None
            failed = gp.GdipSaveImageToFile(image, ctypes.c_wchar_p(path), clsid, None)
            gp.GdipDisposeImage(image)
            if failed:
                return None
        finally:
            gp.GdiplusShutdown(token)
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def image_data_url(w, h, bgra):
    nw, nh = fit_size(w, h)
    small = scale_bgra(bgra, w, h, nw, nh)
    data, mime = jpeg_bytes(nw, nh, small), "image/jpeg"
    if data is None:
        data, mime = png_bytes(nw, nh, small), "image/png"
    return f"data:{mime};base64," + base64.b64encode(data).decode("ascii")


def shot_of_rect(rect):
    """rect = [x, y, w, h] روی صفحه -> data URL یا ""."""
    with dpi_aware():
        x, y, w, h, bgra = grab_screen()
        cut = crop_bgra(bgra, w, h, (rect[0] - x, rect[1] - y, rect[2], rect[3]))
        return image_data_url(*cut) if cut else ""


class RegionPicker(tk.Toplevel):
    """عکس صفحه تمام‌صفحه؛ کشیدن مستطیل -> on_pick((x, y, w, h))؛ Esc یا راست‌کلیک لغو."""
    def __init__(self, master, shot, on_pick):
        super().__init__(master)
        x, y, w, h, bgra = shot
        self.on_pick, self.start = on_pick, None
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.photo = tk.PhotoImage(master=self, data=b"P6 %d %d 255\n" % (w, h) + bgra_to_rgb(bgra), format="PPM")
        c = self.canvas = tk.Canvas(self, highlightthickness=0, cursor="crosshair")
        c.pack(fill="both", expand=True)
        c.create_image(0, 0, image=self.photo, anchor="nw")
        self.box = c.create_rectangle(0, 0, 0, 0, outline="#ff3b30", width=2)
        c.bind("<ButtonPress-1>", self.press)
        c.bind("<B1-Motion>", self.move)
        c.bind("<ButtonRelease-1>", self.release)
        c.bind("<Button-3>", lambda e: self.destroy())
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(50, self.focus_force)

    def press(self, e):
        self.start = (e.x, e.y)

    def move(self, e):
        if self.start:
            self.canvas.coords(self.box, *self.start, e.x, e.y)

    def release(self, e):
        if not self.start:
            return
        (x0, y0), self.start = self.start, None
        rect = (min(x0, e.x), min(y0, e.y), abs(e.x - x0), abs(e.y - y0))
        self.destroy()
        if rect[2] >= 8 and rect[3] >= 8:
            self.on_pick(rect)


