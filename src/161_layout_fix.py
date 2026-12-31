# ---------- LF: تبدیل چیدمان کیبورد (متنی که با زبان اشتباه تایپ شده) ----------
# نگاشت کاراکترها حدس زده نمی‌شود: از خود ویندوز (ToUnicodeEx) برای همان چیدمان نصب‌شده خوانده می‌شود.
LF_SCANS = ((0x29,) + tuple(range(0x02, 0x0E)) + tuple(range(0x10, 0x1C)) + (0x2B,)
            + tuple(range(0x1E, 0x29)) + tuple(range(0x2C, 0x36)) + (0x39,))
LF_LANG_EN, LF_LANG_FA = 0x09, 0x29           # primary language id
LF_WORDS = {
    LF_LANG_EN: frozenset("""a about after again all also am an and any are as ask at back bad be because been before
    best better big but buy by bye call can cannot come could day did do does done down each even every file find fine
    first for from get give go good got great had has have he hello help her here hey hi him his home how i if in into
    is it its just keep know last later let like link little long look love made make man many may me mean message
    more most much must my name need never new next nice night no not now of off ok okay old on one only open or other
    our out over own page people please right run said same say see send she should show so some soon start still stop
    such sure take tell test text than thank thanks that the their them then there these they thing think this those
    time to today tomorrow too try two up us use user very want was way we week well went were what when where which
    while who why will with without word work would write yes yesterday yet you your app code key server password
    email search windows update download install error true false""".split()),
    LF_LANG_FA: frozenset("""و در به از که این را با است برای آن یک خود تا کرد بر هم نیز گفت می شود وی شد دارد ما اما یا
    شده باید هر آنها بود او دیگر دو مورد کند وجود بین پیش پس اگر همه صورت یکی هستند بی من دهد هزار نیست استفاده داد
    داشته راه داشت چه همچنین کنند دادن بوده سلام خوب خوبی ممنون مرسی لطفا بله نه چرا چطور چطوری کجا کی چی چیه هست
    نیستم هستم هستی دارم داری داره داریم ندارم میشه نمیشه شدم کنم کنی کنه کنیم بکن بده بگو برو بیا دیدم الان امروز
    فردا دیروز شب روز خیلی زیاد کم حالا بعد قبل اول آخر کار خانه متن زبان فایل برنامه پیام تست باز بسته اینو اونو
    اون ولی چون وقتی هنوز فقط همین همون دیگه تو شما ایشان آنها خودم خودت می‌شود می‌کنم می‌خوام میخوام خواهم شاید
    حتما درست غلط عالی باشه باشد بشه نشد نشده کرده کردم کردی ببین ببینم تشکر خداحافظ دوست عزیز جان آقا خانم""".split()),
}
_LF_PUNCT = ".,!?;:…'\"()[]{}«»،؛؟-"


def lf_norm(word):
    return word.replace("ي", "ی").replace("ك", "ک").strip(_LF_PUNCT).lower()


def lf_is_word(word, lang):
    w = lf_norm(word)
    return bool(w) and w in LF_WORDS.get(lang & 0x3FF, ())


def lf_convert_token(token, src_map, dst_map):
    """src_map/dst_map: {(scan, shift): chars}. کاراکترِ خارج از چیدمان مبدأ دست‌نخورده می‌ماند."""
    rev = {}
    for key in sorted(src_map, key=lambda k: (k[1], k[0])):       # بدون Shift مقدم است
        rev.setdefault(src_map[key], key)
    longest = max((len(c) for c in rev), default=1)
    out, i = [], 0
    while i < len(token):
        for n in range(min(longest, len(token) - i), 0, -1):
            key = rev.get(token[i:i + n])
            if key is not None and dst_map.get(key):
                out.append(dst_map[key])
                i += n
                break
        else:
            out.append(token[i])
            i += 1
    return "".join(out)


