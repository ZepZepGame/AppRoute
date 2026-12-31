    # ---------- P5: Tunnel entire system ----------
    def tunnel_all_on(self):
        """کلید «Tunnel entire system» روشنه و می‌تونه کار کنه (Admin + موتور builtin)."""
        return bool(self.settings.get("tunnel_all")) and bool(self.admin) and self.engine() == "builtin"

    def tunnel_all_ref(self):
        """مقصد تونل کل سیستم: ""= خاموش؛ وگرنه ref اکانت/گروه/manual.
        اگه انتخاب‌شده موجود نباشه -> گروه Auto (best ping)؛ اگه هیچ اکانتی نیست "none" (ref نامعتبر)
        تا کانفیگ بسته (reject) ساخته بشه و ترافیک هرگز بی‌صدا direct نشه."""
        if not self.tunnel_all_on():
            return ""
        ref = self.settings.get("tunnel_all_ref") or self.tstore.data.get("default_account") or ""
        if ref and ref != "manual" and not self.guard_ref_ok(ref):
            ref = ""
        if not ref and self.tstore.data.get("accounts"):
            self.ensure_auto_all()
            for g in self.tstore.data.get("groups", []):
                if isinstance(g, dict) and g.get("id") == self.AUTO_ALL_ID:
                    ref = group_ref(g)
                    break
        return ref or "none"

    def tunnel_all_free_apps(self):
        """برنامه‌هایی که صریحا Free (direct) هستن: آیتم‌های tunnel/proxy = off + Guardهای off.
        هرکدوم به شکل {paths, dirs, regex} (همون خروجی tunnel_entries)."""
        out = []
        for it in self.items:
            if it.get("tunnel") == "off" or it.get("proxy") == "off":
                e = self.tunnel_entries(it)
                if e["paths"] or e["dirs"] or e["regex"]:
                    out.append(e)
        for g in self.guards():
            if (g.get("tunnel") or "") == "off":
                out.append({"paths": [traffic_app_key(g["path"])], "dirs": [], "regex": []})
        return out

    def tunnel_all_sig(self):
        """امضای وضعیت برای guard_watch: با عوض شدن مقصد یا لیست Free کانفیگ دوباره اعمال بشه. خاموش = ""."""
        ref = self.tunnel_all_ref()
        return repr((ref, self.tunnel_all_free_apps())) if ref else ""

    FA_UI.setdefault("System tunnel", "تونل کل سیستم")

    def tunnel_all_button_sync(self):
        var = getattr(self, "v_tunnel_all", None)         # ZH8: کلید کشویی؛ اگر کاربر تأیید نکند برمی‌گردد
        if var is not None:
            try:
                var.set(bool(self.settings.get("tunnel_all")))
            except tk.TclError:
                pass

    def tunnel_all_toggle(self):
        want = not bool(self.settings.get("tunnel_all"))
        if want:
            if not self.admin or self.engine() != "builtin":
                messagebox.showwarning("Tunnel entire system",
                                       fa_text('This option works only with the Built-in engine and Administrator rights (Tools > Restart as administrator).'), parent=self)
                return
            if not self.tstore.data.get("accounts"):
                messagebox.showwarning("Tunnel entire system", fa_text('Add at least one tunnel account first.'), parent=self)
                return
            if not messagebox.askyesno(
                    "Tunnel entire system",
                    fa_text("With this option the whole system's internet (all programs, even unknown ones) goes through the tunnel; only local/LAN and programs set to Free stay direct.\n\nDestination: the default account (or Auto best ping if there is none).\nTunnel / Direct / Free in the table no longer differ for Default programs. If the tunnel breaks, internet of non-freed programs stays blocked (no direct).\n\nTurn it on?"), icon="warning", parent=self):
                return
        self.settings["tunnel_all"] = want
        self.save_soon()
        self.log(f"tunnel-all: {'ON' if want else 'OFF'}")
        self.tunnel_all_button_sync()
        self.guard_apply_safe()          # روشن: هسته با final=تونل؛ خاموش: فورا final=direct (یا توقف هسته‌ی بیکار)
        self.flash("Tunnel entire system: " + ("ON" if want else "OFF"), 8)

