    # ---------- Lockdown UI (9L: S12-S14) ----------
    def lockdown_save(self, on):
        self.settings["lockdown"] = on
        self.o_ld.set(on)
        self.save()

    def lockdown_exit_save(self):
        self.settings["lockdown_exit"] = self.o_ldx.get()
        self.save()

    def lockdown_toggle(self):
        if self.o_ld.get():
            self.lockdown_turn_on()
        else:
            self.lockdown_turn_off()

    def lockdown_turn_on(self):
        self.o_ld.set(False)       # تا موفق نشده تیک نخوره
        if getattr(self, "_ld_busy", False):
            return
        refs = sorted({a["account"] for a in self.lockdown_apps()})
        problem = (fa_text('Windows only.') if not IS_WIN else
                   fa_text('The program must be run as Administrator.') if not self.admin else
                   fa_text('The engine must be Built-in tunnel.') if self.engine() != "builtin" else
                   fa_text('The tunnel core is not installed (Options > Settings > Tunnel & Network > Core settings).') if not self.core.installed() else
                   fa_text('Windows Firewall is not on for all profiles.') if not firewall_enabled() else
                   fa_text('Connect at least one program to the tunnel first.') if not refs else "")
        if problem:
            messagebox.showwarning("Lockdown", problem, parent=self)
            return
        if not messagebox.askyesno(
                "Lockdown", fa_text("The whole system's outbound internet gets blocked.\nWith this program or the core closed, no program has internet (LAN is free).\nTo undo: Tools > Lockdown > Restore internet or the file:\n{0}\n\nTurn it on?").format(LD_CMD), icon="warning", parent=self):
            return
        self.settings["lockdown"] = True
        self._tcfg = None
        try:
            self.tunnel_sync()
        except ProxyError as e:
            self.lockdown_save(False)
            messagebox.showerror("Lockdown", str(e), parent=self)
            return
        self.save()         # اگه وسط کار بسته شد، شروع بعدی بدونه
        self._ld_busy = True

        def verify():
            ok = False
            for ref in refs:
                try:
                    self.tunnel_preflight(ref)
                    ok = True
                    break
                except ProxyError as e:
                    self.log(f"lockdown self-test: {e}")
            if not ok:
                return False
            port = (self.core.session or {}).get("mixed_port")      # T1.4: Delay کافی نیست؛ اینترنت واقعی باید از TUN برسه
            if not port:
                raise OSError(fa_text('The core has no mixed port'))
            res = tunnel_e2e_check(port)
            for _s, _k, txt in res:
                self.log("lockdown self-test: " + txt)
            bad = [txt for s, k, txt in res if s is False and k in ("proxy_ip", "tun_ip", "tun_name")]
            if bad:
                raise OSError(fa_text('The real internet does not arrive through TUN (Delay was fine): ') + bad[0] +
                              fa_text(' | after internet returns: Tools > Diagnose tunnel'))
            return True

        def done(ok, res):
            self._ld_busy = False
            good, msg = res if ok else (False, str(res))
            if good:
                self.lockdown_save(True)
                self.run_bg(make_unlock_shortcut)
                self.log("lockdown: ON")
                messagebox.showinfo("Lockdown", fa_text('Lockdown is on. A "Restore internet" shortcut is created on the desktop.'),
                                    parent=self)
                self.lockdown_verify()
            else:
                self.lockdown_save(False)
                self.lockdown_resync()
                self.log(f"lockdown: enable failed: {msg}")
                messagebox.showerror("Lockdown", fa_text('Could not turn on:\n{0}').format(msg), parent=self)
        self.run_bg(lambda: lockdown_enable(self.core.exe_path(), verify), done)

    def lockdown_resync(self):
        """بعد از خاموش شدن: هسته به حالت عادی برمی‌گرده."""
        self._tcfg = None
        try:
            if self.tunnel_live:
                self.tunnel_sync()
            elif self.core.state != "stopped":
                self.core.stop()
        except Exception as e:
            self.log(f"lockdown resync: {e}")

    def lockdown_turn_off(self):
        if getattr(self, "_ld_busy", False):
            return False
        if not self.admin:
            self.o_ld.set(bool(self.settings.get("lockdown")))
            messagebox.showwarning("Lockdown", fa_text('Administrator needed; or run this file:\n{0}').format(LD_CMD), parent=self)
            return False
        self.guard_release()        # «Restore internet» قطعِ جامانده از بستن برنامه (EG1) را هم برمی‌دارد
        ok, errors = lockdown_restore()
        if not ok:
            self.o_ld.set(True)
            messagebox.showerror("Lockdown", fa_text('Restore failed:\n') + "\n".join(errors), parent=self)
            return False
        self.lockdown_save(False)
        self.lockdown_resync()
        self.log("lockdown: OFF, internet restored")
        self.flash(fa_text('Internet restored (Lockdown off)'))
        return True

    def lockdown_status(self):
        direct = sum(1 for i in self.items if i.get("tunnel") == "off" or i.get("proxy") == "off")
        messagebox.showinfo("Lockdown", fa_text('Status: {0}\nGuarded: {1}\nDirect: {2}\nOther programs: Free (through the core)').format('ON' if self.settings.get('lockdown') else 'OFF', len(self.lockdown_apps()), direct), parent=self)

    def lockdown_verify(self):
        if not IS_WIN or not os.path.exists(LD_PREV) or not self.settings.get("lockdown"):
            messagebox.showinfo("Verify lockdown", fa_text('Lockdown is not on.'), parent=self)
            return
        # داده‌ی برنامه‌ها روی thread اصلی گرفته می‌شه؛ کار شبکه در thread
        apps = [(it["name"], list(self.app_entries(it))) for it in self.items if self.tunnel_ref(it)]
        self.flash("Verify lockdown...", 60)

        def work():
            addrs = [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None)]
            lines, failed = lockdown_checks(read_firewall_policy(), *adapter_ips(addrs), free_internet_check)
            if not (self.core.running() and self.core.clash):
                return lines + ["[FAIL] Tunnel core is not running"], failed + 1
            conns = self.core.clash.connections().get("connections") or []
            for name, ents in apps:
                _rows, cnt = classify_tunnel_conns(conns, ents, set())
                if cnt["leak"]:
                    failed += 1
                    lines.append(f"[FAIL] Listed program {name}: {cnt['leak']} direct connection(s)")
            if not any("Listed program" in s for s in lines):
                lines.append("[PASS] No direct connection seen from listed programs (only currently open ones)")
            return lines, failed

        def done(ok, res):
            self._flash = None
            self.refresh_title()
            if not ok:
                self.log(f"verify lockdown error: {res}")
                messagebox.showerror("Verify lockdown", str(res), parent=self)
                return
            lines, failed = res
            for s in lines:
                self.log("verify lockdown: " + s)
            head = lockdown_summary(lines, failed)
            (messagebox.showwarning if failed else messagebox.showinfo)(
                "Verify lockdown", head + "\n\n" + "\n".join(lines), parent=self)
        self.run_bg(work, done)

    def remove_all_locks(self):
        """L9: هم Lockdown و هم قانون‌های per-app «فقط تونل» برداشته می‌شن."""
        if not messagebox.askyesno(
                "Locks", fa_text('Lockdown turns off and the "Tunnel only" tick is removed from all programs.\nPrograms may connect directly. Continue?'), icon="warning", parent=self):
            return
        if (self.settings.get("lockdown") or os.path.exists(LD_PREV)) and not self.lockdown_turn_off():
            return
        left = []
        for it in self.items:
            if it.get("strict") or it.get("lock_paths"):
                if self.lock_remove(it):
                    it["strict"] = False
                else:
                    left.append(it["name"])
        self.save()
        self.log(f"locks: remove all, failed={len(left)}")
        if left:
            messagebox.showwarning("Locks", fa_text('Not removed (Administrator needed):\n') + "\n".join(left), parent=self)
        else:
            self.flash(fa_text('All locks removed'))

    def exit_flag_path(self):
        return os.path.join(SM_DIR, "running.flag")

    def exit_flag_set(self):
        """V10: موقع استارت فلگ می‌نویسد؛ اگر از قبل بود = اجرای قبلی تمیز بسته نشده (کرش/Task Manager) -> True."""
        p = self.exit_flag_path()
        crashed = os.path.exists(p)
        try:
            ensure_dir(SM_DIR)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(str(os.getpid()))
        except OSError as e:
            self.log(f"exit flag: write failed: {type(e).__name__}")
        return crashed

    def exit_flag_clear(self):
        try:
            os.remove(self.exit_flag_path())
        except OSError:
            pass

    def crash_recover(self, on, locked):
        """V10: بعد از کرش/بستن از Task Manager: پروکسی سیستمی مانده، قانون‌های kill-switch و Lockdown بدون پرسش پاک می‌شوند
        (مگر کاربر صریحا «keep Lockdown» را روشن کرده باشد)."""
        self.log("recover: previous run did not exit cleanly")
        if IS_WIN:
            for name, fn in (("system proxy", lambda: self.sysproxy_clear("recover")),
                             ("kill-switch", self.killswitch_release)):
                try:
                    fn()
                except Exception as e:
                    self.log(f"recover: {name}: {type(e).__name__}")
        if (on or locked) and self.settings.get("lockdown_exit") != "keep":
            if not self.admin:
                self.log("recover: lockdown left, needs Administrator")
                return
            ok, errors = lockdown_restore()
            if ok:
                self.lockdown_save(False)
                self.log("recover: lockdown removed, internet restored")
                self.flash(fa_text('A lock was left from the last run; internet restored'), 15)
            else:
                self.log("recover: lockdown restore failed: " + mask_secret("; ".join(str(e) for e in errors)))

    def lockdown_refresh_core(self):
        """N7: قانون Allow هسته با مسیر فعلی sing-box دوباره ساخته می‌شود (پوشه‌ی داده ممکن است جابه‌جا شده باشد)."""
        if not (IS_WIN and self.admin):
            return
        run_advfirewall(["firewall", "delete", "rule", f"name={LD_PREFIX}core"])
        rc, _out = run_advfirewall(lockdown_allow_rules(self.core.exe_path())[0])
        if rc:
            self.log(f"lockdown: core rule refresh failed (netsh {rc})")

    def fw_recheck_moved(self):
        """N7: برای «فقط تونل»هایی که exe آن‌ها داخل sm_data است، قانون مسیر جدید اضافه می‌شود (یک بار).
        قانون‌های قبلی حذف نمی‌شوند تا هیچ لحظه‌ای برنامه بی‌محافظ نماند."""
        if not (IS_WIN and self.admin) or self.settings.get("fw_moved_ok"):
            return
        mark, done = os.sep + "sm_data" + os.sep, True
        for it in self.items:
            old = list(it.get("lock_paths") or [])
            moved = [p for p in old if mark in p]
            if not moved:
                continue
            now = [SM_DIR + p[p.index(mark) + len(mark) - 1:] for p in moved]       # پوشه‌ی قدیمی -> فعلی
            it["lock_paths"] = [p for p in old if p not in moved]
            try:
                self.lock_apply(it, [p for p in now if os.path.isfile(p)])
            except Exception as e:
                it["lock_paths"], done = old, False
                self.log(f"firewall recheck failed: {it['name']!r} {type(e).__name__}")
        if done:
            self.settings["fw_moved_ok"] = True
        self.save()

    def lockdown_startup(self):
        self.fw_recheck_moved()
        crashed = self.exit_flag_set()
        on = bool(self.settings.get("lockdown"))
        locked = os.path.exists(LD_PREV)      # فقط تا وقتی فایروال قفله وجود داره
        if crashed:
            self.crash_recover(on, locked)
            on = bool(self.settings.get("lockdown"))
            locked = os.path.exists(LD_PREV)
        if not on and not locked:
            return
        if on and not locked:                  # بیرون از برنامه باز شده (unlock.cmd)
            self.lockdown_save(False)
            self.flash(fa_text('Lockdown had been removed outside the program'), 15)
            return
        problem = fa_text('Turning Lockdown on was left unfinished.')
        if on:
            try:
                self.lockdown_refresh_core()
                if self.engine() != "builtin":
                    raise ProxyError(fa_text('The Built-in engine is not selected.'))
                self.tunnel_sync()
                return
            except Exception as e:
                problem = str(e)
        self.tray_show()
        if messagebox.askyesno("Lockdown", fa_text('{0}\n\nThe internet may be blocked now. Restore it?').format(problem), parent=self):
            self.lockdown_turn_off()

    def lockdown_on_exit(self):
        """False = خروج لغو بشه. V10: پیش‌فرض بدون پرسش Lockdown برداشته می‌شه و اینترنت برمی‌گرده؛
        فقط اگر کاربر در Settings «keep Lockdown» را تیک زده باشد می‌ماند."""
        if not self.settings.get("lockdown"):
            return True
        if self.settings.get("lockdown_exit") == "keep":
            return True
        return self.lockdown_turn_off()

    def exit_running_dialog(self, running):
        """تأیید خروج با فهرست برنامه‌های باز (آیکون، نام، اتصال). -> True = بستن همه، False = باز بمانند، None = انصراف."""
        if getattr(self, "_exit_dlg", False):
            return None
        self._exit_dlg = True
        try:
            dlg = tk.Toplevel(self)
            dlg.title("Exit")
            dlg.resizable(False, False)
            ans = [None]

            def pick(value):
                ans[0] = value
                dlg.destroy()
            core_on = self.core.running()
            on_tunnel = {it["id"] for it in running if core_on and it["id"] in self.tunnel_live}
            ttk.Label(dlg, wraplength=440, text=fa_text('Some programs are still running ({0} on the tunnel).').format(len(on_tunnel))).pack(padx=16, pady=(14, 8))
            box = ttk.Frame(dlg)
            box.pack(fill="x", padx=16)
            tv = ttk.Treeview(box, columns=("route",), height=min(len(running), 8), selectmode="none")
            tv.heading("#0", text="Program", anchor="w")
            tv.heading("route", text="Connection", anchor="w")
            tv.column("#0", width=230)
            tv.column("route", width=210)
            tv._imgs = []                                          # نگه داشتن مرجع تصویرها
            for it in sorted(running, key=lambda i: i["id"] not in on_tunnel):
                size, name = 18, str(it.get("name") or "?")
                data = (self.icons.get(it.get("icon"), it.get("target"), size)
                        or self.icons.stand_in(it.get("icon"), it.get("target"), size) or fallback_bgra(size, name))
                img = tk.PhotoImage(master=dlg, data=base64.b64encode(rgba_png(size, size, data)))
                tv._imgs.append(img)
                route = (fa_text('Tunnel: {0}').format(self.tunnel_label(it) or "VPN") if it["id"] in on_tunnel
                         else fa_text('Not on the tunnel'))
                tv.insert("", "end", text=" " + name, image=img, values=(route,))
            tv.pack(side="left", fill="x", expand=True)
            if len(running) > 8:
                sb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
                tv.configure(yscrollcommand=sb.set)
                sb.pack(side="right", fill="y")
            ttk.Label(dlg, style="Dim.TLabel", wraplength=440, justify="left",
                      text=fa_text('Close all: the programs are closed (timers start).\nLeave open: only the manager closes; tunneled programs then connect directly, and "tunnel only" ones stay without internet.')).pack(padx=16, pady=(8, 0))
            row = ttk.Frame(dlg)
            row.pack(padx=16, pady=12)
            ttk.Button(row, text="Close all programs", command=lambda: pick(True)).pack(side="left", padx=4)
            ttk.Button(row, text="Leave them open", command=lambda: pick(False)).pack(side="left", padx=4)
            cancel = ttk.Button(row, text="Cancel", command=dlg.destroy)
            cancel.pack(side="left", padx=4)
            dlg.bind("<Escape>", lambda e: dlg.destroy())
            if self.winfo_viewable():
                dlg.transient(self)
                self._center(dlg)
            else:                                                  # خروج از Mini: پنجره‌ی اصلی مخفی است
                dlg.update_idletasks()
                dlg.geometry(f"+{(dlg.winfo_screenwidth() - dlg.winfo_reqwidth()) // 2}+{(dlg.winfo_screenheight() - dlg.winfo_reqheight()) // 3}")
            dlg.attributes("-topmost", True)
            self._modal(dlg, cancel)
            return ans[0]
        finally:
            self._exit_dlg = False

    # ---------- تست کرش ----------
    def test_crash_python(self):
        raise RuntimeError("Test error from the menu")     # report_callback_exception -> crash.log؛ برنامه باز می‌ماند

    def test_crash_hard(self):
        if not messagebox.askyesno("Test crash", fa_text("The program will close at once, as in a real crash. Continue?"),
                                   icon="warning", parent=self):
            return
        import faulthandler
        self.log("test: hard crash requested")
        faulthandler._sigsegv()

    def on_close(self):
        if not self.lockdown_on_exit():
            return
        self.rescan()
        self.update_rows()
        running = [i for i in self.items if self.states.get(i["id"]) == "running"]
        action = self.settings.get("exit_action", "block")      # EG1
        if action == "close":
            for t in self.guard_targets():
                self.kill(t["id"])
            self.rescan()
            self.update_rows()
        elif action != "none" and running:      # پیش‌فرض (block) هم بپرسد؛ قطع نت فقط موقع کرش است
            ans = self.exit_running_dialog(running)
            if ans is None:
                return
            if ans:
                for it in running:
                    self.kill(it["id"])
                self.rescan()
                self.update_rows()      # قانون‌های فایروال برنامه‌های بسته‌شده پاک می‌شن
        if self.admin:
            self.guard_release()      # بستن عادی هیچ برنامه‌ای را قطع نمی‌کند؛ قطع (EG1) فقط موقع کرش است
        try:
            self.settings["geometry"] = self.geometry()
            self.acc_store_widths()
        except tk.TclError:
            pass
        self.tstore.save()
        try:
            self.ai_hook.stop()
            self.ai_uia.stop()
            self.ai_hotkey.stop()
            self.ai_fill_uia.stop()
        except Exception:
            pass
        try:
            self.snip_stop()
        except Exception:
            pass
        self.hk_shutdown()
        self.yt_stop()                           # 375: Xray جدای «یوتیوب بدون اکانت»
        self.killswitch_release()
        try:
            self.sysproxy_cleanup()              # V10: پروکسی سیستمی که خود برنامه ست کرده پاک شود (نه فقط atexit)
        except Exception as e:
            self.log(f"close: sysproxy {type(e).__name__}")
        try:
            self.traffic.stop()
        except Exception:
            pass
        try:
            self.core.shutdown()
        except Exception:
            pass
        try:
            if self.tcore:
                self.tcore.shutdown()
        except Exception:
            pass
        try:
            self.mini_shutdown()                 # M5.4/M5.5: تایمر و رزرو AppBar برداشته شود
        except Exception:
            pass
        self.save()
        self.exit_flag_clear()                   # V10: خروج تمیز ثبت شد
        if self.tray:
            self.tray.stop()
        try:
            self.destroy()
        except tk.TclError as e:         # ویجتِ نیمه‌ساخته نباید بستن برنامه را خراب کند
            self.log(f"close: destroy {type(e).__name__}")
            try:
                self.quit()
            except tk.TclError:
                pass


