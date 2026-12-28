    # ---------- قانون‌های آماده برای یک برنامه (منوی راست‌کلیک + پنجره‌ی ویرایش) ----------
    READY_RULES = (
        ("Block Windows Update", {"type": "domain_suffix", "action": "block", "scope": "all",
         "value": "windowsupdate.com, windowsupdate.microsoft.com, update.microsoft.com, delivery.mp.microsoft.com",
         "note": "Also stops Store and Edge downloads"}),
        ("Instagram without photos/videos", {"type": "domain_regex", "action": "block",
         "value": r"^(scontent|instagram\.f).*\.(cdninstagram\.com|fbcdn\.net)$",
         "note": "Unverified; also blocks Facebook photos"}),
        (".ir sites direct", {"type": "domain_suffix", "action": "direct", "value": "ir, xn--mgba3a4f16a",
         "note": "Iranian sites"}),
        ("Block ads and trackers", {"type": "domain_suffix", "action": "block", "scope": "all",
         "value": "doubleclick.net, googlesyndication.com, googleadservices.com, adservice.google.com, google-analytics.com",
         "note": "Common ad domains only"}),
        ("Block Windows telemetry", {"type": "domain_suffix", "action": "block", "scope": "all",
         "value": "events.data.microsoft.com, vortex-win.data.microsoft.com, telemetry.microsoft.com, watson.microsoft.com",
         "note": "Diagnostic data and error reports"}),
        ("YouTube through tunnel", {"type": "domain_suffix", "action": "proxy", "scope": "all",
         "value": "youtube.com, youtu.be, googlevideo.com, ytimg.com, youtubei.googleapis.com", "note": "Video sites"}),
        ("Social networks through tunnel", {"type": "domain_suffix", "action": "proxy", "scope": "all",
         "value": "instagram.com, cdninstagram.com, facebook.com, fbcdn.net, x.com, twitter.com, twimg.com, "
                  "whatsapp.com, whatsapp.net, telegram.org, t.me", "note": "Social sites"}),
        ("Telegram app through tunnel", {"type": "ip_cidr", "action": "proxy", "scope": "all",
         "value": "91.108.4.0/22, 91.108.8.0/22, 91.108.12.0/22, 91.108.16.0/22, 91.108.20.0/22, 91.108.56.0/22, "
                  "91.105.192.0/23, 149.154.160.0/20, 185.76.151.0/24, 2001:67c:4e8::/48, 2001:b28:f23c::/48, "
                  "2001:b28:f23d::/48, 2001:b28:f23f::/48, 2a0a:f280::/32", "note": "Official Telegram addresses"}),
        ("AI services through tunnel", {"type": "domain_suffix", "action": "proxy", "scope": "all",
         "value": "openai.com, chatgpt.com, oaiusercontent.com, anthropic.com, claude.ai, gemini.google.com",
         "note": "AI sites"}),
        ("Steam downloads direct", {"type": "domain_suffix", "action": "direct", "scope": "all",
         "value": "steamcontent.com", "note": "Saves tunnel traffic"}),
        ("Developer tools through tunnel", {"type": "domain_suffix", "action": "proxy", "scope": "all",
         "value": "github.com, githubusercontent.com, githubassets.com, github.io, ghcr.io, npmjs.com, npmjs.org, "
                  "yarnpkg.com, pypi.org, pythonhosted.org, docker.com, docker.io", "note": "Code and package sites"}),
        ("Unity services through tunnel", {"type": "domain_suffix", "action": "proxy", "scope": "all",
         "value": "unity.com, unity3d.com", "note": "Login, license and packages"}),
        ("Iranian non-.ir sites direct", {"type": "domain_suffix", "action": "direct", "scope": "all",
         "value": "aparat.com, digikala.com, filimo.com, namasha.com, torob.com", "note": "Short list, add your own"}),
    )

    for _k, _v in {
            "Ready rules for this program": "قانون‌های آماده برای این برنامه",
            "Developer tools through tunnel": "ابزارهای برنامه‌نویسی از تونل",
            "Unity services through tunnel": "سرویس‌های یونیتی از تونل",
            "Iranian non-.ir sites direct": "سایت‌های ایرانی دیگر مستقیم",
            "Code and package sites": "سایت‌های کد و بسته‌ها",
            "Login, license and packages": "ورود، مجوز و بسته‌ها",
            "Short list, add your own": "فهرست کوتاه؛ خودت تکمیل کن",
            "(already on for all programs)": "(برای همه‌ی برنامه‌ها روشن است)",
            "(no effect with Tunnel only / Lockdown)": "(با «فقط تونل» یا «قفل اینترنت» اثر ندارد)",
            "This program cannot be matched by a rule (no exe found).":
                "برای این برنامه نمی‌شود قانون گذاشت (فایل اجرایی پیدا نشد).",
            "Tunnel only and Lockdown come first: custom rules do not change internet traffic of such programs.":
                "«فقط تونل» و «قفل اینترنت» مقدم‌اند: قانون دلخواه روی ترافیک اینترنتی این برنامه‌ها اثر ندارد.",
            "No tunnel account for this rule: set a tunnel account for the program or a default account.":
                "این قانون اکانتی ندارد: برای برنامه اکانت تونل یا یک اکانت پیش‌فرض تعیین کن."}.items():
        FA_UI.setdefault(_k, _v)

    # ---------- CH: پیام‌های زنجیره (060 و 100) ----------
    for _k, _v in {
            "A chain needs 2 to 4 accounts": "زنجیره باید دو تا چهار اکانت داشته باشد",
            "Chains and groups cannot be a hop of a chain": "زنجیره و گروه نمی‌توانند حلقه‌ی زنجیره باشند",
            "An account cannot be used twice in a chain": "یک اکانت دو بار در زنجیره نمی‌آید",
            "An account of this chain no longer exists": "یکی از اکانت‌های این زنجیره دیگر وجود ندارد",
            "Psiphon can only be the first hop": "سایفون فقط می‌تواند حلقه‌ی اول باشد",
            "Chain not found": "زنجیره پیدا نشد",
            "The first hop cannot be used": "حلقه‌ی اول قابل استفاده نیست",
            "A hop after the first one cannot use the Xray core yet":
                "حلقه‌ی دوم به بعد هنوز نمی‌تواند با هسته‌ی ایکس‌ری کار کند"}.items():
        FA_UI.setdefault(_k, _v)

    # ---------- نوار تب تونل: نام کوتاه هسته + «قانون‌ها»ی تونل کل سیستم ----------
    for _k, _v in {
            "Automatic core": "خودکار", "sing-box": "سینگ‌باکس", "Xray": "ایکس‌ری", "running": "اجرا", "stopped": "متوقف",
            "not installed": "نصب نیست",
            "Which core connects the accounts. An account with its own core setting keeps it.":
                "اکانت‌ها با کدام هسته وصل شوند. اکانتی که هسته‌ی خودش را دارد همان را نگه می‌دارد.",
            "Rules": "قانون‌ها", "Rules ({0})": "قانون‌ها ({0})",
            "Manage rules...": "مدیریت قانون‌ها...",
            "Rule saved. It will not work until \"Tunnel entire system\" is turned on.":
                "قانون ذخیره شد؛ تا «تونل کل سیستم» روشن نشود کار نمی‌کند.",
            "Rules for the system tunnel: they work only while the whole system is tunneled.":
                "قانون‌های تونل کل سیستم: فقط وقتی کل سیستم زیر تونل است کار می‌کنند."}.items():
        FA_UI.setdefault(_k, _v)

    # ---------- RA1: قانون برای اکانت خاص (راست‌کلیک روی اکانت) ----------
    for _k, _v in {
            "Selected accounts": "اکانت‌های انتخابی",
            "No account (rule is off)": "هیچ اکانتی (قانون خاموش است)",
            "Select at least one account.": "حداقل یک اکانت انتخاب کن.",
            "Account rules can only use block or direct": "قانون اکانت فقط می‌تواند بلاک یا مستقیم باشد",
            "Auto groups that contain these accounts follow the rule too.":
                "گروه‌های خودکاری که این اکانت‌ها عضوشان هستند هم مشمول قانون می‌شوند."}.items():
        FA_UI.setdefault(_k, _v)

    def account_rules_menu(self, parent, ids):
        """زیرمنوی تیک‌دار قانون‌های آماده (فقط بلاک/مستقیم) برای اکانت‌های ids."""
        sub = tk.Menu(parent, tearoff=0)
        keep = []

        def fill():
            self.menu_clear(sub)
            keep.clear()
            rules = [r for r in self.quick_rules() if r.get("scope") == "account"]
            for title, preset in self.READY_RULES:
                if preset["action"] == "proxy":
                    continue
                key = self.quick_key(validate_rule(preset)[0] or preset)
                have = {i for r in rules if self.quick_key(r) == key for i in r.get("accounts") or []}
                var = tk.BooleanVar(master=self, value=bool(ids) and set(ids) <= have)
                keep.append(var)
                sub.add_checkbutton(label=fa_text(title), variable=var,
                                    command=lambda p=preset, v=var: self.account_rule_set(ids, p, bool(v.get())))
            sub.add_separator()
            sub.add_command(label=fa_text("Manage rules..."), command=self.routing_dialog)
            sub.add_command(label=fa_text("Auto groups that contain these accounts follow the rule too."),
                            state="disabled")
        sub.configure(postcommand=fill)
        return sub

    def account_rule_set(self, ids, preset, on):
        clean, err = validate_rule(dict(preset, scope="account", accounts=ids))
        if err:
            messagebox.showerror("Routing rule", err, parent=self)
            return
        key = self.quick_key(clean)
        rules = self.quick_rules()
        rule = next((r for r in rules if r.get("scope") == "account" and self.quick_key(r) == key), None)
        old = list(rule.get("accounts") or []) if rule else []
        new = old + [i for i in ids if i not in old] if on else [i for i in old if i not in ids]
        if new == old:
            return
        if rule is None:
            clean.update(accounts=new, note=fa_text(clean.get("note", ""))[:80])
            rules.insert(0 if clean["action"] == "block" else len(rules), clean)
        elif new:
            rule["accounts"] = new
        else:
            rules.remove(rule)
        with self.tstore.lock:
            rt = dict(self.tstore.data.get("routing") or {})
            rt["rules"] = rules
            self.tstore.data["routing"] = rt
        self.tstore.save()
        self.routing_apply()

    CORE_PREFS = ("auto", "singbox", "xray")

    def core_pref(self):
        v = (self.tstore.data.get("settings") or {}).get("core_pref")
        return v if v in self.CORE_PREFS else "auto"

    # ---------- HS1/HS2: فقط هسته‌های نصب‌شده با نسخه + «Add core...» ----------
    FA_UI.setdefault("Add core...", "افزودن هسته...")
    FA_UI.setdefault("All cores are installed", "همه‌ی هسته‌ها نصب هستند")
    FA_UI.setdefault("Core settings...", "تنظیمات هسته...")

    def core_installed_map(self):
        """فقط بررسی وجود فایل (سریع؛ هسته اجرا نمی‌شود)."""
        return {"singbox": os.path.isfile(os.path.join(CORE_DIR, CORE_EXE)),
                "xray": os.path.isfile(xray_exe_path()),
                "psiphon": bool(psiphon_available()),
                "openvpn": bool(self.ovpn_exe())}

    def core_version_text(self, key):
        try:
            if key == "singbox":
                core = getattr(self, "core", None)
                return core.version() if core is not None else ""
            xm = getattr(self, "_xray_probe", None)
            if xm is None:
                xm = self._xray_probe = XrayManager(log=self.log, cfg=self.core_cfg)
            return xm.version()
        except (CoreError, OSError) as e:
            self.log(f"core: version check failed: {type(e).__name__}")
            return ""

    def core_pick_fill(self, versions=False):
        """versions=True فقط هنگام باز شدن فهرست (نسخه‌ها کش می‌شوند)."""
        box, pref, have = self.core_pick, self.core_pref(), self.core_installed_map()
        keys, labels = ["auto"], [fa_text("Automatic core")]
        for key, title in (("singbox", "sing-box"), ("xray", "Xray")):
            if not have[key] and pref != key:
                continue
            label = fa_text(title)
            if not have[key]:
                label += " (" + fa_text("not installed") + ")"
            elif versions:
                ver = self.core_version_text(key)
                label += " " + ver if ver else ""
            keys.append(key)
            labels.append(label)
        keys.append("add")
        labels.append(fa_text("Add core..."))
        self._core_keys = keys
        box.configure(values=labels)
        box.current(keys.index(pref))

    def core_add_menu(self):
        have, box = self.core_installed_map(), self.core_pick
        m = tk.Menu(box, tearoff=0)
        for key, label, cmd in (("singbox", "sing-box", lambda: self.core_dialog(auto_download=True)),
                                ("xray", "Xray", self.core_dialog),
                                ("psiphon", "Psiphon", self.psiphon_get_core),
                                ("openvpn", "OpenVPN", self.ovpn_setup)):
            if not have[key]:
                m.add_command(label=label, command=cmd)
        if m.index("end") is None:
            m.add_command(label="All cores are installed", state="disabled")
        m.add_separator()
        m.add_command(label="Core settings...", command=self.core_dialog)
        m.tk_popup(box.winfo_rootx(), box.winfo_rooty() + box.winfo_height())

    def core_pick_build(self, parent):
        box = ttk.Combobox(parent, state="readonly", width=18)
        box.configure(postcommand=lambda: self.core_pick_fill(versions=True))
        self.core_pick = box
        self.core_pick_fill()
        box.pack(side="left", padx=(0, 6))
        box.bind("<<ComboboxSelected>>", lambda e: self.core_pick_selected())
        self.tip(box, fa_text("Which core connects the accounts. An account with its own core setting keeps it."))

    def core_pick_selected(self):
        new, old = self._core_keys[self.core_pick.current()], self.core_pref()
        if new == "add":
            self.core_pick.current(self._core_keys.index(old))
            self.after(50, self.core_dialog)            # مستقیم تنظیمات هسته (دکمه‌های دانلود همان‌جاست)؛ بعد از بسته شدن فهرست کومبو
            return
        if new == old:
            return
        if new == "xray" and not os.path.isfile(xray_exe_path()):
            self.core_pick_fill()
            messagebox.showwarning("Core", fa_text(XRAY_NEEDED_TEXT), parent=self)
            return
        with self.tstore.lock:
            self.tstore.data.setdefault("settings", {})["core_pref"] = new
        self.tstore.save()
        self.log(f"core: preference = {new}")
        if self.core.running():
            try:
                self.tunnel_sync()
            except (ProxyError, CoreError) as e:
                self.log(f"core: switch failed: {e}")
                messagebox.showerror("Core", str(e), parent=self)

    def core_short_text(self, run):
        box = getattr(self, "core_pick", None)
        if box is not None and self._core_keys[box.current()] != self.core_pref():
            self.core_pick_fill()                                     # بعد از بازیابی پشتیبان
        if not self.core.installed():
            return fa_text("not installed")
        if not run:
            return fa_text("stopped")
        text = fa_text("running")
        try:            # در حالت خودکار، اگر اکانت اصلی با Xray وصل است همین کنارش دیده شود
            acct = self.tdash_account()
            if self.core_pref() == "auto" and acct and resolve_core(acct, os.path.isfile(xray_exe_path())) == "xray":
                text += " \u00b7 " + fa_text("Xray")
        except (UnsupportedAccount, KeyError):
            pass
        return text

    def sys_rules(self):
        with self.tstore.lock:
            return json.loads(json.dumps((self.tstore.data.get("routing") or {}).get("sys_rules") or []))

    def sys_rules_build(self, parent):
        mb = ttk.Menubutton(parent, text=fa_text("Rules"))
        m = tk.Menu(mb, tearoff=0)
        keep = []

        def fill():
            self.menu_clear(m)
            keep.clear()
            have = {self.quick_key(r) for r in self.sys_rules()}
            for title, preset in self.READY_RULES:
                var = tk.BooleanVar(master=self, value=self.quick_key(validate_rule(preset)[0] or preset) in have)
                keep.append(var)
                m.add_checkbutton(label=fa_text(title), variable=var,
                                  command=lambda p=preset, v=var: self.sys_rule_set(p, bool(v.get())))
            m.add_separator()
            m.add_command(label=fa_text("Manage rules..."), command=self.routing_dialog)
        m.configure(postcommand=fill)
        mb["menu"] = m
        mb.pack(side="left", padx=(8, 2))
        self.sys_rules_btn = mb
        self.tip(mb, fa_text("Rules for the system tunnel: they work only while the whole system is tunneled."))
        self.sys_rules_sync()

    def sys_rules_sync(self):
        mb = getattr(self, "sys_rules_btn", None)
        if mb is None:
            return
        n = len(self.sys_rules())
        mb.configure(text=fa_text("Rules ({0})").format(n) if n else fa_text("Rules"))

    def sys_rule_set(self, preset, on):
        clean, err = validate_rule(preset)
        if err:
            messagebox.showerror("Routing rule", err, parent=self)
            return
        key = self.quick_key(clean)
        rules = [r for r in self.sys_rules() if self.quick_key(r) != key]
        if on:
            clean.update(scope="all", note=fa_text(clean.get("note", ""))[:80])
            rules.insert(0 if clean["action"] == "block" else len(rules), clean)      # بستن‌ها مقدم
        with self.tstore.lock:
            rt = dict(self.tstore.data.get("routing") or {})
            rt["sys_rules"] = rules
            self.tstore.data["routing"] = rt
        self.tstore.save()
        self.sys_rules_sync()
        if self.tunnel_all_on():
            self.routing_apply()
        elif on:                                    # انتخاب آزاد است؛ هسته دست نمی‌خورد، فقط خبر بده
            self.flash(fa_text("Rule saved. It will not work until \"Tunnel entire system\" is turned on."), 6, "warn")

    @staticmethod
    def quick_key(r):
        return (r.get("type"), tuple(sorted(split_rule_values(r.get("value")))), r.get("action"))

    def quick_rules(self):
        with self.tstore.lock:
            return json.loads(json.dumps((self.tstore.data.get("routing") or {}).get("rules") or []))

    @staticmethod
    def exe_item(path, strict=False):
        """TR1: آیتم مجازی برای exe خارج از Programs (id = \"exe:<مسیر>\")."""
        return {"id": "exe:" + path, "name": traffic_app_name(path), "exe_only": path, "tunnel": "off",
                "strict": strict}

    def tr_rule_items(self):
        """TR1: ردیف‌های انتخاب‌شده‌ی تب Traffic -> آیتم‌های Programs یا آیتم مجازی."""
        guarded = {traffic_app_key(g["path"]) for g in self.guards() if g.get("tunnel") not in (None, "", "off")}
        out, seen = [], set()
        for k in self.tr_keys():
            it = self.tr_listed(k) or self.exe_item(k, k in guarded)
            if it["id"] not in seen:
                seen.add(it["id"])
                out.append(it)
        return out

    def quick_pickable(self, it):
        return bool(it.get("exe_only") or self.inst_on(it) or any(self.tunnel_entries(it).values()))

    def quick_state(self, items, preset):
        """-> (برای همه‌ی items روشن است؟, همین قانون برای کل سیستم هست؟)"""
        key = self.quick_key(validate_rule(preset)[0] or preset)
        same = [r for r in self.quick_rules() if self.quick_key(r) == key]
        have = {i for r in same if r.get("scope") == "apps" for i in r.get("apps") or []}
        return bool(items) and all(it["id"] in have for it in items), any(r.get("scope") == "all" for r in same)

    def quick_set(self, items, changes):
        """changes = [(preset, on)]؛ همه با یک ذخیره و یک بار اعمال."""
        ok_items = [it for it in items if self.quick_pickable(it)]
        if not ok_items:
            messagebox.showwarning("Routing rule", fa_text("This program cannot be matched by a rule (no exe found)."),
                                   parent=self)
            return
        ids = [it["id"] for it in ok_items]
        rules, changed, added = self.quick_rules(), False, []
        for preset, on in changes:
            clean, err = validate_rule(preset)
            if err:
                messagebox.showerror("Routing rule", err, parent=self)
                continue
            key = self.quick_key(clean)
            rule = next((r for r in rules if r.get("scope") == "apps" and self.quick_key(r) == key), None)
            old = list(rule.get("apps") or []) if rule else []
            new = old + [i for i in ids if i not in old] if on else [i for i in old if i not in ids]
            if new == old:
                continue
            changed = True
            if on:
                added.append(clean["action"])
            if rule is None:
                clean.update(scope="apps", apps=new, note=fa_text(clean.get("note", ""))[:80])
                # اولین قانونِ جور برنده است: قانون برنامه بالاتر از قانون‌های کلی، ولی پایین‌تر از بستن‌های اول لیست
                at = 0
                if clean["action"] != "block":
                    while at < len(rules) and rules[at].get("action") == "block":
                        at += 1
                rules.insert(at, clean)
            elif new:
                rule["apps"] = new
            else:
                rules.remove(rule)
        if not changed:
            return
        if added:                                   # برنامه‌هایی که exe مشترک دارند با هم اثر می‌گیرند
            mine = {p.lower() for it in ok_items if not self.inst_on(it)
                    for v in self.tunnel_entries(it).values() for p in v}
            others = [o["name"] for o in self.items if o["id"] not in ids
                      and mine & {p.lower() for v in self.tunnel_entries(o).values() for p in v}]
            # TR1: برای بستن، «فقط تونل» مانعی نیست (TR2)
            added_other = [a for a in added if a != "block"]
            if others and not messagebox.askyesno("Routing rule", fa_text(
                    "These items share the same exe, so the rule also affects them: {0}\nContinue?").format(
                    fa_text(", ").join(others)), parent=self):
                return
        with self.tstore.lock:
            rt = dict(self.tstore.data.get("routing") or {})
            rt["rules"] = rules
            self.tstore.data["routing"] = rt
        self.tstore.save()
        self.routing_apply()
        if added:
            if added_other and (self.lockdown_on() or any(it.get("strict") for it in ok_items)):
                messagebox.showinfo("Routing rule", fa_text(
                    "Tunnel only and Lockdown come first: custom rules do not change internet traffic of such programs."),
                    parent=self)
            elif ("proxy" in added and not self.settings.get("default_is_account")
                    and not self.tstore.data.get("default_account") and not any(self.tunnel_ref(it) for it in ok_items)):
                messagebox.showinfo("Routing rule", fa_text(
                    "No tunnel account for this rule: set a tunnel account for the program or a default account."),
                    parent=self)

    def quick_menu(self, parent, get_items, on_pick=None, picked=None):
        """زیرمنوی تیک‌دار. on_pick=None یعنی فوری اعمال شود؛ picked = انتخاب‌های هنوز ذخیره‌نشده‌ی پنجره‌ی ویرایش."""
        sub = tk.Menu(parent, tearoff=0)
        keep = []

        def fill():
            self.menu_clear(sub)
            keep.clear()
            items = get_items()
            for title, preset in self.READY_RULES:
                on, everywhere = self.quick_state(items, preset)
                var = tk.BooleanVar(master=self, value=(picked or {}).get(title, on))
                keep.append(var)                     # بدون ارجاع، تیک از منو پاک می‌شود

                def pick(t=title, p=preset, v=var):
                    if on_pick:
                        on_pick(t, p, bool(v.get()))
                    else:
                        self.quick_set(get_items(), [(p, bool(v.get()))])
                label = fa_text(title)
                if everywhere:
                    label += " " + fa_text("(already on for all programs)")
                state = "normal"                     # TR2: قانون مستقیم روی «فقط تونل» بی‌اثر است (برداشتن تیک آزاد)
                if (preset["action"] == "direct" and not var.get()
                        and (self.lockdown_on() or any(it.get("strict") for it in items))):
                    state = "disabled"
                    label += " " + fa_text("(no effect with Tunnel only / Lockdown)")
                sub.add_checkbutton(label=label, variable=var, command=pick, state=state)
        sub.configure(postcommand=fill)      # پر شدن فقط هنگام باز شدن (موقع ساخت منو شاید جدول هنوز نیست)
        return sub
