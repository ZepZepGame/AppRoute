    # ---------- Q5: delay دوره‌ای اکانت‌های فعال تونل ----------
    ACTIVE_DELAY_CHOICES = (("Off", 0), ("Every 1 min", 1), ("Every 2 min", 2), ("Every 5 min", 5),
                            ("Every 10 min", 10), ("Every 30 min", 30))
    ACTIVE_DELAY_MAX_TARGETS = 20

    def active_delay_min(self):
        try:
            v = int(self.settings.get("active_delay_min", 5))
        except (TypeError, ValueError):
            v = 5
        return max(0, min(120, v))

    def active_delay_targets(self):
        """-> [(tag در هسته, account id یا None برای گروه)]: اکانت‌هایی که الان برنامه‌ای/Guard/System tunnel/System proxy
        ازشون رد می‌شه. گروه Auto خودش یک تگ دارد و فقط همان یک بار تست می‌شود (نه همه‌ی اعضا)."""
        refs = {r for r in self.tunnel_live.values() if r}
        for g in self.guards():
            r = g.get("tunnel") or ""
            if r and r != "off":
                refs.add(r)
        for r in (self.tunnel_all_ref(), self.sysproxy_ref()):
            if r:
                refs.add(r)
        with self.tstore.lock:
            known = {a["id"] for a in self.tstore.data.get("accounts", []) if isinstance(a, dict) and a.get("id")}
        out = []
        for r in sorted(refs):
            if r in ("manual", "none"):
                continue
            if str(r).startswith(GROUP_PREFIX):
                out.append((r, None))
            elif r in known:
                out.append(("acct-" + r, r))
        return out[:self.ACTIVE_DELAY_MAX_TARGETS]

    def active_delay_tick(self):
        """از tunnel_tick (هر ثانیه) صدا زده می‌شود؛ خودش با بازه‌ی تنظیم‌شده محدود می‌شود.
        هسته‌ی خاموش، Full test/Speed یا failover در حال کار = هیچ کاری نمی‌کند. تست در thread؛ اعمال در thread اصلی."""
        mins = self.active_delay_min()
        now = time.time()
        if not mins or getattr(self, "_ad_busy", False) or now - getattr(self, "_ad_last", 0) < mins * 60:
            return
        if not self.core.running() or not getattr(self.core, "clash", None):
            return
        if self._test_busy or getattr(self, "_speed_busy", False) or getattr(self, "_fo_busy", False):
            return
        targets = self.active_delay_targets()
        if not targets:
            return
        self._ad_last, self._ad_busy = now, True
        clash = self.core.clash

        def job():
            out = []
            for tag, aid in targets:
                try:
                    ms = int(clash.delay(tag) or 0)
                except CoreError:
                    ms = 0
                out.append((tag, aid, ms if ms > 0 else 0))
            return out

        def done(ok, res):
            self._ad_busy = False
            if not ok:
                self.log(f"active delay: error {type(res).__name__}")
                return
            self.active_delay_apply(res)
        self.run_bg(job, done)

    def active_delay_apply(self, results):
        fails = self.__dict__.setdefault("_ad_fails", {})
        stamp = int(time.time())
        down = []
        with self.tstore.lock:
            accs = {a["id"]: a for a in self.tstore.data.get("accounts", []) if isinstance(a, dict) and a.get("id")}
            for tag, aid, ms in results:
                key = aid or tag
                if aid and aid in accs:
                    a = accs[aid]
                    a["delay_ms"], a["last_test"], a["test_kind"] = ms, stamp, "real"
                    if ms:
                        self.acc_msg.pop(aid, None)
                    else:
                        self.acc_msg[aid] = "Timeout"
                if ms:
                    if fails.pop(key, 0) >= 2:
                        self.log(f"active delay: {key} is back ({ms} ms)")
                    continue
                fails[key] = fails.get(key, 0) + 1
                if fails[key] == 2:                      # دو بار پشت‌سرهم = هشدار (یک بار تا برگشتن)
                    name = (accs[aid].get("name") or accs[aid].get("address") or aid[:6]) if aid in accs else key
                    down.append(str(name))
        self.tstore.save()
        self.log("active delay: " + ", ".join(f"{(aid or tag)[:12]}={ms or 'timeout'}" for tag, aid, ms in results))
        if down:
            msg = fa_text('The active account is not answering: ') + fa_text(', ').join(down)
            self.tray_notify("notify_tunnel", "Tunnel", msg)
            self.flash(msg, 12)
        self.acc_refresh()

    def active_delay_set(self):
        """منوی Tools > Active account delay."""
        self.settings["active_delay_min"] = int(self.o_adelay.get())
        self._ad_last = 0                                # با تغییر بازه از همین تیک بعدی شروع کن
        self.save_soon()
        self.log(f"active delay: every {self.settings['active_delay_min']} min" if self.settings["active_delay_min"] else
                 "active delay: off")

