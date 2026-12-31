
    # ---------- EG1: وقتی برنامه بسته می‌شود یا کرش می‌کند ----------
    # settings[exit_action] = block (قطع نت) | close (بستن برنامه‌ها) | none
    DEFAULT_SETTINGS.setdefault("exit_action", "block")
    EXIT_RULE = FW_PREFIX + "guard-"

    def exit_guard_fa(self):
        for en, fa in (
                ("When AppRoute closes or crashes", "وقتی برنامه بسته می‌شود یا کرش می‌کند"),
                ("Cut the internet of tunneled programs", "اینترنت برنامه‌های تونل‌شده قطع شود"),
                ("Ask whether to close them (on a crash their internet is cut)",
                 "پرسیده شود که بسته شوند یا نه (موقع کرش اینترنتشان قطع می‌شود)"),
                ("Close tunneled programs", "برنامه‌های تونل‌شده بسته شوند"),
                ("Do nothing (they connect directly)", "هیچ کاری نشود (مستقیم وصل می‌شوند)"),
                ("Only programs opened from the list are covered. Cutting the internet needs Administrator.",
                 "فقط برنامه‌هایی که از فهرست باز شده‌اند پوشش داده می‌شوند. قطع اینترنت دسترسی مدیر لازم دارد."),
                ("The internet of these programs was cut when AppRoute closed:\n{0}\n\n"
                 "Restore it now? Without the tunnel they will connect directly.",
                 "هنگام بسته شدن برنامه، اینترنت این برنامه‌ها قطع شد:\n{0}\n\n"
                 "الان وصل شود؟ بدون تونل، مستقیم وصل می‌شوند.")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)

    @staticmethod
    def guard_file(name):
        return os.path.join(SM_DIR, name)

    def guard_targets(self):
        """برنامه‌های در حال اجرایی که نباید مستقیم وصل شوند."""
        out = []
        for it in self.items:
            iid = it["id"]
            if self.states.get(iid) != "running":
                continue
            if iid not in self.tunnel_live:        # فقط برنامه‌هایی که از فهرست روی تونل باز شده‌اند؛ کرومِ از قبل باز قطع نشود
                continue
            paths, pids = set(), []
            if not self.inst_on(it):
                paths.update(self.tunnel_app(it, self.tunnel_live[iid])["paths"])
            for pid in self.owned.get(iid, {}):
                info = self.proc_info.get(pid)
                if info and info[1]:
                    pids.append([pid, info[1]])
                    if not self.inst_on(it):
                        paths.add(info[1])
            paths = sorted(p for p in paths if p.lower().endswith(".exe") and not self.tooling_path(p))
            out.append({"id": iid, "name": str(it.get("name") or "?"), "paths": paths, "pids": pids})
        return out

    def guard_state(self):
        return {"action": self.settings.get("exit_action", "block"), "apps": self.guard_targets()}

    def guard_sync(self):
        """از tunnel_tick: وضعیت برای نگهبان نوشته می‌شود و قفل برنامه‌ای که دوباره روی تونل است برداشته می‌شود."""
        state = self.guard_state()
        if state != getattr(self, "_guard_last", None):
            atomic_write_json(self.guard_file("guard.json"), state)
            self._guard_last = state
        cut = getattr(self, "_guard_cut", None)
        if cut and self.core.running():
            back = [i for i in cut if i in self.tunnel_live and self.states.get(i) == "running"]
            if back:
                self.guard_release(back)

    @staticmethod
    def guard_act(state):
        """قطع نت یا بستن. هم برنامه‌ی اصلی (خروج عادی) و هم نگهبان (کرش) همین را صدا می‌زنند."""
        action, apps = state.get("action"), state.get("apps") or []
        if not IS_WIN or action == "none" or not apps:
            return
        if action == "block" and is_admin():
            path = App.guard_file("guard_blocked.json")
            cut = atomic_read_json(path, None) or {}
            cut.update({a["id"]: a["name"] for a in apps if a["paths"]})
            atomic_write_json(path, cut)                # قبل از قانون‌ها، تا همیشه قابل برگشت باشند
            for a in apps:
                for exe in a["paths"]:
                    args = ["firewall", "add", "rule", f"name={App.EXIT_RULE}{a['id']}", "dir=out", "action=block",
                            f"program={exe}", "enable=yes", "profile=any"]
                    run_advfirewall(args + [f"remoteip={ipv4_except_local('0.0.0.0')}"])
                    if run_advfirewall(args + [f"remoteip={LOCAL_V6_EXCEPT}"])[0]:
                        run_advfirewall(args + ["remoteip=::/0"])
            return
        # close (و block بدون دسترسی مدیر)
        snap = ProcScanner().snapshot()
        mine = {os.path.normcase(p) for a in apps for p in a["paths"]}
        owned = {(pid, os.path.normcase(p)) for a in apps for pid, p in a["pids"]}
        for pid, info in snap.items():
            exe = os.path.normcase(info[1] or "")
            if exe and pid != os.getpid() and (exe in mine or (pid, exe) in owned):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15,
                               creationflags=NO_WINDOW)

    def guard_release(self, ids=None):
        path = self.guard_file("guard_blocked.json")
        cut = atomic_read_json(path, None) or {}
        for iid in list(cut if ids is None else ids):
            run_advfirewall(["firewall", "delete", "rule", f"name={App.EXIT_RULE}{iid}"])
            cut.pop(iid, None)
        if cut:
            atomic_write_json(path, cut)
        else:
            try:
                os.remove(path)
            except OSError:
                pass
        self._guard_cut = cut

    def guard_start(self):
        """نگهبان = همین برنامه با --guard؛ منتظر می‌ماند تا این پروسه تمام شود."""
        self.exit_guard_fa()
        if not IS_WIN:
            return
        self._guard_cut = atomic_read_json(self.guard_file("guard_blocked.json"), None) or {}
        cmd = [sys.executable] + ([] if getattr(sys, "frozen", False) else [os.path.abspath(__file__)])
        cmd += ["--guard", str(os.getpid())]
        if LOCAL_APPDATA:
            cmd += ["--localappdata", LOCAL_APPDATA]
        try:
            subprocess.Popen(cmd, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"),
                             creationflags=NO_WINDOW | 0x200)
        except OSError as e:
            self.log(f"exit guard: not started: {type(e).__name__}")
        if self._guard_cut and is_admin():
            self.after(1500, self.guard_ask_restore)

    def guard_ask_restore(self):
        names = "\n".join(sorted(self._guard_cut.values()))
        if names and messagebox.askyesno("AppRoute", fa_text(
                "The internet of these programs was cut when AppRoute closed:\n{0}\n\n"
                "Restore it now? Without the tunnel they will connect directly.").format(names),
                icon="warning", default="no", parent=self):
            self.guard_release()

    @staticmethod
    def guard_main(pid):
        """پروسه‌ی نگهبان (بدون پنجره). فقط اگر فلگ «در حال اجرا» مانده باشد یعنی بستن تمیز نبوده."""
        import ctypes
        from ctypes import wintypes as wt
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype, k.OpenProcess.argtypes = wt.HANDLE, [wt.DWORD, wt.BOOL, wt.DWORD]
        k.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
        k.CloseHandle.argtypes = [wt.HANDLE]
        handle = k.OpenProcess(0x00100000, False, pid)          # SYNCHRONIZE
        if not handle:
            return 1
        k.WaitForSingleObject(handle, 0xFFFFFFFF)
        k.CloseHandle(handle)
        try:
            with open(App.guard_file("running.flag"), encoding="utf-8") as fh:
                crashed = fh.read().strip() == str(pid)
        except OSError:
            return 0
        if crashed:
            App.guard_act(atomic_read_json(App.guard_file("guard.json"), None) or {})
        return 0

    def exit_guard_settings(self, f):
        self.exit_guard_fa()
        lf = self.settings_box(f, "When AppRoute closes or crashes")
        var = tk.StringVar(value=self.settings.get("exit_action", "block"))

        def pick():
            self.settings["exit_action"] = var.get()
            self.save_soon()
        for code, text in (("block", "Ask whether to close them (on a crash their internet is cut)"), ("close", "Close tunneled programs"),
                           ("none", "Do nothing (they connect directly)")):
            ttk.Radiobutton(lf, text=text, value=code, variable=var, command=pick).pack(anchor="w")
        self.settings_hint(lf, fa_text("Only programs opened from the list are covered. Cutting the internet needs Administrator."))

    def crash_note(self, text):
        """ردپا در crash.log تا کرش بعدی معلوم کند آخرین کار چه بوده."""
        try:
            with open(CRASH_LOG, "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%H:%M:%S ") + text + "\n")
        except OSError:
            pass
