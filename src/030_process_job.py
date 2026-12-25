# ---------------------------------------------------------------------------
# لیست پروسس‌های در حال اجرا (فقط ویندوز، با ctypes، بدون نصب چیز اضافه)
# ---------------------------------------------------------------------------
class ProcScanner:
    def __init__(self):
        import ctypes
        from ctypes import wintypes as wt
        self.ct = ctypes
        self.wt = wt
        self.cache = {}   # pid -> (name, path, create_time)

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
                        ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                        ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
        self.PE = PROCESSENTRY32W
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k = k
        k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
        k.Process32FirstW.restype = wt.BOOL
        k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
        k.Process32NextW.restype = wt.BOOL
        k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        k.OpenProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wt.DWORD, wt.LPWSTR,
                                                 ctypes.POINTER(wt.DWORD)]
        k.QueryFullProcessImageNameW.restype = wt.BOOL
        k.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(wt.FILETIME)] * 4
        k.GetProcessTimes.restype = wt.BOOL
        k.ReadProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                        ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        k.ReadProcessMemory.restype = wt.BOOL
        self.invalid = ctypes.c_void_p(-1).value
        self.cl_cache = {}   # (pid, create_time) -> command line | None

    def cmdline(self, pid):
        """command line پروسه (از PEB). اگه خونده نشد None. فقط وقتی لازمه صدا زده می‌شه."""
        info = self.cache.get(pid)
        key = (pid, info[2] if info else None)
        if key in self.cl_cache:
            return self.cl_cache[key]
        val = None
        try:
            val = self._read_cmdline(pid)
        except Exception:
            val = None
        self.cl_cache[key] = val
        return val

    def _read_cmdline(self, pid):
        ct, k = self.ct, self.k
        big = ct.sizeof(ct.c_void_p) == 8
        nt = ct.WinDLL("ntdll")
        nt.NtQueryInformationProcess.argtypes = [ct.c_void_p, ct.c_int, ct.c_void_p, ct.c_ulong,
                                                 ct.POINTER(ct.c_ulong)]
        nt.NtQueryInformationProcess.restype = ct.c_long

        class PBI(ct.Structure):
            _fields_ = [("Reserved1", ct.c_void_p), ("PebBaseAddress", ct.c_void_p),
                        ("Reserved2", ct.c_void_p * 2), ("UniqueProcessId", ct.c_void_p),
                        ("Reserved3", ct.c_void_p)]

        hp = k.OpenProcess(0x0410, False, pid)   # QUERY_INFORMATION | VM_READ
        if not hp:
            return None
        try:
            pbi = PBI()
            rl = ct.c_ulong()
            if nt.NtQueryInformationProcess(hp, 0, ct.byref(pbi), ct.sizeof(pbi), ct.byref(rl)) != 0:
                return None
            if not pbi.PebBaseAddress:
                return None

            def rd(addr, size):
                buf = ct.create_string_buffer(size)
                n = ct.c_size_t()
                if not k.ReadProcessMemory(hp, ct.c_void_p(addr), buf, size, ct.byref(n)):
                    return None
                return buf.raw[:n.value]

            psz = 8 if big else 4
            b = rd(pbi.PebBaseAddress + (0x20 if big else 0x10), psz)       # PEB.ProcessParameters
            if not b:
                return None
            params = int.from_bytes(b, "little")
            hdr = rd(params + (0x70 if big else 0x40), 16 if big else 8)    # CommandLine (UNICODE_STRING)
            if not hdr:
                return None
            length = int.from_bytes(hdr[0:2], "little")
            ptr = int.from_bytes(hdr[8:16] if big else hdr[4:8], "little")
            if not length or not ptr:
                return None
            data = rd(ptr, length)
            return data.decode("utf-16-le", "replace") if data else None
        finally:
            k.CloseHandle(hp)

    def _details(self, pid):
        ct, wt, k = self.ct, self.wt, self.k
        hp = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not hp:
            return None, None
        try:
            buf = ct.create_unicode_buffer(1024)
            size = wt.DWORD(1024)
            path = buf.value if k.QueryFullProcessImageNameW(hp, 0, buf, ct.byref(size)) else None
            fts = [wt.FILETIME() for _ in range(4)]
            created = None
            if k.GetProcessTimes(hp, *[ct.byref(x) for x in fts]):
                v = (fts[0].dwHighDateTime << 32) | fts[0].dwLowDateTime
                if v:
                    created = (v - 116444736000000000) / 1e7
            return path, created
        finally:
            k.CloseHandle(hp)

    def snapshot(self):
        """dict: pid -> (name, path|None, create_time|None, parent_pid)"""
        ct, k = self.ct, self.k
        h = k.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
        if not h or h == self.invalid:
            return {}
        procs = {}
        try:
            pe = self.PE()
            pe.dwSize = ct.sizeof(self.PE)
            ok = k.Process32FirstW(h, ct.byref(pe))
            while ok:
                pid, name = pe.th32ProcessID, pe.szExeFile
                if pid > 4:
                    c = self.cache.get(pid)
                    if c is None or c[0].lower() != name.lower():
                        path, created = self._details(pid)
                        c = (name, path, created)
                        self.cache[pid] = c
                    procs[pid] = (c[0], c[1], c[2], pe.th32ParentProcessID)
                ok = k.Process32NextW(h, ct.byref(pe))
        finally:
            k.CloseHandle(h)
        for pid in list(self.cache):
            if pid not in procs:
                del self.cache[pid]
        for key in list(self.cl_cache):
            if key[0] not in procs:
                del self.cl_cache[key]
        return procs


