    # ---------- فاز 15 (Y11): Presets = پروفایل‌های آماده‌ی مسیر برنامه‌ها ----------
    # ذخیره در tunnel.json کلید presets: {نام: {item_id: مقدار it["tunnel"]}}؛ فقط مقدارهای داخلی ("" | "off" | "manual" | id اکانت | auto-<id>).
    # اجرا = همان منطق set_row_tunnel برای همه‌ی آیتم‌ها در یک دسته، با یک tunnel_sync و یک save (= یک Undo).
    PRESET_DIRECT = "All direct"
    PRESET_DEFAULT = "All default account"

    def preset_store(self):
        with self.tstore.lock:
            p = self.tstore.data.get("presets")
            if not isinstance(p, dict):
                p = self.tstore.data["presets"] = {}
            return p

    def preset_names(self):
        return sorted(self.preset_store(), key=lambda s: str(s).lower())

    def preset_map(self, name):
        """-> {item_id: ref} یا None اگر پروفایل وجود ندارد."""
        if name == self.PRESET_DIRECT:
            return {it["id"]: "off" for it in self.items}
        if name == self.PRESET_DEFAULT:
            return {it["id"]: "" for it in self.items}
        m = self.preset_store().get(name)
        return dict(m) if isinstance(m, dict) else None

    def preset_ref_ok(self, ref):
        if not isinstance(ref, str):
            return False
        if ref in ("", "off"):
            return True
        if ref == "manual":
            return bool(str(self.settings.get("proxy_host") or "").strip())
        return self.guard_ref_ok(ref)                     # اکانت/گروهی که بعد از ذخیره حذف شده نادیده گرفته می‌شود

    def preset_free_now(self, items):
        """مثل free_now ولی برای یک دسته: فقط یک tunnel_sync در انتها."""
        ids = []
        for it in items:
            if it.get("ks") and IS_WIN and self.admin:
                self.netsh("delete", "rule", f"name={FW_PREFIX}ks-{it['id']}")
                it["ks"] = False
            if it["id"] in self.tunnel_live:
                ids.append(it["id"])
        if ids:
            self.tunnel_drop(*ids)
        if (ids and self.tunnel_live) or self.lockdown_on():
            try:
                self.tunnel_sync()
            except Exception as e:
                self.log(f"preset: sync failed: {type(e).__name__}: {e}")

    def preset_apply(self, name):
        m = self.preset_map(name)
        if m is None:
            return
        plan, stale = [], 0
        for it in self.items:
            if it["id"] not in m:
                continue                                   # آیتم جدیدتر از پروفایل: دست‌نخورده
            ref = m[it["id"]]
            if not self.preset_ref_ok(ref):
                stale += 1
                continue
            if it.get("tunnel", "") == ref and not it.get("proxy"):
                continue
            plan.append((it, ref))
        if not plan:
            self.flash(f"Preset «{name}»: " + (fa_text('Nothing to change') if not stale else fa_text('{0} old items ignored').format(stale)), 6)
            return
        if self.lockdown_on():                             # یک هشدار برای کل دسته (نه یکی برای هر برنامه)
            leaving = [it for it, ref in plan
                       if self.tunnel_ref(it) and not self.tunnel_ref({**it, "tunnel": ref, "proxy": ""})]
            if leaving and not messagebox.askyesno(
                    "Lockdown", fa_text('{0} programs will leave the tunnel and connect directly (their real IP becomes visible). Continue?').format(len(leaving)),
                    icon="warning", parent=self):
                return
            if leaving:
                self.log(f"lockdown: {len(leaving)} program(s) removed from tunnel by preset {name!r}")
        changed, lock_fail, freed = 0, 0, []
        for it, ref in plan:
            if ref == "off" and it.get("strict"):          # قفل «فقط تونل» وگرنه Free هم بسته می‌ماند
                if not self.lock_remove(it):
                    lock_fail += 1
                    continue
                it["strict"] = False
            it.update(tunnel=ref, proxy="")
            changed += 1
            if ref == "off":
                freed.append(it)
        self.preset_free_now(freed)
        self.save()                                        # یک save = یک مرحله‌ی Undo
        try:
            self.refresh_tree()
        except Exception as e:
            self.log(f"preset: refresh failed: {type(e).__name__}")
        self.log(f"preset: applied {name!r}: {changed} changed, {stale} stale, {lock_fail} lock not removed")
        msg = fa_text('Preset "{0}": {1} programs changed').format(name, changed)
        if freed:
            msg += fa_text('; close the open program and run it again')
        else:
            msg += fa_text('; applies on the next Start')
        if stale:
            msg += fa_text(' ({0} old items ignored)').format(stale)
        if lock_fail:
            msg += fa_text(' — the lock of {0} programs was not removed (Administrator needed)').format(lock_fail)
        self.flash(msg, 10)

    def preset_name_dialog(self, title, initial, on_ok):
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        dlg.resizable(False, False)
        ttk.Label(dlg, text="Preset name").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 2))
        v = tk.StringVar(value=initial)
        ent = ttk.Entry(dlg, textvariable=v, width=34)
        ent.grid(row=1, column=0, columnspan=2, sticky="we", padx=10, pady=2)

        def ok(_e=None):
            n = v.get().strip()[:40]
            if not n:
                return
            if on_ok(n) is not False:
                dlg.destroy()
        bar = ttk.Frame(dlg)
        bar.grid(row=2, column=0, columnspan=2, sticky="e", padx=10, pady=10)
        ttk.Button(bar, text="OK", command=ok).pack(side="left", padx=2)
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="left", padx=2)
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.grab_set()
        ent.focus_set()
        ent.select_range(0, "end")

    def preset_save_dialog(self):
        self.mini_guard()                                  # دیالوگ‌ها پنجره‌ی کامل می‌خواهند (M6.1)
        if not self.items:
            self.flash(fa_text('The Programs list is empty'), 5)
            return

        def save(name):
            if name in (self.PRESET_DIRECT, self.PRESET_DEFAULT):
                messagebox.showwarning("Presets", fa_text('This name is reserved for the built-in profiles.'), parent=self)
                return False
            store = self.preset_store()
            if name in store and not messagebox.askyesno("Presets", fa_text('Profile "{0}" exists. Replace it?').format(name), parent=self):
                return False
            with self.tstore.lock:
                store[name] = {it["id"]: it.get("tunnel", "") for it in self.items}
            self.tstore.save()
            self.log(f"preset: saved {name!r} ({len(self.items)} programs)")
            self.flash(fa_text('Preset "{0}" saved').format(name), 5)
            return True
        self.preset_name_dialog("Save current as preset...", "", save)

    def preset_rename(self, old):
        self.mini_guard()

        def do(new):
            store = self.preset_store()
            if new == old:
                return True
            if new in (self.PRESET_DIRECT, self.PRESET_DEFAULT) or new in store:
                messagebox.showwarning("Presets", fa_text('This name is already used or reserved.'), parent=self)
                return False
            with self.tstore.lock:
                store[new] = store.pop(old, {})
            self.tstore.save()
            self.log(f"preset: renamed {old!r} -> {new!r}")
            return True
        self.preset_name_dialog("Rename preset", old, do)

    def preset_delete(self, name):
        self.mini_guard()
        if not messagebox.askyesno("Presets", fa_text('Delete profile "{0}"?').format(name), parent=self):
            return
        with self.tstore.lock:
            self.preset_store().pop(name, None)
        self.tstore.save()
        self.log(f"preset: deleted {name!r}")

    def preset_menu_fill(self, menu):
        """منوی Presets (تب Programs، منوی ⋯ Mini)؛ هر بار از نو ساخته می‌شود."""
        try:
            menu.delete(0, "end")
        except tk.TclError:
            return
        menu.add_command(label=self.PRESET_DIRECT, command=lambda: self.preset_apply(self.PRESET_DIRECT))
        menu.add_command(label=self.PRESET_DEFAULT, command=lambda: self.preset_apply(self.PRESET_DEFAULT))
        names = self.preset_names()
        if names:
            menu.add_separator()
            for n in names:
                menu.add_command(label=n, command=lambda n=n: self.preset_apply(n))
        menu.add_separator()
        menu.add_command(label="Save current as preset...", command=self.preset_save_dialog)
        if names:
            ren, dele = tk.Menu(menu, tearoff=0), tk.Menu(menu, tearoff=0)
            for n in names:
                ren.add_command(label=n, command=lambda n=n: self.preset_rename(n))
                dele.add_command(label=n, command=lambda n=n: self.preset_delete(n))
            menu.add_cascade(label="Rename preset", menu=ren)
            menu.add_cascade(label="Delete preset", menu=dele)
