    # ---------- Y4: دکمه‌ی Connect یک‌کلیکی ----------
    # جریان: (الف) پیشنهاد اضافه‌کردن لینک/اشتراک از کلیپ‌بورد -> (ب) انتخاب سریع‌ترین اکانت سالم (اکانت پیش‌فرض خود کاربر فقط اگر
    # مرده/نشتی بود عوض می‌شود) -> (ج) چک اولیه -> (د) روشن کردن هسته (tunnel_sync) -> (ه) بررسی اتصال و گزارش ساده.
    # Disconnect = core_action("Stop") (همان مسیر امن قبلی)؛ اگر Lockdown روشن است اول می‌پرسد.
    # R6: آدرس اشتراک/سرور/UUID هرگز در پیام یا لاگ نمی‌رود (فقط اسم اکانت و کد کشور).
    CONNECT_WAIT_TICKS = 600          # حداکثر انتظار برای پایان تست‌ها: 600 x 1s

    def connect_is_on(self):
        """«وصل» = هسته روشن است، از هر راهی که روشن شده باشد (Connect، اجرای برنامه‌ی تونلی، منوی Core)."""
        try:
            return bool(self.core.running())
        except Exception:
            return False

    def connect_sync(self):
        """برچسب دکمه‌ی Connect (پنجره‌ی اصلی و Mini) را با وضعیت فعلی هماهنگ می‌کند."""
        busy = bool(getattr(self, "_cx_busy", False))
        if getattr(self, "_connected", False) and not busy and not self.connect_is_on():
            self._connected = False                              # هسته مرده/متوقف شد
        text = "Connecting..." if busy else ("Disconnect" if self.connect_is_on() else "Connect")
        for name in ("connect_btn", "mini_connect_btn"):
            w = getattr(self, name, None)
            try:
                if w is not None and w.winfo_exists():
                    w.configure(text=text)
                    if name == "connect_btn":                   # B6: سپر VPN فقط روی دکمه‌ی پنجره‌ی اصلی
                        w.configure(image=img_asset(w, "vpn16"), compound="left")
                    w.state(["disabled"] if busy else ["!disabled"])
            except (tk.TclError, AttributeError):
                pass

    def connect_toggle(self):
        if getattr(self, "_cx_busy", False):
            return
        if self.connect_is_on():
            self.connect_stop()
        else:
            self.connect_start()

    def connect_fail(self, msg, quiet=False):
        """پایان جریان با خطای ساده (بدون هیچ راز). quiet = پیام قبلا نشان داده شده."""
        self._cx_busy = False
        self.log(f"connect: stopped - {mask_secret(str(msg))[:160]}")
        self.connect_sync()
        if not quiet and msg:
            self.flash(msg.replace("\n", " "), 10)
            try:
                self.fix_show("Connect", msg, self.fix_actions(for_error=True))      # Y5: پیام ساده + «رفعش کن»
            except tk.TclError:
                pass

    def connect_when(self, cond, fn, ticks=None, label=""):
        """هر 1 ثانیه cond() را چک می‌کند؛ وقتی True شد fn() را صدا می‌زند (حداکثر ticks بار، بعد پیام ساده)."""
        left = [self.CONNECT_WAIT_TICKS if ticks is None else ticks]

        def poll():
            if not getattr(self, "_cx_busy", False):
                return                                              # کاربر/خطا جریان را بسته
            if cond():
                fn()
            elif left[0] <= 0:
                self.connect_fail(fa_text('Waiting to finish: ') + (label or fa_text('task')) + fa_text(' I waited but it did not finish; press Connect again.'))
            else:
                left[0] -= 1
                self.after(1000, poll)
        self.after(400, poll)

    # ---- (الف) کلیپ‌بورد ----
    def connect_clip(self):
        """-> ('sub', url, sig) | ('links', تعداد_جدید, sig, متن) | None. هر محتوای کلیپ‌بورد فقط یک بار پیشنهاد می‌شود."""
        try:
            txt = (self.clipboard_get() or "").strip()
        except tk.TclError:
            return None
        if not txt or len(txt) > 200000:
            return None
        sig = hash(txt)
        if sig == getattr(self, "_connect_clip_sig", None):
            return None
        parts = txt.split()
        if len(parts) == 1 and txt.lower().startswith(("http://", "https://")):
            if any(s.get("url") == txt for s in self.tstore.data.get("subs", [])):
                return None
            return ("sub", txt, sig)
        accts, _errs = parse_text_blob(txt)
        if not accts:
            return None
        with self.tstore.lock:
            have = {account_key(a) for a in self.tstore.accounts}
        new = [a for a in accts if account_key(a) not in have]
        return ("links", len(new), sig, txt) if new else None

    def connect_step_clip(self):
        clip = self.connect_clip()
        # لینک http(s) فقط وقتی پیشنهاد می‌شود که اکانت قابل‌استفاده‌ای نداریم (وگرنه هر آدرس سایت کپی‌شده مزاحم می‌شود)
        if clip and (clip[0] == "links" or not self.connect_candidates()[0]):
            self._connect_clip_sig = clip[2]
            q = (fa_text('Add the copied subscription link?') if clip[0] == "sub"
                 else fa_text('There are {0} new accounts in the clipboard; add them?').format(clip[1]))
            if messagebox.askyesno("Connect", q, parent=self):
                if clip[0] == "sub":
                    return self.connect_add_sub(clip[1])
                return self.connect_add_links(clip[3])
        self.connect_step_pick()

    def connect_add_sub(self, url):
        name = urllib.parse.urlsplit(url).hostname or "Subscription"
        sub = next((s for s in self.tstore.data["subs"] if s.get("url") == url), None)
        if not sub:
            sub = self.tstore.add_sub(name, url)
            self.tstore.save()
        self.flash(fa_text('Downloading the subscription and testing accounts...'), 8)
        cbs = getattr(self, "_sub_probe_cb", None)
        if cbs is None:
            cbs = self._sub_probe_cb = {}
        cbs[sub["id"]] = lambda: self.after(200, self.connect_step_pick)        # بعد از پایان زنجیره‌ی دانلود + Delay + Info

        def done(s, stats, err):
            if err:
                cbs.pop(sub["id"], None)
                self.subs_refresh()
                return self.connect_fail(fa_text('The subscription was not downloaded; check the address or internet.\n') + str(err)[:120])
            self.sub_added_done(s, stats, err)                                  # آپدیت جدول + sub_probe
        if not self.sub_update_async(sub["id"], done):
            cbs.pop(sub["id"], None)
            return self.connect_fail(fa_text('This subscription is being updated right now; press Connect again shortly.'))

    def connect_add_links(self, text):
        added, _skipped, _rep, errs = self.tunnel_import_text(text)
        self.acc_refresh()
        if not added:
            return self.connect_fail(fa_text('No valid account link found.'))
        self.flash(fa_text('Added {0} accounts; testing...').format(added), 8)
        ids = [a["id"] for a in self.tstore.accounts if not a.get("last_test")]
        self.connect_test(ids or "all", self.connect_step_pick)

    # ---- (ب) انتخاب اکانت ----
    def connect_level(self, a):
        try:
            ip, mask = self.health_real()
        except Exception:
            ip, mask = "", ""
        try:
            return account_health(a, ip, mask)[0]
        except Exception:
            return "unknown"

    def connect_candidates(self):
        """-> (لیست اکانت، لیست رتبه). اکانت‌های تست‌شده‌ی زنده (delay>0) که سلامتشان bad نیست؛
        ok/unknown (رتبه 0) جلوتر از warn (رتبه 1)، بعد کمترین delay."""
        with self.tstore.lock:
            accts = [a for a in self.tstore.accounts if (a.get("delay_ms") or 0) > 0]
        rank = {"ok": 0, "unknown": 0, "warn": 1}
        out = []
        for a in accts:
            lv = self.connect_level(a)
            if lv != "bad":
                out.append((rank.get(lv, 0), a["delay_ms"], a))
        out.sort(key=lambda t: (t[0], t[1]))
        return [t[2] for t in out], [t[0] for t in out]

    def connect_test(self, scope, then):
        """Real delay برای scope و بعد then(). تست در thread خودش می‌رود؛ اینجا فقط منتظر پایان می‌مانیم."""
        if not self._test_busy:
            self.acc_test("real", scope)
        self.connect_when(lambda: not self._test_busy and not getattr(self, "_ft", None), then, label=fa_text('account test'))

    def connect_step_pick(self, tested=False):
        if not self.tstore.accounts:
            return self.connect_fail(fa_text('No account yet. Copy a subscription or vless/vmess/... link and press Connect again.'))
        da = self.tstore.get_account(self.tstore.data.get("default_account") or "")
        if da and not is_dead(da) and self.connect_level(da) not in ("bad", "warn"):
            return self.connect_step_pre()                       # اکانت پیش‌فرض خود کاربر سالم است: دست نمی‌زنیم
        cands, ranks = self.connect_candidates()
        if not cands:
            if not tested:
                self.flash(fa_text('Testing accounts...'), 8)
                return self.connect_test("all", lambda: self.connect_step_pick(True))
            return self.connect_fail(fa_text('No healthy account found (all are unresponsive or suspicious/leaking).\nUpdate the subscription or add another account.'))
        best = cands[0]
        if ranks[0] == 1 and not messagebox.askyesno(
                "Connect", fa_text('Only suspicious/unstable accounts are left; connect with "{0}"?').format(best.get('name') or '?'), parent=self):
            return self.connect_fail(fa_text('Cancelled.'), quiet=True)
        self.tstore.set_default(best["id"])
        self.tstore.save()
        self.log(f"connect: default account -> {best['id'][:6]} ({best.get('delay_ms')} ms)")
        self.flash(fa_text('Account "{0}" selected ({1} ms)').format(best.get('name') or '?', best.get('delay_ms')), 7)
        try:
            self.acc_refresh()
        except Exception:
            pass
        self.connect_step_pre()

    # ---- (ج) چک اولیه ----
    def connect_step_pre(self):
        qc = getattr(self, "quick_check", None)                  # Y7 (وقتی ساخته شد، جای چک ساده‌ی پایین را می‌گیرد)
        if qc is not None:
            return qc(self.connect_step_core, lambda: self.connect_fail("", quiet=True))
        if not self.admin:
            if messagebox.askyesno("Connect", fa_text('To connect, the program must run as Administrator. Restart it now?'), parent=self):
                self.connect_fail("", quiet=True)
                self.restart_admin(ask=False)
                return
            return self.connect_fail(fa_text('Cannot connect without Administrator.'))
        if not self.core.installed():
            self.connect_fail("", quiet=True)
            self.core_missing_prompt()
            return
        self.connect_step_core()

    # ---- (د) روشن کردن هسته ----
    def connect_step_core(self):
        self.flash(fa_text('Turning the connection on...'), 8)
        self.update_idletasks()
        try:
            self._tcfg = None
            self.tunnel_sync()                                   # همان مسیر اجرای برنامه‌ها: کانفیگ + (ری)استارت هسته
        except NeedAdmin as e:
            return self.connect_fail(str(e))
        except (ProxyError, CoreError, ConfigError, OSError) as e:
            return self.connect_fail(fa_text('The core did not start:\n') + mask_secret(str(e))[:300])
        self._connected = True
        self.killswitch_release()
        self.log("connect: core on")
        self.after(1500, self.connect_step_verify)

    # ---- (ه) گزارش ----
    def connect_step_verify(self):
        self._cx_busy = False
        self.connect_sync()
        self.conn_probe_start()
        self.after(5000, self.connect_report)

    def connect_report(self):
        st = self.conn_state()
        da = self.tstore.get_account(self.tstore.data.get("default_account") or "") or {}
        cc = str(da.get("country") or "").strip()[:20]
        routed = sum(1 for it in self.items if self.tunnel_ref(it))
        if st["state"] == "ok":
            msg = fa_text("Connected") + (fa_text("; IP country {cc}").format(cc=cc) if cc else "") + "."
        else:
            msg = fa_text("The core started, but: ") + st["msg"] + (" (" + st["detail"] + ")" if st.get("detail") else "")
        if routed == 0 and self.items:
            msg += fa_text("\nNo program is on the VPN yet; set the program's route to \"Default account\".")
        self.flash(msg.replace("\n", " "), 10)
        self.log(f"connect: {st['state']} routed={routed}")
        if st["state"] != "ok":
            self.toast(msg)
        self.connect_default_offer()

    def connect_default_offer(self):
        """نصب قدیمی: برنامه‌های «Default» تا الان مستقیم اجرا می‌شدند (R5). فقط یک‌بار و فقط با تایید کاربر عوض می‌شود."""
        if self.settings.get("default_is_account") or self.settings.get("connect_default_asked"):
            return
        if not any(not it.get("tunnel") and it.get("proxy") != "off" for it in self.items):
            return
        self.settings["connect_default_asked"] = True
        self.save()
        if messagebox.askyesno("Connect", fa_text('Programs routed to "default account" have so far run directly (without VPN).\nFrom now on use the default account?'), parent=self):
            self.settings["default_is_account"] = True
            self.save()
            try:
                self.tunnel_sync()
            except (NeedAdmin, ProxyError, CoreError, ConfigError, OSError) as e:
                self.log(f"connect: resync failed: {type(e).__name__}")
            self.flash(fa_text('"Default account" programs now use the VPN.'), 6)

    def connect_start(self):
        if getattr(self, "_cx_busy", False):
            return
        self._cx_busy, self._user_off = True, False
        self.connect_sync()
        self.log("connect: start")
        try:
            self.connect_step_clip()
        except Exception as e:                                    # هر خطای غیرمنتظره = پیام ساده، نه کرش
            self.connect_fail(fa_text('Connection failed ({0}).').format(type(e).__name__))

    def connect_running_apps(self):
        """اسم برنامه‌هایی که همین الان روی تونل در حال اجرا هستند."""
        names = []
        for iid in list(self.tunnel_live):
            it = self.get(iid)
            if it and (self.states.get(iid) == "running" or self.shared_exe_alive(iid)):
                names.append(str(it.get("name") or "?"))
        return names

    def connect_stop(self):
        if self._core_busy:
            return
        # Guard/Block، System tunnel و System proxy هسته را خودشان دوباره روشن می‌کنند (guard_watch)؛ قطع کردن فقط یک وقفه‌ی نشت‌دار می‌شد
        if self.guards_active() or self.tunnel_all_on() or self.sysproxy_ref():
            messagebox.showinfo(
                "Disconnect", fa_text('The connection stays on because System tunnel, System proxy or a program restriction is active. Turn them off first, then disconnect.'),
                parent=self)
            return
        apps = self.connect_running_apps()
        if apps:
            shown = "\n".join(apps[:8]) + ("\n..." if len(apps) > 8 else "")
            if not messagebox.askyesno(
                    "Disconnect", fa_text('These programs are running on the tunnel:\n\n{0}\n\nIf you disconnect, they lose the VPN and their internet is blocked until you connect again or close them. Disconnect?').format(shown),
                    icon="warning", default="no", parent=self):
                return
        if self.lockdown_on():
            ans = messagebox.askyesnocancel(
                "Disconnect",
                fa_text('Lockdown is on; Disconnect will cut the internet.\n\nYes = restore internet and disconnect\nNo = only disconnect (internet stays blocked until Restore internet)\nCancel'), parent=self)
            if ans is None:
                return
            if ans and not self.lockdown_turn_off():
                return
        self._connected = False
        self._user_off = True                    # رصد ترافیک هسته را دوباره روشن نکند
        self.log("connect: stop")
        self.core_action("Stop", confirmed=True)
        self.after(1200, self.connect_sync)
        self.flash(fa_text('Disconnected.'), 5)