class JobTracker:
    """
    Job Object ویندوز: هر پروسه‌ای که برنامه (یا لانچرش) بسازه، حتی بعد از بسته شدن لانچر، توی همون Job می‌مونه.
    برای همین وقتی لانچر می‌ره و برنامه‌ی اصلی جاش میاد، دیگه ردیف Idle نمی‌شه.
    """

    def __init__(self):
        import ctypes
        from ctypes import wintypes as wt
        self.ct = ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k = k
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k.AssignProcessToJobObject.restype = wt.BOOL
        k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        k.SetInformationJobObject.restype = wt.BOOL
        k.QueryInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wt.DWORD,
                                                ctypes.POINTER(wt.DWORD)]
        k.QueryInformationJobObject.restype = wt.BOOL
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.CloseHandle.restype = wt.BOOL

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]
        self.BASIC = BASIC

        class ASSOC(ctypes.Structure):
            _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", ctypes.c_void_p)]
        self.ASSOC = ASSOC
        k.CreateIoCompletionPort.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD]
        k.CreateIoCompletionPort.restype = ctypes.c_void_p
        k.GetQueuedCompletionStatus.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.DWORD),
                                                ctypes.POINTER(ctypes.c_size_t),
                                                ctypes.POINTER(ctypes.c_void_p), wt.DWORD]
        k.GetQueuedCompletionStatus.restype = wt.BOOL
        k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        k.OpenProcess.restype = ctypes.c_void_p
        k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
        k.QueryFullProcessImageNameW.restype = wt.BOOL
        self.wt = wt
        self.port, self.tags, self.keys, self.next_key = None, {}, {}, 0

    def watch(self, on_new):
        """L5.2: on_new(tag, pid, path) از یه thread برای هر پروسه‌ی جدید داخل Jobهای تگ‌دار. True = فعال شد."""
        self.port = self.k.CreateIoCompletionPort(self.ct.c_void_p(-1), None, 0, 1)
        if not self.port:
            return False
        threading.Thread(target=self._watch_loop, args=(on_new,), daemon=True).start()
        return True

    def _watch_loop(self, on_new):
        ct = self.ct
        while True:
            msg, key, ov = self.wt.DWORD(), ct.c_size_t(), ct.c_void_p()
            if not self.k.GetQueuedCompletionStatus(self.port, ct.byref(msg), ct.byref(key), ct.byref(ov), 0xFFFFFFFF):
                return
            try:
                self.dispatch(msg.value, key.value, ov.value or 0, on_new)
            except Exception:
                pass            # یه پیام خراب نباید پایش رو متوقف کنه

    def dispatch(self, msg, key, pid, on_new):
        tag = self.tags.get(key)
        if msg == 6 and tag is not None and pid:         # JOB_OBJECT_MSG_NEW_PROCESS
            on_new(tag, pid, self.image_path(pid))

    def image_path(self, pid):
        hp = self.k.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
        if not hp:
            return None
        try:
            buf = self.ct.create_unicode_buffer(1024)
            size = self.wt.DWORD(1024)
            ok = self.k.QueryFullProcessImageNameW(hp, 0, buf, self.ct.byref(size))
            return buf.value if ok else None
        finally:
            self.k.CloseHandle(hp)

    def create(self, proc, kill_on_close=False, tag=None):
        """Job جدید می‌سازه و پروسه‌ی proc (Popen) رو توش می‌ذاره. handle یا None."""
        ct, k = self.ct, self.k
        h = k.CreateJobObjectW(None, None)
        if not h:
            return None
        try:
            info = self.BASIC()
            info.LimitFlags = 0x2000 if kill_on_close else 0x800   # 0x2000 = KILL_ON_JOB_CLOSE (هسته‌ی sing-box)؛ 0x800 = BREAKAWAY_OK  # JOB_OBJECT_LIMIT_BREAKAWAY_OK: برنامه‌هایی که خودشون جدا می‌شن خراب نشن
            k.SetInformationJobObject(h, 2, ct.byref(info), ct.sizeof(info))
            if tag is not None and self.port:            # قبل از Assign تا هیچ فرزندی از قلم نیفته
                self.next_key += 1
                assoc = self.ASSOC(self.next_key, self.port)
                if k.SetInformationJobObject(h, 7, ct.byref(assoc), ct.sizeof(assoc)):
                    self.tags[self.next_key], self.keys[h] = tag, self.next_key
            ph = int(getattr(proc, "_handle", 0) or 0)
            if not ph or not k.AssignProcessToJobObject(h, ph):
                k.CloseHandle(h)
                return None
        except Exception:
            k.CloseHandle(h)
            return None
        return h

    def pids(self, h):
        """PID همه‌ی پروسه‌های زنده‌ی داخل Job."""
        ct = self.ct
        n = 512
        ptr = ct.sizeof(ct.c_void_p)
        size = 8 + n * ptr
        buf = ct.create_string_buffer(size)
        ok = self.k.QueryInformationJobObject(h, 3, buf, size, None)   # JobObjectBasicProcessIdList
        if not ok and ct.get_last_error() != 234:                      # 234 = ERROR_MORE_DATA (ناقص ولی قابل‌استفاده)
            return []
        cnt = min(int.from_bytes(buf.raw[4:8], "little"), n)
        return [int.from_bytes(buf.raw[8 + i * ptr: 8 + (i + 1) * ptr], "little") for i in range(cnt)]

    def close(self, h):
        self.tags.pop(self.keys.pop(h, None), None)
        self.k.CloseHandle(h)


