    # ---------- P4: موقعیت/IP واقعی خود سیستم روی نقشه (منطق در 130_location_map) ----------
    # ---------- Y16: سلامت اکانت (منطق خالص در 110: account_health) — IP واقعی همان geo_me است که برای نشانگر You گرفته می‌شود ----------
    _health_geo_ts = 0.0
    _health_why = {}
    _health_real = ("", "")

    def health_real(self):
        """-> (IP واقعی کامل از حافظه، ip_mask ذخیره‌شده در دیسک). اگر IP کامل در این نشست نیست و اکانتی IP خروجی دارد،
        حداکثر هر 5 دقیقه یک تشخیص مستقیم می‌زند (مسیر مستقیم نبودن = geo_me_path رد می‌کند؛ IP تونل هرگز به‌جای IP واقعی ثبت نمی‌شود).
        هر خطایی (مثلا هسته/Lockdown هنوز ساخته نشده) = «نامشخص»؛ نتیجه هرگز «سالم» نمی‌شود."""
        try:
            if (self.settings.get("geo_me_consent") is True and not self._geo_me_ip and not self._geo_me_busy
                    and time.time() - self._health_geo_ts > 300):              # GE2: بدون اجازه هیچ درخواستی نمی‌رود
                with self.tstore.lock:
                    need = any(a.get("exit_ip") for a in self.tstore.accounts)
                if need:
                    self._health_geo_ts = time.time()
                    self.geo_me_detect(manual=False, force=True, done=lambda: self.after(100, self._acc_refresh_later))
            return self._geo_me_ip, str(self.geo_me_cache().get("ip_mask") or "")
        except Exception:
            return "", ""

    def health_cell(self, a):
        """-> (متن سلول Health، level، why) برای acc_row."""
        ip, mask = getattr(self, "_health_real", ("", ""))
        level, short, why = account_health(a, ip, mask)
        return f"{HEALTH_SYMBOLS[level]} {fa_text(short)}", level, why

    def health_click(self, e):
        """کلیک روی سلول Health: دلیل در نوار وضعیت (IP کامل هرگز در متن نیست)."""
        tv = self.acc_tree
        try:
            if tv.identify_region(e.x, e.y) != "cell":
                return
            cols = tv["displaycolumns"]
            if isinstance(cols, str) or "#all" in cols:
                cols = tv["columns"]
            if cols[int(tv.identify_column(e.x)[1:]) - 1] != "health":
                return
            why = self._health_why.get(tv.identify_row(e.y))
        except (ValueError, IndexError, tk.TclError):
            return
        if why:
            self.tun_status.config(text=f"{fa_text('Health')}: {self.health_why_text(why)}")

    def health_why_text(self, why):
        """دلیل سلامت به زبان فعلی: جمله‌های ثابت از FA_UI، دو جمله‌ی عدددار از قالب {}."""
        out = []
        for part in str(why).split("; "):
            m = re.match(r"(\d+) of the last (\d+) delay tests failed$", part)
            if m:
                out.append(fa_text("{} of the last {} delay tests failed").format(m.group(1), m.group(2)))
                continue
            m = re.match(r"Delay swings a lot \((\d+) to (\d+) ms\)$", part)
            if m:
                out.append(fa_text("Delay swings a lot ({} to {} ms)").format(m.group(1), m.group(2)))
                continue
            out.append(fa_text(part))
        return "; ".join(out)

    _geo_me_busy = False
    _geo_me_ip = ""            # IP کامل فقط در حافظه (نه دیسک، نه لاگ)
    geo_me_reveal = False      # tooltip نقشه IP کامل را نشان بدهد؟ (فقط با تایید کاربر، تا بسته شدن برنامه)

    def geo_me_path(self):
        return geo_me_path(self.lockdown_on(), bool(self.core.running()), bool(self.settings.get("tunnel_all")))

    def geo_me_cache(self):
        with self.tstore.lock:
            return dict(self.tstore.data.get("geo_me") or {})

    FA_UI.setdefault("My location", "موقعیت من")

    def geo_me_consent(self, ask=True):
        """IP واقعی به سرویس بیرونی می‌رود؛ فقط یک بار پرسیده می‌شود و جواب (بله یا نه) می‌ماند.
        ask=False: هرگز پیام نده (کارهای پس‌زمینه)."""
        v = self.settings.get("geo_me_consent")
        if v is True:
            return True
        if v is False or not ask:
            return False
        self.mini_guard()
        ok = bool(messagebox.askyesno(
            "My location", fa_text('To find your country/city, one direct request (not through the tunnel) is sent to {0} and that service sees your real IP.\nThe full IP is not saved anywhere; only country/city and a half-hidden IP.\n\nContinue?').format(GEO_HOST),
            icon="warning", parent=self))
        self.settings["geo_me_consent"] = ok
        self.save_soon()
        return ok

    def geo_me_detect(self, manual=False, force=True, done=None):
        """-> True اگر درخواست شروع شد. manual=True: پیام به کاربر؛ force=False: کش تازه را نگه می‌دارد."""
        ok, why = self.geo_me_path()
        if not ok:
            if manual:
                messagebox.showinfo("My location", why, parent=self)
            return False
        if not self.geo_me_consent(ask=manual):
            return False
        if self._geo_me_busy:
            return False
        if not force and geo_me_fresh(self.geo_me_cache(), time.time()):
            return False
        self._geo_me_busy = True

        def fin(ok, res):
            self._geo_me_busy = False
            if not ok:
                self.log(f"geo_me: failed {type(res).__name__}")
                if manual:
                    messagebox.showwarning("My location", fa_text('Location detection failed:\n{0}').format(mask_secret(str(res))[:150]), parent=self)
                return
            self._geo_me_ip = res.pop("ip", "")
            with self.tstore.lock:
                self.tstore.data["geo_me"] = res
            self.tstore.save()
            self.log(f"geo_me: {res['cc']}")
            if done:
                done()
        self.run_bg(geo_me_detect, fin)
        return True

    def geo_me_forget(self):
        with self.tstore.lock:
            self.tstore.data["geo_me"] = {}
        self._geo_me_ip, self.geo_me_reveal = "", False
        self.tstore.save()

    def geo_me_reveal_ask(self):
        """IP کامل در tooltip فقط با تایید؛ بدون IP در حافظه یعنی اول باید Detect شود."""
        if not self._geo_me_ip:
            messagebox.showinfo("My location", fa_text('The full IP is kept in memory only in this session after auto detection; wait a few seconds and try again.'), parent=self)
            return False
        if not messagebox.askyesno("My location", fa_text('Show the full real IP in the map tooltip? (it will be visible on screen)'), parent=self):
            return False
        self.geo_me_reveal = True
        return True

    def geo_me_text(self, cache):
        """متن tooltip نشانگر «You»."""
        if not cache:
            return "You"
        nm = COUNTRIES.get(cache.get("cc"), ("?",))[0]
        ip = self._geo_me_ip if (self.geo_me_reveal and self._geo_me_ip) else cache.get("ip_mask", "")
        city = cache.get("city") or ""
        return f"You  ({nm}{', ' + city if city else ''})\nIP: {ip or '?'}"

