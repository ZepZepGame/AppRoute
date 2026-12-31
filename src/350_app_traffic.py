    # ---------- فاز 9N: Guard / Block / Limit و تب Traffic ----------
    def _tl(self, key):
        with self.tstore.lock:
            return self.tstore.data.setdefault(key, [])

    def guards(self):
        return [g for g in self._tl("guards") if g.get("path")]

    def blocked_list(self):
        return [b for b in self._tl("blocked") if b.get("path")]

    # --- X3: «آزادِ قطعی» (Release) — exeهایی که sing-box اولِ همهٔ قانون‌ها direct می‌کند ---
    def free_list(self):
        return [f for f in self._tl("free_exe") if f.get("path")]

    def item_exe_keys(self):
        """کلید exe راه‌انداز هر آیتم Programs (این‌ها هرگز «آزادِ قطعی» نمی‌شوند)."""
        out = set()
        for it in self.items:
            exe = item_exe(it)
            if exe:
                out.add(traffic_app_key(exe))
                out.add(traffic_app_key(canon_path(exe)))
        return out

    def item_own_exe(self, it, k):
        exe = item_exe(it)
        return bool(exe) and k in {traffic_app_key(exe), traffic_app_key(canon_path(exe))}

    def free_keys(self):
        own = self.item_exe_keys()
        return {k for k in (traffic_app_key(f["path"]) for f in self.free_list()) if k not in own}

    def free_paths(self):
        keys, out = self.free_keys(), []
        for f in self.free_list():
            if traffic_app_key(f["path"]) in keys:
                for p in (canon_path(f["path"]), f["path"]):
                    if p and p not in out:
                        out.append(p)
        return sorted(out)

    def free_has(self, path):
        return bool(path) and traffic_app_key(path) in self.free_keys()

    def _free_drop(self, keys):
        """از لیست «آزادِ قطعی» درمی‌آورد (Guard/Block صریح جدید باید بر آن غلبه کند). -> True اگر چیزی عوض شد."""
        ks = set(keys)
        with self.tstore.lock:
            fl = self._tl("free_exe")
            n = len(fl)
            fl[:] = [x for x in fl if traffic_app_key(x.get("path")) not in ks]
            return len(fl) != n

    def free_unlock(self, keys):
        """قانون فایروالِ «فقط تونل» این exeها را از آیتم‌های strict برمی‌دارد (وگرنه با هستهٔ خاموش اینترنتشان بسته می‌ماند)."""
        ks = set(keys)
        for it in self.items:
            lp = it.get("lock_paths") or []
            hit = [p for p in lp if traffic_app_key(p) in ks]
            if not hit:
                continue
            if not (IS_WIN and self.admin):
                self.log(f"free: firewall lock of {it.get('name')!r} stays for {len(hit)} exe (needs Administrator)")
                continue
            for p in hit:
                rc, _out = self.netsh("delete", "rule", f"name={LOCK_PREFIX + it['id']}", f"program={p}")
                if rc != 0:
                    self.log(f"free: lock rule delete rc={rc} for {traffic_app_name(traffic_app_key(p))}")
                lp.remove(p)
            self.save_soon()

    def free_set(self, keys, on, apply=True):
        """on=True: «آزادِ قطعی» (direct؛ اول از همهٔ قانون‌های تونل/Block/قفل)؛ on=False: برمی‌گردد."""
        with self.tstore.lock:
            fl = self._tl("free_exe")
            for k in keys:
                f = next((x for x in fl if traffic_app_key(x.get("path")) == k), None)
                if on and not f:
                    fl.append({"path": k, "name": traffic_app_name(k), "added": time.strftime("%Y-%m-%d %H:%M")})
                elif not on and f:
                    fl.remove(f)
        self.tstore.save()
        self.log(f"free: {len(keys)} app(s) -> {'always free' if on else 'override removed'}")
        if on:
            self.free_unlock(keys)
        if apply:
            self.guard_apply_safe()

    def guard_ref_ok(self, ref):
        if ref == "manual":
            return True
        if str(ref).startswith(GROUP_PREFIX):
            return find_group(self.tstore.data, ref) is not None
        if str(ref).startswith(CHAIN_PREFIX):
            return find_chain(self.tstore.data, ref) is not None
        return self.tstore.get_account(ref) is not None

    def guard_apps(self):
        """-> (apps, locked). apps = Guardهای قابل‌استفاده (فقط تونل، هرگز direct)؛ locked = Blockشده‌ها + Guardهایی که تونلشون نیست (reject).
        Guard با tunnel='off' = direct صریح (قانونی ساخته نمی‌شه)."""
        apps, locked = [], []
        for g in self.guards():
            ref = g.get("tunnel") or ""
            if not ref or ref == "off":
                continue
            key = traffic_app_key(g["path"])
            ap = {"id": "g-" + uuid.uuid5(uuid.NAMESPACE_URL, key).hex[:8], "account": ref, "local_direct": True,
                  "direct_extra": "", "strict": True, "paths": [key], "dirs": [], "regex": []}
            (apps if self.guard_ref_ok(ref) else locked).append(ap)
        for b in self.blocked_list():
            locked.append({"id": "b-" + uuid.uuid5(uuid.NAMESPACE_URL, traffic_app_key(b["path"])).hex[:8],
                           "paths": [traffic_app_key(b["path"])], "dirs": [], "regex": []})
        return apps, locked

    def monitor_wanted(self):
        """رصد ترافیک (تب Traffic): هسته/TUN باید روشن باشد تا ترافیک برنامه‌های Free هم شمرده شود."""
        if self.sysproxy_ref():                    # P6: System proxy هسته روشن می‌خواد (mixed-in)
            return True
        if getattr(self, "_user_off", False):      # کاربر Disconnect زده: فقط برای رصد دوباره روشن نشود
            return False
        if not self.settings.get("traffic_monitor", True) or not self.admin or self.engine() != "builtin":
            return False
        return any(self.states.get(it["id"]) == "running" for it in self.items)

    def guards_active(self):
        a, l = self.guard_apps()
        return bool(a or l)

    def guard_apply(self):
        self._gd_sig = repr(self.guard_apps()) + self.tunnel_all_sig() + self.sysproxy_sig() + self.wide_rules_sig()
        if self.engine() != "builtin":
            raise ProxyError(fa_text('Guard/Block works only with the Built-in engine.'))
        if self.guards_active() or self.tunnel_live or self.lockdown_on() or self.monitor_wanted() or self.tunnel_all_on() or self.wide_rules_sig():
            self.tunnel_sync()
        else:
            self.tunnel_drop()

    def guard_apply_safe(self):
        try:
            self.guard_apply()
        except Exception as e:
            self.log(f"guard: apply failed: {e}")
            self.flash(fa_text('Applying the rule failed: {0}').format(str(e)[:150]), 12)

    def guard_watch(self):
        """هر ثانیه: تغییر Guard/Block رو به هسته اعمال می‌کنه و هسته‌ی خاموش رو (با فاصله‌ی 30 ثانیه) بالا می‌آره."""
        if getattr(self, "_gd_busy", False) or not self.admin or self.engine() != "builtin":
            return
        empty = repr(([], []))
        sig = repr(self.guard_apps()) + self.tunnel_all_sig() + self.sysproxy_sig() + self.wide_rules_sig()
        need_start = ((sig != empty or self.monitor_wanted() or self.tunnel_all_on()) and self.core.state == "stopped"
                      and time.time() >= getattr(self, "_gd_retry", 0))
        if sig == self.__dict__.setdefault("_gd_sig", empty) and not need_start:
            return
        self._gd_busy = True
        try:
            self.guard_apply()
        except Exception as e:
            self._gd_retry = time.time() + 30
            self.log(f"guard: sync failed: {e}")
        finally:
            self._gd_busy = False

    def guard_set(self, keys, ref, apply=True):
        """ref=None یعنی Release (حذف Guard)؛ وگرنه account id / auto-… / manual / off."""
        if ref not in (None, "off"):
            self._free_drop(keys)                         # X3: Guard جدید می‌آید → «آزادِ قطعی» قبلی برداشته می‌شود
        with self.tstore.lock:
            gl = self._tl("guards")
            for k in keys:
                g = next((x for x in gl if traffic_app_key(x.get("path")) == k), None)
                if ref is None:
                    if g:
                        gl.remove(g)
                elif g:
                    g["tunnel"] = ref
                else:
                    gl.append({"path": k, "name": traffic_app_name(k), "tunnel": ref, "note": "",
                               "added": time.strftime("%Y-%m-%d %H:%M")})
        self.tstore.save()
        self.log(f"guard: {len(keys)} app(s) -> {'released' if ref is None else ('direct' if ref == 'off' else 'tunnel')}")
        if apply:
            self.guard_apply_safe()

    def block_set(self, keys, on, limit_id="", apply=True):
        if on:
            self._free_drop(keys)                         # X3: Block صریح باید بر «آزادِ قطعی» غلبه کند
        with self.tstore.lock:
            bl = self._tl("blocked")
            for k in keys:
                b = next((x for x in bl if traffic_app_key(x.get("path")) == k), None)
                if on and not b:
                    bl.append({"path": k, "name": traffic_app_name(k), "limit": limit_id,
                               "added": time.strftime("%Y-%m-%d %H:%M")})
                elif not on and b:
                    bl.remove(b)
        self.tstore.save()
        self.log(f"block: {len(keys)} app(s) {'blocked' if on else 'unblocked'}" + (f" (limit {limit_id})" if limit_id else ""))
        if apply:
            self.guard_apply_safe()

    def block_release_limit(self, lid):
        with self.tstore.lock:
            bl = self._tl("blocked")
            keep = [b for b in bl if b.get("limit") != lid]
            changed = len(keep) != len(bl)
            bl[:] = keep
        if changed:
            self.tstore.save()
            self.guard_apply_safe()

    # --- حد مصرف (N4) ---
    def limit_used(self, lim, summ_app, summ_out):
        per = "today" if lim.get("period") == "day" else "month"
        if lim.get("scope") == "total":
            return sum(sum(e["net"][per]) for e in summ_app.values())
        src = summ_app if lim.get("scope") == "app" else summ_out
        e = src.get(lim.get("key"))
        return sum(e["net"][per]) if e else 0

    def limit_label(self, lim):
        sc, key = lim.get("scope"), lim.get("key", "")
        if sc == "total":
            return "All traffic"
        if sc == "app":
            return traffic_app_name(key)
        return self.out_label(key)

    def out_label(self, out):
        if out.startswith("acct-"):
            a = self.tstore.get_account(out[5:])
            return (a.get("name") or a.get("address") or out) if a else out
        return {"direct": "Direct", MANUAL_TAG: "Manual proxy"}.get(out, out)

    def limits_check(self):
        lims = self._tl("limits")
        if not lims:
            return
        today = time.strftime("%Y-%m-%d")
        sa, so = self._tr_sum, self._tr_out
        changed = False
        for lim in list(lims):
            per = today if lim.get("period") == "day" else today[:7]
            if lim.get("fired") and lim["fired"] != per:        # دوره‌ی جدید: Blockهای همین حد برداشته می‌شه
                lim["fired"] = ""
                self.block_release_limit(lim.get("id"))
                changed = True
            if lim.get("fired") == per or self.limit_used(lim, sa, so) < int(lim.get("bytes") or 0):
                continue
            lim["fired"] = per
            changed = True
            self.log(f"limit: {lim.get('scope')} {self.limit_label(lim)!r} reached ({lim.get('action')})")
            self.flash(fa_text('Usage limit "{0}" reached ({1} / {2})').format(self.limit_label(lim), fmt_bytes(lim.get('bytes')), fa_text('day') if lim.get('period') == 'day' else fa_text('month')), 30)
            try:
                self.bell()
            except tk.TclError:
                pass
            if lim.get("action") == "block":
                if lim["scope"] == "app":
                    keys = [lim["key"]]
                elif lim["scope"] == "total":
                    keys = [k for k in sa if k != UNKNOWN_APP]
                else:
                    keys = [k for k, s in self.traffic.counter.snapshot().items() if lim["key"] in s["by_out"] and k != UNKNOWN_APP]
                if keys:
                    self.block_set(keys, True, lim.get("id"))
        if changed:
            self.tstore.save()

    # UI3-9: واژه‌های ثابت پنجره‌ی حد مصرف؛ مقدار ذخیره‌شده همیشه انگلیسی می‌ماند
    for _en, _fa in (("total", "کل"), ("app", "برنامه"), ("account", "اکانت"), ("day", "روز"), ("month", "ماه"),
                     ("warn", "هشدار"), ("block", "قطع اینترنت"), ("ok", "عادی"), ("REACHED", "رسیده به حد")):
        FA_UI.setdefault(_en, _fa)
    del _en, _fa

    def limit_word(self, english):
        return fa_text(english) if get_lang() == "fa" else english

    def limits_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Traffic limits")
        dlg.transient(self)
        dlg.geometry("720x340")
        ttk.Label(dlg, text=fa_text('When internet usage (without LAN) passes the limit: warn or cut the internet; local is always free. The cut is lifted in the next period.'),
                  wraplength=690, justify="left").pack(fill="x", padx=8, pady=6)
        cols = (("scope", "Scope", 70), ("target", "Target", 200), ("period", "Per", 60), ("limit", "Limit", 90),
                ("action", "Action", 90), ("used", "Used", 100), ("state", "State", 80))
        tv = ttk.Treeview(dlg, columns=[c[0] for c in cols], show="headings", height=8, selectmode="extended")
        for c, t, w in cols:
            tv.heading(c, text=t)
            tv.column(c, width=w, anchor="w")
        tv.pack(fill="both", expand=True, padx=8)

        def fill():
            tv.delete(*tv.get_children())
            for lim in self._tl("limits"):
                used = self.limit_used(lim, self._tr_sum, self._tr_out)
                tv.insert("", "end", iid=str(lim.get("id")), values=(
                    self.limit_word("account" if lim.get("scope") == "out" else lim.get("scope")),
                    fa_text(self.limit_label(lim)) if self.limit_label(lim) in ("All traffic", "Direct", "Manual proxy") else self.limit_label(lim),
                    self.limit_word(lim.get("period")),
                    fmt_bytes(lim.get("bytes")), self.limit_word(lim.get("action")), fmt_bytes(used),
                    self.limit_word("REACHED" if lim.get("fired") else "ok")))

        def remove():
            ids = set(tv.selection())
            for i in ids:
                self.block_release_limit(i)
            with self.tstore.lock:
                lims = self._tl("limits")
                lims[:] = [x for x in lims if str(x.get("id")) not in ids]
            self.tstore.save()
            fill()
        bar = ttk.Frame(dlg)
        bar.pack(fill="x", padx=8, pady=8)
        ttk.Button(bar, text="Add...", command=lambda: self.limit_add_dialog(dlg, fill)).pack(side="left", padx=2)
        ttk.Button(bar, text="Remove", command=remove).pack(side="left", padx=2)
        ttk.Button(bar, text="Close", command=dlg.destroy).pack(side="right", padx=2)
        fill()

    def limit_add_dialog(self, parent, done):
        dlg = tk.Toplevel(parent)
        dlg.title("Add limit")
        dlg.transient(parent)
        dlg.grab_set()
        scopes, periods, actions = ({self.limit_word(w): w for w in words}            # UI3-9: متن نمایشی -> مقدار ذخیره
                                    for words in (("total", "app", "account"), ("day", "month"), ("warn", "block")))
        v_scope, v_target = tk.StringVar(value=self.limit_word("total")), tk.StringVar()
        v_per, v_amt, v_unit, v_act = (tk.StringVar(value=self.limit_word("month")), tk.StringVar(value="10"),
                                       tk.StringVar(value="GB"), tk.StringVar(value=self.limit_word("warn")))
        accts = [("Direct", "direct"), ("Manual proxy", MANUAL_TAG)] + [
            (a.get("name") or a.get("address") or a["id"][:6], "acct-" + a["id"]) for a in self.tstore.data.get("accounts", [])]
        apps_known = sorted({k for k in set(self._tr_sum) | set(self.traffic.counter.snapshot()) if k != UNKNOWN_APP})
        r = 0
        for lbl, w in (("Scope", ttk.Combobox(dlg, textvariable=v_scope, values=tuple(scopes), state="readonly")),
                       ("Target", ttk.Combobox(dlg, textvariable=v_target, width=46)),
                       ("Per", ttk.Combobox(dlg, textvariable=v_per, values=tuple(periods), state="readonly")),
                       ("Limit", None), ("Action", ttk.Combobox(dlg, textvariable=v_act, values=tuple(actions), state="readonly"))):
            ttk.Label(dlg, text=lbl).grid(row=r, column=0, sticky="w", padx=8, pady=4)
            if w is None:
                f = ttk.Frame(dlg)
                ttk.Entry(f, textvariable=v_amt, width=10).pack(side="left")
                ttk.Combobox(f, textvariable=v_unit, values=("MB", "GB"), state="readonly", width=5).pack(side="left", padx=4)
                f.grid(row=r, column=1, sticky="w", padx=8)
            else:
                w.grid(row=r, column=1, sticky="we", padx=8)
                if lbl == "Target":
                    tgt = w
            r += 1

        def scope_changed(*_):
            sc = scopes.get(v_scope.get(), "total")
            tgt.configure(state="disabled" if sc == "total" else "normal",
                          values=apps_known if sc == "app" else [a[0] for a in accts] if sc == "account" else [])
            v_target.set("")
        v_scope.trace_add("write", scope_changed)
        scope_changed()

        def ok():
            sc = scopes.get(v_scope.get(), "total")
            try:
                amt = float(v_amt.get().replace(",", "."))
                assert amt > 0
            except (ValueError, AssertionError):
                messagebox.showerror("Limit", fa_text('Enter a valid value.'), parent=dlg)
                return
            key = ""
            if sc == "app":
                key = traffic_app_key(v_target.get())
                if key == UNKNOWN_APP:
                    messagebox.showerror("Limit", fa_text('Select a program.'), parent=dlg)
                    return
            elif sc == "account":
                key = next((k for n, k in accts if n == v_target.get()), "")
                if not key:
                    messagebox.showerror("Limit", fa_text('Select an account.'), parent=dlg)
                    return
            lim = {"id": uuid.uuid4().hex[:8], "scope": "out" if sc == "account" else sc, "key": key,
                   "period": periods.get(v_per.get(), "month"), "bytes": int(amt * (1024 ** 3 if v_unit.get() == "GB" else 1024 ** 2)),
                   "action": actions.get(v_act.get(), "warn"), "fired": ""}
            with self.tstore.lock:
                self._tl("limits").append(lim)
            self.tstore.save()
            dlg.destroy()
            done()
        bar = ttk.Frame(dlg)
        bar.grid(row=r, column=0, columnspan=2, sticky="e", padx=8, pady=8)
        ttk.Button(bar, text="OK", command=ok).pack(side="left", padx=2)
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="left", padx=2)

    # --- تب Traffic (N2) ---
    TR_COLS = (("path", "Path", 420), ("status", "Status", 70), ("session", "Session", 80), ("today", "Today", 80),
               ("month", "Month", 80), ("total", "Total", 85), ("lan", "LAN total", 80), ("last", "Last", 80),
               ("speed", "Speed ↓/↑", 130), ("route", "Route", 140), ("name", "Name", 150))
    FA_UI.setdefault("All internet", "کل اینترنت")
    FA_UI.setdefault("Local network", "شبکه‌ی محلی")
    FA_UI.setdefault("Direct (without VPN)", "مستقیم (بدون فیلترشکن)")
    FA_UI.setdefault("Usage is counted only while the core is on; very short connections may be slightly under-counted.",
                     "مصرف فقط وقتی هسته روشن است شمرده می‌شود؛ اتصال‌های خیلی کوتاه ممکن است کمی کمتر حساب شوند.")

    TR_SUM_COLS = (("dest", "Route", 260), ("today", "Today", 110), ("month", "Month", 110), ("total", "Total", 110))

    def traffic_report_rows(self):
        """جدول کوچک پایین تب Traffic: کل اینترنت، هر مسیر (پرمصرف‌ترین اول) و شبکه‌ی محلی.
        متن و عدد در خانه‌های جدا هستند تا در فارسی ترتیب‌شان به هم نریزد."""
        sa, so = self._tr_sum, self._tr_out

        def row(name, entries, scope="net"):
            return (name,) + tuple(fmt_bytes(sum(sum(e[scope][p]) for e in entries)) for p in ("today", "month", "total"))

        rows = [row(fa_text("All internet"), sa.values())]
        for o, e in sorted(so.items(), key=lambda kv: -sum(kv[1]["net"]["total"])):
            if sum(e["net"]["total"]):
                name = fa_text("Direct (without VPN)") if o == "direct" else fa_text(self.out_label(o))
                rows.append(row(name, [e]))
        rows.append(row(fa_text("Local network"), sa.values(), "lan"))
        return rows

    def traffic_report_show(self):
        rows, box = self.traffic_report_rows(), self.tr_tot
        if rows == getattr(box, "_rows", None):          # بدون تغییر: جای اسکرول به هم نخورد
            return
        top = box.yview()[0]
        box.delete(*box.get_children())
        for r in rows:
            box.insert("", "end", values=r)
        box.update_idletasks()
        box.yview_moveto(top)
        box._rows = rows

    def traffic_fit_path(self, paths):
        """ستون مسیر تا اندازه‌ی بلندترین مسیر پهن می‌شود (فقط وقتی مسیر بلندتری بیاید) تا اسم exe بریده نشود."""
        from tkinter import font as tkfont
        longest = max(paths, key=len, default="")
        width = min(760, tkfont.nametofont("TkDefaultFont").measure(longest) + 24)
        if width > max(420, getattr(self, "_tr_pathw", 0)):
            self._tr_pathw = width
            self.tr_tree.column("path", width=width)


    def build_traffic_tab(self, parent):
        self._tr_sum, self._tr_out, self._tr_t, self._tr_busy = {}, {}, 0.0, False
        self._tr_map, self._tr_sort = {}, ("total", True)
        parent.configure(style="Page.TFrame")                  # UI2-4: همان قاب‌ها و فاصله‌ی Programs/Tunnel
        head = ttk.Frame(parent, style="Panel.TFrame", padding=6)
        head.pack(fill="x", padx=8, pady=(8, 4))
        bar = WrapBar(head)
        bar.pack(fill="x")
        body = ttk.Frame(parent, style="Panel.TFrame", padding=6)
        body.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        g1, g2, g3 = bar.add_group(), bar.add_group(), bar.add_group()
        self.tr_q, self.tr_f = tk.StringVar(), tk.StringVar(value="All")
        ttk.Label(g1, text="Search").pack(side="left")
        self.tr_q_entry = ttk.Entry(g1, textvariable=self.tr_q, width=22)
        self.tr_q_entry.pack(side="left", padx=4)
        self.tr_q.trace_add("write", lambda *_: self.traffic_redraw())
        cb = ttk.Combobox(g2, textvariable=self.tr_f, state="readonly", width=12,
                          values=("All", "Active now", "Guarded", "Free", "Blocked"))
        cb.pack(side="left")
        self.i18n_combo(cb, self.tr_f, ("All", "Active now", "Guarded", "Free", "Blocked"))      # UI3-9
        cb.bind("<<ComboboxSelected>>", lambda e: self.traffic_redraw())
        b1 = ttk.Button(g3, text="Restrict to VPN...")
        b1.configure(command=lambda: self.tr_ref_menu(b1.winfo_rootx(), b1.winfo_rooty() + b1.winfo_height()))
        b1.pack(side="left", padx=2)
        for text, cmd in (("Release", self.tr_release), ("Block internet", lambda: self.tr_block(True))):      # V6: Unblock حذف شد (داخل Release است)
            b = ttk.Button(g3, text=text, command=cmd)
            b.pack(side="left", padx=2)
            if text == "Release":
                self.tip(b, fa_text("Set free (always direct): the selected program's tunnel restriction and internet block are both removed"))
        mb_more = ttk.Menubutton(g3, text="More")                    # U12: Limits... از نوار به منو رفت
        mb_more["menu"] = mm = tk.Menu(mb_more, tearoff=0)
        mm.add_command(label="Limits...", command=self.limits_dialog)
        mm.add_separator()                                          # TR1
        mm.add_cascade(label=fa_text("Ready rules for this program"), menu=self.quick_menu(mm, self.tr_rule_items))
        mm.add_command(label=fa_text("Manage rules..."), command=self.routing_dialog)
        mb_more.pack(side="left", padx=2)
        foot = ttk.Frame(body)                                     # گزارش سه‌خطیِ اسکرول‌پذیر
        foot.pack(side="bottom", fill="x", pady=(6, 0))
        self.tr_tot = ttk.Treeview(foot, columns=[c[0] for c in self.TR_SUM_COLS], show="headings", height=3,
                                   selectmode="none")
        for c, t, w in self.TR_SUM_COLS:
            self.tr_tot.heading(c, text=t, anchor="w")
            self.tr_tot.column(c, width=w, anchor="w", stretch=(c == "dest"))
        self.tip(self.tr_tot, fa_text("Usage is counted only while the core is on; very short connections may be slightly under-counted."))
        sb = ttk.Scrollbar(foot, orient="vertical", command=self.tr_tot.yview)
        self.tr_tot.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tr_tot.pack(side="left", fill="x", expand=True)
        wrap = ttk.Frame(body)
        wrap.pack(fill="both", expand=True)
        self.tr_tree = tv = ttk.Treeview(wrap, columns=[c[0] for c in self.TR_COLS], show="tree headings", selectmode="extended",
                                         displaycolumns=[c[0] for c in self.TR_COLS if c[0] != "name"])
        for c, t, w in self.TR_COLS:
            tv.heading(c, text=t, command=lambda cc=c: self.tr_sort_by(cc))
            tv.column(c, width=w, anchor="w", stretch=False)
        tv.heading("#0", text="Name", anchor="w", command=lambda: self.tr_sort_by("name"))     # TR1: آیکون + نام
        tv.column("#0", width=200, anchor="w", stretch=False)
        self._tr_imgs = {}
        vs = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        hs = ttk.Scrollbar(wrap, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        tv.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        tv.tag_configure("Guarded", foreground="#1a7f37")
        tv.tag_configure("Blocked", foreground="#b42318")
        tv.tag_configure("Direct", foreground="#9a6700")
        tv.bind("<Button-3>", self.tr_popup)
        self.tbl_columns(tv, "tr", self.TR_COLS, menu=False)                 # TB8 (290)
        self.tr_empty = ttk.Label(wrap, justify="center", anchor="center", wraplength=600)   # L2: حالت خالی
        self.after(2000, self.traffic_tick)

    def tr_sort_by(self, col):
        self._tr_sort = (col, not self._tr_sort[1] if self._tr_sort[0] == col else col not in ("name", "status", "route", "path"))
        self.traffic_redraw()

    def tr_listed(self, key):
        for it in self.items:
            if path_match(self.app_entries(it), key):
                return it
        return None

    def traffic_rows(self):
        snap, summ = self.traffic.counter.snapshot(), self._tr_sum
        gmap = {traffic_app_key(g["path"]): g for g in self.guards()}
        fmap = self.free_keys()                                         # X3
        bmap = {traffic_app_key(b["path"]): b for b in self.blocked_list()}
        listed = [(it, self.app_entries(it)) for it in self.items]
        rows, today = [], time.strftime("%Y-%m-%d")
        for k in set(snap) | set(summ) | set(gmap) | set(bmap):
            s, d = snap.get(k), summ.get(k)
            status, route = "Free", "—"
            if k in bmap:
                status, route = "Blocked", "reject" + (" (limit)" if bmap[k].get("limit") else "")
            elif k in gmap:
                ref = gmap[k].get("tunnel")
                status, route = ("Direct", "Direct (explicit)") if ref == "off" else ("Guarded", self.tunnel_label({"tunnel": ref}) or str(ref))
            elif k in fmap:                                             # X3: «آزادِ قطعی» قبل از تطبیق با آیتم‌ها
                status, route = "Free", "—"
            elif k != UNKNOWN_APP:
                for it, ents in listed:
                    if path_match(ents, k):
                        kind = self.net_kind(it)
                        status = {"Tunnel": "Guarded"}.get(kind, kind or "Free")
                        route = self.tunnel_label(it) or ("Direct" if status == "Direct" else "—")
                        break
            sd, su = (s["speed_down"], s["speed_up"]) if s else (0, 0)
            last = (s["last"] if s and s["last"] else 0) or (d["last_seen"] if d else 0)
            net, lan = (d["net"], d["lan"]) if d else (None, None)
            rows.append({"key": k, "name": traffic_app_name(k), "status": status, "route": route, "sd": sd, "su": su,
                         "session": (s["up"] + s["down"]) if s else 0, "today": sum(net["today"]) if net else 0,
                         "month": sum(net["month"]) if net else 0, "total": sum(net["total"]) if net else 0,
                         "lan": sum(lan["total"]) if lan else 0, "last": last, "conns": s["conns"] if s else 0,
                         "path": "" if k == UNKNOWN_APP else k})
        return rows, today

    def traffic_redraw(self):
        rows, today = self.traffic_rows()
        q, f = self.tr_q.get().strip().lower(), ui_canon(self.tr_f.get())
        rows = [r for r in rows if (not q or q in r["name"].lower() or q in r["path"])
                and (f == "All" or (f == "Active now" and r["conns"]) or f == r["status"]
                     or (f == "Free" and r["status"] == "Direct"))]        # «Direct» زیر Free دیده می‌شود
        col, desc = self._tr_sort
        kf = {"name": lambda r: r["name"].lower(), "status": lambda r: r["status"], "route": lambda r: r["route"],
              "speed": lambda r: r["sd"] + r["su"], "path": lambda r: r["path"]}.get(col, lambda r: r[col])
        rows.sort(key=kf, reverse=desc)
        tv, old = self.tr_tree, set(self.tr_tree.get_children())
        sites = self.traffic.counter.sites_snapshot()                  # TB7
        want = []
        for pos, r in enumerate(rows):
            iid = "t" + uuid.uuid5(uuid.NAMESPACE_URL, r["key"]).hex[:12]
            self._tr_map[iid] = r["key"]
            last = ""
            if r["last"]:
                last = time.strftime("%H:%M:%S" if time.strftime("%Y-%m-%d", time.localtime(r["last"])) == today else "%m-%d %H:%M",
                                     time.localtime(r["last"]))
            sp = f"↓{fmt_bytes(r['sd'])}/s ↑{fmt_bytes(r['su'])}/s" if r["sd"] + r["su"] >= 1 else ""
            cells = {"path": r["path"] or r["name"], "status": fa_text(r["status"]), "route": fa_text(r["route"]),
                     "speed": sp, "last": last, "name": r["name"]}
            vals = tuple(cells[c] if c in cells else fmt_bytes(r[c]) for c, _t, _w in self.TR_COLS)
            img = self._tr_imgs[iid] = self.mini_app_icon(r["key"], r["name"], 16)[0]   # بی‌آیکون = آیکون پیش‌فرض
            if iid in old:
                tv.item(iid, text=" " + r["name"], image=img, values=vals, tags=(r["status"],))
            else:
                tv.insert("", pos, iid=iid, text=" " + r["name"], image=img, values=vals, tags=(r["status"],))
            want.append(iid)
            self.tr_children(iid, sites.get(r["key"], ()), today)      # TB7
        for iid in old - set(want):
            tv.delete(iid)
            self._tr_imgs.pop(iid, None)
        for pos, iid in enumerate(want):
            tv.move(iid, "", pos)
        if rows:
            self.tr_empty.place_forget()
        else:
            self.tr_empty.configure(text=traffic_empty_text(bool(q) or f != "All", self.core.running()))
            self.tr_empty.place(relx=0.5, rely=0.45, anchor="center")
        self.traffic_fit_path([r["path"] for r in rows])
        self.traffic_report_show()

    def tr_children(self, parent, sites, today):
        """TB7: مقصدهای این اجرا زیر ردیف برنامه (دکمه‌ی + خود Treeview)؛ این ردیف‌ها در tr_keys نمی‌آیند."""
        tv, want = self.tr_tree, []
        for host, nbytes, last in sites:
            cid = f"{parent}|{host}"
            when = time.strftime("%H:%M:%S" if time.strftime("%Y-%m-%d", time.localtime(last)) == today else "%m-%d %H:%M",
                                 time.localtime(last))
            cells = {"session": fmt_bytes(nbytes), "last": when}
            vals = tuple(cells.get(c, "") for c, _t, _w in self.TR_COLS)
            if tv.exists(cid):
                tv.item(cid, values=vals)
            else:
                tv.insert(parent, "end", iid=cid, text=host, values=vals, tags=("dest",))
            tv.move(cid, parent, len(want))
            want.append(cid)
        for cid in set(tv.get_children(parent)) - set(want):
            tv.delete(cid)

    def traffic_tick(self):
        try:
            now = time.time()
            tab_vis = self.current_tab() == "traffic"
            vis = tab_vis or (self.mini_active() and self.mini_conf()["tab"] == "traffic")      # M6.3: تب Traffic نوار Mini
            has_lim = bool(self._tl("limits"))
            if not self._tr_busy and ((vis and now - self._tr_t > 6) or (has_lim and now - self._tr_t > 15)):
                self._tr_busy = True

                def work():
                    return self.traffic.store.summary("app"), self.traffic.store.summary("out")

                def done(ok, res):
                    self._tr_busy = False
                    if ok:
                        self._tr_sum, self._tr_out = res
                        self._tr_t = time.time()
                        try:
                            self.limits_check()
                        except Exception as e:
                            self.log(f"limits error: {e}")
                    else:
                        self.log(f"traffic: summary failed: {type(res).__name__}")
                self.run_bg(work, done)
            if tab_vis:
                self.traffic_redraw()
        except Exception as e:
            self.log(f"traffic tick error: {type(e).__name__}: {e}")
        self.after(2000, self.traffic_tick)

    def tr_keys(self):
        pick = getattr(self, "_tr_pick", None)          # M6.3: نوار Mini کلید را مستقیم می‌دهد
        if pick:
            return [k for k in pick if k and k != UNKNOWN_APP]
        return [k for k in (self._tr_map.get(i) for i in self.tr_tree.selection()) if k and k != UNKNOWN_APP]

    def tr_ref_menu(self, x, y):
        keys = self.tr_keys()
        if not keys:
            self.flash(fa_text('First select a program in the table'))
            return
        m = tk.Menu(self, tearoff=0)
        self.add_tunnel_entries(m, lambda ref: (lambda: self.tr_restrict_to(keys, ref)), None, skip=("", "off"))
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def tr_popup(self, e):
        if self.tr_tree.identify_region(e.x, e.y) == "heading":                # Y10: «What is this column?» روی سربرگ
            try:
                n = int(self.tr_tree.identify_column(e.x)[1:])
                cid = str(self.tr_tree.column(f"#{n}", "id")) if n else None      # با ستون مخفی هم درست
            except (ValueError, IndexError, tk.TclError):
                cid = None
            if cid and f"tcol:{cid}" in self.HELP_TIPS:
                self.tbl_column_menu(e, "tr", ("What is this column?", lambda c=cid: self.help_tr_column(c)))
            else:
                self.tbl_column_menu(e, "tr")
            return
        iid = self.tr_tree.identify_row(e.y)
        if iid and self.tr_tree.parent(iid):                  # TB7: ردیف مقصد: فقط کپی
            self.tr_tree.selection_set(iid)
            host = self.tr_tree.item(iid, "text")
            m = tk.Menu(self, tearoff=0)
            m.add_command(label="Copy", command=lambda: (self.clipboard_clear(), self.clipboard_append(host)))
            try:
                m.tk_popup(e.x_root, e.y_root)
            finally:
                m.grab_release()
            return
        if iid and iid not in self.tr_tree.selection():
            self.tr_tree.selection_set(iid)
        keys = self.tr_keys()
        if not keys:
            return
        m, sub = tk.Menu(self, tearoff=0), tk.Menu(self, tearoff=0)
        self.add_tunnel_entries(sub, lambda ref: (lambda: self.tr_restrict_to(keys, ref)), None, skip=("", "off"))
        m.add_cascade(label="Restrict to VPN", menu=sub)
        m.add_command(label="Release (free)", command=self.tr_release)
        m.add_command(label="Set Direct (explicit)...", command=self.tr_direct)
        m.add_separator()
        m.add_command(label="Block internet", command=lambda: self.tr_block(True))
        m.add_separator()
        m.add_cascade(label=fa_text("Ready rules for this program"), menu=self.quick_menu(m, self.tr_rule_items))
        m.add_command(label=fa_text("Manage rules..."), command=self.routing_dialog)
        m.add_separator()
        m.add_command(label="Open location", command=lambda: self.tr_open(keys[0]))
        m.add_command(label="Copy path", command=lambda: (self.clipboard_clear(), self.clipboard_append("\n".join(keys))))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def tr_open(self, key):
        if IS_WIN and os.path.exists(key):
            subprocess.Popen(["explorer", "/select,", key])

    def tr_close_conns(self, keys):
        clash = self.core.clash if self.core.running() else None
        if not clash:
            return
        ks = set(keys)

        def work():
            n = 0
            for c in (clash.connections().get("connections") or []):
                if traffic_app_key((c.get("metadata") or {}).get("processPath")) in ks:
                    try:
                        clash.close_connection(c.get("id"))
                        n += 1
                    except CoreError:
                        pass
            return n
        self.run_bg(work, lambda ok, r: self.log(f"traffic: closed {r} connection(s)") if ok else None)

    def tr_restrict_to(self, keys, ref):
        free = [k for k in keys if not self.tr_listed(k)]
        if len(free) < len(keys):
            self.flash(fa_text('Set programs in the Programs list from there (Tunnel column)'), 8)
        if not free:
            return
        label = self.tunnel_label({"tunnel": ref}) or str(ref)
        if not messagebox.askyesno("Restrict to VPN", fa_text('Should {0} programs connect only through "{1}"?\n\nThey never go direct; if the tunnel does not answer their internet stays blocked (local/LAN is free).').format(len(free), label),
                                   parent=self):
            return
        kill = messagebox.askyesno("Restrict to VPN", fa_text('Also close their current connections so they reconnect through the tunnel?'), parent=self)
        self.guard_set(free, ref)
        if kill:
            self.after(1500, lambda: self.tr_close_conns(free))
        self.traffic_redraw()

    def tr_release(self):
        """X3: Release = «آزادِ قطعی» برنامهٔ انتخاب‌شده. هر چیزی که آن را به تونل/بلاک می‌بندد برداشته می‌شود:
        (الف) Guard/Block ساخته‌شده در تب Traffic؛
        (ب) exe فرزندِ یادگرفته‌شدهٔ یک آیتم Programs (px_paths؛ مثل uv.exe زیر Claude) از آیتم جدا می‌شود و در px_ignore می‌ماند؛
        (ج) خودِ exe در لیست «آزادِ قطعی» (tunnel.json: free_exe) ثبت می‌شود: sing-box آن را اولِ همهٔ قانون‌ها direct
        می‌کند، پس حتی اگر پوشهٔ یک آیتم (dir-cover)، قفل «فقط تونل»، گروه Auto یا Tunnel entire system آن را بگیرد آزاد می‌ماند؛
        قانون فایروالِ قفل برایش برداشته می‌شود. فقط exe راه‌انداز خودِ آیتم‌های Programs (مثل claude.exe) هرگز از اینجا آزاد نمی‌شود."""
        gk = {traffic_app_key(g["path"]) for g in self.guards()}
        bk = {traffic_app_key(b["path"]) for b in self.blocked_list()}
        fk = self.free_keys()
        bkeys, gkeys, child, freed, own_skip, already = [], [], {}, [], [], []
        for k in self.tr_keys():
            it = self.tr_listed(k)
            if it and self.item_own_exe(it, k):
                own_skip.append(it["name"])                               # خودِ آیتم لیست‌شده: هرگز از اینجا Free نمی‌شود
                continue
            if k in bk:
                bkeys.append(k)
            if k in gk:
                gkeys.append(k)
            bound = bool(it and self.tunnel_ref(it)) or self.tunnel_all_on()
            if it and self.tunnel_ref(it):
                px = [p for p in it.get("px_paths", []) if traffic_app_key(p) == k]
                if px:
                    child.setdefault(it["id"], (it, []))[1].append((k, px))
            if k in fk:
                already.append(k)
            elif bound:
                freed.append(k)
        if not (bkeys or gkeys or child or freed):
            if own_skip:
                self.flash(fa_text('"{0}" is itself a Programs item; Release is only for sub-programs; set it in Programs > Tunnel').format(own_skip[0]), 10)
            elif already:
                self.flash(fa_text('The selected program is already always free (direct)'))
            else:
                self.flash(fa_text('The selected program does not use the tunnel now (it is Free)'))
            return
        names = ", ".join(traffic_app_name(k) for k in list(dict.fromkeys(bkeys + gkeys + freed))[:4])
        lines = [fa_text('"{0}" becomes completely free (direct): tunnel, "tunnel only" lock, Block, group and item folder rules will not affect it.').format(names)]
        for it, ks in child.values():
            lines.append(fa_text('{0} child programs of "{1}" are separated from its tunnel ("{2}" itself is unchanged).').format(len(ks), it['name'], it['name']))
        if own_skip:
            lines.append(fa_text('("{0}" is itself a Programs item and is not changed.)').format(own_skip[0]))
        lines.append(fa_text('\nTheir real IP becomes visible and their open connections are closed so they reconnect directly. Continue?'))
        if not messagebox.askyesno("Release", "\n".join(lines), parent=self):
            return
        closed = list(dict.fromkeys(bkeys + gkeys + freed))
        if bkeys:
            self.block_set(bkeys, False, apply=False)
        if gkeys:
            self.guard_set(gkeys, None, apply=False)
        for it, ks in child.values():
            with self.tstore.lock:
                drop = {p for _k, px in ks for p in px}
                it["px_paths"] = [p for p in it.get("px_paths", []) if p not in drop]
                ign = it.setdefault("px_ignore", [])
                ign.extend(p for p in sorted(drop) if p not in ign)
            closed += [k for k, _p in ks]
            self.log(f"release: {len(ks)} child exe(s) detached from {it.get('name')!r}")
        if freed:
            self.free_set(freed, True, apply=False)
        self.save_soon()
        self.guard_apply_safe()
        closed = list(dict.fromkeys(closed))
        self.flash(fa_text('Set free: {0}').format(names), 8)
        if closed:
            self.after(1500, lambda: self.tr_close_conns(closed))
        self.traffic_redraw()

    def tr_direct(self):
        keys = [k for k in self.tr_keys() if any(traffic_app_key(g["path"]) == k for g in self.guards())]
        if keys and messagebox.askyesno("Set Direct", fa_text('Connect {0} programs directly (no tunnel)? Their real IP becomes visible.').format(len(keys)),
                                        icon="warning", parent=self):
            self.guard_set(keys, "off")
            self.traffic_redraw()

    def tr_block(self, on):
        keys = self.tr_keys()
        if not keys:
            self.flash(fa_text('First select a program in the table'))
            return
        if on and not messagebox.askyesno("Block internet", fa_text('Block the internet of {0} programs? (local/LAN stays free. The core stays on.)').format(len(keys)), parent=self):
            return
        self.block_set(keys, on)
        if on:
            self.after(1500, lambda: self.tr_close_conns(keys))
        self.traffic_redraw()

    def net_kind(self, it):
        if self.engine() == "legacy":
            return ""
        if self.tunnel_ref(it):
            return "Tunnel"
        return "Free"

    def confirm_unguard(self, it, tunnel, proxy, parent=None):
        """Lockdown: درآوردن برنامه‌ی لیست‌شده از تونل فقط با تایید. False = لغو."""
        if not (self.lockdown_on() and self.tunnel_ref(it)) or self.tunnel_ref({**it, "tunnel": tunnel, "proxy": proxy}):
            return True
        if not messagebox.askyesno("Lockdown", fa_text('"{0}" will no longer use the tunnel and connects directly. Are you sure?').format(it['name']),
                                   icon="warning", parent=parent or self):
            return False
        self.log(f"lockdown: {it['name']!r} removed from tunnel by user")
        return True

    def lockdown_watch(self):
        """هر تغییر در لیست/تونل/exeهای یادگرفته‌شده فوری به هسته اعمال می‌شه."""
        if not self.lockdown_on() or not self.core.running() or getattr(self, "_ld_busy", False):
            return
        sig = repr(self.lockdown_apps())
        if sig != getattr(self, "_ld_sig", None):
            self._ld_sig = sig
            try:
                self.tunnel_sync()
            except Exception as e:
                self.log(f"lockdown sync: {e}")

    def shared_exe_alive(self, iid):
        """مرورگر/برنامه‌ی چندپروفایلی (SHARED_EXE_KINDS) که از قبل باز بوده: لانچر کار را به پروسه‌ی قبلی می‌دهد و فوراً بسته می‌شود،
        پس Running دیده نمی‌شود؛ تا وقتی خود exe زنده است قانون تونلش نباید برداشته شود (وگرنه مرورگر مستقیم وصل می‌شود)."""
        it = self.get(iid)
        sp = (it or {}).get("special")
        if not isinstance(sp, dict) or sp.get("kind") not in SHARED_EXE_KINDS:
            return False
        exe = os.path.normcase(sp.get("exe") or item_exe(it) or "")
        if not exe:
            return False
        return any(info and info[1] and os.path.normcase(info[1]) == exe for info in list(self.proc_info.values()))

    def tunnel_tick(self):
        self.lockdown_watch()
        self.guard_watch()
        self.guard_sync()                        # EG1
        try:
            self.failover_tick()                     # 9C.7 (خودش با interval محدود می‌شود)
        except Exception as e:
            self.log(f"failover: tick error {type(e).__name__}")
        try:
            self.active_delay_tick()                 # Q5 (بازه‌ی تنظیم‌شده، پیش‌فرض 5 دقیقه)
        except Exception as e:
            self.log(f"active delay: tick error {type(e).__name__}")
        now = time.time()
        gone = [i for i in self.tunnel_live if self.states.get(i) != "running" and self.grace.get(i, 0) <= now
                and not self.shared_exe_alive(i)]
        if gone:
            self.tunnel_drop(*gone)
        # هسته‌ی مرده/متوقف رو از داخل تایمر بالا نیار (اون کار auto-restart با سقف و backoff هست)
        if getattr(self, "_learn_sync", False) and self.tunnel_live and self.core.running():
            self._learn_sync = False
            try:
                self.tunnel_sync()
            except Exception as e:
                self.log(f"tunnel_learn error: {e}")

    def job_new_process(self, iid, pid, path):
        """L5.2: اعلان Job برای exe فرزند؛ بدون صبر برای تیک یک‌ثانیه‌ای به قانون‌ها اضافه می‌شه."""
        it = self.get(iid)
        if (it and path and (iid in self.tunnel_live or (self.lockdown_on() and self.tunnel_ref(it)))
                and self.learn_paths(it, [path])):
            self.tunnel_tick()

    def tunnel_learn(self, it):
        """exeهای جدید درخت برنامه (بیرون از پوشه‌اش) رو به قانون‌ها اضافه می‌کنه."""
        infos = (self.proc_info.get(pid) for pid in self.owned.get(it["id"], {}))
        self.learn_paths(it, [i[1] for i in infos if i])

    def learn_paths(self, it, paths):
        """-> True اگه exe تازه‌ای اضافه شد."""
        ents = self.app_entries(it)
        cur = it.setdefault("px_paths", [])
        ign = {traffic_app_key(x) for x in it.get("px_ignore", [])}      # X2: با Release دستی از آیتم جدا شده‌اند
        new = []
        for p in paths:
            if (p and p.lower().endswith(".exe") and not path_match(ents, p) and not self.tunnel_skip_path(p)
                    and p not in cur and p not in new and traffic_app_key(p) not in ign):
                new.append(p)
        if new:
            cur.extend(new)
            self.save_soon()
            if it.get("strict"):
                try:
                    self.lock_apply(it, new)
                except ProxyError as e:
                    self.log(f"lock error: {e}")
                    self.flash(fa_text('"{0}": locking the new exe failed!').format(it['name']), 15)
            self._learn_sync = True
            if self.lockdown_on():
                self.after_idle(self.tunnel_tick)      # تا تیک بعدی صبر نکن
            # tunnel_tick وقتی هسته روشن باشه اعمالش می‌کنه
        return bool(new)