def lf_convert_text(text, lang_a, map_a, lang_b, map_b):
    """جهت خودکار: کلمه‌ای که در زبان خودش کلمه‌ی پرتکرار است دست نمی‌خورد؛ بقیه‌ی کلمه‌های طرف «اشتباه» برمی‌گردند."""
    maps, langs = (map_a, map_b), (lang_a, lang_b)
    alpha = [{ch for v in m.values() for ch in v if ch.isalpha()} for m in maps]
    only = [alpha[0] - alpha[1], alpha[1] - alpha[0]]
    parts = re.split(r"(\s+)", text)
    info = {}                                   # index -> (side|None, self_word, [conv0, conv1])
    votes, count, own = [0, 0], [0, 0], [0, 0]
    for i, tok in enumerate(parts):
        if not tok or tok.isspace():
            continue
        n = [sum(ch in only[s] for ch in tok) for s in (0, 1)]
        side = None if n[0] == n[1] else (0 if n[0] > n[1] else 1)
        conv = [lf_convert_token(tok, maps[s], maps[1 - s]) for s in (0, 1)]
        sides = (side,) if side is not None else (0, 1)
        self_word = any(lf_is_word(tok, langs[s]) for s in sides)
        info[i] = (side, self_word, conv)
        if side is not None:
            count[side] += len(tok)
            own[side] += self_word
        if not self_word:
            for s in sides:
                votes[s] += lf_is_word(conv[s], langs[1 - s])
    if votes[0] != votes[1]:
        wrong = 0 if votes[0] > votes[1] else 1
    else:
        clean = [s for s in (0, 1) if count[s] and not own[s]]      # طرفی که هیچ کلمه‌ی آشنایی ندارد
        if len(clean) == 1:
            wrong = clean[0]
        elif clean:
            wrong = 0 if count[0] >= count[1] else 1
        else:
            wrong = None
    for i, (side, self_word, conv) in info.items():
        if self_word:
            continue
        if wrong is not None and side == wrong:
            parts[i] = conv[wrong]
        elif side is None and wrong is not None and any(ch.isalpha() for ch in conv[wrong]):
            parts[i] = conv[wrong]              # مثل «,» که در چیدمان فارسی «و» است
        elif side is not None and lf_is_word(conv[side], langs[1 - side]):
            parts[i] = conv[side]
    return "".join(parts)


