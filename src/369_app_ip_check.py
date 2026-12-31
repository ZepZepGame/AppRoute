    # ---------- Y12: «IP این برنامه چیه؟» (منطق خالص: ipchk_* در 233؛ بعد از 368 در parts.txt) ----------
    # سه حالت (R9: همان مکانیزم Verify tunnel در 360 + پورت اختصاصی U19/U28، نه روش جدید):
    #  - مستقیم / هسته خاموش / برنامه Start نشده: فقط پیام دلیل (ipchk_verdict direct/core_off/idle)؛
    #  - inst_on یا also_proxy: درخواست به CF_TRACE از پورت اختصاصی همان آیتم (ipchk_probe) = IP که خود برنامه می‌بیند؛
    #  - بقیه: اتصال‌های زنده‌ی برنامه از Clash API (tunnel_verify_snapshot + classify_tunnel_conns) = نشت یا نه.
    # IP کامل هرگز در لاگ/toast/دیالوگ نمی‌آید (فقط ip_mask)؛ آدرس سرور اکانت به سرویس بیرونی نمی‌رود (R6).
    _ipchk_busy = False

    def ip_check_selected(self):
        it = self.selected()
        if not it:
            self.flash(fa_text('First select a row'))
            return
        self.ip_check(it)

    def ip_check_account(self, ref):
        """اکانت تکی (dict کپی) یا None برای گروه Auto / manual / خالی."""
        if not ref or ref == "manual" or str(ref).startswith(GROUP_PREFIX):
            return None
        with self.tstore.lock:
            for a in self.tstore.data.get("accounts", []):
                if isinstance(a, dict) and a.get("id") == ref:
                    return dict(a)
        return None

    def ip_check_show(self, it, level, text):
        self.log(f"ip check: {it['name']!r} -> {level}")                 # بدون متن نتیجه و بدون IP
        self.flash(f"«{it['name']}»: {text}", 20, level="safety" if level == "bad" else "notice")
        # کاربر خودش نتیجه را خواسته: toast کوتاه است و در Mini بریده می‌شود، پس همیشه پنجره
        self.mini_guard()
        box = messagebox.showwarning if level in ("bad", "warn") else messagebox.showinfo
        box("This app's IP", f"«{it['name']}»\n\n{text}", parent=self)

    def ip_check(self, it):
        if self._ipchk_busy:
            self.flash(fa_text("The IP test is still running..."), 4)
            return
        ref = self.tunnel_ref(it) if self.engine() == "builtin" else None
        if not ref:
            self.ip_check_show(it, *ipchk_verdict("direct"))
            return
        if not self.core.running():
            self.ip_check_show(it, *ipchk_verdict("core_off"))
            return
        port = self.inst_port(it) if (self.inst_on(it) or self.proxy_also(it)) else None
        if not port and it["id"] not in self.tunnel_live:
            self.ip_check_show(it, *ipchk_verdict("idle"))
            return
        acc = self.ip_check_account(ref)
        label = self.tunnel_label(it) or "-"
        snap = None if port else self.tunnel_verify_snapshot(it)         # روی thread اصلی (proc_info/owned)
        self._ipchk_busy = True
        self.flash("IP check...", 6)
        state = {"done": False}

        def go():
            if state["done"]:
                return
            state["done"] = True
            real_ip = self._geo_me_ip or ""
            real_mask = str(self.geo_me_cache().get("ip_mask") or "")

            def fin(ok, res):
                self._ipchk_busy = False
                if not ok:
                    self.log(f"ip check failed: {type(res).__name__}")
                    self.ip_check_show(it, *ipchk_verdict("probe_fail", why=mask_secret(str(res))[:100]))
                    return
                self.ip_check_show(it, *res)
            self.run_bg(lambda: self.ipchk_work(port, snap, acc, label, real_ip, real_mask), fin)

        # IP واقعی برای مقایسه لازم است؛ اگر هنوز نیست اول تشخیص U30 (فقط وقتی مسیر مستقیم است) و بعد تست
        if not self._geo_me_ip and not self._geo_me_busy and self.geo_me_path()[0] and self.geo_me_consent():
            if self.geo_me_detect(manual=False, force=True, done=go):
                self.after(12000, go)                                   # اگر تشخیص شکست خورد، بدون IP واقعی ادامه بده
                return
        go()

    def ipchk_work(self, port, snap, acc, label, real_ip, real_mask):
        """blocking (bg): -> (level, text). فقط Clash API لوکال یا یک درخواست از پورت اختصاصی همان آیتم."""
        acc = acc or {}
        acct_ip = str(acc.get("exit_ip") or "")
        acct_cc = str(acc.get("exit_cc") or acc.get("cc") or "")
        if port:
            try:
                ip, cc = ipchk_probe(port)
            except ValueError as e:
                return ipchk_verdict("probe_fail", why=mask_secret(str(e))[:100])
            return ipchk_verdict("probe", acct=label, exit_ip=ip, exit_cc=cc, acct_ip=acct_ip,
                                 real_ip=real_ip, real_mask=real_mask)
        if not self.core.running() or not self.core.clash:
            return ipchk_verdict("core_off")
        data = self.core.clash.connections()
        rows, cnt = classify_tunnel_conns(data.get("connections") or [], snap["entries"], snap["owned"])
        if not rows or not (cnt["tunnel"] or cnt["leak"]):
            return ipchk_verdict("no_conns")
        return ipchk_verdict("conns", acct=label, exit_ip=acct_ip, exit_cc=acct_cc, acct_ip=acct_ip,
                             real_ip=real_ip, real_mask=real_mask, leak=cnt["leak"], tunnel=cnt["tunnel"])
