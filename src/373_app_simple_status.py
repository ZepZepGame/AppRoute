    # ---------- N13/N14: کلید «VPN / مستقیم» و خط وضعیت ساده ----------
    FA_UI.setdefault("VPN / Direct", "VPN / مستقیم")
    FA_UI.setdefault("Fix it", "رفعش کن")

    def route_toggle(self):
        """برنامه‌های انتخاب‌شده: VPN -> مستقیم، مستقیم -> همان VPN قبلی (vpn_prev)."""
        items = self.selected_items()
        if not items:
            return self.flash(fa_text('Select a program first'))
        self.set_row_tunnel(lambda it: "off" if self.tunnel_ref(it) else
                            ("" if it.get("vpn_prev") == "off" else it.get("vpn_prev", "")))
        if any(it.get("tunnel") != "off" and not self.tunnel_ref(it) for it in items):
            self.flash(fa_text('You have no VPN account yet; add one with the Add button'), 8, "warn")
        self.status_line_sync()

    def status_line_build(self, parent):
        row = ttk.Frame(parent)
        row.pack(fill="x", padx=10, pady=(8, 0))
        self.status_lbl = ttk.Label(row, text=fa_text('Checking the connection...'))
        self.status_lbl.pack(side="left")
        self.status_fix = ttk.Button(row, text="Fix it", command=self.fix_dialog)    # فقط هنگام مشکل pack می‌شود

    def status_line_sync(self):
        lbl = getattr(self, "status_lbl", None)
        if lbl is None:
            return
        try:
            st = self.conn_state()
            n = sum(1 for it in self.items if self.tunnel_ref(it))
            bad = st["state"] in ("bad", "warn")
            if bad:
                text = st["msg"]
            elif st["state"] == "ok" and self.core.running():
                text = fa_text("Connected, {n} programs go through the VPN").format(n=n)
            else:
                text = fa_text("VPN is not connected; {n} programs are set to use it").format(n=n)
            lbl.configure(text=text, foreground=self.CONN_STYLE[st["state"]][1],
                          image=img_asset(lbl, f"{st['state']}20"), compound="right")      # B6 (198)
            if bad:
                self.status_fix.pack(side="left", padx=8)
            else:
                self.status_fix.pack_forget()
        except tk.TclError:
            pass
