    # ---------- 9C.6: Backup / Restore (zip) ----------
    def bk_root(self):
        return os.path.join(SM_DIR, "backups")

    def bk_snapshot(self):
        """{نام: dict} از وضعیت فعلی حافظه (همان چیزی که روی دیسک ذخیره می‌شود)؛ کپی عمیق."""
        with self.tstore.lock:
            tun = json.loads(json.dumps(self.tstore.data, default=str))
        sc = {"version": 3, "settings": self.settings, "items": self.items}
        return {"shortcuts.json": json.loads(json.dumps(sc, default=str)),
                "tunnel.json": tun,
                "ai.json": json.loads(json.dumps(self.ai, default=str))}

    def bk_busy(self, title):
        if self.tunnel_live or self._test_busy or self._core_busy:
            messagebox.showwarning(title, fa_text('First close the tunneled programs and wait for the tests to finish.'), parent=self)
            return True
        return False

    def bk_ask_password(self, title, prompt, confirm=False, parent=None):
        """پنجره‌ی رمز (مخفی). None = کنسل."""
        dlg = tk.Toplevel(parent or self)
        dlg.title(title)
        dlg.transient(parent or self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=prompt, justify="left", wraplength=420).pack(anchor="w", pady=(0, 8))
        v1, v2 = tk.StringVar(), tk.StringVar()
        e1 = EditEntry(frm, v1, width=40, show="*")
        e1.pack(fill="x")
        if confirm:
            ttk.Label(frm, text="Repeat:").pack(anchor="w", pady=(6, 0))
            EditEntry(frm, v2, width=40, show="*").pack(fill="x")
        res = {"v": None}

        def ok(_=None):
            if not v1.get():
                return
            if confirm and v1.get() != v2.get():
                messagebox.showerror(title, fa_text('The two passwords do not match.'), parent=dlg)
                return
            if confirm and len(v1.get()) < 8:
                messagebox.showerror(title, fa_text('The password must be at least 8 characters.'), parent=dlg)
                return
            res["v"] = v1.get()
            dlg.destroy()
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 460)
        self._modal(dlg, e1)
        return res["v"]

    def bk_export_options(self, parent):
        """-> ("strip", None) | ("enc", رمز) | None."""
        dlg = tk.Toplevel(parent or self)
        dlg.title("Export backup")
        dlg.transient(parent or self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        can_enc = crypto_available()
        mode = tk.StringVar(value="strip")
        ttk.Radiobutton(frm, text="Without secrets", value="strip", variable=mode).pack(anchor="w")
        ttk.Label(frm, foreground="#666666", wraplength=440, justify="left", text=(
            fa_text('Passwords, UUIDs, subscription links and API keys are removed. Good for keeping or sending; after Restore you must enter the accounts again.'))).pack(anchor="w", padx=22, pady=(0, 8))
        ttk.Radiobutton(frm, text="Full, encrypted with a password", value="enc", variable=mode,
                        state="normal" if can_enc else "disabled").pack(anchor="w")
        ttk.Label(frm, foreground="#666666", wraplength=440, justify="left", text=(
            fa_text('Everything (including passwords) is encrypted with AES-256-GCM. If you lose the password there is no recovery.')
            if can_enc else fa_text('Encryption needs the cryptography library to be installed (pip install cryptography).'))
        ).pack(anchor="w", padx=22)
        v1, v2 = tk.StringVar(), tk.StringVar()
        row = ttk.Frame(frm)
        row.pack(fill="x", padx=22, pady=(6, 0))
        ttk.Label(row, text="Password", width=10).pack(side="left")
        EditEntry(row, v1, width=30, show="*").pack(side="left")
        row = ttk.Frame(frm)
        row.pack(fill="x", padx=22, pady=2)
        ttk.Label(row, text="Repeat", width=10).pack(side="left")
        EditEntry(row, v2, width=30, show="*").pack(side="left")
        res = {"v": None}

        def ok(_=None):
            if mode.get() == "enc":
                if v1.get() != v2.get():
                    messagebox.showerror("Export", fa_text('The two passwords do not match.'), parent=dlg)
                    return
                if len(v1.get()) < 8:
                    messagebox.showerror("Export", fa_text('The password must be at least 8 characters.'), parent=dlg)
                    return
                res["v"] = ("enc", v1.get())
            else:
                res["v"] = ("strip", None)
            dlg.destroy()
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Export...", command=ok).pack(side="right")
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 480)
        self._modal(dlg)
        return res["v"]

    def bk_export(self, parent=None):
        opt = self.bk_export_options(parent)
        if not opt:
            return
        kind, pw = opt
        path = filedialog.asksaveasfilename(parent=parent or self, defaultextension=".zip",
                                            initialfile="sm-backup-" + time.strftime("%Y-%m-%d") + ".zip",
                                            filetypes=[("Backup zip", "*.zip")])
        if not path:
            return
        try:
            self.save()
            self.tstore.save()
            snap = self.bk_snapshot()
            if kind == "enc":
                files = dict(snap)
                files["ai.json"] = backup_ai_reveal(snap["ai.json"])
                blob = backup_build_zip(files, password=pw)
            else:
                files = {n: backup_strip_secrets(n, d) for n, d in snap.items()}
                blob = backup_build_zip(files, stripped=True)
            tmp = path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(blob)
            os.replace(tmp, path)
        except (OSError, BackupError) as e:
            messagebox.showerror("Export", str(e), parent=parent or self)
            return
        self.log(f"backup: zip exported ({'encrypted' if kind == 'enc' else 'without secrets'}, {len(blob) // 1024} KB)")
        messagebox.showinfo("Export", fa_text('Backup saved.'), parent=parent or self)

    def bk_import(self, parent=None):
        if self.bk_busy("Import"):
            return
        path = filedialog.askopenfilename(parent=parent or self, filetypes=[
            ("Backup (zip / shortcuts.json)", "*.zip *.json *.bak"), ("All", "*.*")])
        if not path:
            return
        if path.lower().endswith((".json", ".json.bak")):     # ریستور مستقیم از shortcuts.json
            try:
                bak = backup_read_save(path)
                if bak is None:
                    raise BackupError(fa_text("This file is not the program's save file (shortcuts.json)"))
            except BackupError as e:
                messagebox.showerror("Import", str(e), parent=parent or self)
                return
            man = {"created": "", "encrypted": False, "stripped": False}
            self.bk_apply_dialog(man, bak, os.path.basename(path), parent, default_mode="replace")
            return
        try:
            if os.path.getsize(path) > 200 * 1024 * 1024:
                raise BackupError(fa_text('The file is too large'))
            with open(path, "rb") as f:
                blob = f.read()
        except (OSError, BackupError) as e:
            messagebox.showerror("Import", str(e), parent=parent or self)
            return
        pw, man, bak = None, None, None
        for _try in range(4):
            try:
                man, bak = backup_read_zip(blob, pw)
                break
            except BackupNeedsPassword:
                pw = self.bk_ask_password("Import", fa_text('This backup is encrypted. Enter the password:'), parent=parent)
            except BackupBadPassword:
                pw = self.bk_ask_password("Import", fa_text('Wrong password; try again:'), parent=parent)
            except BackupError as e:
                messagebox.showerror("Import", str(e), parent=parent or self)
                return
            if pw is None:
                return
        if bak is None:
            return
        self.bk_apply_dialog(man, bak, os.path.basename(path), parent)

    def bk_restore_daily(self, day, parent=None):
        if self.bk_busy("Restore"):
            return
        try:
            bak = backup_load_daily(self.bk_root(), day)
        except BackupError as e:
            messagebox.showerror("Restore", str(e), parent=parent or self)
            return
        self.bk_apply_dialog({"created": day, "encrypted": False, "stripped": False}, bak, "daily " + day, parent)

    def bk_counts_now(self, cur):
        _st, items = _sc_parts(cur["shortcuts.json"])
        tun = cur["tunnel.json"]
        return {"programs": len(items), "accounts": len(tun.get("accounts") or []),
                "subs": len(tun.get("subs") or []), "ai": len((cur["ai.json"] or {}).get("profiles") or [])}

    def bk_apply_dialog(self, man, bak, source, parent=None, default_mode="merge"):
        """پیش‌نمایش (چند مورد داخل بک‌آپ، چند تا جدید برای Merge، چند تا الان) + انتخاب Merge/Replace."""
        self.mini_guard()
        cur = self.bk_snapshot()
        counts, now = backup_preview(cur, bak), self.bk_counts_now(cur)
        dlg = tk.Toplevel(parent or self)
        dlg.title("Restore backup")
        dlg.transient(parent or self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        info = f"{source}  ·  {man.get('created', '')}" + ("  ·  encrypted" if man.get("encrypted") else "")
        ttk.Label(frm, text=info).pack(anchor="w", pady=(0, 6))
        cols = ("item", "bak", "new", "now")
        tv = ttk.Treeview(frm, columns=cols, show="headings", height=4)
        for c, t, w in (("item", "Item", 140), ("bak", "In backup", 90), ("new", "New (Merge adds)", 130),
                        ("now", "Current now", 100)):
            tv.heading(c, text=t)
            tv.column(c, width=w, anchor="w" if c == "item" else "center")
        for key, title in (("programs", "Programs"), ("accounts", "Accounts"), ("subs", "Subscriptions"),
                           ("ai", "AI profiles")):
            if key in counts:
                tv.insert("", "end", values=(title, counts[key][0], counts[key][1], now[key]))
        tv.pack(fill="x")
        mode = tk.StringVar(value=default_mode)
        ttk.Radiobutton(frm, text="Merge (add only what is new)", value="merge", variable=mode).pack(anchor="w", pady=(10, 0))
        ttk.Label(frm, foreground="#666666", wraplength=470, justify="left", text=(
            fa_text('Nothing existing is removed or changed; only new items are added. A duplicate account is linked to the existing one so program tunnel routes are kept.'))).pack(anchor="w", padx=22)
        ttk.Radiobutton(frm, text="Replace (use the backup as is)", value="replace", variable=mode).pack(anchor="w", pady=(6, 0))
        ttk.Label(frm, foreground="#666666", wraplength=470, justify="left", text=(
            fa_text('Each section in the backup is replaced completely. Lockdown and Start with Windows stay as they are now.'))
        ).pack(anchor="w", padx=22)
        warn = ttk.Label(frm, foreground="#b3261e", wraplength=470, justify="left")
        warn.pack(anchor="w", pady=(8, 0))

        def on_mode(*_):
            if man.get("stripped") and mode.get() == "replace":
                warn.config(text=fa_text('This backup was made without passwords/UUIDs; Replace would leave the current accounts without passwords. Merge is safer.'))
            else:
                warn.config(text="")
        mode.trace_add("write", on_mode)
        ttk.Label(frm, foreground="#666666", wraplength=470, justify="left", text=(
            fa_text('Before applying, the current version is saved in sm_data\\backups\\before-restore-...'))).pack(anchor="w", pady=(8, 0))
        res = {"ok": False}

        def go():
            if mode.get() == "replace" and not messagebox.askyesno(
                    "Restore", fa_text('Replace swaps the current settings with the backup. Continue?'), parent=dlg):
                return
            res["ok"] = True
            dlg.destroy()
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Apply", command=go).pack(side="right")
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 520)
        self._modal(dlg)
        if res["ok"]:
            self.bk_apply(bak, mode.get(), source)

    def bk_save_before(self, cur):
        """نسخه‌ی فعلی قبل از Restore؛ فقط 5 تای آخر می‌مونه. خطا = OSError."""
        root = self.bk_root()
        dest = os.path.join(root, "before-restore-" + time.strftime("%Y%m%d-%H%M%S"))
        for name, data in cur.items():
            atomic_write_json(os.path.join(dest, name), data, backup=False)
        olds = sorted(d for d in os.listdir(root) if d.startswith("before-restore-"))
        for d in olds[:-5]:
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
        return dest

    def bk_apply(self, bak, mode, source=""):
        if self.bk_busy("Restore"):
            return False
        if mode == "replace" and "shortcuts.json" in bak and any(s == "running" for s in self.states.values()):
            messagebox.showwarning("Restore", fa_text('Before Replace, close the running programs (Kill all running).'),
                                   parent=self)
            return False
        try:
            self.save()
            self.tstore.save()
            cur = self.bk_snapshot()
            dest = self.bk_save_before(cur)
            bak = json.loads(json.dumps(bak))
            if isinstance(bak.get("ai.json"), dict):
                bak["ai.json"] = backup_ai_restore(bak["ai.json"])
            out = backup_merge(cur, bak) if mode == "merge" else backup_replace(cur, bak)
            notes = []
            if "tunnel.json" in out:
                if mode == "replace":                 # همان پاک‌سازی/اعتبارسنجی Import تونل (routing، تنظیمات هسته، Allow LAN)
                    out["tunnel.json"], _app, notes = tunnel_backup_parse(tunnel_backup_dump(out["tunnel.json"], {}))
                else:
                    out["tunnel.json"] = TunnelStore.normalize(out["tunnel.json"])
            if "ai.json" in out:
                out["ai.json"] = ai_normalize(out["ai.json"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            messagebox.showerror("Restore", fa_text('The backup was not applied (nothing changed):\n{0}: {1}').format(type(e).__name__, e), parent=self)
            return False
        try:
            if "tunnel.json" in out:
                self.core.stop()
                if self.tcore:
                    self.tcore.stop()
                with self.tstore.lock:
                    self.tstore.data = out["tunnel.json"]
                self.core.session, self._tcfg, self._tcore_key, self._sub_sig = None, None, None, None
                self.tstore.save()
            if "ai.json" in out:
                self.ai = out["ai.json"]
                self.ai_write()
                self.ai_load_form()
                try:
                    self.ai_hooks_apply()
                except Exception as e:
                    self.log(f"backup: ai hooks: {type(e).__name__}")
            if "shortcuts.json" in out:
                self.close_editor(True)
                atomic_write_json(DATA_FILE, out["shortcuts.json"])
                self.load()
                self.o_top.set(bool(self.settings["topmost"]))
                self.o_beep.set(bool(self.settings["beep"]))
                self.o_autocd.set(bool(self.settings["auto_cooldown"]))
                for key, var in self.o_tray.items():
                    var.set(bool(self.settings.get(key)))
                for c in HIDEABLE:
                    self.col_vars[c].set(c not in self.settings["hidden_cols"])
                self.v_sort_desc.set(self.settings.get("sort_dir") == "desc")
                self.attributes("-topmost", self.o_top.get())
                self.rescan()
                self.refresh_tree()
                self.apply_columns()
                self.apply_view()
            self.acc_refresh()
            self.subs_refresh()
            self.tray_refresh()
            self.save()
        except Exception as e:
            self.log(f"backup: apply failed midway: {type(e).__name__}: {e}")
            messagebox.showerror("Restore", fa_text('Error while applying: {0}: {1}\nThe previous version is in {2}; close the program and open it again.').format(type(e).__name__, e, dest), parent=self)
            return False
        self.log(f"backup: restored ({mode}) from {source}; programs={len(self.items)} "
                 f"accounts={len(self.tstore.accounts)}")
        messagebox.showinfo("Restore", fa_text('Backup applied.') + "".join("\n• " + n for n in notes[:6]) +
                            fa_text('\n\nPrevious version: {0}\nSome appearance settings (like Mini) apply after a full restart.').format(dest),
                            parent=self)
        return True

    def bk_dialog(self):
        """Tools > Backup & Restore: Export/Import zip + بک‌آپ‌های روزانه."""
        self.mini_guard()
        dlg = tk.Toplevel(self)
        dlg.title("Backup & Restore")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, wraplength=460, justify="left", text=(
            fa_text('Full backup of programs, tunnel (accounts/subscriptions/routing) and AI in one zip file. Import also accepts shortcuts.json (programs and settings only).'))).pack(anchor="w")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=8)
        ttk.Button(row, text="Export zip...", command=lambda: self.bk_export(dlg)).pack(side="left")
        ttk.Button(row, text="Import zip / json...", command=lambda: self.bk_import(dlg)).pack(side="left", padx=6)
        box = ttk.LabelFrame(frm, text="Daily backups (last 14 days)", padding=8)
        box.pack(fill="both", expand=True)
        days = backup_days(self.bk_root())
        lb = tk.Listbox(box, height=8, exportselection=False, activestyle="none")
        for d in days:
            lb.insert("end", d)
        lb.pack(fill="both", expand=True)
        if days:
            lb.selection_set(0)
        else:
            ttk.Label(box, text=fa_text('There is no daily backup yet.')).pack(anchor="w")

        def restore():
            cur = lb.curselection()
            if cur:
                self.bk_restore_daily(days[cur[0]], dlg)
        ttk.Button(box, text="Restore selected day...", command=restore).pack(anchor="w", pady=(6, 0))
        ttk.Label(frm, foreground="#666666", wraplength=460, justify="left", text=(
            fa_text('A daily backup is made automatically and holds all data (with passwords); keep it on this computer only.'))
        ).pack(anchor="w", pady=(8, 0))
        ttk.Button(frm, text="Close", command=dlg.destroy).pack(anchor="e", pady=(8, 0))
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        self._center(dlg, 500)
        self._modal(dlg)

