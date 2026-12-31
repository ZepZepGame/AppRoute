    # ---------- Y5: «رفعش کن» (Fix it) + Y7: Quick check یک‌پنجره‌ای ----------
    # fix_actions() -> [(برچسب، تابع)] از وضعیت U27 (362: _conn["why"]) و محیط؛ نشانگر، دیالوگ جزئیات، Mini و خطای Connect همه از آن استفاده می‌کنند.
    # هیچ اقدامِ کم‌کننده‌ی امنیت (Restore internet، Go direct، خاموش‌کردن پروکسی) بدون تایید کاربر انجام نمی‌شود؛ هر اقدام با self.log.
    # R6: در پیام/لاگ فقط اسم اکانت و نام برنامه‌ها می‌آید، نه آدرس/UUID/IP کامل.
    FIX_PROCS = ("v2rayn.exe", "v2rayng.exe", "clash.exe", "clash-verge.exe", "clash-win64.exe", "mihomo.exe",
                 "wireguard.exe", "openvpn.exe", "nekoray.exe", "nekobox.exe", "hiddify.exe", "xray.exe", "sing-box.exe")
    FIX_ADAPTER_WORDS = ("wintun", "tap-windows", "wireguard", "openvpn", "tun adapter")

    def fix_actions(self, for_error=False):
        """for_error=True: دکمه‌ی Connect حذف می‌شود (وگرنه خطای Connect دوباره Connect را پیشنهاد می‌دهد)."""
        why = (self.conn_state() or {}).get("why", "")
        acts = []
        if not self.admin:
            acts.append(("Run as Administrator", lambda: self.restart_admin(ask=False)))
        try:
            if not self.core.installed():
                acts.append(("Get core", self.core_missing_prompt))
        except Exception:
            pass
        if why == "idle" and not for_error:
            acts.append(("Turn on core", self.connect_toggle))
        if why == "net_off" and self.lockdown_on():
            acts.append(("Restore internet", self.fix_restore_internet))
        if why in ("tun_bad", "acct_bad", "acct_health"):
            acts.append(("Test accounts again", self.fix_retest))
            acts.append(("Next healthy account", self.fix_next_account))
            acts.append(("Go direct", self.fix_go_direct))
        acts.append(("Test again", self.fix_recheck))
        seen, out = set(), []
        for lab, fn in acts:
            if lab not in seen:
                seen.add(lab)
                out.append((lab, fn))
        return out

    def fix_log(self, what):
        self.log("fix: " + what)

    def fix_recheck(self):
        self.fix_log("re-check")
        self.flash(fa_text('Checking again...'), 4)
        self.conn_probe_start()

    def fix_retest(self):
        """Real delay همه‌ی اکانت‌ها، بعد بررسی دوباره‌ی اتصال."""
        self.fix_log("re-test accounts")
        if not self._test_busy:
            self.acc_test("real", "all")
        self.flash(fa_text('Testing accounts...'), 8)

        def poll(n=[0]):
            if self._test_busy and n[0] < 300:
                n[0] += 1
                return self.after(1000, poll)
            self.conn_probe_start()
        self.after(1500, poll)

    def fix_next_account(self):
        cur = self.tstore.data.get("default_account") or ""
        cands, ranks = self.connect_candidates()
        pick = next(((a, r) for a, r in zip(cands, ranks) if a["id"] != cur), None)
        if not pick:
            self.flash(fa_text('No other healthy account found; retest the accounts or update the subscription first.'), 9)
            return
        a, r = pick
        nm = a.get("name") or "?"
        q = fa_text('Switch to account "{0}" ({1} ms)?').format(nm, a.get('delay_ms')) + (fa_text('\n(This account is suspicious/unstable)') if r else "")
        if not messagebox.askyesno("Fix it", q, parent=self):
            return
        self.tstore.set_default(a["id"])
        self.tstore.save()
        self.fix_log(f"default account -> {a['id'][:6]}")
        try:
            self.acc_refresh()
        except Exception:
            pass
        if self.core.running():
            try:
                self._tcfg = None
                self.tunnel_sync()
            except (NeedAdmin, ProxyError, CoreError, ConfigError, OSError) as e:
                self.fix_log(f"resync failed: {type(e).__name__}")
        self.flash(fa_text('Account "{0}" selected.').format(nm), 7)
        self.after(2000, self.conn_probe_start)

    def fix_restore_internet(self):
        if not messagebox.askyesno("Fix it", fa_text('Turn Lockdown off to get internet back?\n(Programs run unprotected until you turn Lockdown on again.)'), parent=self):
            return
        self.fix_log("restore internet")
        self.lockdown_turn_off()
        self.after(2000, self.conn_probe_start)

    def fix_go_direct(self):
        if not messagebox.askyesno("Fix it", fa_text('Turn the core off so programs go direct (without VPN)?'), parent=self):
            return
        self.fix_log("go direct")
        self.connect_stop()

    def fix_programs(self):
        """ST2: برنامه‌هایی که اکانت‌شان جواب نمی‌دهد (از آخرین بررسی U27)."""
        bad = set((self.conn_state() or {}).get("bad_tags") or ())
        if not bad:
            return []
        return [it for it in self.items if it["id"] in self.tunnel_live
                and (self.tunnel_live[it["id"]] if str(self.tunnel_live[it["id"]]).startswith(("manual", CHAIN_PREFIX))
                     else f"acct-{self.tunnel_live[it['id']]}") in bad]

    def fix_program_list(self, parent, items):
        """آیکون + نام، مثل پنجره‌ی خروج (370 exit_running_dialog)."""
        box = ttk.Frame(parent)
        box.pack(fill="x", pady=(0, 10))
        tv = ttk.Treeview(box, columns=(), show="tree", height=min(len(items), 8), selectmode="none")
        tv.column("#0", width=360)
        tv._imgs = []                                          # نگه داشتن مرجع تصویرها
        for it in items:
            size, name = 18, str(it.get("name") or "?")
            data = (self.icons.get(it.get("icon"), it.get("target"), size)
                    or self.icons.stand_in(it.get("icon"), it.get("target"), size) or fallback_bgra(size, name))
            img = tk.PhotoImage(master=tv, data=base64.b64encode(rgba_png(size, size, data)))
            tv._imgs.append(img)
            tv.insert("", "end", text=" " + name, image=img)
        tv.pack(side="left", fill="x", expand=True)
        if len(items) > 8:
            sb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
            tv.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")

    def fix_show(self, title, text, actions, items=()):
        """پنجره‌ی ساده: جمله + دکمه‌های رفع + Close. غیرمودال تا نشانگر/Connect قفل نشود."""
        old = getattr(self, "_fix_win", None)
        try:
            if old is not None and old.winfo_exists():
                old.destroy()
        except tk.TclError:
            pass
        w = self._fix_win = tk.Toplevel(self)
        w.title(title)
        w.transient(self)
        frm = ttk.Frame(w, padding=14)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=text, wraplength=420, justify="right", anchor="e").pack(fill="x", pady=(0, 10))
        if items:
            self.fix_program_list(frm, items)
        bf = ttk.Frame(frm)
        bf.pack(anchor="e")

        def run(fn):
            w.destroy()
            fn()
        for lab, fn in actions:
            ttk.Button(bf, text=lab, command=lambda f=fn: run(f)).pack(side="left", padx=3)
        ttk.Button(bf, text="Close", command=w.destroy).pack(side="left", padx=3)
        w.update_idletasks()
        try:
            x, y = self.dialog_spot(w.winfo_width(), w.winfo_height())      # MB1: پنجره‌ی اصلی پنهان (Mini) = وسط صفحه
            w.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def fix_dialog(self):
        st = self.conn_state()
        text = st["msg"] + ("\n" + st["detail"] if st.get("detail") else "")
        self.fix_show("Fix it", text, self.fix_actions(), self.fix_programs())

    # ---------- Y7: Quick check ----------
    def foreign_core(self, low_tasks, name, ours_running):
        """آیا پروسس هم‌نامِ در حال اجرا مال برنامه‌ی دیگری است؟ RQ3: هر هسته‌ای (امروز یا بعدا) زیر پوشه‌ی داده یا داخل exe باشد مال خودمان است."""
        if '"' + name + '"' not in low_tasks:
            return False
        own = tuple(os.path.normcase(os.path.abspath(d)) + os.sep for d in (SM_DIR, getattr(sys, "_MEIPASS", None)) if d)
        pids = re.findall('"' + re.escape(name) + r'","(\d+)"', low_tasks)
        paths = [p for p in (self.pid_path(int(x)) for x in pids) if p]
        if paths:
            return any(not os.path.normcase(os.path.abspath(p)).startswith(own) for p in paths)
        # مسیر خوانده نشد: با Admin یعنی پروسس تا این لحظه بسته شده (مثلا هسته‌ی تست کوتاه‌عمر خودمان)
        return not ours_running and not self.admin

    @staticmethod
    def pid_path(pid):
        """مسیر exe یک PID (فقط ویندوز)؛ خوانده نشد = رشته‌ی خالی."""
        if not IS_WIN:
            return ""
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD)]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return ""
        try:
            buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else ""
        finally:
            k.CloseHandle(h)

    def qc_conflicts(self, tasks, adapters, ours_running):
        """متن tasklist و آداپتورهای Up -> لیست اسم‌های VPN/پروکسی دیگر. وقتی هسته‌ی خودمان روشن است آداپتور TUN و sing-box خودمان حساب نمی‌شود."""
        low_t = (tasks or "").lower()
        names = []
        for p in self.FIX_PROCS:
            if self.foreign_core(low_t, p, ours_running):
                names.append(p[:-4])
        if not ours_running:
            for line in (adapters or "").lower().splitlines():
                if any(wd in line for wd in self.FIX_ADAPTER_WORDS):
                    names.append("adapter: " + line.strip()[:40])
                    break
        return names

    @staticmethod
    def qc_scan(want_cmds):
        """thread پس‌زمینه، فقط خواندن (بدون دست زدن به Tk یا سیستم). -> {net, tasks, adapters, proxy}"""
        def tcp(host, p, t=3.0):
            try:
                with socket.create_connection((host, p), timeout=t):
                    return True
            except OSError:
                return False

        def run(cmd):
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=10, creationflags=NO_WINDOW)
                return r.stdout or ""
            except (OSError, subprocess.SubprocessError):
                return ""
        res = {"net": any(tcp(h, p) for h, p in (("www.msftconnecttest.com", 80), ("8.8.8.8", 443), ("1.1.1.1", 443))),
               "tasks": "", "adapters": "", "proxy": None}
        if want_cmds:
            res["tasks"] = run(["tasklist", "/FO", "CSV", "/NH"])
            res["adapters"] = run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                   "Get-NetAdapter | Where-Object Status -eq 'Up' | ForEach-Object { $_.InterfaceDescription }"])
        try:
            res["proxy"] = win_proxy_get()
        except Exception:
            res["proxy"] = None
        return res

    def quick_check(self, on_ok, on_cancel, startup=False):
        """چهار ردیف: Administrator، هسته، اینترنت مستقیم، تداخل با VPN/پروکسی دیگر. همه سالم = بدون پنجره (فقط لاگ)."""
        if getattr(self, "_qc_busy", False):
            return
        self._qc_busy = True
        admin_ok = bool(self.admin)
        try:
            core_ok = bool(self.core.installed())
            ours = bool(self.core.running())
        except Exception:
            core_ok, ours = False, False

        def done(ok, res):
            self._qc_busy = False
            if not ok:
                self.log(f"quick check: scan failed: {type(res).__name__}")
                return on_ok()                                   # خود چک خراب شد؛ کاربر را گیر نینداز
            self.qc_finish(admin_ok, core_ok, ours, res, on_ok, on_cancel, startup)
        self.run_bg(lambda: self.qc_scan(True), done)

    def qc_ignore(self, key):
        ign = set(self.settings.get("qc_ignore", []))
        ign.add(key)
        self.settings["qc_ignore"] = sorted(ign)
        self.save()

    def qc_finish(self, admin_ok, core_ok, ours, res, on_ok, on_cancel, startup):
        ign = set(self.settings.get("qc_ignore", []))
        reasons = self.qc_conflicts(res["tasks"], res["adapters"], ours)
        px = res.get("proxy")
        foreign_px = bool(px and ((px["enable"] and px["server"]) or px["pac"]) and not self.sysproxy_is_ours(px))
        if foreign_px:
            reasons.append("system proxy")
        conflict_ok = (not reasons) or ("conflict" in ign)
        # (کلید، سالم؟، جمله، [(برچسب، تابع، پایان‌دهنده‌ی جریان؟)])
        rows = [
            ("admin", admin_ok, fa_text('The program is not running as Administrator; it cannot connect without it.'),
             [("Run as Administrator", lambda: self.restart_admin(ask=False), True)]),
            ("core", core_ok, fa_text('The core file (sing-box) was not found.'), [("Get core", self.core_missing_prompt, True)]),
            ("net", bool(res["net"]), fa_text('Direct internet is not working; check the cable/Wi-Fi.'), [("Test again", lambda: None, False)]),
            ("conflict", conflict_ok, fa_text('Something else is active at the same time and may interfere: ') + mask_secret(fa_text(', ').join(reasons))[:120],
             [("Ignore", lambda: self.qc_ignore("conflict"), False), ("Test again", lambda: None, False)]
             + ([("Turn off system proxy", self.qc_proxy_off, False)] if foreign_px else [])),
        ]
        bad = [r for r in rows if not r[1]]
        if not bad:
            self.log("quick check: ok")
            return on_ok()
        self.log("quick check: problems: " + ",".join(r[0] for r in bad))
        old = getattr(self, "_qc_win", None)
        try:
            if old is not None and old.winfo_exists():
                old.destroy()
        except tk.TclError:
            pass
        w = self._qc_win = tk.Toplevel(self)
        w.title("Quick check")
        w.transient(self)
        frm = ttk.Frame(w, padding=14)
        frm.pack(fill="both", expand=True)
        titles = {"admin": "Administrator", "core": "Core", "net": "Internet", "conflict": "Other VPN / proxy"}

        def finish(cb):
            try:
                w.destroy()
            except tk.TclError:
                pass
            cb()

        def act(fn, final):
            if final:
                return finish(lambda: (on_cancel(), fn()))
            w.destroy()
            fn()
            self.after(200, lambda: self.quick_check(on_ok, on_cancel, startup))
        for key, ok, text, acts in rows:
            r = ttk.Frame(frm)
            r.pack(fill="x", pady=4)
            ttk.Label(r, text=("\u2714 " if ok else "\u2716 ") + titles[key], width=24).pack(side="left", anchor="n")
            if not ok:
                col = ttk.Frame(r)
                col.pack(side="left", fill="x", expand=True)
                ttk.Label(col, text=text, wraplength=380, justify="right", anchor="e").pack(fill="x")
                bf = ttk.Frame(col)
                bf.pack(anchor="e", pady=2)
                for lab, fn, final in acts:
                    ttk.Button(bf, text=lab, command=lambda f=fn, fi=final: act(f, fi)).pack(side="left", padx=2)
        bb = ttk.Frame(frm)
        bb.pack(anchor="e", pady=(10, 0))
        if startup:
            ttk.Button(bb, text="Close", command=lambda: finish(lambda: None)).pack(side="left", padx=3)
        else:
            if admin_ok and core_ok:
                ttk.Button(bb, text="Continue anyway", command=lambda: finish(on_ok)).pack(side="left", padx=3)
            ttk.Button(bb, text="Cancel", command=lambda: finish(on_cancel)).pack(side="left", padx=3)
        w.protocol("WM_DELETE_WINDOW", lambda: finish((lambda: None) if startup else on_cancel))

    def qc_proxy_off(self):
        if not messagebox.askyesno("Quick check", fa_text('Turn off the Windows system proxy?\n(A proxy set by this program is not touched.)'), parent=self):
            return
        try:
            win_proxy_clear()
            win_proxy_refresh()
            self.log("quick check: system proxy cleared by user")
        except Exception as e:
            self.log(f"quick check: proxy clear failed: {type(e).__name__}")

    def quick_check_startup(self):
        """موقع شروع برنامه: فقط اگر مشکلی بود پنجره می‌آید (کاربر می‌تواند با settings[qc_startup]=False خاموش کند)."""
        if not self.settings.get("qc_startup", True):
            return
        self.quick_check(lambda: None, lambda: None, startup=True)

    # ---------- Y6: خلاصه‌ی سه‌خطی Diagnose و Verify ----------
    DIAG_KEY_ORDER = ("core", "tun", "fw", "delay", "proxy_ip", "proxy_name", "tun_ip", "tun_name", "dns", "app", "cfg")

    def diag_summary(self, results, failed, verdict):
        """-> (ok، مشکل، کار پیشنهادی، [(برچسب، تابع)]) برای diag_window. متن همان verdict فارسی 120 است: «علت: کار»."""
        again = ("Test again", self.tunnel_diagnose)
        if not failed:
            return (True, "", "", [again])
        v = str(verdict or "")
        problem, sep, todo = v.partition(":")
        if not sep:
            problem, todo = v, ""
        st = {}
        for s, k, _t in results:
            st[k] = s if k not in st or s is False else st[k]
        first = next((k for k in self.DIAG_KEY_ORDER if st.get(k) is False), "")
        acts = []
        if first == "core":
            acts.append(("Turn on core", self.connect_toggle))
        elif first == "fw":
            acts.append(("Restore internet", self.fix_restore_internet))
        elif first in ("delay", "proxy_ip", "proxy_name"):
            acts.append(("Next healthy account", self.fix_next_account))
        acts.append(again)
        return (False, problem.strip(), todo.strip(), acts)

    def verify_summary(self, snap, leaks):
        if not leaks:
            return (True, "", "", [("Test again", self.verify_tunnel)])
        return (False, fa_text("The program \"{name}\" connected to a non-local destination directly (without VPN): this is a leak.").format(name=snap["name"]),
                fa_text("Set the program's route to \"VPN\", check any custom Routing rule, then run Verify again."),
                [("Test again", self.verify_tunnel)])
