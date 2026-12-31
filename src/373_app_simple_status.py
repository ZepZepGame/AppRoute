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
        self.sel_actions_sync()                                   # متن کلید مسیر فوری عوض شود

    def status_line_build(self, parent):
        # MN7: متن وضعیت در ردیف تب‌ها کنار نشانگر اتصال است (ردیف جدا ندارد)
        self.status_lbl = ttk.Label(self.nb, text=fa_text('Checking the connection...'), justify="right", cursor="hand2")
        self.status_lbl.bind("<Button-1>", lambda e: self.active_retest(False))    # متن و پرچم: کلیک = تست اکانت فعال
        self.status_fix = ttk.Button(self.nb, text="Fix it", command=self.fix_dialog)    # فقط هنگام مشکل place می‌شود
        self._status_bad = False

    def status_place(self, room, edge):
        """کنار نشانگر؛ جای کم = دوخطی، خیلی کم = پنهان (کلیک نشانگر همان جزئیات را دارد)."""
        lbl, fix = self.status_lbl, self.status_fix
        y = self.conn_lbl.winfo_reqheight() // 2
        need = fix.winfo_reqwidth() + 6
        if self._status_bad and room >= need:
            fix.place(relx=1.0, x=-edge, y=y, anchor="e")
            edge, room = edge + need, room - need
        else:
            fix.place_forget()
        if room < 150:
            lbl.place_forget()
            return
        lbl.configure(wraplength=room)
        lbl.place(relx=1.0, x=-edge, y=y, anchor="e")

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
                live = sum(1 for it in self.items                     # ST1: فقط برنامه‌های در حال اجرا
                           if self.states.get(it["id"]) == "running" and self.tunnel_ref(it))
                text = fa_text("Connected, {n} programs go through the VPN").format(n=live)
            else:
                text = fa_text("VPN is not connected; {n} programs are set to use it").format(n=n)
            lbl.configure(text=text, foreground=self.CONN_STYLE[st["state"]][1])
            self._status_bad = bad
            if hasattr(self, "_mini_btn_job"):
                self.mini_btn_later()
        except tk.TclError:
            pass
