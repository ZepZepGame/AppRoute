# ---------- 8.6: میانبرهای سراسری موس (WH_MOUSE_LL) ----------
BTN_DOWN = {0x0201: 0, 0x0207: 1, 0x0204: 2}      # WM_*BUTTONDOWN -> شماره‌ی دکمه مثل افزونه (0 چپ، 1 وسط، 2 راست)
BTN_UP = {0x0202: 0, 0x0208: 1, 0x0205: 2}


def combo_bindings(ai):
    """ai.json -> {(ctrl, alt, shift, button): ("menu"|"question", id)}. ترکیب بدون کلید کمکی قبول نیست."""
    out = {}
    pairs = [(ai.get("menu"), ("menu", None))]
    pairs += [(q, ("question", q.get("id"))) for q in ai.get("questions") or [] if isinstance(q, dict)]
    for c, action in pairs:
        if not isinstance(c, dict):
            continue
        mods = (bool(c.get("ctrl")), bool(c.get("alt")), bool(c.get("shift")))
        if c.get("button") in (0, 1, 2) and any(mods):
            out.setdefault(mods + (c["button"],), action)
    return out


AI_BUTTON_NAMES = {0: "Left", 1: "Middle", 2: "Right", -1: "None"}


def combo_key(c):
    return (bool(c.get("ctrl")), bool(c.get("alt")), bool(c.get("shift")), c.get("button"))


def combo_label(c):
    """ترکیب -> متن خوانا مثل Ctrl+Alt+Right click؛ بدون میان‌بر = —"""
    if not isinstance(c, dict) or c.get("button") not in (0, 1, 2):
        return "—"
    mods = [name for key, name in (("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift")) if c.get(key)]
    return "+".join(mods + [AI_BUTTON_NAMES[c["button"]] + " click"])


def validate_questions(menu, questions):
    """قوانین مثل options.js افزونه (8.11): پنل حتما کلید کمکی + دکمه‌ی موس؛ هر سؤال متن داره؛ سؤال با میان‌بر حتما کلید
    کمکی داره و با پنل/سؤال دیگه‌ای یکی نیست. -> (menu, questions, error, index)؛ index: -1 = پنل، i = سؤال i، None = خطا نیست."""
    def clean(c, default_button):
        try:
            button = int(c.get("button", default_button))
        except (TypeError, ValueError):
            button = default_button
        return {"ctrl": bool(c.get("ctrl")), "alt": bool(c.get("alt")), "shift": bool(c.get("shift")),
                "button": button if button in (-1, 0, 1, 2) else default_button}
    m = clean(menu if isinstance(menu, dict) else {}, 0)
    if m["button"] not in (0, 1, 2) or not (m["ctrl"] or m["alt"] or m["shift"]):
        return m, [], fa_text('The panel needs a mouse button and at least one of Ctrl, Alt or Shift.'), -1
    used, out, ids = [combo_key(m)], [], set()
    for i, q in enumerate(questions):
        c = clean(q, -1)
        item = dict(q)
        item.update(c)
        qid = str(q.get("id") or "")
        while not qid or qid in ids:
            qid = uuid.uuid4().hex[:8]
        ids.add(qid)
        item["id"] = qid
        item["text"] = str(q.get("text") or "").strip()
        item["name"] = str(q.get("name") or "").strip() or fa_text('Question {0}').format(i + 1)
        n = fa_text('Question {0}: ').format(i + 1)
        if not item["text"]:
            return m, out, n + fa_text('Question text is empty.'), i
        if c["button"] != -1:
            if not (c["ctrl"] or c["alt"] or c["shift"]):
                return m, out, n + fa_text('At least one of Ctrl, Alt or Shift is required.'), i
            if combo_key(c) in used:
                return m, out, n + fa_text('This shortcut is the same as the panel or another question.'), i
            used.append(combo_key(c))
        out.append(item)
    return m, out, "", None


def exe_excluded(exe_path, excluded):
    name = str(exe_path or "").replace("/", "\\").rsplit("\\", 1)[-1].lower()
    if not name:
        return False
    for e in excluded or []:
        e = str(e).strip().strip('"').replace("/", "\\").rsplit("\\", 1)[-1].lower()
        if e and name in (e, e + ".exe"):
            return True
    return False