def move_to_primary(pids, moved=None):
    """پنجره‌های این PIDها که روی مانیتور دیگری‌اند به مانیتور اصلی می‌آیند؛ تعداد جابه‌جاشده. moved = شمارنده‌ی هر پنجره (حداکثر ۲ بار)."""
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.WinDLL("user32", use_last_error=True)
    ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    class PLACEMENT(ctypes.Structure):
        _fields_ = [("length", wt.UINT), ("flags", wt.UINT), ("showCmd", wt.UINT), ("ptMin", wt.POINT),
                    ("ptMax", wt.POINT), ("rcNormal", wt.RECT)]
    u.EnumWindows.argtypes = [ENUM, wt.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.IsZoomed.argtypes = [wt.HWND]
    u.GetWindow.argtypes, u.GetWindow.restype = [wt.HWND, wt.UINT], wt.HWND
    u.GetWindowTextLengthW.argtypes = [wt.HWND]
    u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    u.MonitorFromWindow.argtypes, u.MonitorFromWindow.restype = [wt.HWND, wt.DWORD], ctypes.c_void_p
    u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [wt.POINT, wt.DWORD], ctypes.c_void_p
    u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
    u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    u.GetWindowPlacement.argtypes = [wt.HWND, ctypes.POINTER(PLACEMENT)]
    u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
    found = []

    def cb(h, _):
        pid = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if (pid.value in pids and u.IsWindowVisible(h) and not u.GetWindow(h, 4)
                and u.GetWindowTextLengthW(h) > 0 and not (u.GetWindowLongW(h, -20) & 0x80)):
            found.append(h)
        return True

    enum_proc = ENUM(cb)
    u.EnumWindows(enum_proc, 0)
    primary = u.MonitorFromPoint(wt.POINT(0, 0), 1)
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(info)
    if not primary or not u.GetMonitorInfoW(primary, ctypes.byref(info)):
        return 0
    area, count = info.rcWork, 0
    for h in found:
        if moved is not None and moved.get(h, 0) >= 2:
            continue
        iconic = bool(u.IsIconic(h))
        if iconic:                          # مینیمایز: مانیتور از روی جای ذخیره‌شده معلوم می‌شود
            wp = PLACEMENT()
            wp.length = ctypes.sizeof(wp)
            if not u.GetWindowPlacement(h, ctypes.byref(wp)):
                continue
            r = wp.rcNormal
            if area.left <= (r.left + r.right) // 2 < area.right and area.top <= (r.top + r.bottom) // 2 < area.bottom:
                continue
            u.ShowWindow(h, 9)              # SW_RESTORE
        if u.MonitorFromWindow(h, 2) == primary:
            continue
        zoomed = bool(u.IsZoomed(h))
        if zoomed:
            u.ShowWindow(h, 9)
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        w = min(r.right - r.left, area.right - area.left)
        ht = min(r.bottom - r.top, area.bottom - area.top)
        x = area.left + (area.right - area.left - w) // 2
        y = area.top + (area.bottom - area.top - ht) // 2
        ok = u.SetWindowPos(h, None, x, y, w, ht, 0x0014)        # NOZORDER | NOACTIVATE
        if zoomed:
            u.ShowWindow(h, 3)              # SW_MAXIMIZE
        if ok:
            count += 1
            if moved is not None:
                moved[h] = moved.get(h, 0) + 1
    return count


def bring_to_front(pids):
    """پنجره‌ی اصلی پروسه‌ها رو میاره بالا (اگه مینیمایز بود Restore می‌کنه). True اگه پنجره پیدا شد."""
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.WinDLL("user32", use_last_error=True)
    ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    u.EnumWindows.argtypes = [ENUM, wt.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    u.IsWindowVisible.argtypes = [wt.HWND]
    u.IsIconic.argtypes = [wt.HWND]
    u.GetWindow.argtypes = [wt.HWND, wt.UINT]
    u.GetWindow.restype = wt.HWND
    u.GetWindowTextLengthW.argtypes = [wt.HWND]
    u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    u.SetForegroundWindow.argtypes = [wt.HWND]
    u.BringWindowToTop.argtypes = [wt.HWND]
    u.keybd_event.argtypes = [wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_size_t]
    found = []

    def cb(h, _):
        pid = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if (pid.value in pids and u.IsWindowVisible(h) and not u.GetWindow(h, 4)   # 4 = GW_OWNER
                and u.GetWindowTextLengthW(h) > 0
                and not (u.GetWindowLongW(h, -20) & 0x80)):                       # WS_EX_TOOLWINDOW
            found.append(h)
        return True

    enum_proc = ENUM(cb)
    u.EnumWindows(enum_proc, 0)
    if not found:
        return False
    h = found[0]
    if u.IsIconic(h):
        u.ShowWindow(h, 9)          # SW_RESTORE
    u.keybd_event(0x12, 0, 0, 0)    # Alt: ویندوز اجازه‌ی SetForegroundWindow رو بده
    u.SetForegroundWindow(h)
    u.BringWindowToTop(h)
    u.keybd_event(0x12, 0, 2, 0)
    return True


