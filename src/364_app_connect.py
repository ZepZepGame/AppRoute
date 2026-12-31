    # ---------- Y4: دکمه‌ی Connect یک‌کلیکی ----------
    # جریان: (الف) پیشنهاد اضافه‌کردن لینک/اشتراک از کلیپ‌بورد -> (ب) انتخاب سریع‌ترین اکانت سالم (اکانت پیش‌فرض خود کاربر فقط اگر
    # مرده/نشتی بود عوض می‌شود) -> (ج) چک اولیه -> (د) روشن کردن هسته (tunnel_sync) -> (ه) بررسی اتصال و گزارش ساده.
    # Disconnect = core_action("Stop") (همان مسیر امن قبلی)؛ اگر Lockdown روشن است اول می‌پرسد.
    # R6: آدرس اشتراک/سرور/UUID هرگز در پیام یا لاگ نمی‌رود (فقط اسم اکانت و کد کشور).
    CONNECT_WAIT_TICKS = 600          # حداکثر انتظار برای پایان تست‌ها: 600 x 1s
    FA_UI.setdefault('Your default account "{0}" is not responding well. Switch the default to "{1}"?\nNo = keep your account (nothing is moved).',
                     'اکانت پیش‌فرض تو «{0}» درست جواب نمی‌دهد. پیش‌فرض به «{1}» عوض شود؟\nخیر = همان اکانت خودت بماند (چیزی جابه‌جا نمی‌شود).')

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
        if text == "Connect" and not self.ui_advanced() and not self.tstore.accounts:
            text = "Connect at any cost"                        # RQ11: کاربر تازه بدون هیچ سرور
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
        grp = getattr(self, "connect_grp", None)      # RQ4: کلید اتصال/قطع در هر دو حالت همیشه دیده می‌شود
        if grp is not None and grp in self.bar._hidden:
            self.bar.set_group_visible(grp, True)

    FA_UI.setdefault("Connect at any cost", "اتصال به هر قیمتی")                  # RQ11
    FA_UI.setdefault("What should go through the VPN?", "چه چیزی از وی‌پی‌ان رد شود؟")
    FA_UI.setdefault("Whole system", "کل سیستم")
    FA_UI.setdefault("All programs go through the VPN. If the VPN drops, their internet stays blocked.",
                     "همه‌ی برنامه‌ها از وی‌پی‌ان رد می‌شوند. اگر وی‌پی‌ان قطع شود، اینترنتشان بسته می‌ماند.")
    FA_UI.setdefault("Only my programs", "فقط برنامه‌ها")
    FA_UI.setdefault("Only programs set to VPN in the list go through it; everything else stays direct.",
                     "فقط برنامه‌هایی که در فهرست روی وی‌پی‌ان تنظیم شده‌اند از آن رد می‌شوند؛ بقیه مستقیم می‌مانند.")

    def connect_ask_scope(self):
        """حالت ساده: -> "all" | "apps" | None (لغو)."""
        dlg = tk.Toplevel(self)
        dlg.title("Connect")
        dlg.transient(self)
        dlg.resizable(False, False)
        box = ttk.Frame(dlg, padding=14)
        box.pack(fill="both", expand=True)
        pick = [None]

        def choose(value):
            pick[0] = value
            dlg.destroy()

        ttk.Label(box, text="What should go through the VPN?").pack(anchor="w", pady=(0, 10))
        last = "all" if self.settings.get("tunnel_all") else "apps"      # انتخاب قبلی پررنگ است
        buttons = {}
        for value, title, hint in (
                ("apps", "Only my programs", "Only programs set to VPN in the list go through it; everything else stays direct."),
                ("all", "Whole system", "All programs go through the VPN. If the VPN drops, their internet stays blocked.")):
            buttons[value] = ttk.Button(box, text=title, command=lambda v=value: choose(v),
                                        **({"style": "Accent.TButton"} if value == last else {}))
            buttons[value].pack(fill="x")
            ttk.Label(box, text=hint, wraplength=320).pack(anchor="w", pady=(2, 10))
        ttk.Button(box, text="Cancel", command=dlg.destroy).pack(anchor="e")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg)
        self._modal(dlg, buttons[last])
        return pick[0]

    def connect_toggle(self):
        if getattr(self, "_cx_busy", False):
            return
        if self.connect_is_on():
            self.connect_stop()
            return
        scope = None
        if not self.ui_advanced() and not self.tstore.accounts and not self.connect_clip():
            return self.force_window()                          # RQ11
        if not self.ui_advanced():
            scope = self.connect_ask_scope()
            if scope is None or getattr(self, "_cx_busy", False) or self.connect_is_on():
                return
            if scope == "all" and (not self.admin or self.engine() != "builtin"):
                messagebox.showwarning("Tunnel entire system",
                                       fa_text('This option works only with the Built-in engine and Administrator rights (Tools > Restart as administrator).'), parent=self)
                return
        self._cx_scope = scope                  # در connect_step_core اعمال می‌شود؛ تا آن موقع چیزی عوض نمی‌شود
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
        urls, rest = split_sub_links(txt)
        if urls:
            have_urls = {s.get("url") for s in self.tstore.data.get("subs", [])}
            urls = [u for u in urls if u not in have_urls]
        if len(urls) == 1 and not rest.strip():
            return ("sub", urls[0], sig)
        accts, _errs = parse_text_blob(rest)
        with self.tstore.lock:
            have = {account_key(a) for a in self.tstore.accounts}
        new = [a for a in accts if account_key(a) not in have]
        count = len(new) + len(urls)
        return ("links", count, sig, txt) if count else None

    FA_UI.setdefault("There are {0} new links in the clipboard; add them?",
                     "{0} لینک تازه در حافظه ویندوز است؛ اضافه شوند؟")

    def connect_step_clip(self):
        clip = self.connect_clip()
        # لینک http(s) فقط وقتی پیشنهاد می‌شود که اکانت قابل‌استفاده‌ای نداریم (وگرنه هر آدرس سایت کپی‌شده مزاحم می‌شود)
        if clip and (clip[0] == "links" or not self.connect_candidates()[0]):
            self._connect_clip_sig = clip[2]
            q = (fa_text('Add the copied subscription link?') if clip[0] == "sub"
                 else fa_text('There are {0} new links in the clipboard; add them?').format(clip[1]))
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
        urls, rest = split_sub_links(text)
        if urls:                                    # اشتراک‌ها: بعد از دانلود و تست مشترک اتصال ادامه پیدا می‌کند
            if rest.strip():
                self.tunnel_import_text(rest)
            self.flash(fa_text('Downloading the subscription and testing accounts...'), 8)
            return self.sub_bulk_add(urls, then=lambda: self.after(200, self.connect_step_pick))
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
            accts = [a for a in self.tstore.accounts if (a.get("delay_ms") or 0) > 0]      # VG6b: VPN Gate هم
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
        ref = self.tstore.data.get("default_account") or ""
        if str(ref).startswith(GROUP_PREFIX) and find_group(self.tstore.data, ref):
            return self.connect_step_pre()                       # FX1: گروهی که کاربر پیش‌فرض کرده، دست نمی‌خورد
        da = self.tstore.get_account(ref)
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
        if da and da["id"] != best["id"] and not messagebox.askyesno(          # FX1: انتخاب کاربر بی‌اجازه عوض نشود
                "Connect", fa_text('Your default account "{0}" is not responding well. Switch the default to "{1}"?\nNo = keep your account (nothing is moved).').format(
                    da.get('name') or '?', best.get('name') or '?'), parent=self):
            return self.connect_step_pre()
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
        scope, self._cx_scope = getattr(self, "_cx_scope", None), None
        before = bool(self.settings.get("tunnel_all"))

        def set_all(on):
            self.settings["tunnel_all"] = on
            self.save_soon()
            self.tunnel_all_button_sync()

        if scope:
            set_all(scope == "all")
        try:
            self._tcfg = None
            self.tunnel_sync()                                   # همان مسیر اجرای برنامه‌ها: کانفیگ + (ری)استارت هسته
        except NeedAdmin as e:
            set_all(before)
            return self.connect_fail(str(e))
        except (ProxyError, CoreError, ConfigError, OSError) as e:
            set_all(before)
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
        if routed == 0 and self.items and not self.tunnel_all_on():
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

    def auto_connect_startup(self):
        """AC1: اتصال خودکار موقع باز شدن (تنظیم auto_connect، پیش‌فرض خاموش). بدون پرسش کلیپ‌بورد."""
        ready = (self.settings.get("auto_connect", False) and not getattr(self, "_cx_busy", False)
                 and not self.connect_is_on() and self.admin and self.core.installed() and self.tstore.accounts)
        if not ready:
            return self.quick_check_startup()
        self._cx_busy, self._user_off = True, False
        self.connect_sync()
        self.log("connect: auto start")
        try:
            self.connect_step_pick()
        except Exception as e:
            self.connect_fail(fa_text('Connection failed ({0}).').format(type(e).__name__))

    def connect_running_apps(self):
        """اسم برنامه‌هایی که همین الان روی تونل در حال اجرا هستند."""
        names = []
        for iid in list(self.tunnel_live):
            it = self.get(iid)
            if it and (self.states.get(iid) == "running" or self.shared_exe_alive(iid)):
                names.append(str(it.get("name") or "?"))
        return names

    # ---------- توقف هسته: اگر چیزی مانع است فهرستش نشان داده می‌شود و کاربر می‌تواند اجباری متوقف کند ----------
    def stop_blockers(self):
        """-> [(نوع, کلید, اسم, مسیر برای آیکون, علت)]؛ خالی = توقف بدون سؤال."""
        rows = []
        if self.lockdown_on():
            rows.append(("lockdown", None, "Lockdown", "", fa_text("Without the core the internet is cut")))
        if self.tunnel_all_on():
            rows.append(("all", None, fa_text("System tunnel"), "", fa_text("Turns the core on again")))
        if self.sysproxy_ref():
            rows.append(("sysproxy", None, fa_text("System proxy"), "", fa_text("Turns the core on again")))
        for g in self.guards():
            if (g.get("tunnel") or "") not in ("", "off"):
                k = traffic_app_key(g["path"])
                rows.append(("guard", k, g.get("name") or traffic_app_name(k), g["path"], fa_text("Restricted to the tunnel")))
        for b in self.blocked_list():
            k = traffic_app_key(b["path"])
            rows.append(("block", k, b.get("name") or traffic_app_name(k), b["path"], fa_text("Internet blocked")))
        for iid in list(self.tunnel_live):
            it = self.get(iid)
            if not it or not (self.states.get(iid) == "running" or self.shared_exe_alive(iid)):
                continue
            if self.inst_on(it):
                why = fa_text("Own proxy port: close and reopen it after stopping")
            elif it.get("strict"):
                why = fa_text("Running, \"tunnel only\" lock")
            else:
                why = fa_text("Running on the tunnel")
            rows.append(("app", iid, str(it.get("name") or "?"), item_exe(it), why))
        return rows

    def stop_blockers_dialog(self, rows):
        """-> True اگر کاربر «آزاد کن و متوقف کن» را زد. از Mini/کنار ساعت هم دیده می‌شود."""
        if getattr(self, "_stop_dlg", False):
            return False
        self._stop_dlg = True
        try:
            dlg = tk.Toplevel(self)
            dlg.title(fa_text("Stop the connection"))
            dlg.resizable(False, False)
            hidden = self.state() in ("withdrawn", "iconic")
            if not hidden:
                dlg.transient(self)
            ans = [False]

            def pick(value):
                ans[0] = value
                dlg.destroy()
            frm = ttk.Frame(dlg, padding=14)
            frm.pack(fill="both", expand=True)
            ttk.Label(frm, wraplength=470, text=fa_text("These keep the connection on:")).pack(fill="x", pady=(0, 8))
            box = ttk.Frame(frm)
            box.pack(fill="both", expand=True)
            tv = ttk.Treeview(box, columns=("why",), height=min(max(len(rows), 3), 10), selectmode="none")
            tv.heading("#0", text=fa_text("Program"))
            tv.heading("why", text=fa_text("Reason"))
            tv.column("#0", width=190)
            tv.column("why", width=290)
            sb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
            tv.configure(yscrollcommand=sb.set)
            tv.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            ids = []
            for _kind, _key, name, path, why in rows:
                ids.append(tv.insert("", "end", text=" " + name, values=(why,)))

            def icons():
                if not dlg.winfo_exists():
                    return
                keep = []
                for iid, (_kind, _key, name, path, _why) in zip(ids, rows):
                    img = self.mini_app_icon(path or name, name, 16)[0]
                    keep.append(img)
                    tv.item(iid, image=img)
                tv._imgs = keep
            icons()
            for ms in (500, 1500):                 # آیکون‌ها در پس‌زمینه استخراج می‌شوند
                dlg.after(ms, icons)
            ttk.Label(frm, wraplength=470, text=fa_text("If you stop anyway, these restrictions are removed and the programs connect directly with your real IP.")).pack(fill="x", pady=(10, 8))
            bf = ttk.Frame(frm)
            bf.pack()
            ttk.Button(bf, text=fa_text("Free them and stop"), command=lambda: pick(True)).pack(side="left", padx=4)
            first = ttk.Button(bf, text=fa_text("Cancel"), command=lambda: pick(False))
            first.pack(side="left", padx=4)
            dlg.bind("<Escape>", lambda e: pick(False))
            dlg.update_idletasks()
            if hidden:
                x = max(0, (dlg.winfo_screenwidth() - dlg.winfo_reqwidth()) // 2)
                y = max(0, (dlg.winfo_screenheight() - dlg.winfo_reqheight()) // 3)
                dlg.geometry(f"+{x}+{y}")
            else:
                self._center(dlg)
            dlg.attributes("-topmost", True)
            self._modal(dlg, first)
            return ans[0]
        finally:
            self._stop_dlg = False

    def stop_force(self, rows):
        """محدودیت‌های فهرست‌شده را برمی‌دارد تا هسته خاموش بماند. -> False = توقف انجام نشود."""
        live, user_off = dict(self.tunnel_live), getattr(self, "_user_off", False)
        self._user_off = True                    # قانون‌ها/رصد ترافیک هسته را دوباره روشن نکنند
        self.tunnel_live.clear()                 # پیش از Lockdown، وگرنه lockdown_resync هسته را بالا می‌آورد
        if self.lockdown_on() and not self.lockdown_turn_off():
            self.tunnel_live.update(live)
            self._user_off = user_off
            return False
        kinds = {r[0] for r in rows}
        guards = [r[1] for r in rows if r[0] == "guard"]
        blocked = [r[1] for r in rows if r[0] == "block"]
        if guards:
            self.guard_set(guards, None, apply=False)
        if blocked:
            self.block_set(blocked, False, apply=False)
        if "all" in kinds:
            self.settings["tunnel_all"] = False
            self.tunnel_all_button_sync()
        if "sysproxy" in kinds:
            self.settings["sysproxy"] = "off"
            self._sp_sig = None
            try:
                self.sysproxy_clear("forced stop")
                self.v_sysproxy.set(self.sysproxy_label())
            except Exception as e:
                self.log(f"system proxy: clear failed: {type(e).__name__}")
        for kind, iid, name, _path, _why in rows:
            it = self.get(iid) if kind == "app" else None
            if it and it.get("strict"):
                if self.lock_remove(it):
                    it["strict"] = False
                else:
                    self.flash(fa_text('The lock of "{0}" was not removed (Administrator needed).').format(name), 10)
        self.killswitch_release()
        self._gd_sig = repr(([], []))            # guard_watch: چیزی برای همگام‌سازی نمانده
        self.save_soon()
        self.log(f"connect: forced stop, {len(rows)} restriction(s) removed")
        return True

    def connect_stop(self):
        if self._core_busy:
            return
        rows = self.stop_blockers()
        if rows:
            if not self.stop_blockers_dialog(rows) or self._core_busy or not self.stop_force(rows):
                return
        self._connected = False
        self._user_off = True                    # رصد ترافیک هسته را دوباره روشن نکند
        self.log("connect: stop")
        self.core_action("Stop", confirmed=True)
        self.after(1200, self.connect_sync)
        self.flash(fa_text('Disconnected.'), 5)