def _lf_user32():
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.WinDLL("user32", use_last_error=True)

    def sig(name, res, *args):
        f = getattr(u, name)
        f.restype, f.argtypes = res, list(args)
    sig("GetKeyboardLayoutList", ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
    sig("MapVirtualKeyExW", wt.UINT, wt.UINT, wt.UINT, ctypes.c_void_p)
    sig("ToUnicodeEx", ctypes.c_int, wt.UINT, wt.UINT, ctypes.POINTER(ctypes.c_ubyte), wt.LPWSTR, ctypes.c_int,
        wt.UINT, ctypes.c_void_p)
    return u


def lf_installed_layouts():
    """-> {langid: hkl}؛ برای هر زبان اولین چیدمان نصب‌شده."""
    if not IS_WIN:
        return {}
    import ctypes
    u = _lf_user32()
    n = u.GetKeyboardLayoutList(0, None)
    arr = (ctypes.c_void_p * max(n, 1))()
    n = u.GetKeyboardLayoutList(n, arr)
    out = {}
    for hkl in arr[:n]:
        if hkl:
            out.setdefault(hkl & 0xFFFF, hkl)
    return out


def lf_lang_name(langid):
    if not IS_WIN:
        return f"0x{langid:04x}"
    import ctypes
    buf = ctypes.create_unicode_buffer(100)
    ok = ctypes.windll.kernel32.GetLocaleInfoW(langid, 0x1001, buf, 100)      # LOCALE_SENGLISHLANGUAGENAME
    return buf.value if ok else f"0x{langid:04x}"


def lf_layout_map(hkl):
    """-> {(scan, shift): chars} از خود چیدمان ویندوز."""
    import ctypes
    u = _lf_user32()
    state, buf, out = (ctypes.c_ubyte * 256)(), ctypes.create_unicode_buffer(8), {}
    for shift in (0, 1):
        state[0x10] = 0x80 if shift else 0
        for scan in LF_SCANS:
            vk = u.MapVirtualKeyExW(scan, 1, hkl)
            if not vk:
                continue
            n = u.ToUnicodeEx(vk, scan, state, buf, 8, 4, hkl)         # 4 = وضعیت کیبورد عوض نشود
            if n > 0:
                out[(scan, shift)] = buf[:n]
    return out


# اطلاعات کادر زیر موس؛ فقط کادر متنِ قابل‌نوشتن edit=true می‌شود و فوکوس می‌گیرد
LF_UIA = r'''
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase
Add-Type -Name Dpi -Namespace SM -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
[void][SM.Dpi]::SetProcessDPIAware()
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$A = [System.Windows.Automation.AutomationElement]
$TP = [System.Windows.Automation.TextPattern]
$VP = [System.Windows.Automation.ValuePattern]
$CT = [System.Windows.Automation.ControlType]
$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
function Test-Edit($e) {
  $t = $e.Current.ControlType
  if ($t -ne $CT::Edit -and $t -ne $CT::Document -and $t -ne $CT::ComboBox) { return $false }
  if (-not $e.Current.IsEnabled) { return $false }
  $p = $null
  if ($e.TryGetCurrentPattern($VP::Pattern, [ref]$p)) { return (-not $p.Current.IsReadOnly) }
  if ($e.TryGetCurrentPattern($TP::Pattern, [ref]$p)) {
    $ro = $p.DocumentRange.GetAttributeValue($TP::IsReadOnlyAttribute)
    if ($ro -is [bool]) { return (-not $ro) }
  }
  return ($t -eq $CT::Edit)
}
while (($line = [Console]::In.ReadLine()) -ne $null) {
  $r = @{ id = 0; password = $false; edit = $false; selection = $null }
  try {
    $q = $line | ConvertFrom-Json
    $r.id = $q.id
    if ($q.focus) {
      $f = $A::FocusedElement
      if ($f.Current.IsPassword) { $r.password = $true }
      elseif (Test-Edit $f) {
        $r.edit = $true
        $p = $null
        if ($f.TryGetCurrentPattern($TP::Pattern, [ref]$p)) {
          $r.selection = [string]((@($p.GetSelection()) | ForEach-Object { $_.GetText(9000) }) -join "`n")
        }
      }
    }
    if ($q.x -ge 0) {
      $pt = New-Object System.Windows.Point($q.x, $q.y)
      $cur = $A::FromPoint($pt)
      $target = $null
      for ($d = 0; $d -lt 4 -and $cur -and -not $target; $d++) {
        if ($cur.Current.IsPassword) { $r.password = $true; break }
        if (Test-Edit $cur) { $target = $cur } else { $cur = $walker.GetParent($cur) }
      }
      if ($target) {
        $f = $A::FocusedElement
        if (-not [System.Windows.Automation.Automation]::Compare($f, $target)) {
          $b = $f.Current.BoundingRectangle
          if (-not $b.IsEmpty -and $b.Contains($pt) -and (Test-Edit $f)) { $target = $f }
          else { $target.SetFocus(); Start-Sleep -Milliseconds 120; $f = $A::FocusedElement }
        }
        if ($f.Current.IsPassword) { $r.password = $true }
        elseif ([System.Windows.Automation.Automation]::Compare($f, $target) -or (Test-Edit $f)) {
          $b = $f.Current.BoundingRectangle
          if (-not $b.IsEmpty -and $b.Contains($pt)) {
            $r.edit = $true
            $p = $null
            if ($f.TryGetCurrentPattern($TP::Pattern, [ref]$p)) {
              $r.selection = [string]((@($p.GetSelection()) | ForEach-Object { $_.GetText(9000) }) -join "`n")
            }
          }
        }
      }
    }
  } catch { }
  [Console]::Out.WriteLine(($r | ConvertTo-Json -Compress))
  [Console]::Out.Flush()
}
'''


class LfKeys:
    """کلیپ‌بورد + کلیدهای Ctrl+A/C/V برای برنامه‌های دیگر. کلیپ‌بورد قبلی کاربر برگردانده می‌شود."""
    def __init__(self):
        import ctypes
        from ctypes import wintypes as wt
        self.ct = ctypes
        u = ctypes.WinDLL("user32", use_last_error=True)
        k = ctypes.WinDLL("kernel32", use_last_error=True)

        def sig(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f
        H = wt.HANDLE
        self.fg = sig(u, "GetForegroundWindow", wt.HWND)
        self.ancestor = sig(u, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
        self.key_state = sig(u, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
        self.key_event = sig(u, "keybd_event", None, wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_void_p)
        self.sequence = sig(u, "GetClipboardSequenceNumber", wt.DWORD)
        self.open_cb = sig(u, "OpenClipboard", wt.BOOL, wt.HWND)
        self.close_cb = sig(u, "CloseClipboard", wt.BOOL)
        self.empty_cb = sig(u, "EmptyClipboard", wt.BOOL)
        self.enum_cb = sig(u, "EnumClipboardFormats", wt.UINT, wt.UINT)
        self.get_data = sig(u, "GetClipboardData", H, wt.UINT)
        self.set_data = sig(u, "SetClipboardData", H, wt.UINT, H)
        self.create_window = sig(u, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                 ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU,
                                 wt.HINSTANCE, ctypes.c_void_p)
        self.destroy_window = sig(u, "DestroyWindow", wt.BOOL, wt.HWND)
        self.alloc = sig(k, "GlobalAlloc", wt.HGLOBAL, wt.UINT, ctypes.c_size_t)
        self.lock = sig(k, "GlobalLock", ctypes.c_void_p, wt.HGLOBAL)
        self.unlock = sig(k, "GlobalUnlock", wt.BOOL, wt.HGLOBAL)
        self.size_of = sig(k, "GlobalSize", ctypes.c_size_t, wt.HGLOBAL)
        self.free = sig(k, "GlobalFree", wt.HGLOBAL, wt.HGLOBAL)
        self.owner = self.create_window(0, "STATIC", None, 0, 0, 0, 0, 0, wt.HWND(-3), None, None, None)

    def done(self):
        if self.owner:
            self.destroy_window(self.owner)

    def in_front(self, hwnd):
        fg = self.fg()
        return bool(fg) and (self.ancestor(fg, 2) or fg) == hwnd

    def released(self, timeout=2.0):
        end = time.time() + timeout
        while any(self.key_state(vk) & 0x8000 for vk in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
            if time.time() > end:
                return False
            time.sleep(0.03)
        return True

    def tap(self, vk, ctrl=True):
        seq = ((0x11, 0), (vk, 0), (vk, 2), (0x11, 2)) if ctrl else ((vk, 1), (vk, 3))      # 1 = extended
        for code, flags in seq:
            self.key_event(code, 0, flags, None)

    def select_line(self, x, y):
        """کلیک ساده روی همان نقطه (مکان‌نما به آن سطر می‌رود)، بعد Home و Shift+End."""
        import ctypes
        u = ctypes.windll.user32
        u.SetCursorPos(x, y)
        swapped = u.GetSystemMetrics(23)
        for flag in ((0x0008, 0x0010) if swapped else (0x0002, 0x0004)):
            u.mouse_event(flag, 0, 0, 0, 0)
        time.sleep(0.08)
        self.line_keys()

    def line_keys(self):
        """RQ8: سطر زیر مکان‌نما با Home و Shift+End (بدون موس)."""
        self.tap(0x24, ctrl=False)
        self.key_event(0x10, 0, 0, None)
        self.tap(0x23, ctrl=False)
        self.key_event(0x10, 0, 2, None)
        time.sleep(0.05)

    def _open(self):
        for _ in range(20):
            if self.open_cb(self.owner):
                return True
            time.sleep(0.02)
        return False

    def _read(self, fmt):
        h = self.get_data(fmt)
        n = self.size_of(h) if h else 0
        p = self.lock(h) if n else None
        if not p:
            return None
        try:
            return self.ct.string_at(p, n)
        finally:
            self.unlock(h)

    def save(self):
        """-> لیست قالب‌ها یا None (آن‌وقت به کلیپ‌بورد دست نمی‌زنیم)."""
        if not self.owner or not self._open():
            return None
        saved = []
        try:
            fmt = self.enum_cb(0)
            while fmt:
                if fmt not in (2, 3, 9, 14) and not (0x80 <= fmt <= 0x8E) and not (0x300 <= fmt <= 0x3FF):
                    data = self._read(fmt)
                    if data is not None:
                        saved.append((fmt, data))
                fmt = self.enum_cb(fmt)
        finally:
            self.close_cb()
        return saved

    def put(self, items):
        if not self._open():
            return False
        ok = True
        try:
            self.empty_cb()
            for fmt, data in items:
                h = self.alloc(2, len(data))
                p = self.lock(h) if h else None
                if not p:
                    ok = False
                    continue
                self.ct.memmove(p, data, len(data))
                self.unlock(h)
                if not self.set_data(fmt, h):
                    self.free(h)
                    ok = False
        finally:
            self.close_cb()
        return ok

    def set_text(self, text):
        return self.put([(13, (text + "\0").encode("utf-16-le"))])

    def copy(self):
        """Ctrl+C -> متن، یا "" اگر چیزی کپی نشد."""
        before = self.sequence()
        self.tap(0x43)
        end = time.time() + 0.6
        while self.sequence() == before:
            if time.time() > end:
                return ""
            time.sleep(0.02)
        time.sleep(0.04)
        if not self._open():
            return ""
        try:
            data = self._read(13)
        finally:
            self.close_cb()
        return data.decode("utf-16-le", "replace").split("\0", 1)[0] if data else ""


def lf_replace_external(hwnd, selection, convert, x, y):
    """متن انتخاب‌شده، وگرنه فقط سطر زیر کلیک، را تبدیل می‌کند. selection: "" = انتخابی نیست، None = نامعلوم.
    -> ok | same | long | nothing | focus | clipboard"""
    keys = LfKeys()
    try:
        if not keys.released() or not keys.in_front(hwnd):
            return "focus"
        saved = keys.save()
        if saved is None:
            return "clipboard"
        selected_line = pasted = False
        try:
            text = "" if selection == "" else keys.copy()
            if selection is None and text.count("\n") == 1 and text.endswith("\n"):
                text = ""                           # بعضی ویرایشگرها بدون انتخاب کل سطر را کپی می‌کنند
            if not text:
                if selection:                       # انتخاب هست ولی کپی نشد: چیز دیگری عوض نشود
                    return "nothing"
                if x is None:
                    keys.line_keys()                 # RQ8: میانبر کیبورد
                else:
                    keys.select_line(x, y)
                selected_line = True
                text = keys.copy()
                if "\n" in text:                    # سطر خالی: چیزی عوض نشود
                    return "nothing"
            if not text:
                return "nothing"
            if len(text) > GRAB_MAX:
                return "long"
            new = convert(text)
            if new == text:
                return "same"
            if not keys.in_front(hwnd) or not keys.set_text(new):
                return "focus"
            keys.tap(0x56)
            pasted = True
            time.sleep(0.5)                          # برنامه‌ی مقصد فرصت خواندن کلیپ‌بورد داشته باشد
            return "ok"
        finally:
            if selected_line and not pasted and keys.in_front(hwnd):
                keys.tap(0x23, ctrl=False)          # End: متن انتخاب‌شده نماند تا با تایپ بعدی پاک نشود
            keys.put(saved)
    finally:
        keys.done()


def lf_foreground():
    """RQ8: -> (hwnd پنجره‌ی جلو، نام exe، پنجره‌ی خود برنامه است؟)."""
    import ctypes
    from ctypes import wintypes as wt
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.GetForegroundWindow.restype = wt.HWND
    u.GetAncestor.restype, u.GetAncestor.argtypes = wt.HWND, [wt.HWND, wt.UINT]
    u.GetWindowThreadProcessId.restype, u.GetWindowThreadProcessId.argtypes = wt.DWORD, [wt.HWND, ctypes.POINTER(wt.DWORD)]
    k.OpenProcess.restype, k.OpenProcess.argtypes = wt.HANDLE, [wt.DWORD, wt.BOOL, wt.DWORD]
    k.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    fg = u.GetForegroundWindow()
    if not fg:
        return None, "", False
    hwnd, pid, exe = u.GetAncestor(fg, 2) or fg, wt.DWORD(), ""
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    proc = k.OpenProcess(0x1000, False, pid.value)
    if proc:
        buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        if k.QueryFullProcessImageNameW(proc, 0, buf, ctypes.byref(size)):
            exe = buf.value.rsplit("\\", 1)[-1].lower()
        k.CloseHandle(proc)
    return hwnd, exe, pid.value == os.getpid()


def lf_ibeam():
    """نشانگر موس I-beam است؟ (Shift+کلیک روی فایل/لینک/دکمه دست‌نخورده بماند)"""
    import ctypes
    from ctypes import wintypes as wt

    class CURSORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("flags", wt.DWORD), ("hCursor", ctypes.c_void_p), ("pt", wt.POINT)]
    u = ctypes.WinDLL("user32")
    u.LoadCursorW.restype, u.LoadCursorW.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]
    u.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
    ci = CURSORINFO()
    ci.cbSize = ctypes.sizeof(ci)
    return bool(u.GetCursorInfo(ctypes.byref(ci))) and ci.hCursor == u.LoadCursorW(None, 32513)
