    # ---------- P6: System proxy (Off / System proxy / PAC) ----------
    def sysproxy_mode(self):
        m = self.settings.get("sysproxy", "off")
        return m if m in SYSPROXY_MODES else "off"

    def sysproxy_label(self):
        return SYSPROXY_LABELS[SYSPROXY_MODES.index(self.sysproxy_mode())]

    def sysproxy_ref(self):
        """اکانت/گروهی که ترافیک پروکسی سیستم ازش می‌ره (mixed_account): default یا Auto best-ping. خاموش/نشدنی = ""."""
        if self.sysproxy_mode() == "off" or not self.admin or self.engine() != "builtin":
            return ""
        ref = self.tstore.data.get("default_account") or ""
        if ref and not self.guard_ref_ok(ref):
            ref = ""
        if not ref and self.tstore.data.get("accounts"):
            self.ensure_auto_all()
            for g in self.tstore.data.get("groups", []):
                if isinstance(g, dict) and g.get("id") == self.AUTO_ALL_ID:
                    return group_ref(g)
        return ref

    def sysproxy_sig(self):
        return "sp:" + self.sysproxy_ref() if self.sysproxy_ref() else ""

    def sysproxy_port(self):
        return int((getattr(self.core, "session", None) or {}).get("mixed_port") or 0)

    def sysproxy_pac_path(self):
        return os.path.join(SM_DIR, "proxy.pac")

    def sysproxy_pac_url(self):
        return "file:///" + self.sysproxy_pac_path().replace("\\", "/")

    def sysproxy_is_ours(self, cur):
        """تنظیم فعلی ویندوز همونیه که ما گذاشتیم؟ (آدرس آخرین اعمال در settings می‌مونه تا بعد از کرش هم پاک بشه)"""
        servers = {f"127.0.0.1:{self.sysproxy_port()}", self.settings.get("sysproxy_last") or "-"}
        return bool((cur["enable"] and cur["server"] in servers) or (cur["pac"] and cur["pac"] == self.sysproxy_pac_url()))

    def sysproxy_matches(self, cur, mode, port):
        if mode == "proxy":
            return bool(cur["enable"] and cur["server"] == f"127.0.0.1:{port}")
        return bool(cur["pac"] == self.sysproxy_pac_url())

    def sysproxy_apply(self, mode, port):
        """thread اصلی. -> None | متن خطا."""
        if getattr(self, "_sp_prev", None) is None:
            cur = win_proxy_get()
            if not self.sysproxy_is_ours(cur):
                self._sp_prev = cur                      # تنظیم قبلی کاربر؛ موقع خاموش شدن برمی‌گرده
                self.settings["sysproxy_prev"] = dict(cur)      # V10: روی دیسک هم می‌ماند تا بعد از کرش هم برگردد
                self.save()
        errs = []
        if mode == "proxy":
            win_proxy_set("127.0.0.1", port)
            ok, out = winhttp_proxy("127.0.0.1", port)
            if not ok:
                errs.append("WinHTTP: " + out)
            self.settings["sysproxy_last"] = f"127.0.0.1:{port}"
        else:
            ensure_dir(SM_DIR)
            with open(self.sysproxy_pac_path(), "w", encoding="utf-8", newline="\n") as f:
                f.write(pac_text("127.0.0.1", port))
            win_proxy_pac_set(self.sysproxy_pac_url())
        win_proxy_refresh()
        self._sp_on, self._sp_sig = True, (mode, port)
        self.save_soon()
        self.log(f"system proxy: {mode} on 127.0.0.1:{port}" + (f" (warning: {errs[0]})" if errs else ""))
        return errs[0] if errs else None

    def sysproxy_clear(self, why=""):
        """تنظیم ما رو برمی‌داره و حالت قبلی کاربر رو برمی‌گردونه؛ تنظیم غیرِ ما دست‌نخورده می‌مونه."""
        cur = win_proxy_get()
        if getattr(self, "_sp_on", False) or self.sysproxy_is_ours(cur):
            prev = getattr(self, "_sp_prev", None) or self.settings.get("sysproxy_prev")      # V10: بعد از کرش از دیسک
            if prev and not (prev["enable"] and prev["server"] == (self.settings.get("sysproxy_last") or "-")):
                win_proxy_restore(prev)
            else:
                win_proxy_clear()
            if self.settings.get("sysproxy_last"):
                winhttp_proxy()
            win_proxy_refresh()
            self.log("system proxy: cleared" + (f" ({why})" if why else ""))
        if self.settings.pop("sysproxy_prev", None) is not None:
            self.save_soon()
        self._sp_on, self._sp_prev, self._sp_sig = False, None, None

    def sysproxy_check(self):
        mode = self.sysproxy_mode()
        running = bool(self.admin and self.core.running())
        want = mode != "off" and running and bool(self.sysproxy_ref()) and self.sysproxy_port() > 0
        cur = win_proxy_get()
        if want:
            port = self.sysproxy_port()
            if (mode, port) != getattr(self, "_sp_sig", None) and time.time() >= getattr(self, "_sp_retry", 0):
                if not self.sysproxy_matches(cur, mode, port) or not getattr(self, "_sp_on", False):
                    try:
                        warn = self.sysproxy_apply(mode, port)
                        if warn:
                            self.flash("System proxy: " + warn[:120], 10)
                    except (OSError, ValueError) as e:
                        self._sp_retry = time.time() + 30
                        self.log(f"system proxy: apply failed: {e}")
                else:
                    self._sp_on, self._sp_sig = True, (mode, port)
        elif getattr(self, "_sp_on", False) or self.sysproxy_is_ours(cur):
            # خاموش شد یا هسته نیست: پروکسی‌ای که به پورت مرده اشاره می‌کنه کاربر رو بی‌اینترنت می‌کنه
            self.sysproxy_clear("core stopped" if mode != "off" else "off")
            if mode != "off" and not running:
                self.flash(fa_text('System proxy removed for now (the core is off)'), 10)

    def sysproxy_watch(self):
        try:
            if IS_WIN:
                self.sysproxy_check()
        except Exception as e:
            self.log(f"system proxy watch error: {type(e).__name__}: {e}")
        self.after(2000, self.sysproxy_watch)

    def sysproxy_selected(self):
        label = ui_canon(self.v_sysproxy.get())                  # UI3-9
        mode = SYSPROXY_MODES[SYSPROXY_LABELS.index(label)] if label in SYSPROXY_LABELS else "off"
        if mode != "off":
            if not IS_WIN or not self.admin or self.engine() != "builtin":
                messagebox.showwarning("System proxy", fa_text('This option needs the Built-in engine and Administrator rights (Tools > Restart as administrator).'), parent=self)
                self.v_sysproxy.set(self.sysproxy_label())
                return
            if not self.tstore.data.get("accounts"):
                messagebox.showwarning("System proxy", fa_text('Add at least one tunnel account first.'), parent=self)
                self.v_sysproxy.set(self.sysproxy_label())
                return
        self.settings["sysproxy"] = mode
        self.save_soon()
        self.log(f"system proxy: mode {mode}")
        self._sp_sig = None
        if mode == "off":
            try:
                self.sysproxy_clear("off")
            except Exception as e:
                self.log(f"system proxy: clear failed: {e}")
            self.guard_apply_safe()                     # هسته‌ی بیکار می‌تونه خاموش بشه
        else:
            self.guard_apply_safe()                     # هسته با mixed_account بالا بیاد؛ بعد sysproxy_watch اعمال می‌کنه
            self.after(300, self.sysproxy_watch_once)
        self.flash("System proxy: " + SYSPROXY_LABELS[SYSPROXY_MODES.index(mode)], 8)

    def sysproxy_watch_once(self):
        try:
            if IS_WIN:
                self.sysproxy_check()
        except Exception as e:
            self.log(f"system proxy: {type(e).__name__}: {e}")

    def sysproxy_cleanup(self):
        """خروج (atexit): هسته با برنامه می‌میره، پس پروکسی سیستم نباید بمونه. تنظیم mode می‌مونه و دفعه‌ی بعد دوباره اعمال می‌شه."""
        if IS_WIN:
            self.sysproxy_clear("exit")

