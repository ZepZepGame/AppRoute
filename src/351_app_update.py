    # ---------- 9C.13: آپدیت برنامه و گزارش خطا (منطق در 158_update_report) ----------
    def upd_init(self):
        if not str(self.settings.get("update_url") or "").strip():     # UP1: تنظیم خالیِ نسخه‌های قبلی
            self.settings["update_url"] = UPDATE_URL_DEFAULT
            self.save_soon()
        self.upd_hook_sync()
        self.after(8000, self.upd_auto)

    def upd_hook_sync(self):
        global REPORT_HOOK
        on = bool(self.settings.get("report_opt_in"))
        REPORT_HOOK = (lambda t: report_queue_add(report_build(t, APP_VERSION))) if on else None

    def upd_auto(self):
        s = self.settings
        if update_due(s.get("update_last_check"), time.time(), s.get("update_check_days", 1), s.get("update_url")):
            self.upd_check(manual=False)

    def upd_menu_fill(self, menu):
        menu.add_command(label="Check for updates", command=self.upd_check)
        menu.add_command(label="Update & report settings...", command=self.upd_settings_dialog)
        menu.add_command(label="Send error report...", command=self.upd_report_dialog)
        menu.add_command(label="Roll back to previous version", command=self.upd_rollback)

    def upd_window(self, title):
        self.mini_guard()
        w = tk.Toplevel(self)
        w.title(title)
        w.transient(self)
        w.grab_set()
        return w

    def upd_settings_dialog(self):
        w = self.upd_window("Update & report settings")
        self.upd_panel(w, w.destroy)

    def upd_panel(self, w, on_saved=None):
        """آدرس‌ها + Queue crash reports (دیالوگ قدیمی و تب Backup & Updates در Settings)."""
        vals = {}
        for row, (key, label) in enumerate((("update_url", "Update manifest URL"), ("report_url", "Report URL"))):
            ttk.Label(w, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=4)
            vals[key] = tk.StringVar(value=self.settings.get(key, ""))
            ttk.Entry(w, textvariable=vals[key], width=50).grid(row=row, column=1, padx=8, pady=4)
        opt = tk.BooleanVar(value=bool(self.settings.get("report_opt_in")))
        ttk.Checkbutton(w, text="Queue crash reports (nothing is sent without preview)", variable=opt).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=8)
        ttk.Label(w, text=fa_text('An empty address means no connection is made.')).grid(row=3, column=0, columnspan=2, padx=8)

        def save():
            for key, v in vals.items():
                self.settings[key] = v.get().strip()
            self.settings["report_opt_in"] = bool(opt.get())
            self.upd_hook_sync()
            self.save_soon()
            if on_saved:
                on_saved()
        ttk.Button(w, text="Save", command=save).grid(row=4, column=1, sticky="e", padx=8, pady=8)

    def upd_check(self, manual=True):
        url = self.settings.get("update_url", "")
        if not url.lower().startswith("https://"):
            if manual:
                messagebox.showinfo("Update", fa_text('The update address (https) is not set.'), parent=self)
            return

        def fetch():
            with urllib.request.urlopen(url, timeout=20) as r:
                return update_manifest_parse(r.read(65536).decode("utf-8-sig"))
        self.run_bg(fetch, lambda ok, res: self.upd_checked(ok, res, manual))

    def upd_checked(self, ok, res, manual):
        if not ok:
            self.log(f"update: check failed: {type(res).__name__}")
            if manual:
                messagebox.showwarning("Update", fa_text('Update check failed:\n{0}').format(mask_secret(str(res))), parent=self)
            return
        self.settings["update_last_check"] = time.time()
        self.save_soon()
        state = update_status(res, APP_VERSION, "" if manual else self.settings.get("update_skip", ""))
        if state in ("current", "skipped", "too_old"):
            if manual or state == "too_old":
                msg = (fa_text('The current version is too old; install the new one manually.') if state == "too_old"
                       else fa_text('The program is up to date.'))
                messagebox.showinfo("Update", msg, parent=self)
            return
        self.mini_guard()
        ans = messagebox.askyesnocancel(
            "Update", fa_text('Version {0} is available.\n\n{1}\n\nYes = download and install\nNo = skip this version\nCancel = later').format(res['version'], res['notes'][:800]), parent=self)
        if ans is False:
            self.settings["update_skip"] = res["version"]
            self.save_soon()
        if not ans:
            return
        new = os.path.join(SM_DIR, "update", "new.bin")
        self.log(f"update: downloading {res['version']}")
        self.run_bg(lambda: update_download(res["url"], new, res["sha256"]), self.upd_downloaded)

    def upd_target(self):
        return sys.executable if getattr(sys, "frozen", False) else os.path.abspath(sys.argv[0])

    def upd_downloaded(self, ok, res):
        if not ok:
            self.log(f"update: download failed: {type(res).__name__}")
            messagebox.showerror("Update", mask_secret(str(res)), parent=self)
            return
        try:
            update_backup(self.upd_target(), os.path.join(SM_DIR, "backups", "app"), APP_VERSION)
            self.upd_install(res)
        except OSError as e:
            messagebox.showerror("Update", fa_text('Install failed: {0}').format(mask_secret(str(e))), parent=self)

    def upd_install(self, new_path):
        if os.name != "nt":
            return
        if not messagebox.askyesno("Update", fa_text('The program will close and reopen. Continue?'), parent=self):
            return
        cur = self.upd_target()
        restart = f'"{cur}"'
        if not getattr(sys, "frozen", False):
            restart = f'"{sys.executable}" "{cur}"'
        cmd = os.path.join(SM_DIR, "update", "apply.cmd")
        with open(cmd, "w", encoding="utf-8", newline="") as f:
            f.write("@chcp 65001>NUL\r\n" + update_apply_cmd(cur, new_path, os.getpid(), restart))
        subprocess.Popen(["cmd", "/c", cmd], creationflags=0x08000000)     # CREATE_NO_WINDOW
        self.on_close()

    def upd_rollback(self):
        bdir = os.path.join(SM_DIR, "backups", "app")
        name = os.path.basename(self.upd_target())
        try:
            found = [os.path.join(bdir, f) for f in os.listdir(bdir) if f.endswith("-" + name)]
        except OSError:
            found = []
        if not found:
            messagebox.showinfo("Rollback", fa_text('The previous version was not saved.'), parent=self)
            return
        last = max(found, key=lambda p: version_tuple(os.path.basename(p).split("-")[0]))
        if not messagebox.askyesno("Rollback", fa_text('Go back to {0}?').format(os.path.basename(last)), parent=self):
            return
        ensure_dir(os.path.join(SM_DIR, "update"))
        new = os.path.join(SM_DIR, "update", "rollback.bin")
        shutil.copy2(last, new)
        self.upd_install(new)

    def upd_report_dialog(self):
        w = self.upd_window("Send error report")
        ttk.Label(w, text=fa_text('Describe the problem; check the masked preview, then send.')).pack(padx=8, pady=4)
        note = tk.Text(w, height=4, width=80)
        note.pack(padx=8, fill="x")
        view = tk.Text(w, height=16, width=80, wrap="word")
        ready = {}

        def preview():
            try:
                with open(LOG_FILE, encoding="utf-8", errors="replace") as fh:
                    tail = fh.read()[-6000:]
            except OSError:
                tail = ""
            ready["rep"] = report_build(tail + "\n--- user note ---\n" + note.get("1.0", "end").strip(), APP_VERSION)
            view.delete("1.0", "end")
            view.insert("1.0", report_preview(ready["rep"]))
            send_btn.state(["!disabled"])

        def send():
            url = self.settings.get("report_url", "")
            report_queue_add(ready["rep"])
            w.destroy()
            if not url:
                messagebox.showinfo("Report", fa_text('The Report URL is empty; the report stays queued.'), parent=self)
                return
            self.run_bg(lambda: report_flush(url), lambda ok, res: messagebox.showinfo(
                "Report", fa_text('Sent: {0}, queued: {1}').format(res[0], res[1]) if ok else fa_text('Sending failed; kept in the queue.'), parent=self))
        ttk.Button(w, text="Preview", command=preview).pack(pady=4)
        view.pack(padx=8, fill="both", expand=True)
        send_btn = ttk.Button(w, text="Send (with queued reports)", command=send)
        send_btn.pack(pady=8)
        send_btn.state(["disabled"])

