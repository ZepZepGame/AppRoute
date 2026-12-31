    # ---------- ساعت شنی: پیام‌های «...» و هر وقت رابط چند لحظه قفل شود (158a) ----------
    def busy_start(self):
        if getattr(self, "_busy", None) is None:
            self._busy = BusyOverlay()
            self._busy.wait_text = fa_text("Working, please wait...")
            if self._busy.ok:
                try:                                   # ویندوز پنجره‌ی مشغول را سفید و «Not responding» نکند
                    import ctypes
                    ctypes.WinDLL("user32").DisableProcessWindowsGhosting()
                except Exception:
                    pass
                self.busy_beat()

    def busy_beat(self):
        """ضربان رشته‌ی رابط؛ تا این اجرا می‌شود برنامه قفل نیست."""
        try:
            self.busy_sync()
        finally:
            self.after(150, self.busy_beat)

    def busy_sync(self):
        ov = getattr(self, "_busy", None)
        if ov is None or not ov.ok:
            return
        note = getattr(self, "_flash", None)
        text = ""
        if note and time.time() < note[1] and str(note[0]).rstrip().endswith(("...", "\u2026")):
            text = str(note[0])
        ended = bool(ov.text) and not text
        try:
            ov.anchor = None                  # WP1: همیشه یک جای ثابت (پایین، وسط ناحیه‌ی کار صفحه‌ی اصلی)
            pal = getattr(self, "_pal", None)
            if pal:
                ov.colors = (pal["surface2"], pal["fg"], "#e8b339", pal["border"])
            ov.text = text
            ov.last_beat = time.monotonic()
            if (text and ov.foreground_ours()) or ended:        # به‌جای toast بی‌حرکت؛ و پاک کردن پیام تمام‌شده
                self.toast_hide()
                self.mini_toast_hide()
        except tk.TclError:
            pass


    FA_UI.setdefault("Working, please wait...", "در حال انجام کار، لطفا صبر کن...")

    # ---------- UX0: زمان هر مرحله‌ی اجرا در لاگ (خط‌های «time:»؛ بدون نام و آدرس) ----------
    def _timed(label, fn, low=100):
        def run(*args, **kw):
            t0 = time.monotonic()
            try:
                return fn(*args, **kw)
            finally:
                ms = int((time.monotonic() - t0) * 1000)
                if ms >= low:
                    args[0].log(f"time: {label} {ms} ms") if label.startswith("app.") else run.log(f"time: {label} {ms} ms")
        return run

    def _timed_core(sync, timed):
        def run(self):
            core = self.core
            if not getattr(core, "_ux_timed", False):
                core._ux_timed = True
                for name, n in (("check_config", 2), ("stop", 3), ("start", 3)):
                    w = timed("core." + name, getattr(core, name))
                    w.log = self.log

                    def staged(*a, _w=w, _n=n, **kw):
                        self.launch_stage(_n)
                        return _w(*a, **kw)
                    setattr(core, name, staged)
            self.launch_stage(1)
            return sync(self)
        return run

    tunnel_sync = _timed("app.tunnel_sync", _timed_core(tunnel_sync, _timed))
    lock_apply = _timed("app.lock_apply", lock_apply)
    clone_all = _timed("app.clone_all", clone_all)
    tunnel_preflight = _timed("app.tunnel_preflight", tunnel_preflight)
    inst_prepare = _timed("app.inst_prepare", inst_prepare)

    # ---------- UX4: واکنش فوری به کلیک؛ کلیک دوم برنامه را دوباره اجرا نکند ----------
    def _once(fn):
        def start(self, iid, auto=False, _delayed=False):
            until = self.__dict__.setdefault("_launching", {})
            manual = not auto and not _delayed
            if manual and time.monotonic() < until.get(iid, 0):
                return
            until[iid] = float("inf")
            self._launch_now = True
            note = None
            try:
                it = self.get(iid)
                if manual and it and self.states.get(iid) != "running":
                    note = fa_text("Starting {0}...").format(it["name"])
                    self.flash(note, 60)
                    self.launching_show()           # UX4: خود ردیف/آیکون هم «در حال اجرا»
                    self.update_idletasks()
                return fn(self, iid, auto, _delayed)
            finally:
                self._launch_now = False
                until[iid] = time.monotonic() + 1.5      # کلیک‌های صف‌شده هنگام قفل بودن رابط
                if note and getattr(self, "_flash", None) and self._flash[0] == note:
                    self._flash = None
        return start

    start = _timed("app.start", _once(start))
    del _timed, _timed_core, _once

    # ---------- UX4: نشان «در حال اجرا...» روی ردیف، آیکون و کاشی Mini ----------
    def is_launching(self, iid):
        return (self.__dict__.get("_launching", {}).get(iid) == float("inf")
                and self.states.get(iid) != "running")

    def launching_mark(self):
        for iid in list(self.__dict__.get("_launching", {})):
            if self.is_launching(iid) and self.tree.exists(iid):
                self.tree.set(iid, "status", fa_text("\u25cc Starting..."))

    def launching_show(self):
        try:
            self.launching_mark()
            if getattr(self, "grid_view", None) is not None:
                self.grid_view.redraw()
            if self.mini_active() and getattr(self, "mini_tiles", None) is not None:
                self.mini_tiles.redraw()
        except (tk.TclError, AttributeError):
            pass

    def _mark_rows(fn):
        def update_rows(self):
            fn(self)
            self.launching_mark()
            self.relock_tick()
        return update_rows

    def _mark_icon(fn):
        def icon_view_state(self, it, *args, **kw):
            img, state, text = fn(self, it, *args, **kw)
            if self.is_launching(it["id"]):
                text = fa_text("\u25cc Starting...")
            return img, state, text
        return icon_view_state

    update_rows = _mark_rows(update_rows)
    icon_view_state = _mark_icon(icon_view_state)
    del _mark_rows, _mark_icon
    FA_UI.setdefault("\u25cc Starting...", "\u25cc در حال اجرا...")
    FA_UI.setdefault("Starting {0}...", "در حال اجرای «{0}»...")

    # ---------- UX2: مرحله‌ی در جریان (فقط هنگام اجرای برنامه) ----------
    LAUNCH_STAGES = ("Step 1 of 4: preparing the tunnel...", "Step 2 of 4: checking the settings...",
                     "Step 3 of 4: starting the core...", "Step 4 of 4: testing the account...")

    def launch_stage(self, n):
        if getattr(self, "_launch_now", False):
            self.flash(fa_text(self.LAUNCH_STAGES[n - 1]), 60)
            self.busy_sync()
            self.update_idletasks()

    PF_TRIES = 4
    PF_NAMES = ("First test", "Second test", "Third test", "Fourth test")

    def _staged_preflight(fn):
        def tunnel_preflight(self, ref):
            self.launch_stage(4)
            if not getattr(self, "_launch_manual", False) or threading.current_thread() is not threading.main_thread():
                return fn(self, ref)                     # اجرای خودکار: یک تست، بدون پنجره
            prog, stop = {"n": 1}, threading.Event()

            def work():
                for n in range(1, self.PF_TRIES + 1):
                    prog["n"] = n
                    try:
                        return fn(self, ref)
                    except ProxyError:
                        self.log(f"tunnel: preflight attempt {n}/{self.PF_TRIES} failed")
                        if n == self.PF_TRIES or stop.wait(1.5):
                            raise
            try:
                return self.off_ui(work, prog, stop)
            except ProxyError:
                self._pf_failed = True                   # start: پنجره‌ی «تست دوباره / آزاد»
                raise
        return tunnel_preflight

    tunnel_preflight = _staged_preflight(tunnel_preflight)
    del _staged_preflight

    # ---------- UX3: خطای اجرا با دکمه‌ی حل ----------
    def start_error(self, iid, err):
        it = self.get(iid)
        if not it:
            return

        def again():
            self.__dict__.setdefault("_launching", {}).pop(iid, None)
            self.start(iid)

        def other():
            cur = self.tunnel_ref(it)
            pick = next((a for a in self.connect_candidates()[0] if a["id"] != cur), None)
            if not pick:
                self.flash(fa_text('No other healthy account found; retest the accounts or update the subscription first.'), 9)
                return
            q = fa_text('Use account "{0}" for "{1}" and start it?').format(pick.get("name") or "?", it["name"])
            if messagebox.askyesno("Fix it", q, parent=self):
                it["tunnel"] = pick["id"]
                self.save_soon()
                again()

        def direct():                                  # فقط همین بار؛ انتخاب ذخیره‌شده عوض نمی‌شود
            if not messagebox.askyesno("Fix it", fa_text('Run "{0}" this time without VPN?').format(it["name"]), parent=self):
                return
            old = it.get("tunnel", "")
            it["tunnel"] = "off"
            try:
                again()
            finally:
                it["tunnel"] = old
                self.save_soon()

        def direct_locked():                           # «فقط تونل»: تایید صریح؛ قفل بعد از بسته شدن برمی‌گردد
            q = fa_text('"{0}" is "tunnel only". Run it once WITHOUT VPN?\nYour real IP will be visible. The lock is off until the program closes, then it is put back.').format(it["name"])
            if not messagebox.askyesno("Fix it", q, parent=self, icon="warning", default="no"):
                return
            old = it.get("tunnel", "")
            it["tunnel"], it["relock"] = "off", True
            self._relock_hold = iid                    # تا پایان اجرا تایمر قفل را زود برنگرداند
            try:
                self.log(f"tunnel only: {it['name']!r} run without VPN once (user confirmed)")
                again()
            finally:
                self._relock_hold = None
                it["tunnel"] = old
                self.save_soon()

        acts = [("Test again", again), ("Another account", other)]
        if not it.get("strict"):
            acts.append(("Free (no VPN)", direct))
        elif not self.lockdown_on() and not adv_cfg(it)["delay_s"]:      # Lockdown/تأخیر شروع: اجرای مستقیم ندارد
            acts.append(("Free (no VPN)", direct_locked))
        acts += [a for a in self.fix_actions(for_error=True) if a[0] in ("Run as Administrator", "Get core")]
        text = fa_text('"{0}" did not start, because the VPN connection is not ready.').format(it["name"])
        self.fix_show("Fix it", text + "\n\n" + str(err)[:400], acts)

    def relock_tick(self):
        """UX3: قفل «فقط تونل» که برای یک اجرای مستقیم برداشته شد، بعد از بسته شدن برنامه دوباره ساخته می‌شود."""
        for it in self.items:
            iid = it["id"]
            if (not it.get("relock") or iid == getattr(self, "_relock_hold", None)
                    or self.states.get(iid) == "running" or self.grace.get(iid, 0) > time.time()):
                continue
            it.pop("relock")
            it["strict"] = True
            try:
                self.lock_apply(it)
                self.log(f"tunnel only: lock restored for {it['name']!r}")
            except Exception as e:                     # strict می‌ماند؛ Start بعدی قفل را دوباره می‌سازد
                self.log(f"tunnel only: lock not restored for {it['name']!r}: {type(e).__name__}")
                self.flash(fa_text('The "tunnel only" lock of "{0}" was not put back; run the manager as Administrator and start it once.').format(it["name"]), 15, level="safety")
            self.save_soon()

    FA_UI.setdefault('"{0}" is "tunnel only". Run it once WITHOUT VPN?\nYour real IP will be visible. The lock is off until the program closes, then it is put back.',
                     "«{0}» روی «فقط تونل» است. یک بار بدون تونل اجرا شود؟\nآی‌پی واقعی تو دیده می‌شود. قفل تا بسته شدن برنامه برداشته می‌شود و بعد برمی‌گردد.")
    FA_UI.setdefault('The "tunnel only" lock of "{0}" was not put back; run the manager as Administrator and start it once.',
                     "قفل «فقط تونل» برای «{0}» برنگشت؛ مدیر را با دسترسی ادمین اجرا کن و یک بار برنامه را اجرا کن.")
    FA_UI.setdefault("Step 1 of 4: preparing the tunnel...", "مرحله‌ی ۱ از ۴: آماده کردن تونل...")
    FA_UI.setdefault("Step 2 of 4: checking the settings...", "مرحله‌ی ۲ از ۴: بررسی تنظیمات...")
    FA_UI.setdefault("Step 3 of 4: starting the core...", "مرحله‌ی ۳ از ۴: روشن کردن هسته...")
    FA_UI.setdefault("Step 4 of 4: testing the account...", "مرحله‌ی ۴ از ۴: آزمایش اکانت...")
    FA_UI.setdefault('Use account "{0}" for "{1}" and start it?', "اکانت «{0}» برای «{1}» انتخاب و برنامه اجرا شود؟")
    FA_UI.setdefault('Run "{0}" this time without VPN?', "«{0}» فقط همین بار بدون تونل اجرا شود؟")
    FA_UI.setdefault('"{0}" did not start, because the VPN connection is not ready.', "«{0}» اجرا نشد، چون اتصال تونل آماده نیست.")
    FA_UI.setdefault("Try again", "تلاش دوباره")
    FA_UI.setdefault("Another account", "اکانت دیگر")
    FA_UI.setdefault("Run without VPN", "اجرای مستقیم")

    # ---------- UX5: وضعیت در یک نگاه (علامت رنگی + جمله + پرچم کشور و پینگ اکانت پیش‌فرض) ----------
    def _status_plus(fn):
        def status_line_sync(self):
            fn(self)
            lbl = getattr(self, "status_lbl", None)
            if lbl is None:
                return
            try:
                state = self.conn_state()["state"]
                text = self.CONN_STYLE[state][0] + " " + str(lbl.cget("text"))
                flag = None
                a = self.tstore.get_account(self.tstore.data.get("default_account") or "")
                if a and state != "off" and self.core.running():
                    if (a.get("delay_ms") or 0) > 0:
                        text += "  |  " + fa_text("Default account ping: {0} ms").format(a["delay_ms"])
                    geo = account_geo(a)
                    flag = self.tdash_flag(geo["cc"]) if geo else None
                lbl.configure(text=text, image=flag or "", compound="right")
            except (tk.TclError, AttributeError, KeyError):
                pass
        return status_line_sync

    status_line_sync = _status_plus(status_line_sync)
    del _status_plus
    FA_UI.setdefault("Default account ping: {0} ms", "پینگ اکانت پیش‌فرض: {0} میلی‌ثانیه")

    # ---------- UX1: تست اکانت (کندترین مرحله) بیرون از رشته‌ی رابط، با دکمه‌ی لغو ----------
    class LaunchCancelled(Exception):
        pass

    def off_ui(self, work, prog=None, stop_ev=None):
        """work (بدون Tk) در thread؛ رابط زنده می‌ماند. فقط هنگام اجرای دستی."""
        if not getattr(self, "_launch_manual", False) or threading.current_thread() is not threading.main_thread():
            return work()
        res, stop, done = [], [], tk.BooleanVar(self)
        t0, info = time.monotonic(), tk.StringVar(self)

        def show():
            text = fa_text("{0} s").format(int(time.monotonic() - t0))
            if prog:
                text = fa_text(self.PF_NAMES[prog["n"] - 1]) + " \u00b7 " + text
                note = fa_text("The previous test failed; testing again") if prog["n"] > 1 else " "
                text = note + "\n" + text               # همیشه دو خط؛ ارتفاع پنجره عوض نشود
            info.set(text)

        def run():
            try:
                res.append((True, work()))
            except Exception as e:
                res.append((False, e))

        def cancel():
            stop.append(1)
            done.set(True)

        def poll():
            if done.get():
                return
            show()
            if res:
                done.set(True)
            else:
                self.after(100, poll)
        w = tk.Toplevel(self)
        self._waiting, self._flash = True, None          # تایمرها و tray/IPC تا پایان صبر می‌کنند
        try:
            w.title("VPN")
            if self.winfo_viewable():
                w.transient(self)
            steps = [("\u25b6 " if i == 3 else "\u2713 ") + fa_text(s) for i, s in enumerate(self.LAUNCH_STAGES)]
            ttk.Label(w, text="\n".join(steps), padding=(16, 16, 16, 8), justify="right" if get_lang() == "fa" else "left").pack()
            if prog:                                         # اندازه‌ی پنجره با بلندترین متن گرفته شود
                info.set(fa_text("The previous test failed; testing again") + "\n" + fa_text(self.PF_NAMES[-1])
                         + " \u00b7 " + fa_text("{0} s").format(999))
            ttk.Label(w, textvariable=info, padding=(16, 0, 16, 12), justify="center").pack()
            ttk.Button(w, text="Cancel", command=cancel).pack(pady=(0, 12))
            self._center(w)                                  # WP2
            show()
            w.protocol("WM_DELETE_WINDOW", cancel)
            threading.Thread(target=run, daemon=True).start()
            w.update_idletasks()
            try:
                w.grab_set()                             # کلیک روی بقیه‌ی برنامه بسته است
            except tk.TclError:
                pass
            poll()
            if not done.get():
                self.wait_variable(done)
        finally:
            self._waiting = False
            if stop_ev:
                stop_ev.set()                            # لغو: تست بعدی شروع نشود
            w.destroy()
        if stop:
            raise self.LaunchCancelled()
        ok, val = res[0]
        if not ok:
            raise val
        return val

    def _hold(fn, again=0):
        """هنگام انتظار اجرا نشود؛ again>0 = بعدا دوباره صدا زده شود."""
        def held(self, *args, **kw):
            if getattr(self, "_waiting", False):
                if again:
                    self.after(again, lambda: held(self, *args, **kw))
                return None
            return fn(self, *args, **kw)
        return held

    def _cancellable(fn):
        def start(self, iid, auto=False, _delayed=False):
            self._launch_manual = not auto and not _delayed
            self._pf_failed = False
            try:
                return fn(self, iid, auto, _delayed)
            except self.LaunchCancelled:                  # برنامه اجرا نمی‌شود؛ قفل «فقط تونل» می‌ماند
                self._flash = None
                self.tunnel_drop(iid)
                self.refresh_title()
                self.log("start: cancelled by user")
                self.flash(fa_text("Start cancelled"), 5)
        return start

    start = _hold(_cancellable(start), 500)
    tunnel_tick = _hold(tunnel_tick)
    tunnel_sync = _hold(tunnel_sync)
    on_window_close = _hold(on_window_close)
    _bg_poll = _hold(_bg_poll, 150)
    _core_watch = _hold(_core_watch, 1000)
    del _hold, _cancellable
    FA_UI.setdefault("Start cancelled", "اجرا لغو شد")
    FA_UI.setdefault("First test", "تست اول")
    FA_UI.setdefault("Second test", "تست دوم")
    FA_UI.setdefault("Third test", "تست سوم")
    FA_UI.setdefault("Fourth test", "تست چهارم")
    FA_UI.setdefault("{0} s", "{0} ثانیه")
    FA_UI.setdefault("The previous test failed; testing again", "تست قبلی ناموفق بود؛ دوباره تست می‌شود")
    FA_UI.setdefault("Test again", "تست دوباره")
    FA_UI.setdefault("Free (no VPN)", "آزاد (بدون تونل)")

    # ---------- UX6: تب تونل مرتب (نوار تست فقط هنگام تست، ستون خوانا، بنر فارسی) ----------
    DEFAULT_SETTINGS.setdefault("acc_simple", False)
    DEFAULT_SETTINGS.setdefault("acc_cols2", False)
    DEFAULT_SETTINGS.setdefault("acc_layout2", False)    # بدون این load کلید را دور می‌ریخت و عرض ستون‌ها هر اجرا برمی‌گشت
    ACC_MIN_WIDTHS = {"name": 120, "loc": 60, "speed": 60, "delay": 70, "health": 100, "apps": 150, "status": 90}
    ACC_NARROW = {"name": 220, "loc": 65, "status": 90, "speed": 75}       # چیدمان تازه (یک بار اعمال می‌شود)
    FA_UI.setdefault("Speed", "سرعت")

    def acc_tools_sync(self):
        """خنثی شد: test_cancel_btn/ft_btn هیچ‌وقت عضو WrapBar نبودن (داخل _acc_prog_one/_acc_prog_full از 260 هستن)؛
        نمایش/پنهانی همین دو نوار از قبل با acc_progress_sync (260) درست انجام می‌شه. FIX: رفع AttributeError 'Frame' object has no attribute '_hidden'."""
        return

    def _tidy_tab(fn):
        def build_tunnel_tab(self, parent):
            fn(self, parent)
            tech = {"protocol", "ping", "address", "port", "network", "tls", "speed_up", "country", "isp", "dns"}
            if not self.settings.get("acc_cols2"):         # ZH3، یک بار: فقط اگر کاربر ستون‌ها را دستی عوض نکرده باشد
                old = set(self.settings.get("acc_hidden") or []) - {"group"}
                if not old or old == tech:
                    keep = {"star", "name", "loc", "status", "protocol", "speed", "delay"}
                    self.settings["acc_hidden"] = sorted(c[0] for c in self.ACC_COLS if c[0] not in keep)
                self.settings["acc_cols2"] = True
                self.save_soon()
            self.acc_apply_columns()
            for col, width in self.ACC_MIN_WIDTHS.items():
                if int(self.acc_tree.column(col, "width")) < width:
                    self.acc_tree.column(col, width=width)
            if not self.settings.get("acc_layout2"):
                for col, width in self.ACC_NARROW.items():
                    self.acc_tree.column(col, width=width)
                self.settings["acc_layout2"] = True
                self.acc_store_widths()
                self.save_soon()
            self.ft_lbl.configure(width=28)
            self.acc_tools_sync()
        return build_tunnel_tab

    def _tidy_tick(fn):
        def tunnel_ui_tick(self):
            self.acc_tools_sync()
            return fn(self)
        return tunnel_ui_tick

    def _fa_banner(fn):
        def tdash_state(self):
            level, text, acct = fn(self)
            m = re.match(r"(\d+) apps? tunneled(?: via (.*?))? \u00b7 others direct(.*)", text)
            if m and get_lang() == "fa":
                text = fa_text("Programs using the VPN: {0}; the rest connect directly").format(m.group(1)) + m.group(3)
            return level, text, acct
        return tdash_state

    build_tunnel_tab = _tidy_tab(build_tunnel_tab)
    tunnel_ui_tick = _tidy_tick(tunnel_ui_tick)
    tdash_state = _fa_banner(tdash_state)
    del _tidy_tab, _tidy_tick, _fa_banner
    FA_UI.setdefault("Programs using the VPN: {0}; the rest connect directly",
                     "{0} برنامه از تونل می‌روند؛ بقیه مستقیم وصل می‌شوند")

    # ---------- خواست کاربر: نوار داشبورد حذف؛ نمودار و گیج کنار متن وضعیت؛ متن کوتاه ----------
    TOPNET_W, TOPNET_H = 220, 42

    def topnet_draw(self):
        cv, pal = getattr(self, "top_cv", None), getattr(self, "_pal", None)
        if cv is None or not pal:
            return
        d, W, H = self._tdash, self.TOPNET_W, self.TOPNET_H
        cv.delete("all")
        cv.configure(background=pal["bg"], highlightthickness=0)      # هم‌رنگ زمینه‌ی زیرش
        small = (ui_font_family(self), 8)
        gw = 62                                             # گیج سمت راست
        sw = W - gw - 6
        for data, color in ((self._tdash_up, pal["dim"]), (self._tdash_down, pal["accent"])):
            if len(data) > 1:
                top, step = max(d.get("peak", 0.0), 1.0), sw / (SPARK_SAMPLES - 1)
                x0 = sw - step * (len(data) - 1)
                pts = [v for i, s in enumerate(data) for v in (x0 + i * step, H - 3 - (H - 18) * min(1.0, s / top))]
                cv.create_line(*pts, fill=color, width=2)
        cv.create_text(4, 2, text=f"\u2193 {fmt_speed(d['down'])}", fill=pal["accent"], font=small, anchor="nw")
        cv.create_text(sw, 2, text=f"\u2191 {fmt_speed(d['up'])}", fill=pal["dim"], font=small, anchor="ne")
        box = (W - gw + 8, 4, W - 8, 4 + gw - 16)
        cv.create_arc(*box, start=0, extent=180, style="arc", outline=pal["border"], width=5)
        level = max(0.0, min(1.0, d.get("g", 0.0)))
        if level > 0.01:
            cv.create_arc(*box, start=180, extent=-180 * level, style="arc", outline=pal["accent"], width=5)
        cv.create_text(W - gw / 2, H - 2, text=fmt_speed(d["total"]), fill=pal["fg"], font=small, anchor="s")

    def _no_banner(fn):
        def tdash_build(self, parent):
            old = fn(self, parent)
            old.pack_forget()
            self.top_cv = tk.Canvas(self.nb, width=self.TOPNET_W, height=self.TOPNET_H, highlightthickness=0, bd=0, cursor="hand2")
            self.top_cv.bind("<Button-1>", lambda e: self.active_retest(False))
            return old
        return tdash_build

    def _short_status(fn):
        def status_line_sync(self):
            fn(self)
            try:
                if self.conn_state()["state"] != "ok" or not self.core.running():
                    return
                a = self.tstore.get_account(self.tstore.data.get("default_account") or "")
                n = sum(1 for it in self.items if self.tunnel_ref(it))
                text = fa_text("Connected \u00b7 {0} programs").format(n)
                if a and (a.get("delay_ms") or 0) > 0:
                    text += " \u00b7 " + fa_text("ping {0}").format(a["delay_ms"])
                self.status_lbl.configure(text=text)
            except (tk.TclError, AttributeError, KeyError):
                pass
        return status_line_sync

    def _net_tick(fn):
        def tunnel_ui_tick(self):
            fn(self)
            self.topnet_draw()
        return tunnel_ui_tick

    tdash_build = _no_banner(tdash_build)
    status_line_sync = _short_status(status_line_sync)
    tunnel_ui_tick = _net_tick(tunnel_ui_tick)
    del _no_banner, _short_status, _net_tick
    FA_UI.setdefault("Connected \u00b7 {0} programs", "وصل هستی · {0} برنامه")
    FA_UI.setdefault("ping {0}", "پینگ {0}")