def lockdown_summary(lines, failed):
    """L1: سه خط ساده برای Verify lockdown: نتیجه / چه چیزی / کار بعدی."""
    if not failed:
        return fa_text("Result: Lockdown works correctly.\nDirect internet is blocked and no leak was seen.\nNext step: nothing to do.")
    bad = [s for s in lines if s.startswith("[FAIL]")]
    if any("Firewall outbound" in s or "Direct " in s for s in bad):
        what, todo = (fa_text("Direct internet is not fully blocked."),
                      fa_text("Turn Lockdown off and on again."))
    elif any("Listed program" in s for s in bad):
        what, todo = (fa_text("A listed program has a direct connection."),
                      fa_text("Close that program and open it again."))
    else:
        what, todo = (fa_text("Internet through the tunnel is not working."),
                      fa_text("Run Tools > Diagnose tunnel or change the account."))
    return fa_text("Result: {failed} tests failed.\n{what}\nNext step: {todo}").format(failed=failed, what=what, todo=todo)


def traffic_empty_text(filtered, running):
    """L2: متن جدول خالی Traffic."""
    if filtered:
        return fa_text('No program matches this search or filter.')
    if not running:
        return fa_text('The tunnel is off; press Connect to see usage.')
    return fa_text('No traffic seen yet; open a program.')