class ComboFilter:
    """تصمیم هوک (بدون وابستگی به ویندوز). down مصرف‌شده => up همون دکمه هم مصرف می‌شه."""
    def __init__(self, bindings=None):
        self.bindings = bindings or {}
        self.held = set()

    def feed(self, msg, mods_fn, allowed_fn, swapped=False):
        """-> (swallow, action, context). mods_fn/allowed_fn فقط وقتی لازمه صدا زده می‌شن."""
        down = msg in BTN_DOWN
        if not down and msg not in BTN_UP:
            return False, None, None
        button = BTN_DOWN[msg] if down else BTN_UP[msg]
        if swapped and button != 1:
            button = 2 - button
        if not down:
            swallow = button in self.held
            self.held.discard(button)
            return swallow, None, None
        self.held.discard(button)
        action = self.bindings.get(tuple(mods_fn()) + (button,))
        if not action:
            return False, None, None
        ctx = allowed_fn()
        if ctx is None:
            return False, None, None
        self.held.add(button)
        return True, action, ctx


class MouseHook:
    """هوک سراسری موس توی thread جدا. on_action(action, ctx) از همون thread صدا زده می‌شه و باید فوری برگرده."""
    def __init__(self, on_action):
        self.on_action = on_action
        self.filter = ComboFilter()
        self.excluded = []
        self.allow_own, self.gate = False, None      # LF: کلیک روی پنجره‌ی خودمان؛ شرط اضافه‌ی سریع (قبل از مصرف کلیک)
        self.thread, self.tid, self.error = None, 0, ""

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        """-> "" یا متن خطا."""
        if not IS_WIN:
            return fa_text('Windows only')
        if self.running():
            return ""
        ready = threading.Event()
        self.error = ""
        self.filter.held.clear()
        self.thread = threading.Thread(target=self._run, args=(ready,), daemon=True)
        self.thread.start()
        if not ready.wait(3):
            return fa_text('The mouse hook did not respond')
        return self.error

    def stop(self):
        if self.running() and self.tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)      # WM_QUIT
            self.thread.join(2)
        self.thread, self.tid = None, 0

    def _run(self, ready):
        try:
            self._loop(ready)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            ready.set()

    def _loop(self, ready):
        import ctypes
        from ctypes import wintypes as wt
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)

        class MSLL(ctypes.Structure):
            _fields_ = [("pt", wt.POINT), ("data", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD),
                        ("extra", ctypes.c_void_p)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

        def sig(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f
        set_hook = sig(user32, "SetWindowsHookExW", ctypes.c_void_p, ctypes.c_int, HOOKPROC, ctypes.c_void_p, wt.DWORD)
        call_next = sig(user32, "CallNextHookEx", LRESULT, ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        unhook = sig(user32, "UnhookWindowsHookEx", wt.BOOL, ctypes.c_void_p)
        key_state = sig(user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
        key_event = sig(user32, "keybd_event", None, wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_void_p)
        from_point = sig(user32, "WindowFromPoint", wt.HWND, wt.POINT)
        ancestor = sig(user32, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
        win_pid = sig(user32, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD))
        foreground = sig(user32, "GetForegroundWindow", wt.HWND)
        win_rect = sig(user32, "GetWindowRect", wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT))
        class_name = sig(user32, "GetClassNameW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
        from_window = sig(user32, "MonitorFromWindow", ctypes.c_void_p, wt.HWND, wt.DWORD)
        monitor_info = sig(user32, "GetMonitorInfoW", wt.BOOL, ctypes.c_void_p, ctypes.POINTER(MONITORINFO))
        get_msg = sig(user32, "GetMessageW", wt.BOOL, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
        peek_msg = sig(user32, "PeekMessageW", wt.BOOL, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT)
        open_proc = sig(kernel32, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
        image_name = sig(kernel32, "QueryFullProcessImageNameW", wt.BOOL, wt.HANDLE, wt.DWORD, wt.LPWSTR,
                         ctypes.POINTER(wt.DWORD))
        close = sig(kernel32, "CloseHandle", wt.BOOL, wt.HANDLE)
        module = sig(kernel32, "GetModuleHandleW", ctypes.c_void_p, wt.LPCWSTR)

        def mods():
            return tuple(bool(key_state(vk) & 0x8000) for vk in (0x11, 0x12, 0x10))      # Ctrl, Alt, Shift

        def exe_of(pid):
            h = open_proc(0x1000, False, pid)
            if not h:
                return ""
            try:
                buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
                return buf.value if image_name(h, 0, buf, ctypes.byref(size)) else ""
            finally:
                close(h)

        def fullscreen():
            hwnd = foreground()
            if not hwnd:
                return False
            name = ctypes.create_unicode_buffer(64)
            class_name(hwnd, name, 64)
            if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
                return False
            r, mi = wt.RECT(), MONITORINFO()
            mi.cbSize = ctypes.sizeof(mi)
            if not win_rect(hwnd, ctypes.byref(r)) or not monitor_info(from_window(hwnd, 2), ctypes.byref(mi)):
                return False
            m = mi.rcMonitor
            return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom

        def context(pt):
            """None = این کلیک مال ما نیست (پنجره‌ی خودمون، برنامه‌ی مستثنی، تمام‌صفحه)."""
            hwnd = from_point(pt)
            root = (ancestor(hwnd, 2) or hwnd) if hwnd else None
            pid = wt.DWORD()
            if root:
                win_pid(root, ctypes.byref(pid))
            own = pid.value == os.getpid()
            if (own and not self.allow_own) or (self.gate and not self.gate()):
                return None
            exe = exe_of(pid.value) if pid.value else ""
            if exe_excluded(exe, self.excluded) or fullscreen():
                return None
            return {"hwnd": root, "exe": exe, "x": pt.x, "y": pt.y, "own": own}

        try:      # مختصات هوک فیزیکی‌اند؛ thread هم per-monitor aware باشه تا WindowFromPoint/GetWindowRect هم‌مقیاس باشند (ویندوز با اسکیل غیر 100%)
            _dpi = user32.SetThreadDpiAwarenessContext
            _dpi.restype, _dpi.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
            _dpi(ctypes.c_void_p(-4))
        except (AttributeError, OSError):
            pass
        swapped = bool(user32.GetSystemMetrics(23))      # SM_SWAPBUTTON

        def proc(code, wparam, lparam):
            try:
                if code >= 0 and (wparam in BTN_DOWN or wparam in BTN_UP):
                    pt = MSLL.from_address(lparam).pt
                    swallow, action, ctx = self.filter.feed(wparam, mods, lambda: context(pt), swapped)
                    if action:
                        ctrl, alt, _ = mods()
                        if alt and not ctrl:      # وگرنه رها کردن Alt منوی برنامه رو باز می‌کنه
                            key_event(0xE8, 0, 0, None)
                            key_event(0xE8, 0, 2, None)
                        self.on_action(action, ctx)
                    if swallow:
                        return 1
            except Exception:
                pass      # هوک هیچ‌وقت نباید ورودی موس رو خراب کنه
            return call_next(None, code, wparam, lparam)

        msg = wt.MSG()
        peek_msg(ctypes.byref(msg), None, 0, 0, 0)      # صف پیام thread ساخته بشه تا WM_QUIT برسه
        self.tid = kernel32.GetCurrentThreadId()
        callback = HOOKPROC(proc)
        hook = set_hook(14, callback, module(None), 0)      # WH_MOUSE_LL
        if not hook:
            self.error = f"SetWindowsHookEx error {ctypes.get_last_error()}"
            return
        ready.set()
        try:
            while get_msg(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            unhook(hook)


# ---------- 8.7: گرفتن متن زیر موس ----------
GRAB_MAX = 8000
TERMINAL_EXES = ("cmd.exe", "powershell.exe", "pwsh.exe", "windowsterminal.exe", "conhost.exe", "mintty.exe",
                 "putty.exe", "alacritty.exe", "wezterm-gui.exe")      # Ctrl+C اینجا دستور رو قطع می‌کنه
UIA_SCRIPT = r'''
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
$TXT = New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty, $CT::Text)
function Get-ElText($e, $pt) {
  $p = $null
  try {
    if ($e.TryGetCurrentPattern($VP::Pattern, [ref]$p)) {
      $v = [string]$p.Current.Value
      if ($v.Trim()) { return $v }
    }
  } catch { }
  try {
    if ($e.TryGetCurrentPattern($TP::Pattern, [ref]$p)) {
      if ($pt) {
        try {
          $rg = $p.RangeFromPoint($pt)
          $rg.ExpandToEnclosingUnit([System.Windows.Automation.Text.TextUnit]::Paragraph)
          $t = [string]$rg.GetText(8000)
          if ($t.Trim()) { return $t }
        } catch { }
      }
      $t = [string]$p.DocumentRange.GetText(8000)
      if ($t.Trim()) { return $t }
    }
  } catch { }
  try {
    $ct = $e.Current.ControlType
    $isList = ([string]$e.Current.ClassName -eq 'SysListView32') -and ($ct -eq $CT::Pane -or $ct -eq $CT::List)
    if (-not $isList) {      # the desktop list itself is named FolderView; that is not content
      $n = [string]$e.Current.Name
      if ($n.Trim()) { return $n }
    }
  } catch { }
  return ''
}
function Refine-Hit($el, $pt) {
  $script:hitnote = ''
  if (-not $el) { return $el }
  try {
    if ([string]$el.Current.ClassName -ne 'SysListView32') { return $el }
    $script:hitnote = 'desk-none:'      # desktop: FromPoint returns the whole list; find the icon under the cursor among its children
    $col = $el.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
    $n = 0
    foreach ($c in $col) {
      if ($n -ge 500) { break }
      $n++
      $b = $c.Current.BoundingRectangle
      if (-not $b.IsEmpty -and $b.Contains($pt)) { $script:hitnote = 'desk-item:'; return $c }
    }
  } catch { }
  return $el
}
function Get-Region($e) {
  try {
    $col = $e.FindAll([System.Windows.Automation.TreeScope]::Descendants, $TXT)
    $sb = New-Object System.Text.StringBuilder
    $n = 0
    foreach ($c in $col) {
      if ($n -ge 300 -or $sb.Length -ge 4000) { break }
      $n++
      $t = [string]$c.Current.Name
      if ($t.Trim()) { [void]$sb.AppendLine($t) }
    }
    return $sb.ToString()
  } catch { return '' }
}
function Find-Text($el, $pt) {
  $cur = $el
  for ($d = 0; $d -lt 5 -and $cur; $d++) {
    $ctl = $cur.Current.ControlType
    if ($d -gt 0 -and $ctl -eq $CT::Window) { break }
    $big = ($ctl -eq $CT::Window -or $ctl -eq $CT::Document)
    $skip = ($d -gt 0) -and ($big -or $ctl -eq $CT::Pane -or $ctl -eq $CT::TitleBar)
    if (-not $skip) {
      if ($d -eq 0) { $t = Get-ElText $cur $pt } else { $t = Get-ElText $cur $null }
      if ($t.Trim()) { return @($t, "up$d") }
    }
    if ($d -le 2 -and -not $big) {
      $t = Get-Region $cur
      if ($t.Trim()) { return @($t, "region$d") }
    }
    $cur = $walker.GetParent($cur)
  }
  return @('', '')
}
while (($line = [Console]::In.ReadLine()) -ne $null) {
  $r = @{ id = 0; password = $false; selection = $null; text = ''; image = $null; ctl = ''; cls = ''; fw = ''; step = ''; err = '' }
  try {
    $q = $line | ConvertFrom-Json
    $r.id = $q.id
    $pt = New-Object System.Windows.Point($q.x, $q.y)
    $el = $A::FromPoint($pt)
    $f = $null
    try { $f = $A::FocusedElement } catch { }
    $r.ctl = [string]$el.Current.ControlType.ProgrammaticName
    $r.cls = [string]$el.Current.ClassName
    $r.fw = [string]$el.Current.FrameworkId
    $el = Refine-Hit $el $pt
    if ($el.Current.IsPassword -or ($f -and $f.Current.IsPassword)) {
      $r.password = $true
    } else {
      if ($el.Current.ControlType -eq [System.Windows.Automation.ControlType]::Image) {
        $b = $el.Current.BoundingRectangle
        $r.image = @([int]$b.X, [int]$b.Y, [int]$b.Width, [int]$b.Height)
      }
      $p = $null
      foreach ($e in @($f, $el)) {
        if ($e -and $e.Current.ProcessId -eq $el.Current.ProcessId -and $e.TryGetCurrentPattern($TP::Pattern, [ref]$p)) {
          $s = (@($p.GetSelection()) | ForEach-Object { $_.GetText(8000) }) -join "`n"
          if ($s) { $r.selection = $s; break }
          $r.selection = ''
        }
      }
      if (-not $r.selection) {
        for ($attempt = 0; $attempt -lt 2 -and -not $r.text; $attempt++) {
          if ($attempt -eq 1) { Start-Sleep -Milliseconds 350; $el = Refine-Hit ($A::FromPoint($pt)) $pt }
          $res = Find-Text $el $pt
          $r.text = [string]$res[0]
          $r.step = $script:hitnote + [string]$res[1]
        }
      }
    }
  } catch { $r.err = [string]$_.Exception.Message }
  [Console]::Out.WriteLine(($r | ConvertTo-Json -Compress))
  [Console]::Out.Flush()
}
'''


class UiaServer:
    """یه PowerShell مخفی ماندگار: هر خط درخواست JSON -> یه خط جواب JSON."""
    def __init__(self, argv=None, script=None):
        self.argv, self.script = argv, script
        self.proc, self.lines, self.seq = None, None, 0
        self.lock = threading.Lock()

    def _start(self):
        argv = self.argv or ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                             base64.b64encode((self.script or UIA_SCRIPT).encode("utf-16-le")).decode("ascii")]
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     creationflags=NO_WINDOW)
        self.lines = queue.Queue()

        def read(pipe, out):
            try:
                for raw in pipe:
                    out.put(raw)
            except (OSError, ValueError):
                pass
        threading.Thread(target=read, args=(self.proc.stdout, self.lines), daemon=True).start()

    def query(self, x, y, timeout=8.0):
        """-> dict یا None (خطا/تایم‌اوت)."""
        return self.request({"x": int(x), "y": int(y)}, timeout)

    def request(self, payload, timeout=8.0):
        with self.lock:
            try:
                if not self.proc or self.proc.poll() is not None:
                    self._start()
                self.seq += 1
                self.proc.stdin.write((json.dumps({"id": self.seq, **payload}) + "\n").encode("ascii"))
                self.proc.stdin.flush()
                end = time.time() + timeout
                while True:
                    raw = self.lines.get(timeout=max(0.05, end - time.time()))
                    try:
                        res = json.loads(raw.decode("utf-8", "replace"))
                    except ValueError:
                        continue
                    if isinstance(res, dict) and res.get("id") == self.seq:
                        return res
            except (queue.Empty, OSError, ValueError):
                self.stop()
                return None

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            try:
                p.kill()
                p.wait(2)
            except (OSError, subprocess.TimeoutExpired):
                pass


def grab_text(info, copy_fn, terminal=False):
    """-> (متن, منبع). info خروجی UiaServer (یا None). ترتیب: انتخاب UIA، Ctrl+C، متن المان زیر موس."""
    info = info or {}
    if info.get("password"):
        return "", "password"
    sel = str(info.get("selection") or "")
    if sel.strip():
        return sel[:GRAB_MAX], "selection"
    if not terminal:
        copied = copy_fn()
        if copied and copied.strip():
            return copied[:GRAB_MAX], "clipboard"
    text = str(info.get("text") or "")
    return (text[:GRAB_MAX], "element") if text.strip() else ("", "none")


def copy_selection(hwnd):
    """Ctrl+C روی پنجره‌ی جلو و برگردوندن کلیپ‌بورد قبلی. اگه انتخابی نبود یا پنجره جلو نبود -> ""."""
    if not IS_WIN:
        return ""
    import ctypes
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    def sig(dll, name, res, *args):
        f = getattr(dll, name)
        f.restype, f.argtypes = res, list(args)
        return f
    foreground = sig(user32, "GetForegroundWindow", wt.HWND)
    ancestor = sig(user32, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
    key_state = sig(user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
    key_event = sig(user32, "keybd_event", None, wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_void_p)
    sequence = sig(user32, "GetClipboardSequenceNumber", wt.DWORD)
    open_cb = sig(user32, "OpenClipboard", wt.BOOL, wt.HWND)
    close_cb = sig(user32, "CloseClipboard", wt.BOOL)
    empty_cb = sig(user32, "EmptyClipboard", wt.BOOL)
    enum_cb = sig(user32, "EnumClipboardFormats", wt.UINT, wt.UINT)
    get_data = sig(user32, "GetClipboardData", wt.HANDLE, wt.UINT)
    set_data = sig(user32, "SetClipboardData", wt.HANDLE, wt.UINT, wt.HANDLE)
    create_window = sig(user32, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int,
                        ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, ctypes.c_void_p)
    destroy_window = sig(user32, "DestroyWindow", wt.BOOL, wt.HWND)
    alloc = sig(kernel32, "GlobalAlloc", wt.HGLOBAL, wt.UINT, ctypes.c_size_t)
    lock = sig(kernel32, "GlobalLock", ctypes.c_void_p, wt.HGLOBAL)
    unlock = sig(kernel32, "GlobalUnlock", wt.BOOL, wt.HGLOBAL)
    size_of = sig(kernel32, "GlobalSize", ctypes.c_size_t, wt.HGLOBAL)
    free = sig(kernel32, "GlobalFree", wt.HGLOBAL, wt.HGLOBAL)

    fg = foreground()
    if not fg or (hwnd and (ancestor(fg, 2) or fg) != hwnd):
        return ""
    end = time.time() + 2.0                      # تا کاربر Ctrl/Alt/Shift ترکیب رو رها نکنه، Ctrl+C خراب می‌شه
    while any(key_state(vk) & 0x8000 for vk in (0x10, 0x11, 0x12)):
        if time.time() > end:
            return ""
        time.sleep(0.03)
    owner = create_window(0, "STATIC", None, 0, 0, 0, 0, 0, wt.HWND(-3), None, None, None)   # message-only

    def opened():
        for _ in range(20):
            if open_cb(owner):
                return True
            time.sleep(0.02)
        return False

    def read(fmt):
        h = get_data(fmt)
        n = size_of(h) if h else 0
        p = lock(h) if n else None
        if not p:
            return None
        try:
            return ctypes.string_at(p, n)
        finally:
            unlock(h)

    try:
        saved = []
        if not owner or not opened():
            return ""                            # بدون نسخه‌ی پشتیبان به کلیپ‌بورد دست نمی‌زنیم
        try:
            fmt = enum_cb(0)
            while fmt:
                # handleهای GDI و owner-display حافظه‌ی عادی نیستن (عکس با CF_DIB حفظ می‌شه)
                if fmt not in (2, 3, 9, 14) and not (0x80 <= fmt <= 0x8E) and not (0x300 <= fmt <= 0x3FF):
                    data = read(fmt)
                    if data is not None:
                        saved.append((fmt, data))
                fmt = enum_cb(fmt)
        finally:
            close_cb()
        before = sequence()
        for vk, flags in ((0x11, 0), (0x43, 0), (0x43, 2), (0x11, 2)):
            key_event(vk, 0, flags, None)
        end = time.time() + 0.6
        while sequence() == before:
            if time.time() > end:
                return ""
            time.sleep(0.02)
        time.sleep(0.03)
        text = ""
        if opened():
            try:
                data = read(13)                  # CF_UNICODETEXT
                if data:
                    text = data.decode("utf-16-le", "replace").split("\0", 1)[0]
                empty_cb()
                for fmt, data in saved:
                    h = alloc(2, len(data))      # GMEM_MOVEABLE
                    p = lock(h) if h else None
                    if p:
                        ctypes.memmove(p, data, len(data))
                        unlock(h)
                        if not set_data(fmt, h):
                            free(h)
            finally:
                close_cb()
        return text
    finally:
        if owner:
            destroy_window(owner)


