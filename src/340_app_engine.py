    # ---------- هسته‌ی sing-box (فاز 4) ----------
    def core_cfg(self, key):
        with self.tstore.lock:
            return (self.tstore.data.get("core") or {}).get(key, CORE_DEFAULTS.get(key))

    def core_cfg_set(self, **kw):
        with self.tstore.lock:
            self.tstore.data.setdefault("core", {}).update(kw)
        self.tstore.save()

    def init_core(self):
        self.core = CoreManager(log=self.log, jobtr=getattr(self, "jobtr", None), cfg=self.core_cfg, fixed_ports=True)
        self.tunnel_live, self._tcfg = {}, None          # iid -> اکانت؛ آخرین کانفیگ اعمال‌شده
        self.tcore, self._tcore_key, self._tcore_last = None, None, 0.0     # 7.5: هسته‌ی جداگانه‌ی تست (بدون TUN)
        self._test_busy, self._test_cancel, self._test_stat = False, threading.Event(), {}
        self.acc_msg = {}                                # id -> علت کوتاه شکست آخرین تست (فقط حافظه)
        self.after(1500, self.killswitch_release)        # قانون‌های جامونده از اجرای قبلی
        bundled = os.path.join(getattr(sys, "_MEIPASS", ""), "core.zip")
        if getattr(sys, "frozen", False) and os.path.isfile(bundled) and not self.core.installed():
            def unpack(core=self.core):                  # 11.7: هسته‌ی داخل exe، بدون دانلود
                try:
                    want = CORE_PINNED_SHA256.get(f"{CORE_PINNED_VERSION}-windows-{core_arch()}")
                    if want and sha256_file(bundled) != want:
                        raise CoreError("bundled core.zip sha256 mismatch")
                    core.install(bundled)
                except Exception as e:
                    self._bgq.put((self.log, (f"bundled core install failed: {e}",)))
            self._core_unpack = threading.Thread(target=unpack, daemon=True)      # V9: تا پایان استخراج، پیام «هسته نیست» نده
            self._core_unpack.start()

        def done(ok, res):
            if not ok:
                self.log(f"core: orphan cleanup failed: {res}")
            elif res:
                self.log(f"core: orphan cleanup closed {res} process(es)")
        self.run_bg(self.core.cleanup_orphans, done)        # 4.6: پروسه‌ی یتیم sing-box مدیر قبلی
        xzip = os.path.join(getattr(sys, "_MEIPASS", ""), "xray.zip")
        if getattr(sys, "frozen", False) and os.path.isfile(xzip) and not os.path.isfile(xray_exe_path()):
            def unpack_xray():                           # فاز XR: Xray داخل exe
                try:
                    want = XRAY_PINNED_SHA256.get(f"{XRAY_PINNED_VERSION}-windows-{core_arch()}")
                    if want and sha256_file(xzip) != want:
                        raise CoreError("bundled xray.zip sha256 mismatch")
                    XrayManager(log=self.log).install(xzip)
                except Exception as e:
                    self._bgq.put((self.log, (f"bundled xray install failed: {e}",)))
            threading.Thread(target=unpack_xray, daemon=True).start()
        self.after(4000, self.core_upgrade_check)
        self.after(30000, self.storage_auto)                # ST10
        self.after(1000, self._core_watch)
        self.busy_start()                                   # ساعت شنی «صبر کن» (158a/376)
        self.after(3000, self.sysproxy_watch)               # P6: System proxy ویندوز (اعمال/پاک‌کردن با وضعیت هسته)
        self.traffic = TrafficCollector(self.core, StatsStore(os.path.join(SM_DIR, "stats.db")), log=self.log)
        self.traffic.start()                              # 9N/N1: شمارش ترافیک به تفکیک برنامه

    def core_upgrade_check(self):
        """فاز XR 2.2: sing-box نصب‌شده قدیمی‌تر از pin -> فقط با تایید کاربر آپدیت (یک بار در هر اجرا)."""
        def done(ok, ver):
            if not ok or not ver or not version_newer(CORE_PINNED_VERSION, ver):
                return
            self.log(f"core: installed sing-box {ver} is older than {CORE_PINNED_VERSION}")
            if not messagebox.askyesno("Core", fa_text('The installed tunnel core ({0}) is old and may fail to connect to newer servers. Update it to {1} now?').format(ver, CORE_PINNED_VERSION), parent=self):
                return
            bundled = os.path.join(getattr(sys, "_MEIPASS", ""), "core.zip")
            want = CORE_PINNED_SHA256.get(f"{CORE_PINNED_VERSION}-windows-{core_arch()}")
            if getattr(sys, "frozen", False) and os.path.isfile(bundled) and want and sha256_file(bundled) == want and not self.core.running():
                def installed(ok2, res):
                    self.log(f"core: update {'OK ' + str(res) if ok2 else 'failed: ' + str(res)}")
                    if not ok2:
                        self.core_dialog()
                self.run_bg(lambda: self.core.install(bundled), installed)
            else:
                self.core_dialog(auto_download=True)
        self.run_bg(self.core.version, done)

    def _core_watch(self):
        """هر ثانیه: اگه هسته ناگهان مرده باشه -> kill-switch (فاز 6.6) + auto-restart با backoff."""
        try:
            if self.core.poll() == "crashed":
                self.core_on_crash()
        except Exception as e:
            self.log(f"core watch error: {type(e).__name__}: {e}")
        self.after(1000, self._core_watch)

    def core_on_crash(self):
        self.tray_notify("notify_tunnel", "Tunnel", fa_text('The tunnel core stopped unexpectedly.'))
        ks = getattr(self, "killswitch_engage", None)       # فاز 6.6 این متد رو می‌سازه
        if ks:
            try:
                ks()
            except Exception as e:
                self.log(f"kill-switch error: {type(e).__name__}: {e}")
        if self.lockdown_on():
            # بدون سقف: تا هسته برنگرده هیچ برنامه‌ای اینترنت نداره (هیچ مسیر direct نیست)
            now = time.time()
            if now - getattr(self, "_ld_crash_at", 0) > 60:
                self._ld_tries = 0
            delay = (1, 2, 5, 10)[min(self._ld_tries, 3)]
            self._ld_tries, self._ld_crash_at = self._ld_tries + 1, now
            self.log(f"lockdown: core down, restart in {delay}s (no internet until it is back)")
            self.after(delay * 1000, self._core_auto_restart)
            return
        if self.core.may_restart():
            delay = self.core.backoff_s()
            self.core.note_restart()
            self.log(f"core: auto-restart in {delay}s (attempt {len(self.core.restarts)})")
            self.after(int(delay * 1000), self._core_auto_restart)
        else:
            self.core.state = "failed"
            self.log("core: auto-restart is off or the limit was reached; the core stays down")

    def _core_auto_restart(self):
        if self.core.state != "crashed":       # کاربر خودش Stop/Start کرده
            return

        def done(ok, res):
            if ok:
                self.log("core: auto-restart OK")
                rel = getattr(self, "killswitch_release", None)
                if rel:
                    try:
                        rel()
                    except Exception as e:
                        self.log(f"kill-switch release error: {type(e).__name__}: {e}")
            else:
                self.log(f"core: auto-restart failed: {res}")
                self.core.state = "crashed"
                self.core_on_crash()           # دوباره با backoff بزرگ‌تر؛ سقف داره
        self.run_bg(self.core.restart, done)

    def _bg_poll(self):
        try:
            while True:
                cb, res = self._bgq.get_nowait()
                if cb:
                    try:
                        cb(*res)
                    except Exception as e:
                        self.log(f"bg callback error: {type(e).__name__}: {e}")
        except queue.Empty:
            pass
        self.after(150, self._bg_poll)

    def tunnel_import_text(self, text, mode="skip"):
        """-> (added, skipped, replaced, errors)"""
        urls, text = split_sub_links(text)          # آدرس‌های اشتراکِ قاطیِ متن
        if urls:
            self.sub_bulk_add(urls)
        accts, errs = parse_text_blob(text)
        added, skipped, replaced = self.tstore.add_accounts(accts, mode)
        self.tstore.save()
        self.log(f"IMPORT text: +{added} skipped={skipped} replaced={replaced} errors={len(errs)}")
        return added, skipped, replaced, errs

    def tunnel_import_clipboard(self, mode="skip"):
        try:
            txt = self.clipboard_get()
        except tk.TclError:
            txt = ""
        return self.tunnel_import_text(txt, mode)

    def tunnel_import_file(self, path, mode="skip"):
        with open(path, "rb") as f:
            text = f.read(8000000).decode("utf-8-sig", "replace")
        if is_wireguard_conf(text):                 # اسم اکانت = اسم فایل؛ خطا با دلیلش نمایش داده می‌شود
            acct = parse_wireguard_conf(text, os.path.splitext(os.path.basename(path))[0])
            added, skipped, replaced = self.tstore.add_accounts([acct], mode)
            self.tstore.save()
            self.log(f"IMPORT wireguard conf: +{added} skipped={skipped} replaced={replaced}")
            return added, skipped, replaced, []
        return self.tunnel_import_text(text, mode)

    def tunnel_import_v2rayn(self, path, mode="skip"):
        """پوشه/فایل v2rayN -> اکانت‌ها + سابسکریپشن‌ها. -> (added, skipped, replaced, subs_added, errors)"""
        accts, subs, errs = import_v2rayn(path)
        idmap, subs_added = {}, 0
        for s in subs:
            same = next((x for x in self.tstore.data["subs"] if x["url"] == s["url"]), None)
            if same:
                idmap[s["id"]] = same["id"]
            else:
                n = self.tstore.add_sub(s["name"], s["url"], enabled=s["enabled"], ua=s["ua"], filter=s["filter"])
                idmap[s["id"]] = n["id"]
                subs_added += 1
        for a in accts:
            a["sub_id"] = idmap.get(a["sub_id"], "")
        added, skipped, replaced = self.tstore.add_accounts(accts, mode)
        self.tstore.hold_reserved()
        self.tstore.save()
        self.log(f"IMPORT v2rayN: +{added} skipped={skipped} replaced={replaced} subs+={subs_added} errors={len(errs)}")
        return added, skipped, replaced, subs_added, errs

    def sub_proxy_url(self, sub):
        """thread پس‌زمینه (زیر _sel_lock). via = direct | core (اکانت پیش‌فرض) | account:<id>؛ از هسته‌ی تست رد می‌شه."""
        via = sub.get("via", "direct")
        if via == "direct":
            return None
        aid = via[8:] if via.startswith("account:") else self.tstore.data.get("default_account")
        tags, _skipped, clash = self.test_core_ready(keep=True, need=[aid])
        if aid not in tags:
            raise RuntimeError(fa_text('The download account was not found or is unusable (set a normal account as default for "core")'))
        self._tcore_last = time.time()
        clash.select("proxy-select", tags[aid])
        return f"http://127.0.0.1:{self.tcore.session['mixed_port']}"

    def sub_fetch_any(self, sub, url, ua, limit_s=300, chain=False):
        """thread پس‌زمینه: اشتراک را مستقیم و بعد با تک‌تک اکانت‌ها (سالم‌ها اول) می‌گیرد.
        -> (accts, errs, headers) یا None."""
        def parsed(proxy):
            text, hdr = fetch_url(url, ua, timeout=8, proxy_url=proxy)
            accts, errs = parse_text_blob(text)
            return (accts, errs, hdr) if accts else None          # صفحه‌ی فیلتر = بدون اکانت

        def rank(a):
            d = a.get("delay_ms") or 0
            return (0, d) if d > 0 else (2 if a.get("last_test") else 1, 0)
        if sub.get("via", "direct") != "direct" and not chain:
            try:
                found = parsed(None)
                if found:
                    return found
            except Exception:
                pass
        with self.tstore.lock:
            accounts = [(a["id"], a.get("name") or a.get("address"), rank(a)) for a in self.tstore.accounts]
        accounts.sort(key=lambda x: x[2])
        end = time.time() + limit_s
        FA_UI.setdefault("Subscription is blocked; trying tunnel {0} of {1}...", "اشتراک مسدود است؛ امتحان تونل {0} از {1}...")
        for n, (aid, name, _rank) in enumerate(accounts, 1):
            if time.time() > end:
                self.log(f"sub fallback {sub['name']!r}: time limit after {n - 1} accounts")
                break
            msg = fa_text("Subscription is blocked; trying tunnel {0} of {1}...").format(n, len(accounts))
            self._bgq.put((lambda m: self.tun_status.config(text=m), (msg,)))
            try:
                with self._sel_lock:
                    tags, _skipped, clash = self.test_core_ready(keep=True)
                    if aid not in tags:
                        continue
                    self._tcore_last = time.time()
                    clash.select("proxy-select", tags[aid])
                    found = parsed(f"http://127.0.0.1:{self.tcore.session['mixed_port']}")
            except (CoreError, ConfigError) as e:             # هسته‌ی تست بالا نمی‌آید: ادامه بی‌فایده است
                self.log(f"sub fallback: test core failed: {mask_secret(str(e))[:200]}")
                break
            except Exception:
                continue
            if found:
                sub["_via_now"] = name                      # ستون «وضع»
                self.log(f"sub fallback {sub['name']!r}: downloaded through account {name!r}")
                return found
        return None

    FA_UI.setdefault("No account to download through (test your accounts first)",
                     "حسابی برای دانلود از پشت آن پیدا نشد (اول حساب‌ها را تست کنید)")

    def psiphon_sub_regions(self, sub, chain=False):
        """thread پس‌زمینه: کشورهای اشتراک سایفون. مستقیم؛ نشد (یا chain) = از پشت یک حساب دیگر."""
        jobtr = getattr(self, "jobtr", None)
        via = sub.get("via", "direct")
        error = None
        if via == "direct" and not chain:
            try:
                return psiphon_fetch_regions(sub["psiphon"], jobtr=jobtr)
            except CoreError as e:
                error = e
        with self.tstore.lock:
            if via != "direct":                       # حسابی که کاربر برای این اشتراک انتخاب کرده
                ids = [via[8:] if via.startswith("account:") else self.tstore.data.get("default_account")]
            else:                                     # سه حساب سالمِ سریع‌تر
                good = sorted((a for a in self.tstore.accounts
                               if a.get("protocol") != "psiphon" and (a.get("delay_ms") or 0) > 0),
                              key=lambda a: a["delay_ms"])
                ids = [a["id"] for a in good[:3]]

        def tick():                                   # هسته‌ی تست حین انتظار بیکار حساب نشود
            self._tcore_last = time.time()
        for aid in ids:
            with self._sel_lock:
                tags, _skipped, clash = self.test_core_ready(keep=True, need=[aid])
                if aid not in tags:
                    continue
                tick()
                clash.select("proxy-select", tags[aid])
                try:
                    regions = psiphon_fetch_regions(
                        sub["psiphon"], jobtr=jobtr, tick=tick,
                        upstream=f"http://127.0.0.1:{self.tcore.session['mixed_port']}")
                except CoreError as e:
                    error = e
                    continue
            used = self.tstore.get_account(aid) or {}
            sub["_via_now"] = used.get("name") or used.get("address") or "?"
            return regions
        raise error or CoreError(fa_text("No account to download through (test your accounts first)"))

    def sub_update_async(self, sid, on_done=None, chain=False):
        """دانلود + پارس توی thread؛ اعمال نتیجه توی thread اصلی. on_done(sub, stats_or_None, error_str).
        chain=True: مستقیم امتحان نشود و از پشت یک حساب دیگر گرفته شود."""
        sub = self.tstore.get_sub(sid)
        if not sub or sid in self._sub_busy:
            return False
        self._sub_busy.add(sid)
        sub["last_try"] = int(time.time())
        url, ua = sub["url"], sub["ua"] or SUB_UA

        def work():
            sub.pop("_via_now", None)
            if sub["url"] in ("opera://", "hola://", TOR_SUB_URL):    # OH5/TO7: منطقه‌های Opera / Hola / Tor
                return self.opera_sub_accounts(sub), [], None
            if sub.get("psiphon"):                      # اشتراک سایفون: کشورها از خود هسته
                regions = self.psiphon_sub_regions(sub, chain)
                accts = psiphon_region_accounts(sub["name"], unprotect_secret(sub["psiphon"]), sub["psiphon"], regions)
                return accts, [], None
            try:
                if chain:
                    found = self.sub_fetch_any(sub, url, ua, chain=True)
                    if not found:
                        raise CoreError(fa_text("No account to download through (test your accounts first)"))
                    accts, errs, hdr = found
                    return accts, errs, parse_userinfo(hdr.get("subscription-userinfo", ""))
                if sub.get("via", "direct") == "direct":
                    text, hdr = fetch_url(url, ua)
                else:
                    with self._sel_lock:
                        text, hdr = fetch_url(url, ua, proxy_url=self.sub_proxy_url(sub))
                    via = sub.get("via", "")
                    aid = via[8:] if via.startswith("account:") else self.tstore.data.get("default_account")
                    used = self.tstore.get_account(aid) or {}
                    sub["_via_now"] = used.get("name") or used.get("address") or "?"
                accts, errs = parse_text_blob(text)
                if not accts:
                    raise ValueError(fa_text('The response had no valid account'))     # لیست قبلی پاک نشه
            except Exception as first:                  # آدرس فیلتر است: با تونل‌های موجود امتحان شود
                if chain:
                    raise
                found = self.sub_fetch_any(sub, url, ua)
                if not found:
                    raise first
                accts, errs, hdr = found
            return accts, errs, parse_userinfo(hdr.get("subscription-userinfo", ""))

        def done(ok, res):
            self._sub_busy.discard(sid)
            if sub.get("via", "direct") != "direct" or self.tcore is not None:
                self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
            if ok:
                accts, errs, ui = res
                sub["got_via"] = sub.pop("_via_now", "")       # "" = لینک مستقیم در دسترس بود
                stats = self.tstore.apply_sub_update(sid, accts, ui)
                self.log(f"SUB update {sub['name']!r}: +{stats[0]} ~{stats[1]} -{stats[2]} dup={stats[3]} bad={len(errs)}")
                self.sub_quota_warn(sub)
                err = ""
            else:
                stats, err = None, mask_secret(str(res) or type(res).__name__)
                self.tstore.apply_sub_update(sid, [], error=err)
                self.log(f"SUB update FAILED {sub['name']!r}: {err}")
            self.tstore.save()
            if on_done:
                on_done(sub, stats, err)

        self.run_bg(work, done)
        return True

    def sub_auto_check(self):
        try:
            for s in self.tstore.subs_due():
                if s.get("psiphon"):        # آپدیت خودکار نه: هسته را بالا می‌آورد؛ فقط با Update دستی
                    continue
                self.sub_update_async(s["id"])
        except Exception as e:
            self.log(f"sub_auto_check error: {type(e).__name__}: {e}")
        self.after(60000, self.sub_auto_check)

    @staticmethod
    def sub_quota_level(sub, now=None):
        """9C.8: وضعیت حجم/انقضای ساب -> "" | "expiring" | "expired" | "quota90" | "quota100" (جدی‌ترین مورد)."""
        now = now or time.time()
        total, used, exp = sub.get("total") or 0, sub.get("used") or 0, sub.get("expire") or 0
        if exp and exp <= now:
            return "expired"
        if total and used >= total:
            return "quota100"
        if total and used >= total * 0.9:
            return "quota90"
        if exp and exp - now <= 3 * 86400:
            return "expiring"
        return ""

    def sub_quota_warn(self, sub):
        """هشدار (لاگ + نوتیف + flash) فقط وقتی سطح بدتر شده؛ اگه بهتر شد (تمدید/حجم جدید) ریست می‌شه."""
        lvl = self.sub_quota_level(sub)
        seen = self.__dict__.setdefault("_sub_warned", {})
        if seen.get(sub["id"], "") == lvl:
            return
        seen[sub["id"]] = lvl
        text = {"expired": fa_text('Subscription expired'), "quota100": fa_text('Data quota used up'),
                "quota90": fa_text('More than 90% of the quota is used'), "expiring": fa_text('Less than 3 days until expiry')}.get(lvl)
        if not text:
            return
        msg = f"{sub.get('name') or 'Subscription'}: {text}"
        self.log(f"sub quota: {lvl} {sub.get('name')!r}")
        self.tray_notify("notify_tunnel", "Subscription", msg)
        self.flash(msg, 15)

    # ---------- لاگ / Job ----------
    def log(self, msg):
        try:
            msg = mask_secret(msg)          # هیچ‌وقت پسورد/UUID/کلید توی لاگ نمی‌ره
            path = log_path_for(msg)
            if os.path.exists(path) and os.path.getsize(path) > 300000:
                os.replace(path, path + ".old")
            with open(path, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + msg + "\n")
        except OSError:
            pass

    def job_attach(self, iid, proc):
        self.job_close(iid)
        if self.jobtr:
            try:
                h = self.jobtr.create(proc, tag=iid)
            except Exception:
                h = None
            if h:
                self.jobs[iid] = h

    def job_close(self, iid):
        h = self.jobs.pop(iid, None)
        if h and self.jobtr:
            try:
                self.jobtr.close(h)
            except Exception:
                pass

    # ---------- موتور پروکسی + ورودی‌های قانون تونل ----------
    def engine(self):
        return "legacy" if self.settings.get("proxy_engine") == "legacy" else "builtin"

    def lockdown_on(self):
        """Lockdown (9L) فقط با موتور builtin معنی داره؛ روی legacy همیشه خاموش حساب می‌شه."""
        return bool(self.settings.get("lockdown")) and self.engine() == "builtin"

    def app_entries(self, it):
        """appNames این آیتم برای قانون‌های تونل: پوشه‌ی برنامه (یا مسیر exe) + فیلد Process + مسیرهایی که قبلا یاد گرفته."""
        iid = it["id"]
        key = (it.get("target", ""), item_exe(it), it.get("process", ""), tuple(it.get("px_paths", [])),
               bool(self.settings.get("proxy_cover_dir", True) or self.lockdown_on()))
        c = self._app_cache.get(iid)
        if c and c[0] == key:
            return c[1]
        out, seen = [], set()

        def add(e):
            e = (e or "").strip()
            if e and e.lower() not in seen:
                seen.add(e.lower())
                out.append(e)

        exe = item_exe(it)
        root = self.app_root(it) if self.settings.get("proxy_cover_dir", True) or self.lockdown_on() else ""
        if root:
            for rt in (canon_path(root), root):
                add(rt.rstrip("\\/") + "\\")
        elif exe.lower().endswith((".exe", ".com")):
            for p in (canon_path(exe), exe):
                add(p)
        for part in re.split(r"[;,|]", it.get("process", "")
                             or ("" if exe.lower().endswith(".exe") else lnk_exe_name(it.get("target", "")))):
            p = part.strip().strip('"')
            if not p:
                continue
            if any(ch in p for ch in "\\/"):
                p = os.path.normpath(os.path.expandvars(p))
                add(canon_path(p))
                add(p)
            else:
                add(p if "." in p else p + ".exe")
        for p in it.get("px_paths", []):
            if not self.tooling_path(p):             # U24: uv/uvx/python از اجراهای قبلی (px_paths ذخیره‌شده) هم دیگر در قانون تونل نیست
                add(p)
        self._app_cache[iid] = (key, out)
        return out

    def tunnel_entries(self, it):
        """همون ورودی‌های app_entries در قالبی که build_singbox_config می‌خواد (paths / dirs / regex)."""
        paths, dirs, regex = [], [], []
        only = it.get("exe_only")                    # TR1: برنامه‌ی تب Traffic که در Programs نیست (فقط همان exe)
        for ent in ([only] if only else self.app_entries(it)):
            p = ent.replace("/", "\\")
            if p.endswith("\\"):
                dirs.append(p)
            elif re.match(r"^([A-Za-z]:\\|\\\\)", p):
                paths.append(p)
            else:                                    # اسم exe یا تکه‌ای از مسیر
                regex.append(r"(?i)(^|\\)" + _regex_escape(p) + "$")
        return {"paths": paths, "dirs": dirs, "regex": regex}

    def lockdown_apps(self):
        """Lockdown (9L): ap برای همه‌ی آیتم‌های لیست‌شده (tunnel_ref غیر None)، نه فقط Running.
        آیتمی که exe قابل تشخیص نداره رد می‌شه و فقط یک بار لاگ می‌خوره (خطای کل تونل نیست)."""
        out = []
        warned = self.__dict__.setdefault("_ld_warned", set())
        for it in self.items:
            ref = self.tunnel_ref(it)
            if not ref or self.inst_on(it):
                continue
            ap = self.tunnel_app(it, ref)
            if not (ap["paths"] or ap["dirs"] or ap["regex"]):
                if it["id"] not in warned:
                    warned.add(it["id"])
                    self.log(f"lockdown: {it.get('name')!r} skipped (no exe to match)")
                continue
            out.append(ap)
        return out

    def tunnel_app(self, it, account):
        ap = {"id": it["id"], "account": account, "local_direct": it.get("local_direct", True),
              "direct_extra": it.get("direct_extra", ""), "strict": bool(it.get("strict"))}
        ap.update(self.tunnel_entries(it))
        return ap

    # ---------- U19: هر پروفایل/اکانت یک اکانت تونل جدا (پورت پروکسی اختصاصی داخل همان هسته) ----------
    INST_KINDS = ("chromium", "claude", "vscode", "firefox")
    INST_PORT_BASE, INST_PORT_SPAN = 21000, 9000
    INST_FLAG_RE = re.compile(r"\s--(?:proxy-server|force-webrtc-ip-handling-policy)=\S+")

    def inst_on(self, it):
        """آیتم شورتکات خاص chromium/claude که اکانت تونل دارد و User Data dir جدا (یعنی پروسه‌ی مستقل). بدون آن
        مرورگر تمام پروفایل‌ها را در یک پروسه باز می‌کند و فلگ پروکسی نادیده گرفته می‌شود."""
        sp = it.get("special")
        if self.engine() != "builtin" or not isinstance(sp, dict) or sp.get("kind") not in self.INST_KINDS:
            return False
        ref = self.tunnel_ref(it)
        if not ref or ref == "manual":
            return False
        o = sp.get("opts") or {}
        if sp["kind"] == "firefox":
            return bool(o.get("profile"))
        if sp["kind"] == "chromium":              # کپی پروفایل لاگین‌ها را می‌پراند: فقط با پوشه‌ی دستی یا تیک Isolated profile
            return (bool(o.get("user_data_dir"))
                    or bool(re.search(r"--user-data-dir[= ]", self.ISO_RE.sub("", it.get("target", ""))))
                    or bool(o.get("isolated", True) and chromium_root(sp.get("exe", ""))))
        if re.search(r"--user-data-dir[= ]", it.get("target", "")):
            return True
        return sp["kind"] == "vscode"             # بدون User data dir دستی: پوشهٔ ایزولهٔ خودکار (همیشه، بدون تیک)

    def iso_exe(self, it):
        """exe مرورگر Chromium که این آیتم می‌تواند پروفایل جدا بگیرد (با پوشه‌ی دستی کاربر یا غیر Chromium = "")."""
        sp = it.get("special")
        if re.search(r"--user-data-dir[= ]", self.ISO_RE.sub("", it.get("target", ""))):
            return ""
        if isinstance(sp, dict):
            if sp.get("kind") != "chromium" or (sp.get("opts") or {}).get("user_data_dir"):
                return ""
            exe = sp.get("exe", "")
        else:
            exe = item_exe(it) or ""
            if not it.get("target", "").lstrip('"').lower().startswith(exe.lower()):
                return ""
        return exe if exe and chromium_root(exe) else ""

    def set_iso(self, it, on):
        """آیتم معمولی Chromium را «شورتکات خاص» می‌کند و تیک Isolated profile را ذخیره می‌کند."""
        exe = self.iso_exe(it)
        if not exe:
            return
        sp = it.get("special")
        if not isinstance(sp, dict):
            opts = {}
            m = re.search(r'--profile-directory=(?:"([^"]+)"|([^"]+?))(?="|\s+--|\s*$)', it.get("target", ""))
            if m:
                opts["profile"] = (m.group(1) or m.group(2)).strip()
            sp = it["special"] = {"kind": "chromium", "exe": exe, "opts": opts}
        sp.setdefault("opts", {})["isolated"] = bool(on)

    def inst_port(self, it):
        """پورت loopback اختصاصی آیتم (پایدار: از hash از id، تصادم و پورت اشغال‌شده رد می‌شود)."""
        cache = self.__dict__.setdefault("_inst_ports", {})
        if it["id"] in cache:
            return cache[it["id"]]
        taken = set(cache.values())
        sess = (self.core.session or {}) if getattr(self, "core", None) else {}
        taken |= {sess.get("clash_port"), sess.get("mixed_port")}
        base = int(hashlib.md5(str(it["id"]).encode()).hexdigest()[:8], 16) % self.INST_PORT_SPAN
        for k in range(self.INST_PORT_SPAN):
            p = self.INST_PORT_BASE + (base + k) % self.INST_PORT_SPAN
            if p in taken:
                continue
            if not self.core.running():            # با هستهٔ روشن، bind تست با پورت‌های خودمان اشتباه می‌دهد
                s = socket.socket()
                try:
                    s.bind(("127.0.0.1", p))
                except OSError:
                    continue
                finally:
                    s.close()
            cache[it["id"]] = p
            return p
        return None

    def proxy_also(self, it):
        """U28: «علاوه بر تونل، پروکسی هم بده»: آیتم اکانت تونل دارد و تیک also_proxy خورده؛ قانون مسیر exe همچنان می‌ماند
        (برنامه‌ای که پروکسی را نادیده بگیرد باز هم از تونل رد می‌شود). پورت همان پورت اختصاصی inst_port است (U19)."""
        if self.engine() != "builtin" or not it.get("also_proxy") or self.inst_on(it):
            return False
        ref = self.tunnel_ref(it)
        return bool(ref) and ref != "manual"

    def inst_apps(self):
        out = []
        for it in self.items:
            if self.inst_on(it) or self.proxy_also(it):
                p = self.inst_port(it)
                if p:
                    out.append({"id": it["id"], "port": p, "account": self.tunnel_ref(it)})
        return out

    # U20: «Isolated profile»: پوشه‌ی داده را خود برنامه می‌سازد (کاربر پوشه نمی‌سازد) + Firefox با user.js
    ISO_RE = re.compile(r'\s(?:"--user-data-dir=[^"]*[\\/]isolated[\\/][^"]*"|--user-data-dir=\S*[\\/]isolated[\\/]\S*)')

    def inst_isolate(self, it):
        """پوشه‌ی داده‌ی خودکار sm_data\\isolated\\<id> (بار اول از پروفایل اصلی کپی می‌شود) -> مسیر؛ بدون Isolate = ""."""
        sp = it.get("special") or {}
        o = sp.get("opts") or {}
        if sp.get("kind") not in ("chromium", "vscode") or o.get("user_data_dir") \
                or re.search(r"--user-data-dir[= ]", self.ISO_RE.sub("", it.get("target", ""))):
            return ""                                   # کاربر خودش پوشه داده است
        dst = os.path.join(SM_DIR, "isolated", str(it["id"]))
        if os.path.isdir(dst):
            return dst
        try:
            if sp["kind"] == "chromium":
                root = chromium_root(sp.get("exe", ""))
                if not root:
                    raise ProxyError(fa_text('Isolated profile is not supported for this browser; set a User Data dir in Edit special.'))
                done, skipped = clone_chromium_profile(root, o.get("profile") or "Default", dst)
            else:
                done, skipped = clone_vscode_user(os.path.join(os.environ.get("APPDATA", ""), "Code"), dst)
        except OSError as e:
            shutil.rmtree(dst, ignore_errors=True)
            raise ProxyError(fa_text('Could not create the isolated profile: {0}').format(e))
        self.log(f"isolated profile created for {it.get('name')!r}: {done} files copied, {skipped} skipped")
        if skipped:
            self.flash(fa_text('Some files were not copied (the browser was open); you may need to sign in again in the new window'), 12)
        return dst

    def inst_firefox(self, it, port):
        """پروکسی SOCKS اختصاصی را در user.js پروفایل Firefox این آیتم می‌نویسد (port=None: برگرداندن به حالت قبل)."""
        o = (it.get("special") or {}).get("opts") or {}
        d = firefox_profile_path(o.get("profile", ""))
        if not d or not os.path.isdir(d):
            if port:
                raise ProxyError(fa_text('Firefox profile folder not found.'))
            return
        p = os.path.join(d, "user.js")
        try:
            text = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
            new = firefox_userjs_update(text, port)
            if new != text:
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(new)
        except OSError as e:
            if port:
                raise ProxyError(fa_text("Could not write the Firefox profile's user.js: {0}").format(e))

    def inst_firefox_clear(self, it):
        """آیتم Firefox که دیگر تونل اختصاصی ندارد: بلاک پروکسی قبلی ما از user.js برداشته شود (وگرنه مرورگر به پورت مرده وصل می‌شود)."""
        sp = it.get("special")
        if isinstance(sp, dict) and sp.get("kind") == "firefox" and (sp.get("opts") or {}).get("profile") and not self.inst_on(it):
            try:
                self.inst_firefox(it, None)
            except ProxyError:
                pass

    def inst_unisolate(self, it):
        """Chromium بدون User Data dir دستی: فلگ‌هایی که نسخه‌های قبلی در Target ذخیره کرده‌اند (پوشه‌ی کپی + پروکسی) برداشته شود."""
        sp = it.get("special")
        if not isinstance(sp, dict) or sp.get("kind") != "chromium" or self.inst_on(it):
            return
        old = it.get("target", "")
        t = self.ISO_RE.sub("", old)
        if t != old or "--force-webrtc-ip-handling-policy=disable_non_proxied_udp" in t:
            t = self.INST_FLAG_RE.sub("", t)
        if t != old:
            it["target"] = t
            self.log(f"isolated profile removed from Target of {it.get('name')!r}; the normal browser profile is used")
            self.save_soon()

    def inst_prepare(self, it):
        """قبل Start: فلگ‌های پروکسی اختصاصی (و پوشه‌ی ایزوله / user.js) را آماده می‌کند (تشخیص Running با آرگومان‌های Target همان می‌ماند)."""
        port = self.inst_port(it)
        if not port:
            raise ProxyError(fa_text('No free port for the dedicated proxy.'))
        kind = (it.get("special") or {}).get("kind")
        t = self.INST_FLAG_RE.sub("", it["target"])
        if kind == "firefox":
            self.inst_firefox(it, port)
            if "-no-remote" not in t:
                t += " -no-remote"
        else:
            iso = self.inst_isolate(it)
            if iso:
                t = self.ISO_RE.sub("", t) + " " + subprocess.list2cmdline([f"--user-data-dir={iso}"])
            t += f" --proxy-server=socks5://127.0.0.1:{port} --force-webrtc-ip-handling-policy=disable_non_proxied_udp"
        if t != it["target"]:
            it["target"] = t
            self.save_soon()
        self.log(f"instance proxy: {it.get('name')!r} -> 127.0.0.1:{port}")

    # ---------- U21: هر برنامه‌ی دیگر (exe مشترک، اکانت تونل متفاوت) نسخه‌ی مستقل با مسیر منحصربه‌فرد می‌گیرد ----------
    CLONE_ENABLED = False       # خواسته‌ی کاربر: هیچ برنامه‌ای داخل sm_data کپی نشود (حجم زیاد و هنگ)
    NOCLONE_EXES = ("claude", "claude-desktop",                                   # برنامه‌هایی که خودشان چندپروفایلی/چنداکانتی هستند
                    "chrome", "msedge", "brave", "vivaldi", "opera", "opera_gx", "chromium", "browser", "yandex",
                    "firefox", "librewolf", "waterfox", "thunderbird",
                    "code", "code-insiders", "codium", "vscodium", "cursor", "windsurf",
                    "telegram")
    NOCLONE_RE = re.compile(r"(?i)(^|[\\/\s\"'])(" + "|".join(re.escape(x) for x in NOCLONE_EXES) + r")\.exe\b")

    def no_clone(self, it):
        """U25/U26 (خواسته‌ی صریح کاربر): Claude و هر برنامه‌ای که خودش چندپروفایلی است (مرورگرها، Firefox/Thunderbird، VS Code و نسخه‌هایش، Telegram) هرگز نسخه‌ی مستقل (کلون) نمی‌گیرد؛
        کلون APPDATA/LOCALAPPDATA و کش uv را جدا می‌کرد و MCP از کار می‌افتاد. شامل آیتم معمولی با همین exeها، Special از نوع INST_KINDS، و فیلد Process."""
        sp = it.get("special")
        if isinstance(sp, dict) and sp.get("kind") in self.INST_KINDS:
            return True
        for s in (item_exe(it) or "", it.get("target", ""), it.get("process", "")):
            if self.NOCLONE_RE.search(s):
                return True
        return False

    def clone_revert(self, it):
        """کلونِ قبلاً ساخته‌شده‌ی یک آیتم no_clone را برمی‌گرداند: Target/Start in به حالت اصلی (پوشه‌ی داده‌ی کلون دست‌نخورده می‌ماند)."""
        c = it.get("clone")
        if not c:
            return
        if c.get("orig_target"):
            it["target"] = c["orig_target"]
        if "orig_start_in" in c:
            it["start_in"] = c.get("orig_start_in") or ""
        it.pop("clone", None)
        self.__dict__.get("_app_cache", {}).clear()
        self.log(f"clone: {it.get('name')!r} reverted to the original exe")
        self.save_soon()

    def clone_need(self, it):
        """آیتمی که exe مشترک با آیتم قبلیِ دارای اکانت تونل دیگر دارد (و پروکسی اختصاصی U19/U20 ندارد) نسخه‌ی خودش را می‌گیرد؛
        آیتم اول همان exe اصلی را نگه می‌دارد. بدون تیک و کاملاً خودکار."""
        if self.engine() != "builtin":
            return False
        if self.no_clone(it):                                            # U25: Claude هرگز کلون نمی‌شود
            return False
        ref = self.tunnel_ref(it)
        if not ref or ref == "manual" or self.inst_on(it):
            return False
        sp = it.get("special")
        if isinstance(sp, dict) and sp.get("kind") in self.INST_KINDS:   # U23: برای این نوع‌ها کلون ساخته نشود
            return False
        if it.get("clone"):
            return True
        exe = item_exe(it)
        if not exe.lower().endswith(".exe") or not os.path.isfile(exe):
            return False
        key = canon_path(exe)
        for o in self.items:
            if o is it:
                break
            r2 = self.tunnel_ref(o)
            if r2 and r2 != ref and not o.get("clone") and not self.inst_on(o):
                e2 = item_exe(o)
                if e2.lower().endswith(".exe") and canon_path(e2) == key:
                    return True
        return False

    def clone_prepare(self, it):
        """نسخه‌ی مستقل برنامه را در sm_data\\clones\\<id>\\app می‌سازد و Target را به آن می‌برد (فقط یک بار)."""
        if it.get("clone") or not self.clone_need(it):
            return
        if not (self.CLONE_ENABLED or it.get("clone_ok")):   # بدون تایید کاربر کپی نمی‌شود (TT4): یک exe = یک اکانت
            if it["id"] not in self.__dict__.setdefault("_clone_warned", set()):
                self._clone_warned.add(it["id"])
                self.log(f"clone: disabled; {it.get('name')!r} shares its exe with another item (one tunnel account for both)")
                self.flash(fa_text('"{0}" shares its exe with another item; both use one account').format(it.get('name')), 10)
            return
        exe = item_exe(it)
        src = os.path.dirname(exe)
        if not self.clone_src_ok(src):
            if it["id"] not in self.__dict__.setdefault("_clone_warned", set()):
                self._clone_warned.add(it["id"])
                self.log(f"clone: {it.get('name')!r} skipped (exe folder not clonable: {src})")
            return
        dst = os.path.join(SM_DIR, "clones", str(it["id"]))
        app = os.path.join(dst, "app")
        self.flash(fa_text('Building a separate copy for "{0}" ...').format(it.get('name')), 60)
        self.update_idletasks()
        try:
            shutil.rmtree(app, ignore_errors=True)
            linked, copied, nbytes = clone_app_tree(src, app)
        except OSError as e:
            shutil.rmtree(dst, ignore_errors=True)
            self._flash = None
            if it["id"] not in self.__dict__.setdefault("_clone_warned", set()):
                self._clone_warned.add(it["id"])
                self.log(f"clone FAILED for {it.get('name')!r}: {e}  (this item shares the exe with another item: one tunnel account for both)")
            return
        self._flash = None
        new_exe = os.path.join(app, os.path.basename(exe))
        old_target, old_in = it["target"], it.get("start_in", "")
        new_target = re.sub(re.escape(exe), lambda m: new_exe, old_target, count=1, flags=re.I)
        if new_target == old_target:                     # مثلا Target = .lnk/.url: مسیر exe داخل Target نیست -> نمی‌شود عوضش کرد
            shutil.rmtree(dst, ignore_errors=True)
            if it["id"] not in self.__dict__.setdefault("_clone_warned", set()):
                self._clone_warned.add(it["id"])
                self.log(f"clone: {it.get('name')!r} skipped (Target does not contain the exe path, e.g. a .lnk); "
                         "set Target to the exe itself to get a separate copy")
            return
        it["clone"] = {"orig_target": old_target, "orig_start_in": old_in, "dir": dst}
        it["target"] = new_target
        if not old_in or os.path.normcase(old_in.rstrip("\\/")) == os.path.normcase(src.rstrip("\\/")):
            it["start_in"] = app
        self.__dict__.get("_app_cache", {}).clear()
        self.log(f"clone: {it.get('name')!r} -> {new_exe} ({linked} hardlinked, {copied} copied, {nbytes // 1048576} MB)")
        self.save_soon()

    def clone_all(self):
        for it in list(self.items):
            try:
                if self.no_clone(it) or not (self.CLONE_ENABLED or it.get("clone_ok")):   # U25: کلونِ قبلی به exe اصلی برگردد
                    self.clone_revert(it)
                    if self.no_clone(it):
                        continue
                self.clone_prepare(it)
            except Exception as e:                       # هیچ‌وقت tunnel_sync را نشکند
                self.log(f"clone error for {it.get('name')!r}: {type(e).__name__}: {e}")

    @staticmethod
    def clone_src_ok(src):
        """پوشه‌ی برنامه قابل کلون است (نه ریشه‌ی درایو، نه Windows/Program Files/AppData)."""
        parts = [x for x in os.path.normpath(src).split(os.sep) if x]
        bad = {os.path.normcase(os.environ.get(k, "")) for k in ("WINDIR", "PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA", "APPDATA")}
        return not (len(parts) < 2 or os.path.normcase(src) in bad
                    or os.path.normcase(src).startswith(os.path.normcase(os.environ.get("WINDIR", "\0"))))

    # ---------- TT1-TT4: دو آیتم با یک exe و دو تونل متفاوت ----------
    def same_exe_key(self, it):
        """-> (exe, اکانت) آیتمی که فقط با قانون مسیر exe تونل می‌شود؛ وگرنه None (پروکسی اختصاصی/کلون/مستقیم)."""
        ref = self.tunnel_ref(it)
        if not ref or ref == "manual" or self.inst_on(it) or it.get("clone") or it.get("clone_ok"):
            return None
        exe = item_exe(it) or ""
        return (canon_path(exe), ref) if exe.lower().endswith(".exe") else None

    def same_exe_check(self, items):
        """بعد از تغییر تونل: برای هر exe مشترک با اکانت متفاوت یک بار تذکر و راه جدا کردن."""
        if self.engine() != "builtin":
            return
        done = set()
        for it in items:
            key = self.same_exe_key(it)
            if not key or key[0] in done:
                continue
            group = [o for o in self.items if (self.same_exe_key(o) or (None, None))[0] == key[0]]
            if len({self.same_exe_key(o)[1] for o in group}) > 1:
                done.add(key[0])
                self.same_exe_ask(it, group)

    def same_exe_ask(self, it, group):
        texts = {
            "base": ("\"{0}\" and \"{1}\" are the same program with different accounts.\n\nUntil they are separated, all windows of this program (for example every Chrome account) go through one tunnel.",
                     "«{0}» و «{1}» یک برنامه با دو اکانت متفاوت‌اند.\n\nتا وقتی جدا نشوند همه‌ی پنجره‌های این برنامه (مثلا همه‌ی اکانت‌های کروم) از یک تونل رد می‌شوند."),
            "iso": ("Turn on a separate browser profile for \"{0}\"?\n\nClose the browser before the next Start. You will have to sign in again in the new profile.",
                    "برای «{0}» پروفایل جدای مرورگر روشن شود؟\n\nپیش از اجرای بعدی مرورگر را ببندید. در پروفایل تازه باید دوباره وارد حساب شوید."),
            "busy": ("To separate them, close \"{0}\" first and then pick its account again.",
                     "برای جدا کردن، اول «{0}» را ببندید و دوباره اکانتش را انتخاب کنید."),
            "clone": ("Make a separate copy of the program for \"{0}\"?\n\nAbout {1} MB of disk space is used (see Settings > Backup & Updates > Storage). The copy has its own settings, so you may have to sign in again.",
                      "برای «{0}» یک نسخه‌ی جدا از برنامه ساخته شود؟\n\nحدود {1} مگابایت از دیسک استفاده می‌شود (تنظیمات > پشتیبان و به‌روزرسانی > فضا). نسخه‌ی تازه تنظیمات خودش را دارد و شاید لازم باشد دوباره وارد حساب شوید."),
        }
        for en, fa in texts.values():
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)

        def busy(x):
            return x["id"] in self.tunnel_live or self.states.get(x["id"]) == "running"

        other = next(o for o in group if o is not it and self.tunnel_ref(o) != self.tunnel_ref(it))
        base = fa_text(texts["base"][0]).format(it.get("name"), other.get("name"))
        if self.iso_exe(it):                                             # TT3
            if busy(it):
                messagebox.showwarning("Tunnel", base + "\n\n" + fa_text(texts["busy"][0]).format(it.get("name")), parent=self)
            elif messagebox.askyesno("Tunnel", base + "\n\n" + fa_text(texts["iso"][0]).format(it.get("name")),
                                     icon="warning", default="no", parent=self):
                self.set_iso(it, True)
                self.save_soon()
            return
        pick = group[-1]                       # TT4: آیتم اول exe اصلی را نگه می‌دارد (clone_need)
        exe = item_exe(pick) or ""
        src = os.path.dirname(exe)
        if (not self.no_clone(pick) and os.path.isfile(exe) and self.clone_src_ok(src)
                and exe.lower() in pick.get("target", "").lower()):
            if busy(pick):
                messagebox.showwarning("Tunnel", base + "\n\n" + fa_text(texts["busy"][0]).format(pick.get("name")), parent=self)
                return
            same_drive = os.path.splitdrive(src)[0].lower() == os.path.splitdrive(SM_DIR)[0].lower()
            size = clone_copy_size(src, same_drive)
            if size <= CLONE_BUDGET:
                if messagebox.askyesno("Tunnel", base + "\n\n" + fa_text(texts["clone"][0]).format(
                        pick.get("name"), max(1, size // 1048576)), icon="warning", default="no", parent=self):
                    pick["clone_ok"] = True
                    self.save_soon()
                return
        messagebox.showwarning("Tunnel", base, parent=self)              # TT2

    def clone_env(self, it, env):
        """نسخه‌ی مستقل: APPDATA/LOCALAPPDATA مخصوص خودش (لاگین/تنظیمات جدا از نسخه‌ی اصلی)."""
        sp = it.get("special")
        if self.no_clone(it):                                            # U25: Claude همیشه APPDATA/LOCALAPPDATA اصلی را دارد
            return env
        if isinstance(sp, dict) and sp.get("kind") in self.INST_KINDS:   # U23: Claude/VS Code/مرورگر ایزوله‌ی خودشان را دارند؛ APPDATA/LOCALAPPDATA عوض نشود (کش uv و ابزارهای MCP خالی می‌شد)
            return env
        c = it.get("clone")
        if not c or not c.get("dir"):
            return env
        e = dict(env if env is not None else os.environ)
        for var, sub in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
            p = os.path.join(c["dir"], "data", sub)
            os.makedirs(p, exist_ok=True)
            e[var] = p
        return e

    # ---------- تونل داخلی (فاز 6) ----------
    def default_route_ref(self):
        """Y1: مسیر «اکانت پیش‌فرض» برای آیتم با Tunnel=Default (و proxy قدیمی خاموش). فقط وقتی settings[default_is_account] روشن است
        (نصب تازه؛ نصب قدیمی = همان رفتار قبلی، R5) و اکانت پیش‌فرض واقعا وجود دارد؛ وگرنه None = اجرای مستقیم (U27)."""
        if not self.settings.get("default_is_account"):
            return None
        da = self.tstore.data.get("default_account") or ""
        if da and any(isinstance(a, dict) and a.get("id") == da for a in self.tstore.data.get("accounts", [])):
            return da
        return None

    def tunnel_ref(self, it):
        """این برنامه از کجا رد بشه: id اکانت | "manual" | None (مستقیم)."""
        t = it.get("tunnel", "")
        if it.get("proxy") == "off" or t == "off":
            return None
        if not t:
            if not self.item_wants_proxy(it):
                return self.default_route_ref()          # Y1
            # U27: Default بدون هیچ مقصدی (نه اکانت پیش‌فرض، نه پروکسی دستی) = اجرای معمولی بدون تونل؛ دیگر «manual» ساخته نمی‌شود که Start را بشکند
            t = self.tstore.data.get("default_account") or ("manual" if str(self.settings.get("proxy_host") or "").strip() else "")
            if not t:
                return None
        return t

    def tunnel_label(self, it, acc_names=None):
        """متن ستون Tunnel: اسم اکانت / Manual proxy / خالی (مستقیم یا موتور Legacy)."""
        if self.engine() == "legacy":
            return ""
        ref = self.tunnel_ref(it)
        if not ref:
            return ""
        if ref == "manual":
            return "Manual proxy"
        if ref.startswith(GROUP_PREFIX):
            g = find_group(self.tstore.data, ref)
            return f"Auto: {g.get('name')}" if g else "(group missing)"
        if ref.startswith(CHAIN_PREFIX):                      # CH6
            c = find_chain(self.tstore.data, ref)
            return fa_text("Chain: {0}").format(c.get("name")) if c else fa_text("(chain missing)")
        if acc_names is None:
            acc_names = {a["id"]: (a.get("name") or a.get("address") or "?")
                         for a in self.tstore.data.get("accounts", [])}
        return acc_names.get(ref, "(account missing)")

    AUTO_ALL_ID = "bestping"

    def ensure_auto_all(self):
        """گروه Auto (best ping, همه‌ی اکانت‌ها) اگه نبود ساخته می‌شه تا همیشه اول لیست باشه (فایل قدیمی سالم، R5)."""
        data = self.tstore.data
        if not data.get("accounts"):
            return
        groups = data.setdefault("groups", [])
        if any(isinstance(g, dict) and g.get("id") == self.AUTO_ALL_ID for g in groups):
            return
        with self.tstore.lock:
            groups.insert(0, {"id": self.AUTO_ALL_ID, "name": "Best ping (all)", "source": "", "members": [],
                              "interval_s": GROUP_DEFAULTS["interval_s"], "tolerance_ms": GROUP_DEFAULTS["tolerance_ms"],
                              "url": GROUP_DEFAULTS["url"]})
        self.tstore.save()

    @staticmethod
    def natural_key(text):
        """مرتب‌سازی اسم: بدون حساسیت به بزرگی حروف؛ عددها عددی (2 قبل از 10)."""
        return [int(x) if i % 2 else x for i, x in enumerate(re.split(r"(\d+)", str(text).casefold()))]

    def tunnel_sort_key(self, a):
        """سبز (<500ms)، زرد (کندتر)، تست‌نشده، قرمز (قطع)؛ داخل هر رنگ بر اساس اسم."""
        d = a.get("delay_ms") or 0
        rank = (0 if d < 500 else 1) if d > 0 else (3 if a.get("last_test") else 2)
        return rank, self.natural_key(a.get("name") or a.get("address") or "?")

    def tunnel_choices(self):
        """Default/Free/Manual، بعد Auto (اول)، بعد اکانت‌ها با delay کنار اسم (تست‌شده‌های سالم اول، بر اساس delay)."""
        self.ensure_auto_all()
        out = [("Default account", ""), ("Direct (no VPN)", "off"), ("Manual proxy", "manual")]
        groups = [g for g in self.tstore.data.get("groups", []) if isinstance(g, dict) and g.get("id")]
        groups.sort(key=lambda g: g.get("id") != self.AUTO_ALL_ID)
        out += [(("\u2605 Best automatic" if g.get("id") == self.AUTO_ALL_ID else f"\u2605 Auto: {g.get('name')}")
                 + f"  [{str(g['id'])[:6]}]", group_ref(g)) for g in groups]
        out += [(f"{c.get('name')}  [{str(c['id'])[:6]}]", chain_ref(c))          # CH6
                for c in self.tstore.data.get("chains") or [] if c.get("id")]
        for a in sorted(self.tstore.data.get("accounts", []), key=self.tunnel_sort_key):
            d = a.get("delay_ms") or 0
            tag = f"  \u25CF {d} ms" if d > 0 else ("  \u2717 timeout" if a.get("last_test") else "")
            out.append((f"{a.get('name') or a.get('address') or '?'}{tag}  [{a['id'][:6]}]", a["id"]))
        return out

    def tunnel_is_advanced(self, ref):
        """Y1: Manual proxy و گروه‌های Auto غیر از Best automatic زیر «Advanced route...» می‌روند (فقط نمایش)."""
        return ref == "manual" or (str(ref).startswith(GROUP_PREFIX) and ref != group_ref({"id": self.AUTO_ALL_ID}))

    def tunnel_pick_dialog(self, items, command_for, radio_var=None):
        """لیست کامل اکانت‌ها با جستجو (items = [(برچسب, ref)])."""
        FA_UI.setdefault("Choose account", "انتخاب اکانت")
        dlg = tk.Toplevel(self)
        dlg.title(fa_text("Choose account"))
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        q = tk.StringVar()
        ent = EditEntry(frm, q, width=55)
        ent.pack(fill="x")
        lb = tk.Listbox(frm, height=18, width=60, exportselection=False)
        lb.pack(fill="both", expand=True, pady=6)
        shown = []

        def fill(*_a):
            text = q.get().strip().lower()
            shown[:] = [x for x in items if text in x[0].lower()]
            lb.delete(0, "end")
            if shown:
                lb.insert("end", *[label for label, _ref in shown])
                lb.selection_set(0)

        def ok(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            ref = shown[sel[0]][1]
            dlg.destroy()
            if radio_var is not None:
                radio_var.set(ref)
            command_for(ref)()

        q.trace_add("write", fill)
        fill()
        lb.bind("<Double-Button-1>", ok)
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg, 480)
        self._modal(dlg, ent)

    def tunnel_choice_color(self, ref):
        """سبز = سریع (<500ms)، زرد = کندتر، قرمز = تست شکست‌خورده، None = تست‌نشده/Default/Free."""
        a = self.tstore.get_account(ref) or find_chain(self.tstore.data, ref)
        if not a:
            return None
        d = a.get("delay_ms") or 0
        if d > 0:
            return "#1a8f3c" if d < 500 else "#b8860b"
        return "#c0392b" if a.get("last_test") else None

    def add_tunnel_entries(self, menu, command_for, radio_var=None, skip=()):
        """ورودی‌های تونل را با رنگ به منو اضافه می‌کند (برای منوی ردیف و Traffic)؛ اکانت‌ها زیرمنوی جدا برای هر اشتراک."""
        data = self.tstore.data
        accs = {a["id"]: a for a in data.get("accounts", [])}
        subs = {x["id"]: x.get("name") for x in data.get("subs") or []}
        current = radio_var.get() if radio_var is not None else None
        adv, groups, chains = None, {}, None

        def add(tgt, label, ref):
            kw = {"foreground": c} if (c := self.tunnel_choice_color(ref)) else {}
            if radio_var is not None:
                tgt.add_radiobutton(label=label, value=ref, variable=radio_var, command=command_for(ref), **kw)
            else:
                tgt.add_command(label=label, command=command_for(ref), **kw)

        for label, ref in self.tunnel_choices():
            if ref in skip:
                continue
            a = accs.get(ref)
            if a:
                sid = a.get("sub_id")
                title = subs.get(sid) or a.get("group") or ""
                key = (sid if subs.get(sid) else title) if title else ""
                groups.setdefault(key, (title, []))[1].append((label.rsplit("  [", 1)[0], ref))
                continue
            if str(ref).startswith(CHAIN_PREFIX):                  # CH6: Tunnel > Chain > اسم
                if chains is None:
                    chains = tk.Menu(menu, tearoff=0)
                add(chains, label.rsplit("  [", 1)[0], ref)
                continue
            if self.tunnel_is_advanced(ref):
                if adv is None:
                    adv = tk.Menu(menu, tearoff=0)
                add(adv, label, ref)
            else:
                add(menu, label, ref)
        if groups:
            menu.add_separator()
        only_loose = list(groups) == [""]                      # بدون هیچ اشتراک: همان لیست تخت
        for key, (title, items) in sorted(groups.items(), key=lambda g: (g[0] == "", self.natural_key(g[1][0]))):
            sub = menu if only_loose else tk.Menu(menu, tearoff=0)
            top = items[:30]                      # منوی ویندوز با هزاران آیتم قفل می‌کند؛ مرتب‌شده: سالم‌ها اول
            top += [x for x in items[30:] if x[1] == current]
            for label, ref in top:
                add(sub, label, ref)
            if len(items) > 30:
                FA_UI.setdefault("All accounts ({0})...", "همه‌ی اکانت‌ها ({0})...")
                sub.add_separator()
                sub.add_command(label=fa_text("All accounts ({0})...").format(len(items)),
                                command=lambda i=items: self.tunnel_pick_dialog(i, command_for, radio_var))
            if not only_loose:
                mark = "\u25CF " if any(ref == current for _l, ref in items) else ""
                green = sum(self.tunnel_choice_color(ref) == "#1a8f3c" for _l, ref in items)      # MN6
                menu.add_cascade(label=f"{mark}{title or fa_text('Other accounts')}  ({green}/{len(items)})", menu=sub)
        if chains is not None:
            mark = "\u25CF " if str(current).startswith(CHAIN_PREFIX) else ""
            menu.add_cascade(label=mark + fa_text("Chain"), menu=chains)
        if adv is not None:
            menu.add_cascade(label="Advanced route...", menu=adv)

    def fill_tunnel_menu(self):
        self.tunnel_sub.delete(0, "end")
        for w in self.tunnel_sub.winfo_children():             # زیرمنوهای دفعه‌ی قبل
            w.destroy()
        self.add_tunnel_entries(self.tunnel_sub, lambda ref: self.set_row_tunnel, self.v_row_tunnel)

    def set_row_tunnel(self, pick=None, items=None):
        ref, changed, moves, touched = self.v_row_tunnel.get(), 0, [], []
        for it in (items or self.selected_items()):                    # items: MP16 (نقشه)
            if pick:                                                   # N13: مقدار جدا برای هر برنامه
                ref = pick(it)
            if not self.confirm_unguard(it, ref, ""):                  # تأیید جدا برای هر برنامه
                continue
            if ref == "off" and it.get("strict"):                      # قفل «فقط تونل» وگرنه Free هم بسته می‌ماند
                if not self.lock_remove(it):
                    messagebox.showwarning("Free", fa_text('The lock of "{0}" was not removed (Administrator needed).').format(it['name']), parent=self)
                    continue
                it["strict"] = False
            if ref == "off" and it.get("tunnel") != "off":
                it["vpn_prev"] = it.get("tunnel", "")                 # N13: انتخاب قبلی VPN حفظ شود
            if it.get("tunnel", "") != ref:
                touched.append(it)
            it.update(tunnel=ref, proxy="")
            changed += 1
            if ref == "off":
                self.free_now(it)
            elif it["id"] in self.tunnel_live:                        # برنامه‌ی روشن: تعویض درجا
                new = self.tunnel_ref(it)
                if new and new != self.tunnel_live[it["id"]]:
                    moves.append((it, new))
        if changed:
            self.save_soon()
            self.flash(fa_text('Free ({0}): applied; close the open program and run it again').format(changed) if ref == "off"
                       else fa_text('Tunnel ({0}): applies on the next Start').format(changed))
        if moves:
            self.hot_switch(moves)
        self.same_exe_check(touched)                               # TT1

    def hot_switch(self, moves):
        """تعویض اکانت برنامه‌ی روشن: تا وقتی اکانت تازه جواب ندهد اینترنت همان برنامه بسته است."""
        for en, fa in (("Switching the tunnel...", "در حال تعویض تونل..."),
                       ("Tunnel switched", "تونل عوض شد"),
                       ("{0}\n\nThe internet of the program stays blocked. Pick another account or restart the program.",
                        "{0}\n\nاینترنت برنامه بسته می‌ماند. اکانت دیگری انتخاب کنید یا برنامه را دوباره اجرا کنید.")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)
        ids = [it["id"] for it, _ref in moves]
        self.flash(fa_text('Switching the tunnel...'), 60)
        self.update_idletasks()
        self.killswitch_engage(crash=False, only=ids)       # اول بستن، بعد تعویض
        for it, ref in moves:
            self.tunnel_live[it["id"]] = ref
        try:
            self.tunnel_sync()
            for ref in {r for _it, r in moves}:
                self.tunnel_preflight(ref)
        except ProxyError as e:
            self.killswitch_engage(crash=False, only=ids)   # tunnel_sync ممکن است قفل را برداشته باشد
            self.log(f"tunnel switch failed: {e}")
            messagebox.showwarning("Tunnel", fa_text(
                "{0}\n\nThe internet of the program stays blocked. Pick another account or restart the program."
            ).format(e), parent=self)
            return
        self.killswitch_release()
        self.flash(fa_text('Tunnel switched'), 8)

    def set_row_free(self):
        self.v_row_tunnel.set("off")
        self.set_row_tunnel()

    def free_now(self, it):
        """برنامه‌ی در حال اجرا همین الان از تونل و kill-switch خارج می‌شود."""
        if it.get("ks") and IS_WIN and self.admin:
            self.netsh("delete", "rule", f"name={FW_PREFIX}ks-{it['id']}")
            it["ks"] = False
        live = it["id"] in self.tunnel_live
        if live:
            self.tunnel_drop(it["id"])
        if (live and self.tunnel_live) or self.lockdown_on():
            try:
                self.tunnel_sync()
            except Exception as e:
                self.log(f"free: sync failed: {e}")

    def scoped_rules(self):
        """RL: قانون‌های «کل سیستم» و «برنامه‌های انتخابی» (لیست خالی = غیرفعال)."""
        with self.tstore.lock:
            rules = list((self.tstore.data.get("routing") or {}).get("rules") or [])
        return [r for r in rules if r.get("scope") == "all" or (r.get("scope") == "apps" and r.get("apps"))]

    def rule_apps_opts(self):
        """RL6: مسیر آیتم‌هایی که قانون scope=apps انتخابشان کرده."""
        ids = {i for r in self.scoped_rules() for i in r.get("apps") or []}
        out = {it["id"]: dict(self.tunnel_entries(it), inbound_only=self.inst_on(it))
               for it in self.items if it["id"] in ids}
        for i in ids:                                  # TR1: "exe:<مسیر>"
            if str(i).startswith("exe:"):
                out[i] = dict(self.tunnel_entries(self.exe_item(i[4:])), inbound_only=False)
        return out

    def wide_rules_sig(self):
        """RL3: "" = لازم نیست TUN برای قانون‌ها روشن شود؛ وگرنه امضای قانون‌ها (تغییر مسیر برنامه = همگام‌سازی)."""
        if (getattr(self, "_user_off", False) or not self.admin or self.engine() != "builtin"
                or not self.scoped_rules() or not self.core.installed()):
            return ""
        return "rules" + json.dumps([self.scoped_rules(), self.rule_apps_opts()], sort_keys=True)

    def tunnel_sync(self):
        """کانفیگ هسته رو با self.tunnel_live هماهنگ می‌کنه: فقط rule-set، یا بالا آوردن/ری‌استارت هسته."""
        if not self.admin:
            raise NeedAdmin(fa_text('The built-in tunnel (TUN) needs Administrator rights.'))
        if not self.core.installed():
            self._bgq.put((self.core_missing_prompt, ()))      # امن از هر thread؛ روی thread اصلی نشون داده می‌شه
            raise ProxyError(fa_text('The tunnel core (sing-box) is not installed.'))
        ld = self.lockdown_on()
        self.clone_all()                                   # U21: قبل از ساخت کانفیگ، مسیر exe آیتم‌های تعارضی منحصربه‌فرد شود
        apps = []
        for iid, ref in self.tunnel_live.items():
            it = self.get(iid)
            if not it or self.inst_on(it):          # U19: پروفایل با پورت اختصاصی قانون مسیر exe ندارد
                continue
            ap = self.tunnel_app(it, ref)
            if not (ap["paths"] or ap["dirs"] or ap["regex"]):
                raise ProxyError(fa_text('"{0}": it is unclear which exe to tunnel. Set Target to an exe or fill in Process.').format(it['name']))
            apps.append(ap)
        if ld:      # Lockdown: همه‌ی آیتم‌های لیست‌شده؛ اکانتِ برنامه‌ی live مقدمه
            live = {a["id"]: a for a in apps}
            apps = [live.pop(a["id"], a) for a in self.lockdown_apps()] + list(live.values())
        gapps, glocked = self.guard_apps()                  # 9N: Guard (فقط تونل) و Block برنامه‌های بیرون از لیست
        have = {a["id"] for a in apps}
        apps += [a for a in gapps if a["id"] not in have]
        st = self.settings
        opts = {"cfg_dir": CFG_DIR, "log_level": self.core_cfg("log_level") or "info",
                "manual_proxy": {"type": st.get("proxy_type"), "host": st.get("proxy_host"), "port": st.get("proxy_port"),
                                 "user": st.get("proxy_user"), "pass": st.get("proxy_pass")}}
        ts = self.tstore.data.get("settings") or {}
        opts.update({k: ts[k] for k in TUN_DEFAULTS if k in ts})
        opts["lockdown"] = ld
        if getattr(self, "_connected", False) or getattr(self, "_cx_busy", False):     # دکمه‌ی Connect: حساب پیش‌فرض آماده باشد
            opts["connect_ref"] = self.tstore.data.get("default_account") or ""
        sp_ref = self.sysproxy_ref()                            # P6: ترافیک پروکسی سیستم (mixed-in) از کدوم اکانت بره
        if sp_ref:
            opts["mixed_account"] = sp_ref
        opts["tunnel_all_ref"] = self.tunnel_all_ref()          # P5 ("" = خاموش)
        if opts["tunnel_all_ref"]:
            opts["free_apps"] = self.tunnel_all_free_apps()
        listed = {a["id"] for a in apps}
        opts["locked_apps"] = [self.tunnel_entries(i) for i in self.items
                               if i.get("strict") and i["id"] not in listed] + glocked
        idle = []                  # U18: آیتم‌های لیست‌شده‌ی غیر Running -> فقط ساختار کانفیگ ثابت می‌ماند (rule-set خالی)
        for i in self.items:
            if i["id"] in listed:
                continue
            iref = self.tunnel_ref(i)
            if not iref or iref == "manual" or self.inst_on(i):
                continue
            ent = self.tunnel_entries(i)
            if ent["paths"] or ent["dirs"] or ent["regex"]:
                idle.append({"id": i["id"], "account": iref, "direct_extra": i.get("direct_extra", "")})
        opts["idle_apps"] = idle
        opts["ps_live_ids"] = list(self.tunnel_live)          # سایفون فقط برای برنامه‌های در حال اجرا
        opts["inst_apps"] = self.inst_apps()                    # U19
        opts["rule_apps"] = self.rule_apps_opts()               # RL6
        opts["always_free"] = self.free_paths()                # X3: Release = «آزادِ قطعی» (direct صریح، اول از همهٔ قانون‌ها)
        opts["dns_account"] = self.tstore.data.get("default_account") or ""
        try:
            if not self.core.session:
                self.core.new_session()
            with self.tstore.lock:
                cfg, info = build_singbox_config(self.tstore.data, "live", self.core.session, apps, opts)
            for w in info["warnings"]:
                self.log("tunnel: " + w)
            key = json.dumps(cfg, sort_keys=True)
            if self.core.running() and key == self._tcfg:
                write_rulesets(CFG_DIR, info["rulesets"])
                return
            path = write_config_files(CFG_DIR, "live.json", cfg, info)
            ok, out = self.core.check_config(path)
            if not ok:
                raise CoreError("sing-box check:\n" + out)
            if self.core.running():
                self.killswitch_engage(crash=False)      # در فاصله‌ی ری‌استارت نشت نکنه
                self.core.stop()
            self._user_off = False
            self.core.start(path, self.core.session, skip_check=True)
            self._tcfg = key
            self.killswitch_release()
        except (ConfigError, CoreError, OSError) as e:
            raise ProxyError(fa_text('The tunnel is not ready:\n{0}').format(e))

    def core_missing_prompt(self):
        """9A.5: هسته نصب نیست -> پیام فارسی با دکمه‌ی مستقیم «دانلود هسته»."""
        if getattr(self, "_core_prompt_open", False) or self.core.installed():
            return
        t = getattr(self, "_core_unpack", None)
        if t is not None and t.is_alive():              # V9: هسته‌ی داخل exe در حال استخراج است
            self.flash(fa_text('The core is getting ready; try again in a few seconds'), 6)
            return
        self._core_prompt_open = True
        try:
            if messagebox.askyesno(
                    "Tunnel",
                    fa_text('The tunnel core (sing-box) is not installed yet, and tunneled programs cannot run without it.\n\nDownload it now? ("Yes" opens Core settings with "Download tested" and shows it to you before downloading.)'), parent=self):
                self.core_dialog(auto_download=True)
        finally:
            self._core_prompt_open = False

    def tunnel_preflight(self, ref):
        """6.5: قبل از اجرای برنامه، اکانت باید جواب بده."""
        try:
            if ref.startswith(GROUP_PREFIX):              # گروه Auto: کافیه یکی از اعضا جواب بده (موازی)
                with self.tstore.lock:
                    g = find_group(self.tstore.data, ref)
                    tags = [acct_tag(a) for a in group_members(self.tstore.data, g)] if g else []
                got = []
                run_parallel(tags, self.core.clash.delay, 16, threading.Event(),
                             lambda _t, ok, val: got.append(val) if ok and val > 0 else None)
                if not got:
                    raise CoreError(fa_text('No member of the group answered'))
                ms = min(got)
            else:
                ms = self.core.clash.delay(ref if ref == "manual" or ref.startswith(CHAIN_PREFIX) else "acct-" + ref)
        except CoreError as e:
            raise ProxyError(fa_text('The account did not answer:\n{0}').format(e))
        self.log(f"tunnel: preflight OK {ms} ms")

    def tunnel_drop(self, *iids):
        for i in iids:
            self.tunnel_live.pop(i, None)
        if not self.tunnel_live:
            self.killswitch_release()
            # Lockdown: بدون هسته هیچ برنامه‌ای اینترنت نداره، پس بیکار هم روشن می‌مونه
            if self.guards_active() or self.tunnel_all_on() or self.wide_rules_sig():
                try:
                    self.tunnel_sync()
                except Exception as e:
                    self.log(f"guard: sync failed: {e}")
            elif self.monitor_wanted():
                pass                                   # رصد ترافیک: تا وقتی برنامه‌ای Running است هسته روشن می‌ماند
            elif getattr(self, "_connected", False):
                pass                                   # Y4: کاربر با دکمه‌ی Connect هسته را روشن کرده؛ فقط Disconnect آن را می‌بندد
            elif not self.lockdown_on() and self.settings.get("stop_idle", True) and self.core.state != "stopped":
                self.core.stop()
                self._tcfg = None

