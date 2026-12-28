    # ---------- ST10: فضای ذخیره (Settings > Backup & Updates) ----------
    def storage_fa(self):
        for en, fa in (
                ("Storage", "فضای ذخیره"),
                ("Calculating...", "در حال محاسبه..."),
                ("Total: {0}\nBrowser profiles: {1}\nCache (safe to delete): {2}\nOld downloads: {3}\nLeftovers of deleted programs: {4}",
                 "کل: {0}\nپروفایل‌های مرورگر: {1}\nکش (پاک‌کردنش امن است): {2}\nدانلودهای قدیمی: {3}\nباقی‌مانده‌ی برنامه‌های حذف‌شده: {4}"),
                ("Refresh size", "محاسبه‌ی دوباره"),
                ("Clear cache", "پاک‌کردن کش"),
                ("Delete leftovers...", "حذف باقی‌مانده‌ها..."),
                ("Clear cache automatically when the data is larger than", "پاک‌کردن خودکار کش وقتی حجم داده‌ها بیشتر شد از"),
                ("Off", "خاموش"),
                ("500 MB", "۵۰۰ مگابایت"),
                ("1 GB", "۱ گیگابایت"),
                ("2 GB", "۲ گیگابایت"),
                ("Clearing the cache keeps sign-ins and settings. A profile whose browser is open is skipped.",
                 "پاک‌کردن کش ورود به حساب‌ها و تنظیمات را نگه می‌دارد. پروفایلی که مرورگرش باز است رد می‌شود."),
                ("Freed {0}.", "{0} آزاد شد."),
                ("Freed {0}. Open browsers skipped: {1}. Close them and try again.",
                 "{0} آزاد شد. مرورگرهای باز رد شدند: {1}. آن‌ها را ببندید و دوباره امتحان کنید."),
                ("There are no leftovers.", "چیزی باقی نمانده است."),
                ("Delete {0} leftover folders ({1})? Saved sign-ins inside them are removed too. If you undo a deleted program later, you will have to sign in again.",
                 "{0} پوشه‌ی باقی‌مانده ({1}) حذف شود؟ ورودهای ذخیره‌شده‌ی داخل آن‌ها هم پاک می‌شود. اگر بعدا حذف برنامه‌ای را برگردانید باید دوباره وارد حساب شوید.")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)

    @staticmethod
    def storage_text(n):
        return f"{n / 1073741824:.2f} GB" if n >= 1073741824 else f"{n / 1048576:.0f} MB"

    def storage_ui(self, f):
        self.storage_fa()
        lf = self.settings_box(f, "Storage")
        self._st_label = ttk.Label(lf, justify="left")
        self._st_label.pack(anchor="w")
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(6, 0))
        for text, cmd in (("Refresh size", self.storage_refresh), ("Clear cache", self.storage_clear),
                          ("Delete leftovers...", self.storage_delete_orphans), ("Open data folder", self.open_data_folder)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 6))
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(8, 0))
        ttk.Label(row, text="Clear cache automatically when the data is larger than").pack(side="left", padx=(0, 8))
        cb = ttk.Combobox(row, state="readonly", width=12, values=[fa_text(n) for n, _v in STORAGE_AUTO_CHOICES])
        values = [v for _n, v in STORAGE_AUTO_CHOICES]
        cur = self.settings.get("storage_auto_mb")
        cb.current(values.index(cur) if cur in values else 0)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: (self.settings.__setitem__("storage_auto_mb", values[cb.current()]),
                                                   self.save_soon()))
        self.settings_hint(lf, fa_text('Clearing the cache keeps sign-ins and settings. A profile whose browser is open is skipped.'))
        self.storage_refresh()

    def storage_say(self, text):
        try:
            self._st_label.config(text=text)
        except (AttributeError, tk.TclError):
            pass

    def storage_refresh(self, note=""):
        self.storage_say((note + "\n" if note else "") + fa_text('Calculating...'))
        items = [dict(it) for it in self.items]

        def done(ok, res):
            if not ok:
                self.log(f"storage: scan failed: {type(res).__name__}")
                return
            text = fa_text('Total: {0}\nBrowser profiles: {1}\nCache (safe to delete): {2}\nOld downloads: {3}\nLeftovers of deleted programs: {4}').format(
                *[self.storage_text(res[k]) for k in ("total", "profiles", "cache", "downloads", "orphans")])
            self.storage_say((note + "\n" if note else "") + text)
        self.run_bg(lambda: storage_report(DATA_ROOT, SM_DIR, CORE_DIR, items), done)

    def storage_result(self, res):
        freed, busy = res
        self.log(f"storage: freed {freed // 1048576} MB, busy {busy}")
        if busy:
            return fa_text('Freed {0}. Open browsers skipped: {1}. Close them and try again.').format(self.storage_text(freed), busy)
        return fa_text('Freed {0}.').format(self.storage_text(freed))

    def storage_clear(self):
        self.storage_say(fa_text('Calculating...'))

        def done(ok, res):
            if ok:
                self.storage_refresh(self.storage_result(res))
            else:
                self.log(f"storage: clear failed: {type(res).__name__}")
        self.run_bg(lambda: storage_clean_cache(SM_DIR, CORE_DIR), done)

    def storage_delete_orphans(self):
        self.storage_fa()
        parent = getattr(self, "_set_win", None) or self
        dirs = storage_orphans(SM_DIR, self.items)
        if not dirs:
            messagebox.showinfo("Storage", fa_text('There are no leftovers.'), parent=parent)
            return
        size = self.storage_text(sum(storage_size(d) for d in dirs))
        if not messagebox.askyesno("Storage", fa_text('Delete {0} leftover folders ({1})? Saved sign-ins inside them are removed too. If you undo a deleted program later, you will have to sign in again.').format(len(dirs), size), parent=parent):
            return

        def done(ok, res):
            if ok:
                self.storage_refresh(self.storage_result(res))
            else:
                self.log(f"storage: delete failed: {type(res).__name__}")
        self.run_bg(lambda: storage_remove_dirs(dirs), done)

    def storage_auto(self):
        """کمی بعد از باز شدن برنامه: اگر حد تعیین شده و حجم بیشتر است، فقط کش و دانلودهای قدیمی پاک می‌شود."""
        limit = self.settings.get("storage_auto_mb") or 0
        if not limit:
            return

        def work():
            if storage_size(DATA_ROOT) <= limit * 1048576:
                return None
            return storage_clean_cache(SM_DIR, CORE_DIR)

        def done(ok, res):
            if not ok:
                self.log(f"storage: auto clean failed: {type(res).__name__}")
            elif res:
                self.storage_fa()
                self.storage_result(res)
        self.run_bg(work, done)

