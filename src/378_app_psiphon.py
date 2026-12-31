    # ---------- Psiphon: اکانت از فایل config خود کاربر ----------
    def psiphon_add(self, path=None, name=None):
        """path = فایلی که روی برنامه رها شده؛ اکانت حتی بدون هسته اضافه می‌شود."""
        if not path and not psiphon_available():
            self.psiphon_get_core()
            return
        path = path or filedialog.askopenfilename(parent=self, filetypes=[("Psiphon config", "*.json *.config *.conf *.txt"),
                                                                           ("All", "*.*")])
        if not path:
            return
        try:
            with open(path, "rb") as f:
                text = f.read(4000001).decode("utf-8-sig")
            if len(text) > 4000000:
                raise ValueError("too large")
            psiphon_parse_config(text)
        except (OSError, ValueError):
            messagebox.showwarning("Psiphon", fa_text(
                "This is not a Psiphon config file (PropagationChannelId and SponsorId are required)."), parent=self)
            return
        if not messagebox.askokcancel("Psiphon", fa_text(
                "Use only a config that Psiphon has given to you. It is stored encrypted for this Windows user. Continue?"),
                parent=self):
            return
        if name is None:
            name = self.ask_text("Psiphon", fa_text("Subscription name:"), "Psiphon")
        if name is None:
            return
        try:
            secret = protect_secret(text)
        except OSError:
            messagebox.showwarning("Psiphon", fa_text("The config could not be encrypted, so it was not saved."),
                                   parent=self)
            return
        url = PSIPHON_SUB_PREFIX + psiphon_text_hash(text)     # هر فایل = یک اشتراک؛ کشورها زیرمجموعه‌اش
        with self.tstore.lock:
            sub = next((s for s in self.tstore.data["subs"] if s["url"] == url), None)
            if sub is None:
                sub = self.tstore.add_sub(name.strip() or "Psiphon", url)
            sub["psiphon"] = secret
        self.tstore.save()
        self.subs_refresh()

        def update():
            self.tun_status.config(text=fa_text("Getting the Psiphon country list; this can take a few minutes..."))
            self.sub_update_async(sub["id"], self.sub_added_done)
            self.subs_refresh()
        if psiphon_available():
            update()
        else:
            self.psiphon_get_core(then_add=False, then=update)    # اشتراک ذخیره شده؛ فقط هسته

    def psiphon_get_core(self, then_add=True, then=None):
        """هسته نیست: دانلود داخل برنامه، یا انتخاب فایلی که کاربر خودش گرفته. بعدش افزودن اکانت ادامه می‌یابد."""
        ans = messagebox.askyesnocancel("Psiphon", fa_text(
            "The Psiphon core is not installed.\n\nYes = download it now from GitHub\n"
            "No = choose a file you downloaded yourself\n\n{0}").format(PSIPHON_EXE_URL), parent=self)
        if ans is None:
            return

        def done(ok, res):
            if not ok:
                messagebox.showwarning("Psiphon", fa_text("The Psiphon core was not installed: {0}").format(res),
                                       parent=self)
                return
            self.log("psiphon: core installed")
            if then_add:
                self.psiphon_add()
            elif then:
                then()

        if ans:
            self.log("psiphon: downloading core...")
            self.run_bg(psiphon_download, done)
            return
        path = filedialog.askopenfilename(parent=self, filetypes=[("exe", "*.exe"), ("All", "*.*")])
        if path:
            self.run_bg(lambda: psiphon_from_file(path), done)

    def psiphon_rename(self, a):
        title = "Opera VPN" if a["protocol"] == "opera" else "Psiphon"
        name = self.ask_text(title, fa_text("Account name:"), a.get("name") or title)
        if not name or not name.strip():
            return "break"
        with self.tstore.lock:
            cur = self.tstore.get_account(a["id"])
            if cur is None:
                return "break"
            cur["name"] = name.strip()
        return self.acc_done(f"Saved: {name.strip()}")


    FA_UI.setdefault("Psiphon config file...", "فایل تنظیم سایفون...")
    FA_UI.setdefault("The Psiphon core is not installed.\n\nYes = download it now from GitHub\n"
                     "No = choose a file you downloaded yourself\n\n{0}",
                     "هسته‌ی سایفون نصب نیست.\n\nبله = همین حالا از گیت‌هاب دانلود شود\n"
                     "خیر = فایلی را که خودتان دانلود کرده‌اید انتخاب کنید\n\n{0}")
    FA_UI.setdefault("The Psiphon core was not installed: {0}", "هسته‌ی سایفون نصب نشد: {0}")
    FA_UI.setdefault("Account name:", "نام اکانت:")
    FA_UI.setdefault("Subscription name:", "نام اشتراک:")
    FA_UI.setdefault("Getting the Psiphon country list; this can take a few minutes...",
                     "در حال گرفتن فهرست کشورهای سایفون؛ ممکن است چند دقیقه طول بکشد...")
    FA_UI.setdefault("Psiphon sent no country list (server list downloaded: {0}, connected: {1})",
                     "سایفون فهرست کشوری نداد (دانلود فهرست سرور: {0}، اتصال: {1})")
    FA_UI.setdefault("yes", "بله")
    FA_UI.setdefault("no", "خیر")
    FA_UI.setdefault("The Psiphon core is not included in this build.", "هسته‌ی سایفون در این نسخه قرار داده نشده است.")
    FA_UI.setdefault("This is not a Psiphon config file (PropagationChannelId and SponsorId are required).",
                     "این فایل، تنظیم سایفون نیست (شناسه‌ی کانال انتشار و شناسه‌ی حامی لازم است).")
    FA_UI.setdefault("Use only a config that Psiphon has given to you. It is stored encrypted for this Windows user. Continue?",
                     "فقط از تنظیمی استفاده کنید که سایفون به خود شما داده است. این تنظیم برای همین کاربر ویندوز رمز می‌شود. ادامه می‌دهید؟")
    FA_UI.setdefault("The config could not be encrypted, so it was not saved.", "تنظیم رمز نشد، بنابراین ذخیره نشد.")
    FA_UI.setdefault("Psiphon config is missing; add the config file again", "تنظیم سایفون موجود نیست؛ فایل را دوباره اضافه کنید")
    FA_UI.setdefault("The Psiphon core is not available", "هسته‌ی سایفون در دسترس نیست")
    FA_UI.setdefault("Add Psiphon accounts from Add > Psiphon config file.", "اکانت سایفون را از منوی افزودن و گزینه‌ی فایل تنظیم سایفون اضافه کنید.")

