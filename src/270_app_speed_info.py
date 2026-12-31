    def fail_info(self, aid, exc):
        """فاز XR: -> (برچسب کوتاه, متن کامل برای لاگ) از خطا و لاگ هسته‌ی تست."""
        ring, tc = [], self.tcore
        if tc is not None:
            ring = list(tc.ring) + (list(tc.xray.ring) if tc.xray is not None else [])
        with self.tstore.lock:
            a = self.tstore.get_account(aid)
            reality = bool(a) and a.get("tls") == "reality"
        label, line = fail_detail(exc, ring, "acct-" + str(aid), reality)
        return label, label + (f" | {line}" if line else "")

    # ---------- 7.6: Speed test ----------
    def acc_speed(self, scope):
        """Speed test صفی (یکی‌یکی): سلکتور proxy-select هسته‌ی تست روی اکانت می‌ره و دانلود (و اختیاری آپلود) از HTTP proxy لوکال انجام می‌شه."""
        if self._test_busy:
            self.tun_status.config(text=fa_text('A test is already running (press Cancel or wait)'))
            return "break"
        accts = self.acc_scope(scope)
        if not accts:
            self.tun_status.config(text=fa_text('No account selected for testing'))
            return "break"
        c = {k: self.test_cfg(k) for k in ("speed_url", "speed_max_s", "speed_max_mb", "speed_upload", "speed_up_url", "speed_up_mb")}
        per = float(c["speed_max_s"]) * (2 if c["speed_upload"] else 1) + 3
        if len(accts) > 10 and not messagebox.askyesno(
                "Speed test", fa_text('Speed test runs one by one: {0} accounts, about {1} minutes. Continue?').format(len(accts), int(len(accts) * per / 60) + 1),
                parent=self):
            return "break"
        targets = [{"id": a["id"], "name": a["name"], "ps": a["protocol"] == "psiphon"} for a in accts]
        targets.sort(key=lambda t: t["ps"])          # سایفون آخر و یکی‌یکی (هر بار فقط یک پروسه)
        self._test_busy = True
        self._test_cancel.clear()
        self._test_stat = {"kind": "speed", "n": len(targets), "done": 0, "ok": 0, "bad": 0, "err": ""}
        self.test_bar.config(maximum=len(targets), value=0)
        self.test_cancel_btn.state(["!disabled"])
        self.acc_progress_sync()
        self.tun_status.config(text=f"Speed test 0/{len(targets)} ...")

        def job():
            tags, skipped, clash = self.test_core_ready()
            port = self.tcore.session["mixed_port"]
            max_s, max_b = float(c["speed_max_s"]), int(c["speed_max_mb"]) * 1048576

            def one(t):
                nonlocal tags, skipped, clash, port
                if t["ps"]:
                    tags, skipped, clash = self.test_core_ready(need=[t["id"]])
                    port = self.tcore.session["mixed_port"]
                tag = tags.get(t["id"])
                if not tag:
                    raise UnsupportedAccount(skipped.get(t["id"], "unsupported"))
                self._sel_lock.acquire()                 # سلکتور مشترکه با دانلود سابسکریپشن
                try:
                    clash.select("proxy-select", tag)
                    return measure(t)
                finally:
                    self._sel_lock.release()

            def measure(t):
                def prog(arrow):
                    def f(nbytes, el):
                        self._bgq.put((self.acc_speed_progress, (True, (t["name"], arrow, nbytes * 8 / max(el, 0.05) / 1e6))))
                    return f
                out = {"down": speed_download(port, c["speed_url"], max_s, max_b, self._test_cancel, prog("↓"))["mbps"], "up": None}
                if c["speed_upload"]:
                    try:
                        out["up"] = speed_upload(port, c["speed_up_url"], int(c["speed_up_mb"]) * 1048576, max_s,
                                                 self._test_cancel, prog("↑"))["mbps"]
                    except TestCancelled:
                        raise
                    except Exception as e:                    # آپلود اختیاریه: شکستش دانلود رو خراب نمی‌کنه
                        self.log(f"upload test failed ({t['name']}): {speed_fail_text(e)}")
                return out

            def res(t, ok, val):
                self._bgq.put((self.acc_speed_result, (True, (t["id"], t["name"], ok, val))))
            return run_parallel(targets, one, 1, self._test_cancel, res)
        self.run_bg(job, self.acc_speed_done)
        return "break"

    def acc_speed_progress(self, ok, payload):                 # thread اصلی: نمایش لحظه‌ای
        name, arrow, mbps = payload
        st = self._test_stat
        if self._test_busy and st.get("kind") == "speed" and not self._test_cancel.is_set():
            self.tun_status.config(text=f"Speed {st['done'] + 1}/{st['n']}  {name}  {arrow} {mbps:.1f} Mbps   (OK {st['ok']} · Failed {st['bad']})")

    def acc_speed_result(self, ok, payload):
        aid, name, good, val = payload
        if isinstance(val, TestCancelled):
            return
        st = self._test_stat
        with self.tstore.lock:
            a = self.tstore.get_account(aid)
            if a is not None:
                if good:
                    a["speed_down"] = round(val["down"], 1)
                    a["speed_up"] = round(val["up"], 1) if val.get("up") else None
                else:
                    a["speed_down"] = a["speed_up"] = None
        if not good:
            label, detail = self.fail_info(aid, val)
            st["err"] = f"{name}: {label}"
            self.log(f"speed test failed ({name}): {detail}")
        st["done"] = st.get("done", 0) + 1
        st["ok" if good else "bad"] = st.get("ok" if good else "bad", 0) + 1
        self.test_bar["value"] = st["done"]
        if not getattr(self, "_acc_refresh_pending", False):
            self._acc_refresh_pending = True
            self.after(self._acc_gap, self._acc_refresh_later)

    def acc_speed_done(self, ok, res):
        self._test_busy = False
        self.psiphon_test_release()
        self.test_cancel_btn.state(["disabled"])
        self.acc_progress_sync()
        self._tcore_last = time.time()
        self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
        st = self._test_stat
        if not ok:
            self.log(f"speed test failed: {type(res).__name__}: {mask_secret(str(res))}")
            self.test_bar["value"] = 0
            self.tstore.save()
            self.acc_done(fa_text('Speed test did not run'), save=False)
            messagebox.showerror("Speed test", mask_secret(str(res)), parent=self)
            return
        cancelled = self._test_cancel.is_set() and st.get("done", 0) < st.get("n", 0)
        with self.tstore.lock:
            fast = [a for a in self.acc_scope("view") if (a.get("speed_down") or 0) > 0]
            best = max(fast, key=lambda a: a["speed_down"]) if fast else None
        tail = f" · best ↓ {best['speed_down']} Mbps ({best['name']})" if best else ""
        err = f" · last error: {st['err']}" if st.get("err") else ""
        self.acc_done(f"{'Cancelled' if cancelled else 'Done'}: Speed {st['done']}/{st['n']} · OK {st['ok']} · Failed {st['bad']}{tail}{err}")

    # ---------- 7.7: Info test ----------
    def acc_info(self, scope):
        """یکی‌یکی (سلکتور proxy-select مشترکه و APIها محدودیت نرخ دارن)."""
        if self._test_busy:
            self.tun_status.config(text=fa_text('A test is already running (press Cancel or wait)'))
            return "break"
        targets = [{"id": a["id"], "name": a["name"], "ps": a["protocol"] == "psiphon"} for a in self.acc_scope(scope)]
        targets.sort(key=lambda t: t["ps"])
        if not targets:
            self.tun_status.config(text=fa_text('No account selected for testing'))
            return "break"
        url, check_dns = self.test_cfg("info_url"), bool(self.test_cfg("info_dns"))
        self._test_busy = True
        self._test_cancel.clear()
        self._test_stat = {"kind": "info", "n": len(targets), "done": 0, "ok": 0, "bad": 0, "err": ""}
        self.test_bar.config(maximum=len(targets), value=0)
        self.test_cancel_btn.state(["!disabled"])
        self.acc_progress_sync()
        self.tun_status.config(text=f"Info 0/{len(targets)} ...")

        def job():
            tags, skipped, clash = self.test_core_ready()
            port = self.tcore.session["mixed_port"]

            def one(t):
                nonlocal tags, skipped, clash, port
                if t["ps"]:
                    tags, skipped, clash = self.test_core_ready(need=[t["id"]])
                    port = self.tcore.session["mixed_port"]
                tag = tags.get(t["id"])
                if not tag:
                    raise UnsupportedAccount(skipped.get(t["id"], "unsupported"))
                with self._sel_lock:
                    clash.select("proxy-select", tag)
                    return info_lookup(port, url, check_dns, self._test_cancel)

            def res(t, ok, val):
                self._bgq.put((self.acc_info_result, (True, (t["id"], t["name"], ok, val))))
            return run_parallel(targets, one, 1, self._test_cancel, res)
        self.run_bg(job, self.acc_info_done)
        return "break"

    def acc_info_result(self, ok, payload):                   # thread اصلی
        aid, name, good, val = payload
        if isinstance(val, TestCancelled):
            return
        st = self._test_stat
        info = val if good else {}
        with self.tstore.lock:
            a = self.tstore.get_account(aid)
            if a is not None:
                a.update(exit_ip=info.get("ip", ""), country=info.get("country", ""),
                         isp=info.get("isp", ""), dns_info=info.get("dns_info", ""))
                cc = str(info.get("country", "")).upper()
                if good and cc in COUNTRIES and (a.get("geo") or {}).get("src") != "manual":
                    a["geo"] = {"cc": cc, "lat": info.get("lat"), "lon": info.get("lon"), "src": "exit", "ts": int(time.time())}
        if not good:
            label, detail = self.fail_info(aid, val)
            st["err"] = f"{name}: {label}"
            self.log(f"info test failed ({name}): {detail}")
        st["done"] += 1
        st["ok" if good else "bad"] += 1
        self.test_bar["value"] = st["done"]
        self.tun_status.config(text=f"Info {st['done']}/{st['n']}   OK {st['ok']} · Failed {st['bad']}")
        if not getattr(self, "_acc_refresh_pending", False):
            self._acc_refresh_pending = True
            self.after(self._acc_gap, self._acc_refresh_later)

    def acc_info_done(self, ok, res):
        self._test_busy = False
        self.psiphon_test_release()
        self.test_cancel_btn.state(["disabled"])
        self.acc_progress_sync()
        self._tcore_last = time.time()
        self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
        st = self._test_stat
        if not ok:
            self.log(f"info test failed: {type(res).__name__}: {mask_secret(str(res))}")
            self.test_bar["value"] = 0
            self.tstore.save()
            self.acc_done(fa_text('Info test did not run'), save=False)
            messagebox.showerror("Info test", mask_secret(str(res)), parent=self)
            return
        cancelled = self._test_cancel.is_set() and st["done"] < st["n"]
        err = f" · last error: {st['err']}" if st.get("err") else ""
        self.acc_done(f"{'Cancelled' if cancelled else 'Done'}: Info {st['done']}/{st['n']} · OK {st['ok']} · Failed {st['bad']}{err}")

    def acc_sort_speed(self):
        self.settings["acc_sort"] = ["speed", True]
        self.save_soon()
        self.acc_refresh()

    FA_UI.setdefault(" · not tested (test core restarted) {0}", " · تست‌نشده (هسته‌ی تست دوباره راه افتاد) {0}")

    def test_core_ready(self, keep=False, extra_chains=None, need=()):
        """thread پس‌زمینه: هسته‌ی جداگانه‌ی تست (کانفیگ test: همه‌ی اکانت‌ها، بدون TUN/Admin) رو بالا میاره.
        -> (tags {id: tag}, skipped {id: علت}, ClashApi). هسته‌ی زنده‌ی تونل دست‌نخورده می‌مونه."""
        if self.tcore is None:
            self.tcore = CoreManager(log=self.log, jobtr=getattr(self, "jobtr", None), cfg=self.core_cfg)
        tc = self.tcore
        # سایفون فقط برای اکانت‌های خواسته‌شده (need) و حلقه‌ی اول زنجیره‌های موقت
        ps_ids = set(need) | {c["hops"][0] for c in extra_chains or () if c.get("hops")}
        with tc.op_lock:
            def build(sess):
                with self.tstore.lock:
                    data = self.tstore.data
                    if extra_chains:                    # زنجیره‌های موقت «تست از طریق زنجیره»؛ ذخیره نمی‌شوند
                        data = dict(data, chains=list(data.get("chains") or []) + list(extra_chains))
                    return build_singbox_config(data, "test", sess, None,
                                                {"cfg_dir": CFG_DIR, "log_level": "warn", "psiphon_ids": ps_ids,
                                                 "openvpn_ids": set(need)})
            sess = tc.session if (tc.running() and tc.session) else tc.new_session()
            cfg, info = build(sess)
            key = json.dumps(cfg, sort_keys=True)
            if not (tc.running() and key == self._tcore_key):
                # keep = دانلود اشتراک وسط تست: هسته‌ی در حال اجرا ری‌استارت نشود وگرنه بقیه‌ی تست‌ها می‌شکند
                if keep and self._test_busy and tc.running() and self._tcore_info:
                    return self._tcore_info["tags"], self._tcore_info["skipped"], tc.clash
                if tc.running():                                  # اکانت‌ها عوض شدن: ری‌استارت با پورت تازه
                    tc.stop()
                    sess = tc.new_session()
                    cfg, info = build(sess)
                    key = json.dumps(cfg, sort_keys=True)
                path = write_config_files(CFG_DIR, "probe.json", cfg, info)
                self._tcore_key = None
                tc.start(path, sess)
                self._tcore_key = key
                self._tcore_info = info
            return info["tags"], info["skipped"], tc.clash

    _tcore_info = None

    def psiphon_test_release(self):
        """پایان تست: هسته‌ی تستِ دارای Psiphon بسته شود تا اتصال متوقف‌شده برگردد."""
        tc = self.tcore
        if tc is None or tc.psiphon is None or not tc.psiphon.items:
            return

        def job():
            with tc.op_lock:
                if not self._test_busy:
                    tc.stop()
        self.run_bg(job)

    def tcore_idle_check(self):
        tc = self.tcore
        if not tc or not tc.running():
            return
        if self._test_busy or time.time() - self._tcore_last < int(self.test_cfg("test_core_idle_s")):
            self.after(10000, self.tcore_idle_check)
            return
        self.run_bg(tc.stop)

    def acc_sort_delay(self):
        self.settings["acc_sort"] = ["delay", False]
        self.save_soon()
        self.acc_refresh()

    def acc_select_fastest(self):
        best = fastest_account(self.acc_selected(True))
        if not best:
            self.tun_status.config(text=fa_text('No successful test result yet'))
            return
        self.acc_reveal([best["id"]])
        self.acc_tree.selection_set([best["id"]])
        self.acc_tree.see(best["id"])
        self.tun_status.config(text=f"Fastest: {best['name']} ({best['delay_ms']} ms)")

    def acc_remove_dead(self):
        dead = [a for a in map(self.tstore.get_account, self.acc_visible()) if a and is_dead(a)]      # فقط دیده‌شده‌ها
        if not dead:
            self.tun_status.config(text=fa_text('There is no dead (Timeout) account in the current list'))
            return
        ids = [a["id"] for a in dead]
        msg = fa_text('Delete {0} Timeout/Dead accounts? (shown rows only)').format(len(ids))
        used = [it["name"] for it in self.items if it.get("tunnel") in ids]
        if used:
            msg += fa_text('\nThese programs use them: ') + fa_text(', ').join(used[:8])
        if messagebox.askyesno("Remove dead", msg, parent=self):
            self.acc_done(f"Removed {self.tstore.remove_accounts(ids)} dead")

    def acc_test_settings(self):
        dlg = tk.Toplevel(self)
        dlg.title("Test settings")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)
        fields = (("test_url", "Real delay URL (https://)"), ("test_timeout_ms", "Real delay timeout (ms)"),
                  ("test_concurrency", "Concurrent tests"), ("tcp_timeout_ms", "TCP ping timeout (ms)"),
                  ("test_core_idle_s", "Stop test core after idle (s)"),
                  ("speed_url", "Speed test download URL"), ("speed_max_s", "Speed test max seconds"),
                  ("speed_max_mb", "Speed test max download (MB)"), ("speed_upload", "Also test upload (slower)"),
                  ("speed_up_url", "Upload URL (POST)"), ("speed_up_mb", "Upload size (MB)"),
                  ("info_url", "Info (IP/country) API URL"), ("info_dns", "Info: also check exit DNS"),
                  ("ovpn_max_live", "VPN Gate: simultaneous connections (1 to 10)"))      # SZ2: از منوی Add به این‌جا آمد
        FA_UI.setdefault("VPN Gate: simultaneous connections (1 to 10)", "وی‌پی‌ان گیت: تعداد اتصال هم‌زمان (۱ تا ۱۰)")
        vs = {}
        for r, (k, lab) in enumerate(fields):
            ttk.Label(frm, text=lab).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
            if k in ("speed_upload", "info_dns"):
                vs[k] = tk.BooleanVar(value=bool(self.test_cfg(k)))
                ttk.Checkbutton(frm, variable=vs[k]).grid(row=r, column=1, sticky="w", pady=3)
                continue
            vs[k] = tk.StringVar(value=str(ovpn_limit(self.tstore.data) if k == "ovpn_max_live" else self.test_cfg(k)))
            EditEntry(frm, vs[k], width=44 if k.endswith("url") else 12).grid(row=r, column=1, sticky="ew", pady=3)
        ttk.Label(frm, foreground="#666666", wraplength=420, justify="left",
                  text=fa_text('URL must be https:// and the server must also answer HEAD (like generate_204).')).grid(
            row=len(fields), column=0, columnspan=2, sticky="w", pady=(6, 0))

        def ok():
            out = {"test_url": vs["test_url"].get().strip()}
            if not out["test_url"].lower().startswith("https://"):
                messagebox.showerror("Test settings", fa_text('URL must start with https://.'), parent=dlg)
                return
            for k, lo, hi in (("test_timeout_ms", 500, 60000), ("test_concurrency", 1, 64),
                              ("tcp_timeout_ms", 200, 30000), ("test_core_idle_s", 10, 3600),
                              ("speed_max_s", 2, 120), ("speed_max_mb", 1, 2000), ("speed_up_mb", 1, 200),
                              ("ovpn_max_live", 1, 10)):
                try:
                    out[k] = int(vs[k].get())
                    if not lo <= out[k] <= hi:
                        raise ValueError
                except ValueError:
                    messagebox.showerror("Test settings", fa_text('{0}: a number from {1} to {2}').format(k, lo, hi), parent=dlg)
                    return
            for k in ("speed_url", "speed_up_url", "info_url"):
                u = vs[k].get().strip()
                if u and not u.lower().startswith(("http://", "https://")):
                    messagebox.showerror("Test settings", fa_text('{0}: must start with http:// or https://.').format(k), parent=dlg)
                    return
                out[k] = u
            out["speed_upload"] = bool(vs["speed_upload"].get())
            out["info_dns"] = bool(vs["info_dns"].get())
            if out["ovpn_max_live"] != ovpn_limit(self.tstore.data):
                self._tcfg = None                       # کانفیگ بعدی با سقف تازه
            with self.tstore.lock:
                self.tstore.data.setdefault("settings", {}).update(out)
            self.tstore.save()
            dlg.destroy()
        bf = ttk.Frame(frm)
        bf.grid(row=len(fields) + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.bind("<Return>", lambda e: ok())
        self._center(dlg, 520)

