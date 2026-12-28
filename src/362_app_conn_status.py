    # ---------- U27: نشانگر اتصال (شکل + رنگ) کنار دکمه‌ی Mini و کنار سرعت‌سنج Mini ----------
    # دوشاخه‌ی سبز = سالم | زرد = هشدار | سیم پاره = قطع/تونل به اینترنت نمی‌رسد | خاکستری = تونل خاموش (تصویرها: 198)
    # علامت و رنگ CONN_STYLE هنوز برای متن‌ها استفاده می‌شود.
    CONN_STYLE = {"ok": ("\u25cf", "#2ea44f"), "warn": ("\u25b2", "#d29922"),
                  "bad": ("\u2716", "#e25555"), "off": ("\u25cb", "#8b949e")}
    CONN_EVERY_MS = 12000

    def conn_state(self):
        return getattr(self, "_conn", None) or {"state": "off", "msg": fa_text('Checking the connection...'), "detail": ""}

    def conn_tick(self):
        """هر ~12 ثانیه یک بررسی سبک در thread پس‌زمینه (UI را نمی‌بندد)."""
        try:
            health_apply(self.tstore.data.get("settings"))          # L3: آستانه‌های سلامت
            self.conn_probe_start()
        except Exception as e:
            self.log(f"conn: tick error: {type(e).__name__}: {e}")
        self.after(self.CONN_EVERY_MS, self.conn_tick)

    @staticmethod
    def conn_probe(port, refs, clash):
        """thread پس‌زمینه، بدون دست زدن به Tk. -> {net, tun, bad, nref}
        net = اینترنت مستقیم (چند مقصد)؛ tun = تونل به اینترنت می‌رسد؟ (None = هسته خاموش)؛
        bad = اسم اکانت‌هایی که برنامه‌های تونل‌شده از آن‌ها رد می‌شوند ولی Delay نمی‌دهند."""
        def tcp(host, p, t=3.0):
            try:
                with socket.create_connection((host, p), timeout=t):
                    return True
            except OSError:
                return False
        net = any(tcp(h, p) for h, p in (("www.msftconnecttest.com", 80), ("8.8.8.8", 443), ("1.1.1.1", 443)))
        res = {"net": net, "tun": None, "bad": [], "bad_tags": [], "nref": len(refs), "ms": {}}
        if not port:
            return res
        if refs:
            for tag, name in refs.items():
                for url in ("https://www.gstatic.com/generate_204", "https://cp.cloudflare.com/generate_204"):
                    try:
                        ms = clash.delay(tag, url=url, timeout_ms=8000)
                        if ms > 0:
                            res["ms"][tag] = ms
                            break
                    except Exception:
                        pass
                else:                       # هر دو مقصد ناموفق
                    res["bad"].append(name)
                    res["bad_tags"].append(tag)
            res["tun"] = not res["bad"]
        else:
            import urllib.request as _ur
            purl = f"http://127.0.0.1:{port}"
            op = _ur.build_opener(_ur.ProxyHandler({"http": purl, "https": purl}))
            res["tun"] = False
            for url in ("http://www.gstatic.com/generate_204", "http://cp.cloudflare.com/generate_204"):
                try:
                    with op.open(url, timeout=8) as r:
                        res["tun"] = r.status in (200, 204)
                except Exception:
                    continue
                if res["tun"]:
                    break
        return res

    def conn_probe_start(self):
        if getattr(self, "_conn_busy", False):
            return
        running = bool(self.core.running())
        sess = getattr(self.core, "session", None) or {}
        port = int(sess.get("mixed_port") or 0) if running else 0
        ld = bool(self.settings.get("lockdown"))
        names = {a["id"]: (a.get("name") or a.get("address") or "?") for a in self.tstore.data.get("accounts", [])}
        names.update({chain_ref(c): c.get("name") or "Chain"
                      for c in self.tstore.data.get("chains") or [] if isinstance(c, dict) and c.get("id")})
        refs = {}
        for _iid, ref in list(self.tunnel_live.items()):         # اکانت‌های واقعا استفاده‌شده (گروه Auto جدا تست نمی‌شود)
            if ref == "manual":
                refs["manual"] = "Manual proxy"
            elif not str(ref).startswith(GROUP_PREFIX):
                refs[ref if str(ref).startswith(CHAIN_PREFIX) else "acct-" + ref] = names.get(ref, "?")   # تگ زنجیره = خود شناسه
        clash = self.core.clash if running else None
        used = [tag[5:] for tag in refs if tag.startswith("acct-")]
        if running and not refs:
            used = [self.tstore.data.get("default_account") or ""]
        self._conn_busy = True

        def done(ok, res):
            self._conn_busy = False
            if not ok:
                self.log(f"conn: probe failed: {type(res).__name__}: {str(res)[:100]}")
                return
            res["health"] = self.conn_health(used) if running else ""
            self._chain_ms = {t: res["ms"].get(t, 0) for t in refs if t.startswith(CHAIN_PREFIX)}
            self.conn_set(running, ld, res)
        self.run_bg(lambda: self.conn_probe(port, refs, clash), done)

    def conn_health(self, ids):
        """L3: دلیل ساده‌ی مشکل سلامت اکانت‌های در حال استفاده ("" = مشکلی نیست؛ بدون IP، R6)."""
        out = []
        try:
            ip, mask = self.health_real()
            for aid in ids:
                a = self.tstore.get_account(aid)
                if not a:
                    continue
                level, _short, why = account_health(a, ip, mask)
                if level in ("bad", "warn"):
                    out.append(f"{a.get('name') or '?'}: {health_why_text(why)}")
        except Exception as e:
            self.log(f"conn: health error: {type(e).__name__}")
        return (fa_text(', ') if get_lang() == "fa" else ", ").join(out[:2])

    def conn_set(self, running, ld, res):
        net, tun, bad, nref = res["net"], res["tun"], res["bad"], res["nref"]
        names = (fa_text(', ') if get_lang() == "fa" else ", ").join(bad[:3])
        detail = ""
        why = "ok"                                                  # Y5: کد وضعیت برای fix_actions (365)؛ نه مقایسه‌ی متن پیام
        if not running:
            if net:
                st, msg, why = "off", fa_text("Tunnel is off; direct internet works"), "idle"
            else:
                st, msg, why = "bad", fa_text("Internet is down"), "net_off"
                if ld:
                    detail = fa_text("Lockdown is on and the core is off; Tools > Lockdown > Restore internet")
        elif tun is False or (bad and len(bad) >= max(1, nref)):
            st, msg, why = "bad", fa_text("The tunnel cannot reach the internet"), "tun_bad"
            detail = ((fa_text("Account: {names}").format(names=names) if bad else fa_text("The connection test through the tunnel failed"))
                      + (fa_text("; direct internet is down too") if not net else ""))
        elif bad:
            st, msg, detail, why = "warn", fa_text("The account of some programs is not responding"), names, "acct_bad"
        elif not net:
            st, msg, why = "warn", fa_text("Direct internet is down; tunnel works"), "net_direct_down"
        else:
            st, msg = "ok", fa_text("Connection is healthy")
        health = res.get("health")
        if health:                                                  # L3: دلیل سلامت در نشانگر
            if st == "ok":
                st, msg, detail, why = "warn", fa_text("The account in use has a health problem"), health, "acct_health"
            else:
                detail = (detail + (fa_text('; ') if get_lang() == "fa" else "; ") if detail else "") + health
        old = getattr(self, "_conn", None)
        # یک شکست تنها آیکون سالم را قرمز نمی‌کند: چند ثانیه بعد دوباره تست می‌شود
        self._conn_fails = getattr(self, "_conn_fails", 0) + 1 if why == "tun_bad" else 0
        if self._conn_fails == 1 and old and old["why"] not in ("tun_bad", "idle", "net_off"):
            self.after(3000, self.conn_probe_start)
            return
        self._conn = {"state": st, "msg": msg, "detail": detail, "why": why, "t": time.time(),
                      "bad_tags": list(res.get("bad_tags") or [])}
        if not old or old["state"] != st or old["msg"] != msg:
            self.log(f"conn: {st} - {msg}" + (f" ({detail})" if detail else ""))
        self.conn_apply()

    def conn_apply(self):
        """هر دو نشانگر (پنجره‌ی اصلی و Mini) را از آخرین وضعیت به‌روز می‌کند (N6: دایره‌ی تپنده)."""
        self.conn_draw_all()
        if not getattr(self, "_beat_on", False):
            self._beat_on = True
            self.conn_beat()
        self.connect_sync()                                        # Y4: برچسب دکمه‌ی Connect هم هماهنگ شود
        self.status_line_sync()                                    # N14 (373)

    def conn_beat(self):
        """تنها تایمر تپش؛ وقتی Effects خاموش یا نشانگر دیده نمی‌شود کند می‌شود (CPU کم)."""
        wait = 500
        try:
            if self.conn_draw_all() and self.settings.get("effects", "on") != "off":
                wait = 60
        except Exception as e:
            self.log(f"conn: beat error: {type(e).__name__}: {e}")
        self.after(wait, self.conn_beat)

    @staticmethod
    def beat_shape(state, t):
        """-> (اندازه 0..1، لرزش افقی). ok/warn = تپش آرام و منظم؛ bad/off = تند و نامنظم."""
        def bump(x, at, width):
            d = abs(x - at) / width
            return 1.0 - d * d if d < 1 else 0.0
        if state in ("ok", "warn"):
            x = t % 1.6
            return 0.72 + 0.28 * max(bump(x, 0.15, 0.15), 0.6 * bump(x, 0.45, 0.15)), 0.0
        x = t % 2.1
        k = max(bump(x, a, 0.11) for a in (0.11, 0.36, 0.95, 1.17, 1.42))
        return 0.62 + 0.38 * k, (1.0 if int(t * 16) % 2 else -1.0) * k

    def conn_draw_all(self):
        """-> True اگر دست‌کم یک نشانگر روی صفحه دیده می‌شود."""
        state = self.conn_state()["state"]
        live = self.settings.get("effects", "on") != "off"
        k, jit = self.beat_shape(state, time.monotonic()) if live else (0.9, 0.0)
        seen = False
        for name in ("conn_lbl", "mini_conn_lbl"):
            w = getattr(self, name, None)
            try:
                if w is None or not w.winfo_exists():
                    continue
                c = self.conn_canvas(w)
                if c is not w:                                      # نوار Mini خودش Canvas است و Label زیرین ندارد
                    bg = str(ttk.Style().lookup(str(w.cget("style")) or "TLabel", "background") or w.winfo_toplevel().cget("bg"))
                    if getattr(c, "_bg", None) != bg:               # فقط هنگام تغییر؛ تنظیم مدام = رسم دوباره‌ی Label روی تصویر
                        c._bg = bg
                        c.configure(bg=bg)
                self.conn_draw(c, state, k, jit)
                seen = seen or bool(w.winfo_viewable())
            except tk.TclError:
                pass
        return seen

    def conn_canvas(self, w):
        if isinstance(w, tk.Canvas):
            return w
        c = getattr(w, "_beat", None)
        if c is None or not c.winfo_exists():
            size = int(round(44 * max(1.0, w.winfo_fpixels("1i") / 96.0)))        # U8: دو برابر
            w._blank = tk.PhotoImage(master=w, width=size, height=size)          # جای دقیق Canvas داخل برچسب
            w.configure(text="", image=w._blank, width="", anchor="center")
            c = tk.Canvas(w, width=size, height=size, highlightthickness=0, bd=0, cursor="hand2")
            c.place(relx=0.5, rely=0.5, anchor="center")
            c.bindtags((str(w),) + c.bindtags())                  # کلیک و tooltip همان برچسب
            c._size, w._beat = size, c
        return c

    def conn_draw(self, c, state, k, jit):
        size = c._size
        width, height = c.winfo_width(), c.winfo_height()
        x = (width if width > 1 else size) / 2.0 + jit
        y = (height if height > 1 else size) / 2.0
        small, big = (54, 60) if size >= 60 else (36, 40)          # تپش = جابه‌جایی بین دو اندازه‌ی آماده (بدون زوم)
        name = f"{state}{big if k >= 0.86 else small}"
        if not c.find_withtag("beat"):                              # یک آیتم ثابت؛ بدون پاک و ساخت مدام
            c.create_image(x, y, image=self.conn_img(c, name), tags="beat")
            c._shown = (name, x, y)
        elif c._shown != (name, x, y):
            c.coords("beat", x, y)
            c.itemconfigure("beat", image=self.conn_img(c, name))
            c._shown = (name, x, y)

    def conn_img(self, c, name):
        """تصویر نشانگر در اندازه‌ی واقعی؛ اگر 198 قدیمی باشد همان زوم دو برابر قبلی."""
        if name in IMG_DATA:
            return img_asset(c, name)
        cache = self.__dict__.setdefault("_conn_imgs", {})
        img = cache.get(name)
        if img is None:
            state = name.rstrip("0123456789")
            img = cache[name] = img_asset(c, f"{state}{int(name[len(state):]) // 2}").zoom(2)
        return img

    def conn_click(self, mini=False):
        bad = self.conn_state()["state"] in ("bad", "warn")
        self.active_retest(mini)                                  # کلیک = پینگ و Delay اکانت فعال + بررسی دوباره
        if bad:                                                   # Y5: مشکل = جمله + دکمه‌های «رفعش کن»
            return self.fix_dialog()

    def retest_say(self, text, mini, secs=8):
        if mini and self.mini_active():
            self.mini_toast(text)
        else:
            self.flash(text, secs)

    def active_retest(self, mini=False):
        """کلیک روی نمودار/گیج/پرچم/دوشاخه (عادی و Mini): TCP ping و Real delay اکانت فعال، بعد تست دوباره‌ی اتصال.
        اکانت فعال = اکانت‌های در حال استفاده؛ اگر نبود، اکانت پیش‌فرض."""
        if getattr(self, "_retest_busy", False):
            return
        running = bool(self.core.running() and getattr(self.core, "clash", None))
        targets = list(self.active_delay_targets()) if running else []
        for ref in sorted({str(r) for r in self.tunnel_live.values() if str(r).startswith(CHAIN_PREFIX)}):
            targets.append((ref, None))
        default = self.tstore.data.get("default_account") or ""
        if not targets and default:
            targets = [(default if default.startswith((GROUP_PREFIX, CHAIN_PREFIX)) else "acct-" + default, default)]
        rows = []
        for tag, aid in targets[:5]:
            a = self.tstore.get_account(aid) if aid else None
            name = (a.get("name") or a.get("address") or "?") if a else fa_text("Group")
            udp = a and str(a.get("protocol") or "").lower() in ("hysteria2", "tuic", "wireguard")
            addr = (a.get("address"), a.get("port")) if a and not udp else None
            rows.append((tag, aid if a else None, name, addr))
        if not rows:
            self.conn_probe_start()
            return self.retest_say(fa_text("No active account to test"), mini)
        clash = self.core.clash if running else None
        self._retest_busy = True
        self.retest_say(fa_text("Testing the active account..."), mini, 30)

        def job():
            try:
                known = set((clash.proxies() or {}).get("proxies") or {}) if clash else set()
            except CoreError:
                known = set()
            out = []
            for tag, aid, name, addr in rows:
                ping = ms = None                       # None = قابل اندازه‌گیری نبود؛ 0 = ناموفق
                if addr and addr[0] and addr[1]:
                    try:
                        ping = tcp_ping(*addr)
                    except (OSError, ValueError):
                        ping = 0
                if clash and (not known or tag in known):
                    try:
                        ms = max(0, int(clash.delay(tag) or 0))
                    except CoreError:
                        ms = 0
                out.append((aid, name, ping, ms))
            return out

        def show(v):
            return "-" if v is None else ("Timeout" if not v else f"{v} ms")

        def done(ok, res):
            self._retest_busy = False
            if not ok:
                self.log(f"retest: error {type(res).__name__}")
                return self.retest_say(fa_text("The test failed"), mini)
            lines = []
            with self.tstore.lock:
                for aid, name, ping, ms in res:
                    a = self.tstore.get_account(aid) if aid else None
                    if a:
                        if ping is not None:
                            apply_test_result(a, "tcp", ping)
                        if ms is not None:
                            apply_test_result(a, "real", ms)
                            if ms:
                                self.acc_msg.pop(aid, None)
                            else:
                                self.acc_msg[aid] = "Timeout"
                    lines.append(fa_text("{0}: ping {1}, delay {2}").format(name, show(ping), show(ms)))
            self.tstore.save()
            self.log("retest: " + ", ".join(f"ping={show(p)} delay={show(m)}" for _a, _n, p, m in res))
            self.acc_refresh()
            self.retest_say(" | ".join(lines), mini)
            self.conn_probe_start()                    # تست دوباره‌ی اتصال و به‌روزشدن نشانگر
        self.run_bg(job, done)

    FA_UI.setdefault("Testing the active account...", "در حال تست اکانت فعال...")
    FA_UI.setdefault("No active account to test", "اکانت فعالی برای تست نیست")
    FA_UI.setdefault("The test failed", "تست انجام نشد")
    FA_UI.setdefault("{0}: ping {1}, delay {2}", "{0}: پینگ {1}، دیلی {2}")
    FA_UI.setdefault("Group", "گروه")