def elevate_if_needed():
    """اگه Administrator نیستیم، همون اول با UAC دوباره اجرا می‌شه. رد کردن UAC = ادامه بدون ادمین.
    برای اجرای عادی بدون درخواست: با آرگومان --no-admin اجرا کن."""
    if not IS_WIN or is_admin() or "--no-admin" in sys.argv:
        return
    try:
        import ctypes
        exe = sys.executable
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        params = self_args() + (" --unlock" if "--unlock" in sys.argv else "") + (" --reset-lock" if "--reset-lock" in sys.argv else "")
        cli = cli_command(sys.argv)               # 9C.9: --show/--start/--kill بعد از UAC هم برسد
        if cli:
            params += " " + subprocess.list2cmdline(["--" + cli[0]] + ([cli[1]] if cli[1] else []))
        if LOCAL_APPDATA:                         # N7: پوشه‌ی داده‌ی همین کاربر، حتی با حساب ادمین دیگر
            params += " " + subprocess.list2cmdline(["--localappdata", LOCAL_APPDATA])
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    except Exception:
        r = 0
    if r > 32:
        sys.exit(0)


def acquire_single_instance():
    """فقط یک نسخه از هر پوشه (11.3). False یعنی نسخه‌ی دیگه‌ای بازه."""
    if not IS_WIN:
        return True
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    name = "Local\\ShortcutManager-" + hashlib.sha256(SM_DIR.lower().encode("utf-8")).hexdigest()[:16]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    # بعد از Run as admin نسخه‌ی قبلی هنوز چند لحظه بازه، پس صبر می‌کنیم
    deadline = time.monotonic() + (15 if "--relaunch" in sys.argv else 0)
    while True:
        handle = k32.CreateMutexW(None, False, name)        # تا پایان پروسه باز می‌مونه
        err = ctypes.get_last_error()
        if not (err == 183 or (not handle and err == 5)):   # ALREADY_EXISTS / ACCESS_DENIED
            return True
        if handle:
            k32.CloseHandle(handle)
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.3)


