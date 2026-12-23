    # ---------- 9C.11: قفل اختیاری ----------
    def lock_init(self):
        self.locked, self._lock_fails, self._lock_until, self._lock_dlg = False, 0, 0.0, None
        self._lock_last = time.monotonic()
        self.bind_all("<Key>", self._lock_touch, add="+")
        self.bind_all("<Button>", self._lock_touch, add="+")
        self.bind_all("<Motion>", self._lock_touch, add="+")
        self.bind_all("<MouseWheel>", self._lock_touch, add="+")
        self.bind_all("<Control-Key>", self._lock_ctrl, add="+")
        self.after(5000, self.lock_tick)
        if self.lock_enabled() and (self.settings.get("lock_on_start") or "--minimized" in sys.argv):
            self.locked = True
            self.withdraw()
            self.log("lock: locked at start")
            if "--minimized" not in sys.argv or not (self.tray and self.tray.ok):
                self.after(150, self.lock_startup_prompt)
        if getattr(self.tstore, "broken", False):
            self.log("tunnel.json: DPAPI decrypt failed; saving disabled")
            self.after(1500, lambda: messagebox.showerror(
                "tunnel.json", fa_text('The tunnel file is DPAPI-encrypted but could not be opened by this Windows user.\nSaving tunnel data is disabled until you sign in as that user (or restore the file from a backup).'), parent=self))

    def _lock_touch(self, _e=None):
        self._lock_last = time.monotonic()

    def _lock_ctrl(self, e):
        key = e.keycode if IS_WIN else (76 if e.keysym.lower() == "l" else 0)
        if key == 76 and self.lock_enabled() and not self.locked:
            self.lock_now("Ctrl+L")

    def lock_enabled(self):
        return bool(self.settings.get("lock_on") and lock_rec_ok(self.settings.get("lock_rec")))

    def lock_now(self, why="manual"):
        if not self.lock_enabled() or self.locked:
            return False
        self.locked = True
        try:
            g = self.grab_current()                      # دیالوگ مودال باز = اول بسته شود
            if g is not None and g is not self:
                g.winfo_toplevel().destroy()
        except tk.TclError:
            pass
        if self.mini_active():
            self.mini_exit(force_full=True, remember=False)
        for w in self.winfo_children():
            if isinstance(w, tk.Toplevel):
                try:
                    w.withdraw()
                except tk.TclError:
                    pass
        self.withdraw()
        self.log(f"lock: locked ({why})")
        return True

    def lock_gate(self):
        """True = اجازه‌ی نمایش/اجرا (قفل نیست یا رمز درست زده شد)."""
        return (not self.locked) or self.lock_prompt()

    def lock_startup_prompt(self):
        if self.locked and self.lock_prompt():
            self.tray_show()

    def lock_prompt(self):
        if self._lock_dlg is not None:
            try:
                self._lock_dlg.lift()
            except tk.TclError:
                pass
            return False
        rec = self.settings.get("lock_rec")
        dlg = tk.Toplevel(self)
        self._lock_dlg = dlg
        dlg.title("Unlock")
        dlg.resizable(False, False)
        dlg.attributes("-topmost", True)
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=tr("lock.prompt")).pack(anchor="w", pady=(0, 8))
        pw = tk.StringVar()
        ent = EditEntry(frm, pw, width=34, show="*")
        ent.pack(fill="x")
        status = ttk.Label(frm, foreground="#b00020", wraplength=300)
        status.pack(anchor="w", pady=(6, 0))
        res = {"ok": False, "quit": False}
        can_cancel = bool(self.tray and self.tray.ok)

        def tick():
            if not dlg.winfo_exists():
                return
            left = self._lock_until - time.monotonic()
            if left > 0:
                status.config(text=tr("lock.wait", n=int(left) + 1))
                btn.state(["disabled"])
                dlg.after(250, tick)
            else:
                btn.state(["!disabled"])

        def attempt(_=None):
            if time.monotonic() < self._lock_until:
                return
            if lock_check(pw.get(), rec):
                self._lock_fails = 0
                res["ok"] = True
                dlg.destroy()
                return
            self._lock_fails += 1
            self._lock_until = time.monotonic() + lock_delay(self._lock_fails)
            self.log(f"lock: wrong password (#{self._lock_fails})")
            pw.set("")
            status.config(text=tr("lock.wrong"))
            tick()

        def quit_app():
            res["quit"] = True
            dlg.destroy()
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Quit app", command=quit_app).pack(side="left")
        if can_cancel:
            ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        btn = ttk.Button(bf, text="Unlock", command=attempt)
        btn.pack(side="right")
        dlg.bind("<Return>", attempt)
        if can_cancel:
            dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.protocol("WM_DELETE_WINDOW", dlg.destroy if can_cancel else quit_app)
        dlg.update_idletasks()
        w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
        dlg.geometry(f"+{(dlg.winfo_screenwidth() - w) // 2}+{(dlg.winfo_screenheight() - h) // 3}")
        try:
            dlg.wait_visibility()
            dlg.grab_set()
        except tk.TclError:
            pass
        ent.focus_force()
        tick()
        self.wait_window(dlg)
        self._lock_dlg = None
        if res["ok"]:
            self.locked = False
            self._lock_last = time.monotonic()
            self.log("lock: unlocked")
            return True
        if res["quit"]:
            self.on_close()
        return False

    def lock_tick(self):
        try:
            if self.lock_enabled() and not self.locked:
                now = time.monotonic()
                hidden = not self.mini_active() and self.state() == "withdrawn"
                if hidden and self.settings.get("lock_on_tray"):
                    self.lock_now("tray")
                elif lock_idle_due(self._lock_last, now, self.settings.get("lock_idle_min")):
                    self.lock_now("idle")
        except Exception as e:
            self.log(f"lock: tick error {type(e).__name__}")
        finally:
            self.after(5000, self.lock_tick)

    def lock_set_password(self, parent):
        """-> True اگر رمز تازه ذخیره شد (اگر قفل روشنه اول رمز فعلی پرسیده می‌شود)."""
        if self.lock_enabled():
            cur = self.bk_ask_password("Lock", fa_text('Current password:'), parent=parent)
            if cur is None or not lock_check(cur, self.settings.get("lock_rec")):
                if cur is not None:
                    messagebox.showerror("Lock", fa_text('The current password is wrong.'), parent=parent)
                return False
        new = self.bk_ask_password("Lock", fa_text('New password (at least {0} characters):').format(LOCK_MIN_LEN), confirm=True, parent=parent)
        if not new:
            return False
        self.settings["lock_rec"] = lock_make(new)
        self.settings["lock_on"] = True
        self._lock_fails, self._lock_until = 0, 0.0
        self.save()
        self.log("lock: password set")
        return True

    def lock_dialog(self):
        self.mini_guard()
        dlg = tk.Toplevel(self)
        dlg.title("Lock")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        apply_opts = self.lock_panel(frm, dlg)
        ttk.Button(frm, text="Close", command=lambda: (apply_opts(), dlg.destroy())).grid(
            row=9, column=1, sticky="e", pady=(10, 0))
        dlg.bind("<Escape>", lambda e: (apply_opts(), dlg.destroy()))
        self._center(dlg, 520)
        self._modal(dlg)

    def lock_panel(self, frm, dlg):
        """محتوای قفل (دیالوگ قدیمی + تب Tunnel & Network در Settings)؛ -> تابع apply_opts برای ذخیره‌ی گزینه‌ها."""
        state = ttk.Label(frm, font=("", 10, "bold"))
        state.grid(row=0, column=0, columnspan=2, sticky="w")
        v_start = tk.BooleanVar(value=bool(self.settings.get("lock_on_start")))
        v_tray = tk.BooleanVar(value=bool(self.settings.get("lock_on_tray")))
        v_idle = tk.StringVar(value=str(self.settings.get("lock_idle_min", 10)))
        v_dp = tk.BooleanVar(value=bool(self.settings.get("dpapi_secrets")))

        def refresh():
            state.config(text="Lock: ON" if self.lock_enabled() else "Lock: OFF")
            b_set.config(text="Change password..." if self.lock_enabled() else "Set password & turn on...")
            for w in (b_off, b_now):
                w.state(["!disabled"] if self.lock_enabled() else ["disabled"])

        def set_pw():
            if self.lock_set_password(dlg):
                refresh()

        def turn_off():
            cur = self.bk_ask_password("Lock", fa_text('Current password to turn it off:'), parent=dlg)
            if cur is None:
                return
            if not lock_check(cur, self.settings.get("lock_rec")):
                messagebox.showerror("Lock", fa_text('Wrong password.'), parent=dlg)
                return
            self.settings["lock_on"], self.settings["lock_rec"] = False, None
            self.save()
            self.log("lock: turned off")
            refresh()

        def lock_now_btn():
            dlg.destroy()
            self.lock_now("button")

        def apply_opts(*_):
            self.settings["lock_on_start"] = bool(v_start.get())
            self.settings["lock_on_tray"] = bool(v_tray.get())
            t = v_idle.get().strip().translate(_DIGITS)
            self.settings["lock_idle_min"] = max(0, min(1440, int(t))) if t.isdigit() else 0
            self.save_soon()

        def dpapi_toggle():
            on = bool(v_dp.get())
            if on and not IS_WIN:
                messagebox.showinfo("DPAPI", fa_text('DPAPI is Windows only.'), parent=dlg)
                v_dp.set(False)
                return
            if on and not messagebox.askyesno(
                    "DPAPI", fa_text('tunnel.json (account passwords/UUIDs) is encrypted with this Windows user account.\n• It cannot be opened by another Windows user or on another computer.\n• Reinstalling Windows or changing the account loses the tunnel data (only an export/encrypted backup saves it; make one first in Backup & Restore).\n• Old daily backups (sm_data\\backups) made unencrypted stay unencrypted.\nContinue?'), parent=dlg):
                v_dp.set(False)
                return
            self.tstore.dpapi = on
            if not (self.tstore.save() and self.tstore.save()):       # بار دوم: .bak هم رمز بشه
                self.tstore.dpapi = not on
                v_dp.set(not on)
                messagebox.showerror("DPAPI", fa_text('Could not save tunnel.json; nothing changed.'), parent=dlg)
                return
            self.settings["dpapi_secrets"] = on
            self.save()
            self.log(f"tunnel.json: DPAPI {'on' if on else 'off'}")
            self.flash("tunnel.json " + (fa_text('Encrypted (DPAPI)') if on else fa_text('Unencrypted again')), 6)

        b_set = ttk.Button(frm, command=set_pw)
        b_set.grid(row=1, column=0, sticky="w", pady=6)
        b_off = ttk.Button(frm, text="Turn off...", command=turn_off)
        b_off.grid(row=1, column=1, sticky="w", padx=6)
        b_now = ttk.Button(frm, text="Lock now  (Ctrl+L)", command=lock_now_btn)
        b_now.grid(row=2, column=0, sticky="w")
        ttk.Checkbutton(frm, variable=v_start, text="Ask for password at start", command=apply_opts).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Checkbutton(frm, variable=v_tray, text="Lock when the window is hidden to the tray",
                        command=apply_opts).grid(row=4, column=0, columnspan=2, sticky="w")
        ir = ttk.Frame(frm)
        ir.grid(row=5, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Label(ir, text="Lock after idle (minutes, 0 = never):").pack(side="left")
        ie = EditEntry(ir, v_idle, width=6)
        ie.pack(side="left", padx=6)
        ie.bind("<FocusOut>", apply_opts)
        ttk.Separator(frm, orient="horizontal").grid(row=6, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Checkbutton(frm, variable=v_dp, command=dpapi_toggle,
                        text="Encrypt tunnel.json with Windows DPAPI").grid(row=7, column=0, columnspan=2, sticky="w")
        ttk.Label(frm, foreground="#666666", wraplength=470, justify="left", text=(
            fa_text('To be clear: the lock is only a user-interface gate (it stops someone sitting at your computer), not file encryption; a Windows admin or anyone with file access can bypass it. To protect the files themselves turn on DPAPI (it only helps against another user / copied files).\nForgot the password: close the program and run it with --reset-lock (admin needed); the lock turns off and data is untouched. Restore internet and Exit in the tray always work.'))
                  ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(6, 0))
        refresh()
        return apply_opts

