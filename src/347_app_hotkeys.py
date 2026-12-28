    # ---------- 9C.9: Hotkey / IPC / میان‌بر دسکتاپ ----------
    def hk_init(self):
        self.hk_errors, self._hk_sig = {}, None
        self.hk = HotkeyManager(lambda key: self._bgq.put((self.hk_handle, (key,))))
        self.ipc = IpcServer(lambda cmd, arg: self._bgq.put((self.ipc_dispatch, (cmd, arg))))
        err = self.ipc.start()
        if err:
            self.log(f"ipc: start failed {err}")
        self.hk_sync(force=True)
        if IS_WIN:
            self.bind_all("<KeyRelease-Print>", self.prtsc_snip, add="+")

    def prtsc_snip(self, _event=None):
        """برنامه Admin است و ویندوز با PrtSc ابزار برش را روی پنجره‌ی Admin باز نمی‌کند؛ خودمان بازش می‌کنیم."""
        try:
            import ctypes
            state = ctypes.windll.user32.GetAsyncKeyState
            if any(state(vk) & 0x8000 for vk in (0x12, 0x5B, 0x5C)):    # Alt/Win + PrtSc رفتار خود ویندوز
                return
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Keyboard") as key:
                    if not winreg.QueryValueEx(key, "PrintScreenKeyForSnippingEnabled")[0]:
                        return                                          # گزینه خاموش: فقط کلیپ‌بورد
            except FileNotFoundError:
                pass
            subprocess.Popen(["explorer.exe", "ms-screenclip:"], creationflags=NO_WINDOW)
        except Exception as e:
            self.log(f"prtsc: {type(e).__name__}")

    def hk_shutdown(self):
        for obj in (getattr(self, "hk", None), getattr(self, "ipc", None)):
            try:
                if obj:
                    obj.stop()
            except Exception:
                pass

    def hk_binds(self):
        binds = {}
        if self.settings.get("hk_show_on") and str(self.settings.get("hk_show") or "").strip():
            binds["show"] = str(self.settings["hk_show"]).strip()
        for it in self.items:
            if str(it.get("hotkey") or "").strip():
                binds["app:" + it["id"]] = str(it["hotkey"]).strip()
        return binds

    def hk_sync(self, force=False):
        """از save() صدا زده می‌شود؛ فقط وقتی مجموعه‌ی میانبرها عوض شده دوباره ثبت می‌کند."""
        if not getattr(self, "hk", None):
            return
        binds = self.hk_binds()
        sig = json.dumps(binds, sort_keys=True)
        if not force and sig == self._hk_sig:
            return
        self._hk_sig = sig
        errs = self.hk.apply(binds, reserved=[FILL_HOTKEY])
        self.hk_errors = {k: e for k, e in errs.items() if e}
        for k, e in self.hk_errors.items():
            label = "show window" if k == "show" else (self.hk_item_name(k) or "?")
            self.log(f"hotkey {label!r}: {e}")

    def hk_item_name(self, key):
        it = self.get(key[4:]) if key.startswith("app:") else None
        return it["name"] if it else ""

    def hk_handle(self, key):
        if key == "show":
            self.tray_command("toggle")
            return
        it = self.get(key[4:]) if key.startswith("app:") else None
        if not it:
            return
        if self.states.get(it["id"]) == "running":
            self.kill(it["id"])
        else:
            self.tray_command("start:" + it["id"])

    def hk_find(self, name):
        """نام دقیق (بدون حساسیت به حروف)، وگرنه تنها آیتمی که نامش با name شروع می‌شود."""
        n = (name or "").strip().casefold()
        if not n:
            return None
        own = next((it for it in self.items if str(it.get("id", "")).casefold() == n), None)
        if own:                                   # شورتکات دسکتاپِ دریافتی با id (نام ممکن است تکراری باشد)
            return own
        exact = [it for it in self.items if it["name"].casefold() == n]
        if len(exact) == 1:
            return exact[0]
        part = [it for it in self.items if it["name"].casefold().startswith(n)]
        return part[0] if len(part) == 1 and not exact else None

    def ipc_dispatch(self, cmd, arg):
        """دستور دریافتی از --show / --start / --kill (روی thread اصلی Tk)."""
        if cmd == "show":
            self.tray_command("show")
            return True
        it = self.hk_find(arg)
        if not it:
            self.log(f"cli: {cmd} {arg!r}: no unique program with this name")
            self.flash(fa_text('CLI: "{0}" was not found or several are similar').format(arg), 8)
            return False
        self.log(f"cli: {cmd} {it['name']!r}")
        if cmd == "start":
            if self.states.get(it["id"]) != "running":
                self.tray_command("start:" + it["id"])
        elif cmd == "kill":
            self.kill(it["id"])
        return True

    def hk_desktop_shortcut(self, cmd, it=None):
        try:
            title = {"show": "AppRoute", "start": f"Start {it['name']}" if it else "", "kill": f"Kill {it['name']}" if it else ""}[cmd]
            name = make_cli_shortcut(title, cmd, it["name"] if it else "")
        except Exception as e:
            self.log(f"desktop shortcut failed: {type(e).__name__}")
            messagebox.showerror("Desktop shortcut", fa_text('Not created: ') + mask_secret(str(e)), parent=self)
            return
        self.flash(fa_text('Desktop shortcut "{0}" created').format(name), 6)

    def hk_desktop_selected(self, cmd):
        it = self.selected()
        if it:
            self.hk_desktop_shortcut(cmd, it)

    def hk_dialog(self):
        self.mini_guard()
        dlg = tk.Toplevel(self)
        dlg.title("Hotkeys")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        self.hk_panel(frm, dlg, True)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg, 520)
        self._modal(dlg)

    def hk_panel(self, frm, dlg, with_close=False):
        """محتوای Hotkeys؛ هم توی دیالوگ قدیمی هم تب AI & Hotkeys در Settings (dlg = پنجره‌ی والد پیام‌ها)."""
        v_on = tk.BooleanVar(value=bool(self.settings.get("hk_show_on")))
        v_key = tk.StringVar(value=str(self.settings.get("hk_show") or HOTKEY_DEFAULTS["hk_show"]))
        ttk.Checkbutton(frm, variable=v_on, text="Global hotkey: show / hide this window").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frm, text="Keys").grid(row=1, column=0, sticky="w", pady=6)
        EditEntry(frm, v_key, width=24).grid(row=1, column=1, sticky="w")
        ttk.Label(frm, foreground="#666666", wraplength=460, justify="left", text=(
            fa_text("Format: Ctrl+Alt+Space, Ctrl+Shift+F5, Win+Q ... (at least one of Ctrl/Alt/Win). Set each program's hotkey in its Edit window: one press = Start, and if running it is killed."))
                  ).grid(row=2, column=0, columnspan=2, sticky="w")
        status = ttk.Label(frm, wraplength=460, justify="left")
        status.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

        def show_status():
            lines = []
            for k, e in self.hk_errors.items():
                lines.append(f"✗ {fa_text('show window') if k == 'show' else self.hk_item_name(k) or '?'}: {e}")
            ok = [k for k in self.hk_binds() if k not in self.hk_errors]
            lines.append(fa_text("✓ {0} hotkey(s) active").format(len(ok)))
            status.config(text="\n".join(lines))

        def apply():
            if v_on.get() and parse_hotkey(v_key.get()) is None:
                messagebox.showerror("Hotkeys", fa_text('Invalid hotkey (e.g. Ctrl+Alt+Space).'), parent=dlg)
                return
            self.settings["hk_show_on"] = bool(v_on.get())
            self.settings["hk_show"] = v_key.get().strip()
            self.save_soon()
            self.hk_sync(force=True)
            show_status()
        bf = ttk.Frame(frm)
        bf.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
        if with_close:
            ttk.Button(bf, text="Close", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Apply", command=apply).pack(side="right")
        ttk.Button(bf, text="Desktop shortcut: Show window",
                   command=lambda: self.hk_desktop_shortcut("show")).pack(side="right", padx=6)
        show_status()