def report_crash(exc_type, exc, tb, show=True):
    """خطای پیش‌بینی‌نشده -> فایل لاگ (ماسک‌شده) + پیام (11.4)."""
    import traceback
    text = mask_secret("".join(traceback.format_exception(exc_type, exc, tb)))
    try:
        with open(CRASH_LOG, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S") + " CRASH " + text)
    except OSError:
        pass
    if REPORT_HOOK:
        try:
            REPORT_HOOK(text)
        except Exception:
            pass
    if show:
        try:
            messagebox.showerror("Error", fa_text('An unexpected error occurred; details are in crash.log.\n\n')
                                 + mask_secret(f"{exc_type.__name__}: {exc}"))
        except Exception:
            pass


def dpi_setup():
    """V8: قبل از ساخت هر پنجره. بدون این، ویندوز برنامه را روی مانیتور 125/150/200% بیت‌مپ بزرگ می‌کند و تار می‌شود.
    UNAWARE_GDISCALED (Windows 10 1809+): همان چینش فعلی (هیچ پیکسل‌ثابتی عوض نمی‌شود) ولی متن‌ها و خطوط GDI با دقت
    مانیتور رسم می‌شوند (نه بیت‌مپ کشیده‌شده). نسخه‌های قدیمی‌تر ویندوز: همان رفتار قبلی. --no-dpi-fix = رفتار قبلی.
    -> "gdi-scaled" | "preset" | "unaware" | "skipped" (برای لاگ)."""
    if not IS_WIN or "--no-dpi-fix" in sys.argv:
        return "skipped"
    try:
        import ctypes
        f = ctypes.windll.user32.SetProcessDpiAwarenessContext
        f.restype, f.argtypes = ctypes.c_bool, [ctypes.c_void_p]
        return "gdi-scaled" if f(ctypes.c_void_p(-5)) else "preset"      # -5 = DPI_AWARENESS_CONTEXT_UNAWARE_GDISCALED
    except (AttributeError, OSError):
        return "unaware"


if __name__ == "__main__":
    CLI_CMD = cli_command(sys.argv)
    if CLI_CMD and ipc_send(*CLI_CMD):        # 9C.9: نسخه‌ی در حال اجرا دستور را گرفت؛ بدون UAC و بدون پنجره‌ی جدید
        sys.exit(0)
    if "--guard" in sys.argv[:-1]:           # EG1: نگهبان کرش؛ قبل از UAC و قفل تک‌نسخه
        sys.exit(App.guard_main(int(sys.argv[sys.argv.index("--guard") + 1])))
    elevate_if_needed()
    if "--unlock" in sys.argv:
        if IS_WIN and is_admin():
            cut = atomic_read_json(App.guard_file("guard_blocked.json"), None) or {}
            for iid in cut:
                run_advfirewall(["firewall", "delete", "rule", f"name={App.EXIT_RULE}{iid}"])
        sys.exit(unlock_from_cli())
    if "--reset-lock" in sys.argv:                 # 9C.11: فراموشی رمز قفل (بدون UI)
        ok = lock_reset_cli()
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, "قفل خاموش شد." if ok else "قفلی فعال نبود.", "AppRoute", 0x40)
        except Exception:
            print("lock reset" if ok else "no lock")
        sys.exit(0)
    DPI_MODE = dpi_setup()
    sys.excepthook = report_crash
    # در threadها پنجره باز نمی‌کنیم (Tk فقط از نخ اصلی)
    threading.excepthook = lambda a: report_crash(a.exc_type, a.exc_value, a.exc_traceback, show=False)
    if not acquire_single_instance():
        if IS_WIN and tray_signal_show():
            sys.exit(0)
        hidden = tk.Tk()
        hidden.withdraw()
        messagebox.showinfo("AppRoute", "برنامه از قبل باز است.")
        sys.exit(0)
    if IS_WIN:
        try:                             # 10.9: آیکون خود برنامه در Taskbar، نه پایتون
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(       # هر پوشه دکمه‌ی Taskbar جدا
                "ArvanPlan.AppRoute." + hashlib.sha256(APP_DIR.lower().encode("utf-8")).hexdigest()[:8])
        except Exception:
            pass
    try:                                 # کرش سخت (access violation / Fatal Python error): محل کد در crash.log
        import faulthandler
        ensure_dir(DATA_ROOT)
        if os.path.exists(CRASH_LOG) and os.path.getsize(CRASH_LOG) > 300000:
            os.replace(CRASH_LOG, CRASH_LOG + ".old")
        crash_fh = open(CRASH_LOG, "a", encoding="utf-8")     # تا پایان برنامه باز می‌ماند
        crash_fh.write(time.strftime("---- start %Y-%m-%d %H:%M:%S") + f" pid={os.getpid()} ----\n")
        crash_fh.flush()
        faulthandler.enable(file=crash_fh, all_threads=True)
    except (OSError, ImportError, ValueError):
        pass
    app = App()
    app.report_callback_exception = report_crash
    def hang_watch():                    # اگر رابط ۸ ثانیه گیر کند، محل کد همه‌ی threadها در crash.log
        try:
            faulthandler.dump_traceback_later(8, file=crash_fh)
        except Exception:
            return
        tk_gc_drain()                    # CR1: آزادسازی اشیای Tk که GC در نخ‌های دیگر کنار گذاشته
        app.after(2000, hang_watch)
    app.after(2000, hang_watch)
    app.guard_start()                        # EG1
    app.log(f"dpi: {DPI_MODE}")
    def cleanup():                       # 11.4: خروج غیرعادی؛ قانون‌های دائمی (Lockdown/SMLock) عمدا می‌مونن
        for fn in (app.killswitch_release, app.sysproxy_cleanup, app.mini_shutdown, app.core.shutdown, lambda: app.tcore and app.tcore.shutdown(), app.layoutfix_stop):
            try:
                fn()
            except Exception:
                pass

    atexit.register(cleanup)
    atexit.register(app.hk_shutdown)
    if CLI_CMD:                          # برنامه باز نبود: بعد از بالا آمدن دستور را اجرا کن (show نیازی نیست)
        if CLI_CMD[0] != "show":
            app.after(1500, lambda c=CLI_CMD: app.ipc_dispatch(*c))
        else:
            app.after(300, app.tray_show)
    if "--minimized" in sys.argv and not app.settings.get("start_in_mini"):     # start_in_mini: پنجره پنهان می‌ماند و Mini باز می‌شود
        if app.tray and app.tray.ok:
            app.withdraw()
        else:
            app.iconify()
    app.mainloop()
