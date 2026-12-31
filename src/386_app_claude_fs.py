
    # ---------- CF1: دسترسی افزونه‌ی Filesystem برای شورتکات‌های Claude (راست‌کلیک تب Programs) ----------
    CFS_ID = "ant.dir.ant.anthropic.filesystem"
    for _k, _v in {
            "Claude file access...": "دسترسی فایل Claude...",
            "Claude file access": "دسترسی فایل Claude",
            "New folder": "پوشه‌ی تازه",
            "Browse...": "انتخاب...",
            "Set folder": "ثبت پوشه",
            "Add folder": "افزودن پوشه",
            "Save and restart": "ذخیره و ری‌استارت",
            "None of the selected programs is running.": "هیچ‌کدام از برنامه‌های انتخاب‌شده باز نیست.",
            "Restarting...": "در حال ری‌استارت...",
            "These programs will close and open again:": "این برنامه‌ها بسته و دوباره باز می‌شوند:",
            "Other windows of the same program may close too. Continue?": "ممکن است پنجره‌های دیگر همین برنامه هم بسته شوند. ادامه؟",
            "File access": "دسترسی فایل",
            "Saved.": "ذخیره شد.",
            "Turn off access": "بستن دسترسی",
            "off": "بسته",
            "not installed": "نصب نیست",
            "unreadable": "خوانده نمی‌شود",
            "Select a Claude shortcut first.": "اول یک شورتکات Claude را انتخاب کن.",
            "Choose an existing folder.": "یک پوشه‌ی موجود انتخاب کن.",
            "Saved. Kill and Start these shortcuts to apply.": "ذخیره شد. برای اعمال، این شورتکات‌ها را Kill و دوباره Start کن.",
            "Not changed (install the Filesystem extension in that account once, or check the shortcut):":
                "تغییر نکرد (افزونه‌ی Filesystem را یک بار در آن اکانت نصب کن، یا شورتکات را بررسی کن):"}.items():
        FA_UI.setdefault(_k, _v)

    def cfs_is_claude(self, it):
        sp = it.get("special")
        if isinstance(sp, dict) and sp.get("kind") == "claude":
            return True
        for path in (item_exe(it), it.get("process", "")):
            low = (path or "").lower().replace("/", "\\")
            if (_base(low) in ("claude.exe", "claude-desktop.exe")
                    and "\\.local\\bin\\" not in low and "\\claude-code\\" not in low):     # Claude Code نه
                return True
        return False

    def cfs_data_dirs(self, it):
        """پوشه‌های داده‌ی این شورتکات: از --user-data-dir، وگرنه پوشه‌ی پیش‌فرض (معمولی و Store).
        [] = قابل تشخیص نیست (میان‌بر .lnk آرگومان‌هایش معلوم نیست)."""
        target = it.get("target", "")
        if target.strip().strip('"').lower().endswith(".lnk"):
            return []
        roaming = os.environ.get("APPDATA", "")
        packages = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Packages")
        try:
            stores = [os.path.join(packages, n, "LocalCache", "Roaming")
                      for n in os.listdir(packages) if n.startswith("Claude_")]
        except OSError:
            stores = []
        m = re.search(r'"--user-data-dir=([^"]+)"|--user-data-dir[= ](?:"([^"]+)"|(\S+))', target)
        if not m:
            return [os.path.join(r, "Claude") for r in [roaming] + stores if r]
        udd = os.path.expandvars(next(g for g in m.groups() if g))
        dirs = [udd]
        if roaming and udd.lower().startswith(roaming.lower() + os.sep):           # نسخه‌ی Store مسیر AppData را جابه‌جا می‌کند
            dirs += [s + udd[len(roaming):] for s in stores]
        return dirs

    def cfs_files(self, it):
        """فایل تنظیمات افزونه در پوشه‌هایی که افزونه واقعا در آن‌ها هست."""
        files = []
        for base in self.cfs_data_dirs(it):
            path = os.path.join(base, "Claude Extensions Settings", self.CFS_ID + ".json")
            if os.path.isfile(path) or os.path.isdir(os.path.join(base, "Claude Extensions", self.CFS_ID)):
                files.append(path)
        return files

    def cfs_read(self, path):
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("bad settings")
        return data

    def cfs_state(self, it):
        if not self.cfs_data_dirs(it):
            return fa_text("unreadable")
        files = self.cfs_files(it)
        if not files:
            return fa_text("not installed")
        try:
            data = self.cfs_read(files[0])
            if not data.get("isEnabled"):
                return fa_text("off")
            return "; ".join((data.get("userConfig") or {}).get("allowed_directories") or []) or "-"
        except (OSError, ValueError, AttributeError, TypeError):
            return fa_text("unreadable")

    def cfs_apply(self, items, folder, add=False):
        """folder=None -> دسترسی بسته. برمی‌گرداند: نام آیتم‌هایی که تغییر نکردند."""
        failed, done = [], set()
        for it in items:
            try:
                files = self.cfs_files(it)
                if not files:
                    failed.append(it.get("name", ""))
                    continue
                for path in files:
                    if path in done:
                        continue
                    data = self.cfs_read(path)        # فایل خراب = دست نمی‌خورد
                    if folder is not None:
                        config = data.setdefault("userConfig", {})
                        old = config.get("allowed_directories") or []
                        # افزودن فقط وقتی دسترسی روشن است؛ پوشه‌ی حذف‌شده افزونه را از کار می‌اندازد
                        keep = [d for d in old if add and data.get("isEnabled") and os.path.isdir(d)
                                and os.path.normcase(d) != os.path.normcase(folder)]
                        config["allowed_directories"] = keep + [folder]
                    data["isEnabled"] = folder is not None
                    atomic_write_json(path, data)
                    done.add(path)
            except (OSError, ValueError, AttributeError, TypeError) as ex:
                self.log(f"claude file access: {it.get('name')!r} {type(ex).__name__}")
                failed.append(it.get("name", ""))
        self.log(f"claude file access: {'off' if folder is None else 'folder set'}, files={len(done)}, failed={len(failed)}")
        return failed

    # ---------- CF2: منوی فقط-Claude + باز کردن پوشه‌ی برنامه و پوشه‌ی داده (همه‌ی برنامه‌ها) ----------
    for _k, _v in {
            "Open program folder": "باز کردن پوشه‌ی برنامه",
            "Open data folder": "باز کردن پوشه‌ی داده (ذخیره‌ها)",
            "Folder not found for:": "پوشه پیدا نشد برای:"}.items():
        FA_UI.setdefault(_k, _v)

    def cfs_menu_sync(self):
        """زیرمنوی Claude فقط وقتی همه‌ی انتخاب‌ها Claude باشند در منو هست (در غیر این صورت حذف، نه خاکستری)."""
        sub = getattr(self, "_cfs_sub", None)
        if sub is None:
            return
        m = self.row_menu
        if self._cfs_index is not None:
            m.delete(self._cfs_index)
            self._cfs_index = None
        sel = self.selected_items()
        if sel and all(self.cfs_is_claude(i) for i in sel):
            self._cfs_index = m.index("end") - 2          # قبل از جداکننده‌ی Edit/Delete
            m.insert_cascade(self._cfs_index, label="Claude", menu=sub)

    def program_folder(self, it):
        exe = item_exe(it)
        if exe.lower().endswith(".lnk") and IS_WIN and os.path.isfile(exe):
            exe = self.resolve_lnks([exe]).get(exe, ("",))[0] or exe
        if exe and not exe.lower().endswith(".lnk") and os.path.isfile(exe):
            return os.path.dirname(exe)
        start = it.get("start_in") or ""
        return start if os.path.isdir(start) else ""

    def data_folder(self, it):
        """پوشه‌ی داده/ذخیره‌ی برنامه ("" = پیدا نشد). برای برنامه‌های ناشناس حدس از روی نام در AppData."""
        exe, target = item_exe(it), it.get("target", "")
        sp = it.get("special") if isinstance(it.get("special"), dict) else {}
        opts = sp.get("opts") or {}
        kind = "claude" if self.cfs_is_claude(it) else (sp.get("kind") or special_kind(exe))
        roaming, local = os.environ.get("APPDATA", ""), os.environ.get("LOCALAPPDATA", "")

        def first(paths):
            return next((p for p in paths if p and os.path.isdir(p)), "")

        if kind == "claude":
            dirs = self.cfs_data_dirs(it)
            if "windowsapps" in exe.lower():          # نسخه‌ی Store: پوشه‌ی Packages جلوتر
                dirs = sorted(dirs, key=lambda d: "Packages" not in d)
            used = [os.path.dirname(os.path.dirname(f)) for f in self.cfs_files(it)]
            return first([d for d in dirs if d in used] + dirs)
        flag = "-workdir" if kind == "telegram" else "--user-data-dir"
        m = re.search(rf'"{flag}=([^"]+)"|(?<!\S){flag}[= ](?:"([^"]+)"|(\S+))', target)
        if m:                                          # پوشه‌ی جدای خود این شورتکات: هرگز پوشه‌ی مشترک باز نشود
            return first([os.path.expandvars(next(g for g in m.groups() if g))])
        own = opts.get("workdir" if kind == "telegram" else "user_data_dir")
        if own:
            return first([os.path.expandvars(own)])
        clone = it.get("clone") or {}
        if clone.get("dir"):
            return first([os.path.join(clone["dir"], "data")])
        if kind == "chromium":
            return first([chromium_root(exe)])
        if kind == "firefox":
            if opts.get("profile"):
                return first([firefox_profile_path(opts["profile"])])
            return first([os.path.join(roaming, "Mozilla", "Firefox", "Profiles") if roaming else ""])
        stem = os.path.splitext(_base(exe))[0]
        names = [stem, _base(os.path.dirname(exe.replace("\\", "/"))), it.get("name", "")]
        names = {"code": ["Code"], "code-insiders": ["Code - Insiders"], "telegram": ["Telegram Desktop"],
                 "unity hub": ["UnityHub"]}.get(stem.lower(), names)
        names = [n for n in names if n and n.lower() not in ("bin", "app", ".", "..") and not re.search(r"[\\/:]", n)]
        return first([os.path.join(root, n) for n in names for root in (roaming, local) if root])

    def open_folders(self, finder):
        missing, opened = [], set()
        for it in self.selected_items()[:8]:           # سقف: ده‌ها پنجره‌ی Explorer باز نشود
            try:
                path = finder(it)
                if not path:
                    missing.append(it.get("name", ""))
                elif path not in opened:
                    opened.add(path)
                    os.startfile(path)
            except OSError as ex:
                self.log(f"open folder: {it.get('name')!r} {type(ex).__name__}")
                missing.append(it.get("name", ""))
        if missing:
            messagebox.showinfo("AppRoute", fa_text("Folder not found for:") + "\n" + "\n".join(missing), parent=self)

    def cfs_remember(self, folder):
        old = [d for d in self.settings.get("cfs_recent", [])
               if isinstance(d, str) and os.path.normcase(d) != os.path.normcase(folder)]
        self.settings["cfs_recent"] = [folder] + old[:7]
        self.save_soon()

    def cfs_save(self, items, folder, add, restart, parent, write=True, apply=None, has=None):
        """ثبت (و با restart، ری‌استارت برنامه‌های باز؛ write=False = فقط ری‌استارت). None = کاربر منصرف شد.
        اول بستن، بعد نوشتن، تا برنامه‌ی در حال بسته شدن تنظیم را بازنویسی نکند."""
        running = [i for i in items
                   if restart and self.states.get(i["id"]) == "running" and (has or self.cfs_files)(i)]
        if running and not messagebox.askyesno("Claude file access", "\n".join(
                [fa_text("These programs will close and open again:")] + [i.get("name", "") for i in running]
                + ["", fa_text("Other windows of the same program may close too. Continue?")]), parent=parent):
            return None
        closed = [i["id"] for i in running if self.kill(i["id"], cooldown=False)]
        failed = (apply() if apply else self.cfs_apply(items, folder, add)) if write else []
        if folder is not None and len(failed) < len(items):
            self.cfs_remember(folder)
        for iid in closed:
            self.after(800, self.start, iid)
        return failed

    # ---------- CF3: روشن/خاموش کردن افزونه‌های Claude ----------
    for _k, _v in {
            "Claude extensions...": "افزونه‌های Claude...",
            "Claude extensions": "افزونه‌های Claude",
            "Save": "ذخیره",
            "No extensions found for this shortcut.": "برای این شورتکات افزونه‌ای پیدا نشد.",
            "Not changed (check the shortcut and its installed extensions):":
                "تغییر نکرد (شورتکات و افزونه‌های نصب‌شده‌ی آن را بررسی کن):"}.items():
        FA_UI.setdefault(_k, _v)

    def cfx_list(self, it):
        """افزونه‌های نصب‌شده‌ی این شورتکات: {id: (نام، [فایل‌های تنظیمات])}."""
        found = {}
        for base in self.cfs_data_dirs(it):
            root = os.path.join(base, "Claude Extensions")
            try:
                ids = os.listdir(root)
            except OSError:
                continue
            for ext in ids:
                folder = os.path.join(root, ext)
                if not os.path.isdir(folder):
                    continue
                name = ext
                try:
                    man = self.cfs_read(os.path.join(folder, "manifest.json"))
                    name = str(man.get("display_name") or man.get("name") or ext)
                except (OSError, ValueError):
                    pass
                path = os.path.join(base, "Claude Extensions Settings", ext + ".json")
                found.setdefault(ext, (name, []))[1].append(path)
        return found

    def cfx_state(self, paths):
        """True/False؛ None = معلوم نیست (فایل تنظیمات نیست یا خوانده نمی‌شود)."""
        for path in paths:
            if os.path.isfile(path):
                try:
                    return bool(self.cfs_read(path).get("isEnabled"))
                except (OSError, ValueError):
                    return None
        return None

    def cfx_apply(self, items, changes):
        """changes = {id: bool}. برمی‌گرداند: نام آیتم‌هایی که تغییر نکردند."""
        failed, done = [], set()
        for it in items:
            found = self.cfx_list(it)
            ok = any(ext in found for ext in changes)
            for ext, on in changes.items():
                for path in found.get(ext, ("", []))[1]:
                    if path in done:
                        continue
                    try:
                        data = self.cfs_read(path)        # فایل خراب = دست نمی‌خورد
                        data["isEnabled"] = bool(on)
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        atomic_write_json(path, data)
                        done.add(path)
                    except (OSError, ValueError, TypeError) as ex:
                        self.log(f"claude extensions: {it.get('name')!r} {type(ex).__name__}")
                        ok = False
            if not ok:
                failed.append(it.get("name", ""))
        self.log(f"claude extensions: changed={len(changes)}, files={len(done)}, failed={len(failed)}")
        return failed

    # ---------- CF4: سرورهای MCP دستی (claude_desktop_config.json) ----------
    # خاموش = تعریف سرور به فایل کناری CFM_OFF می‌رود (Claude کلید ناشناس را ممکن است پاک کند)؛ متن سرورها هرگز لاگ نمی‌شود (R6).
    CFM_CONFIG = "claude_desktop_config.json"
    CFM_OFF = "approute_mcp_off.json"
    DEFAULT_SETTINGS.setdefault("claude_modes", {})     # load فقط کلیدهای DEFAULT_SETTINGS را نگه می‌دارد
    DEFAULT_SETTINGS.setdefault("cfs_recent", [])

    def cfm_servers(self, path):
        data = self.cfs_read(path)
        servers = data.get("mcpServers", {})
        if not isinstance(servers, dict):
            raise ValueError("bad mcpServers")
        return data, dict(servers)

    def cfm_list(self, it):
        """{نام سرور: روشن؟}. فایل خراب = آن پوشه نادیده."""
        found = {}
        for base in self.cfs_data_dirs(it):
            try:
                on = self.cfm_servers(os.path.join(base, self.CFM_CONFIG))[1]
                off = self.cfm_servers(os.path.join(base, self.CFM_OFF))[1]
            except (OSError, ValueError):
                continue
            for name in off:
                found.setdefault(name, False)
            for name in on:
                found[name] = True
        return found

    def cfm_apply(self, items, changes):
        """changes = {نام: bool}. برمی‌گرداند: نام آیتم‌هایی که تغییر نکردند."""
        failed, done = [], {}
        for it in items:
            ok = False
            for base in self.cfs_data_dirs(it):
                if base not in done:
                    done[base] = self.cfm_apply_dir(base, changes)
                if done[base] is False:
                    failed.append(it.get("name", ""))
                    break
                ok = ok or done[base] is True
            else:
                if not ok:
                    failed.append(it.get("name", ""))
        self.log(f"claude mcp: changes={len(changes)}, failed={len(failed)}")
        return failed

    def cfm_apply_dir(self, base, changes):
        """True = سرورها پیدا و اعمال شد؛ None = این پوشه چنین سروری ندارد؛ False = خطا."""
        cfg, offp = os.path.join(base, self.CFM_CONFIG), os.path.join(base, self.CFM_OFF)
        try:
            data, on = self.cfm_servers(cfg)
            off_data, off = self.cfm_servers(offp)
            old_on, old_off, hit = dict(on), dict(off), False
            for name, want in changes.items():
                if name not in on and name not in off:
                    continue
                hit = True
                if want:
                    spec = off.pop(name, None)
                    on.setdefault(name, spec)
                elif name in on:
                    off[name] = on.pop(name)
            if on == old_on and off == old_off:
                return True if hit else None
            if os.path.isfile(cfg):
                shutil.copy2(cfg, cfg + ".approute.bak")
            # ترتیب امن: اول هر دو نسخه در فایل خاموش‌ها، بعد تنظیمات، بعد پاک‌سازی؛ تعریف سرور هیچ‌وقت گم نمی‌شود
            off_data["mcpServers"] = {**old_off, **off}
            atomic_write_json(offp, off_data)
            data["mcpServers"] = on
            atomic_write_json(cfg, data)
            off_data["mcpServers"] = off
            atomic_write_json(offp, off_data)
            return True
        except (OSError, ValueError, TypeError) as ex:
            self.log(f"claude mcp: {type(ex).__name__}")
            return False

    # ---------- CF5: حالت‌ها (گروهی از افزونه‌ها و سرورها) ----------
    for _k, _v in {
            "Claude extensions and MCP...": "افزونه‌ها و MCP...",
            "Claude modes": "حالت‌ها",
            "(no modes yet)": "(هنوز حالتی نیست)",
            "Mode": "حالت",
            "Save mode": "ذخیره‌ی حالت",
            "Delete mode": "حذف حالت",
            "Extensions": "افزونه‌ها",
            "MCP servers": "سرورهای MCP",
            "Type a name for the mode first.": "اول یک نام برای حالت بنویس."}.items():
        FA_UI.setdefault(_k, _v)

    def cfx_has(self, it):
        return bool(self.cfx_list(it) or self.cfm_list(it))

    def cfx_change(self, items, changes):
        """changes = {"ext": {id: bool}, "mcp": {نام: bool}}؛ هر شورتکات فقط موارد موجود خودش را می‌گیرد."""
        failed = []
        for it in items:
            have_e, have_m = self.cfx_list(it), self.cfm_list(it)
            ext = {k: v for k, v in changes.get("ext", {}).items() if k in have_e}
            mcp = {k: v for k, v in changes.get("mcp", {}).items() if k in have_m}
            bad = not ext and not mcp
            if ext:
                bad = bool(self.cfx_apply([it], ext)) or bad
            if mcp:
                bad = bool(self.cfm_apply([it], mcp)) or bad
            if bad:
                failed.append(it.get("name", ""))
        return failed

    def cfx_modes(self):
        modes = self.settings.get("claude_modes")
        return {k: v for k, v in modes.items() if isinstance(v, dict)} if isinstance(modes, dict) else {}

    def cfx_commit(self, items, changes, restart, parent):
        """ثبت + پیام. False = کاربر منصرف شد."""
        running = any(self.states.get(i["id"]) == "running" for i in items)
        failed = self.cfs_save(items, None, False, restart, parent, write=bool(changes["ext"] or changes["mcp"]),
                               apply=lambda: self.cfx_change(items, changes), has=self.cfx_has)
        if failed is None:
            return False
        text = ""
        if failed:
            text = fa_text("Not changed (check the shortcut and its installed extensions):") + "\n" + "\n".join(failed)
        if running and not restart and len(failed) < len(items):
            text = fa_text("Saved. Kill and Start these shortcuts to apply.") + ("\n\n" + text if text else "")
        if text:
            messagebox.showinfo("Claude extensions", text, parent=parent)
        else:
            self.flash(fa_text("Restarting..." if restart and running else "Saved."), 5)
        return True

    def cfx_fill_modes(self, menu):
        menu.delete(0, "end")
        modes = self.cfx_modes()
        for name in sorted(modes, key=str.casefold):
            menu.add_command(label=name, command=lambda n=name: self.cfx_mode_run(n))
        if not modes:
            menu.add_command(label="(no modes yet)", state="disabled")

    def cfx_mode_run(self, name):
        """یک کلیک از منو: اعمال حالت و ری‌استارت برنامه‌های باز (با تایید)."""
        items = [i for i in self.selected_items() if self.cfs_is_claude(i)]
        mode = self.cfx_modes().get(name)
        if items and mode:
            self.cfx_commit(items, {"ext": dict(mode.get("ext", {})), "mcp": dict(mode.get("mcp", {}))}, True, self)

    def cfx_dialog(self):
        items = [i for i in self.selected_items() if self.cfs_is_claude(i)]
        if not items:
            return
        exts, servers = [self.cfx_list(i) for i in items], [self.cfm_list(i) for i in items]
        names = {}                                        # (نوع، کلید) -> (برچسب، وضعیت‌ها)
        for found in exts:
            for ext, (label, paths) in found.items():
                names.setdefault(("ext", ext), (label, set()))[1].add(self.cfx_state(paths))
        for found in servers:
            for name, on in found.items():
                names.setdefault(("mcp", name), (name, set()))[1].add(on)
        if not names:
            messagebox.showinfo("Claude extensions", "No extensions found for this shortcut.", parent=self)
            return
        dlg = tk.Toplevel(self)
        dlg.title("Claude extensions")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=", ".join(i.get("name", "") for i in items), wraplength=460).pack(anchor="w", pady=(0, 8))
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(0, 8))
        ttk.Label(row, text="Mode").pack(side="left")
        mode_var = tk.StringVar()
        combo = ttk.Combobox(row, textvariable=mode_var, values=sorted(self.cfx_modes(), key=str.casefold), width=24)
        combo.pack(side="left", fill="x", expand=True, padx=6)
        values, boxes, touched = {}, {}, set()
        for kind, title in (("ext", "Extensions"), ("mcp", "MCP servers")):
            keys = sorted((k for k in names if k[0] == kind), key=lambda k: names[k][0].casefold())
            if keys:
                ttk.Label(frm, text=title).pack(anchor="w", pady=(6, 2))
            for key in keys:
                label, states = names[key]
                values[key] = tk.BooleanVar(value=states == {True})
                box = boxes[key] = ttk.Checkbutton(frm, text=label, variable=values[key],
                                                   command=lambda k=key: touched.add(k))
                box.pack(anchor="w", padx=(12, 0), pady=2)
                if len(states) != 1 or None in states:    # نامعلوم یا متفاوت بین شورتکات‌ها: تا کلیک نشود دست نمی‌خورد
                    box.state(["alternate"])

        def load_mode(_e=None):
            mode = self.cfx_modes().get(mode_var.get().strip(), {})
            for (kind, k), var in values.items():
                if k in mode.get(kind, {}):
                    var.set(bool(mode[kind][k]))
                    boxes[(kind, k)].state(["!alternate"])
                    touched.add((kind, k))

        def store(modes):
            self.settings["claude_modes"] = modes
            self.save_soon()
            combo.configure(values=sorted(modes, key=str.casefold))

        def save_mode():
            name = mode_var.get().strip()
            if not name:
                messagebox.showinfo("Claude extensions", "Type a name for the mode first.", parent=dlg)
                return
            mode = {"ext": {}, "mcp": {}}
            for (kind, k), var in values.items():
                if not boxes[(kind, k)].instate(["alternate"]):
                    mode[kind][k] = var.get()
            store({**self.cfx_modes(), name: mode})
            self.flash(fa_text("Saved."), 3)

        def delete_mode():
            modes = self.cfx_modes()
            if modes.pop(mode_var.get().strip(), None) is not None:
                store(modes)
                mode_var.set("")

        combo.bind("<<ComboboxSelected>>", load_mode)
        ttk.Button(row, text="Save mode", command=save_mode).pack(side="left")
        ttk.Button(row, text="Delete mode", command=delete_mode).pack(side="left", padx=(6, 0))

        def run(restart):
            changes = {"ext": {}, "mcp": {}}
            for kind, k in touched:
                changes[kind][k] = values[(kind, k)].get()
            running = any(self.states.get(i["id"]) == "running" for i in items)
            if not touched and not (restart and running):
                if restart:
                    messagebox.showinfo("Claude extensions", "None of the selected programs is running.", parent=dlg)
                else:
                    dlg.destroy()
                return
            if self.cfx_commit(items, changes, restart, dlg):
                dlg.destroy()

        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(12, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Save and restart", command=lambda: run(True), style="Accent.TButton").pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Save", command=lambda: run(False)).pack(side="right", padx=(6, 0))
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg, max(520, dlg.winfo_reqwidth()))
        self._modal(dlg, combo)

    # ---------- CF6: کپی روشن/خاموش افزونه‌ها و سرورهای MCP یک شورتکات روی بقیه (مقدارها هرگز لاگ نمی‌شوند) ----------
    for _k, _v in {
            "Copy these settings to other accounts...": "کپی این تنظیمات روی اکانت‌های دیگر...",
            "Select exactly one Claude shortcut as the source.": "دقیقا یک شورتکات Claude را به‌عنوان مبدأ انتخاب کن.",
            "There is no other Claude account to copy to.": "اکانت Claude دیگری برای کپی نیست.",
            "Copy the on/off state of extensions and MCP servers from {0} to:":
                "روشن/خاموش بودن افزونه‌ها و سرورهای MCP از {0} کپی شود روی:",
            "A backup of each file is made first. Continue?": "اول از هر فایل پشتیبان گرفته می‌شود. ادامه؟",
            "Also copy their settings values (userConfig and env)? They can contain keys and passwords.":
                "مقدارهای تنظیمات (userConfig و env) هم کپی شود؟ ممکن است کلید و رمز داشته باشند.",
            "Not installed in {0}: {1}": "روی {0} نصب نیست: {1}",
            "MCP servers to be added to {0}: {1}": "این سرورهای MCP به {0} اضافه می‌شوند: {1}"}.items():
        FA_UI.setdefault(_k, _v)

    def cfc_targets(self, src):
        def dirs(it):
            return {os.path.normcase(os.path.abspath(d)) for d in self.cfs_data_dirs(it)}
        used, out = dirs(src), []
        for it in self.items:
            mine = dirs(it) if it is not src and self.cfs_is_claude(it) else set()
            if mine and not mine & used:          # پوشه‌ی داده‌ی مشترک = همان اکانت
                out.append(it)
                used |= mine
        return out

    def cfc_values(self, src):
        """-> ({id افزونه: userConfig}, {نام سرور: env})"""
        ext, env = {}, {}
        for key, (_name, paths) in self.cfx_list(src).items():
            for path in paths:
                try:
                    conf = self.cfs_read(path).get("userConfig")
                except (OSError, ValueError):
                    continue
                if isinstance(conf, dict) and conf:
                    ext.setdefault(key, conf)
        for base in self.cfs_data_dirs(src):
            for fname in (self.CFM_CONFIG, self.CFM_OFF):
                try:
                    servers = self.cfm_servers(os.path.join(base, fname))[1]
                except (OSError, ValueError):
                    continue
                for name, spec in servers.items():
                    if isinstance(spec, dict) and spec.get("env"):
                        env.setdefault(name, spec["env"])
        return ext, env

    def cfc_specs(self, src):
        """{نام سرور: تعریف کامل} از تنظیمات و فایل خاموش‌ها (هرگز لاگ نمی‌شود)."""
        specs = {}
        for base in self.cfs_data_dirs(src):
            for fname in (self.CFM_OFF, self.CFM_CONFIG):      # تعریف روشن مقدم است
                try:
                    servers = self.cfm_servers(os.path.join(base, fname))[1]
                except (OSError, ValueError):
                    continue
                specs.update({n: s for n, s in servers.items() if isinstance(s, dict)})
        return specs

    def cfc_add(self, it, specs, with_env):
        """سرورهایی که مقصد ندارد به تنظیماتش اضافه می‌شوند. False = پوشه‌ی داده‌ای ندارد."""
        have = self.cfm_list(it)
        new = {n: dict(s) for n, s in specs.items() if n not in have}
        if not new:
            return True
        if not with_env:
            for spec in new.values():
                spec.pop("env", None)
        dirs = self.cfs_data_dirs(it)
        bases = ([d for d in dirs if os.path.isfile(os.path.join(d, self.CFM_CONFIG))]
                 or [d for d in dirs if os.path.isdir(d)])
        for base in bases:
            path = os.path.join(base, self.CFM_CONFIG)
            data, servers = self.cfm_servers(path)
            data["mcpServers"] = {**new, **servers}            # تعریف موجود مقصد بازنویسی نمی‌شود
            atomic_write_json(path, data)
        return bool(bases)

    def cfc_backup(self, it):
        paths = [p for _n, ps in self.cfx_list(it).values() for p in ps]
        paths += [os.path.join(b, f) for b in self.cfs_data_dirs(it) for f in (self.CFM_CONFIG, self.CFM_OFF)]
        for path in paths:
            if os.path.isfile(path):
                shutil.copy2(path, path + ".approute.copy.bak")

    for _k, _v in {
            "These differ from {0}. Untick what should not change.":
                "این‌ها با {0} فرق دارند. تیک هر چیزی را که نباید عوض شود بردار.",
            "(on)": "(روشن)", "(off)": "(خاموش)",
            "will be turned on": "روشن می‌شود", "will be turned off": "خاموش می‌شود",
            "will be added": "اضافه می‌شود", "will be added (off)": "اضافه می‌شود (خاموش)",
            "settings values will be replaced": "مقدارهای تنظیماتش جایگزین می‌شود",
            "No on/off differences.": "تفاوتی در روشن/خاموش بودن نیست.",
            "All accounts are already the same.": "همه‌ی اکانت‌ها از قبل یکسان‌اند.",
            "Also copy their settings values (userConfig and env). They can contain keys and passwords.":
                "مقدارهای تنظیمات (userConfig و env) هم کپی شود. ممکن است کلید و رمز داشته باشند.",
            "A backup of each file is made first.": "اول از هر فایل پشتیبان گرفته می‌شود.",
            "Nothing is ticked.": "هیچ موردی تیک ندارد."}.items():
        FA_UI.setdefault(_k, _v)

    def cfc_diff(self, targets, exts, changes, values):
        """فقط تفاوت‌ها: [(مقصد، [(نوع، کلید، نام، توضیح، فقط‌مقدار؟)])]. مقدارها مقایسه می‌شوند ولی نمایش داده نمی‌شوند."""
        out = []
        for it in targets:
            found, servers = self.cfx_list(it), self.cfm_list(it)
            mine = self.cfc_values(it)
            rows = []
            for kind in ("ext", "mcp"):
                i = 0 if kind == "ext" else 1
                for key, state in changes[kind].items():
                    if kind == "ext" and key not in found:        # افزونه‌ی نصب‌نشده قابل کپی نیست
                        continue
                    name = exts[key][0] if kind == "ext" else key
                    only_value = False
                    if kind == "mcp" and key not in servers:
                        note = "will be added" if state else "will be added (off)"
                    elif (self.cfx_state(found[key][1]) if kind == "ext" else servers[key]) != state:
                        note = "will be turned on" if state else "will be turned off"
                    elif key in values[i] and values[i][key] != mine[i].get(key):
                        note, only_value = "settings values will be replaced", True
                    else:
                        continue
                    rows.append((kind, key, name, note, only_value))
            if rows:
                out.append((it, rows))
        return out

    def cfc_pick(self, src, diff):
        """فهرست تفاوت‌ها زیر نام هر اکانت، همه با تیک. -> ({id مقصد: (افزونه‌ها، سرورها)}, مقدارها؟) یا None."""
        dlg = tk.Toplevel(self)
        dlg.title("Claude extensions")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=fa_text("These differ from {0}. Untick what should not change.").format(src.get("name", "")),
                  wraplength=520).pack(anchor="w", pady=(0, 8))
        bottom = ttk.Frame(frm)                       # اول پایین، تا دکمه‌ها هیچ‌وقت بیرون نیفتند
        bottom.pack(side="bottom", fill="x")
        mid = ttk.Frame(frm)
        mid.pack(fill="both", expand=True)
        cv = tk.Canvas(mid, highlightthickness=0, bg=ttk.Style().lookup("TFrame", "background") or "#f0f0f0")
        ys = ttk.Scrollbar(mid, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=ys.set)
        mid.columnconfigure(0, weight=1)
        mid.rowconfigure(0, weight=1)
        cv.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        body = ttk.Frame(cv)
        body.columnconfigure(0, weight=1)
        win = cv.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda e: cv.configure(scrollregion=(0, 0, e.width, e.height)))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        with_values = tk.BooleanVar(dlg, value=False)
        cells, groups = {}, []                        # (نوع، کلید، id مقصد) -> (BooleanVar، فقط‌مقدار؟)
        empty = ttk.Label(body, text="No on/off differences.")
        empty.grid(row=0, column=0, sticky="w", padx=6)

        def toggle(master, keys):
            for k in keys:
                cells[k][0].set(master.get())

        row = 1
        for it, rows in diff:
            head_var = tk.BooleanVar(dlg, value=True)
            keys = [(kind, key, it["id"]) for kind, key, *_rest in rows]
            head = ttk.Checkbutton(body, text=it.get("name", ""), variable=head_var,
                                   command=lambda v=head_var, k=keys: toggle(v, k))
            head.grid(row=row, column=0, sticky="w", padx=6, pady=(10, 2))
            row += 1
            boxes = []
            for kind, key, name, note, only_value in rows:
                var = tk.BooleanVar(dlg, value=True)
                cells[(kind, key, it["id"])] = (var, only_value)
                box = ttk.Checkbutton(body, variable=var, text=f"{name}  \u2014  {fa_text(note)}")
                box.grid(row=row, column=0, sticky="w", padx=28, pady=1)
                boxes.append((box, only_value))
                row += 1
            groups.append((head, boxes))

        def show():
            """ردیف‌هایی که فقط مقدارشان فرق دارد، فقط با تیک «کپی مقدارها» دیده می‌شوند."""
            any_row = False
            for head, boxes in groups:
                seen = False
                for box, only_value in boxes:
                    if with_values.get() or not only_value:
                        box.grid()
                        seen = any_row = True
                    else:
                        box.grid_remove()
                head.grid() if seen else head.grid_remove()
            empty.grid_remove() if any_row else empty.grid()

        ttk.Checkbutton(bottom, variable=with_values, command=show,
                        text="Also copy their settings values (userConfig and env). They can contain keys and passwords."
                        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(bottom, text="A backup of each file is made first.").pack(anchor="w", pady=(4, 0))
        show()
        body.update_idletasks()
        cv.configure(width=520, height=max(60, min(body.winfo_reqheight(), 360)))

        def wheel(e):
            if body.winfo_reqheight() > cv.winfo_height():
                cv.yview_scroll(-1 if e.delta > 0 else 1, "units")
        dlg.bind("<MouseWheel>", wheel)
        result = []

        def ok():
            picks = {}
            for (kind, key, iid), (var, only_value) in cells.items():
                if var.get() and (with_values.get() or not only_value):
                    picks.setdefault(iid, (set(), set()))[0 if kind == "ext" else 1].add(key)
            if not picks:
                messagebox.showinfo("Claude extensions", "Nothing is ticked.", parent=dlg)
                return
            result.append((picks, bool(with_values.get())))
            dlg.destroy()

        bf = ttk.Frame(bottom)
        bf.pack(fill="x", pady=(12, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Copy", command=ok, style="Accent.TButton").pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg)
        self._modal(dlg)
        return result[0] if result else None

    def cfc_apply(self, targets, picks, changes, values, specs):
        """پشتیبان -> روشن/خاموش -> (اگر خواسته شد) مقدارها؛ فقط موارد تیک‌خورده‌ی هر مقصد. -> نام مقصدهای تغییرنکرده."""
        failed = []
        for it in targets:
            exts, mcps = picks[it["id"]]
            want = {"ext": {k: v for k, v in changes["ext"].items() if k in exts},
                    "mcp": {k: v for k, v in changes["mcp"].items() if k in mcps}}
            conf = {k: v for k, v in values[0].items() if k in exts}
            env = {k: v for k, v in values[1].items() if k in mcps}
            try:
                self.cfc_backup(it)                     # بدون پشتیبان چیزی نوشته نمی‌شود
                bad = not self.cfc_add(it, {n: s for n, s in specs.items() if n in mcps}, bool(values[1]))
                bad = bool(self.cfx_change([it], want)) or bad
                for key, (_name, paths) in self.cfx_list(it).items():
                    for path in paths if key in conf else ():
                        data = self.cfs_read(path)
                        data["userConfig"] = conf[key]
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        atomic_write_json(path, data)
                for base in self.cfs_data_dirs(it) if env else ():
                    for fname in (self.CFM_CONFIG, self.CFM_OFF):
                        path = os.path.join(base, fname)
                        data, servers = self.cfm_servers(path)
                        hit = [n for n in servers if n in env and isinstance(servers[n], dict)]
                        for n in hit:
                            servers[n] = dict(servers[n], env=env[n])
                        if hit:
                            data["mcpServers"] = servers
                            atomic_write_json(path, data)
            except (OSError, ValueError, TypeError, AttributeError) as ex:
                self.log(f"claude copy: {it.get('name')!r} {type(ex).__name__}")
                bad = True
            if bad:
                failed.append(it.get("name", ""))
        return failed

    def cfc_copy(self):
        title = "Claude extensions"
        items = [i for i in self.selected_items() if self.cfs_is_claude(i)]
        if len(items) != 1:
            messagebox.showinfo(title, "Select exactly one Claude shortcut as the source.", parent=self)
            return
        src = items[0]
        targets = self.cfc_targets(src)
        if not targets:
            messagebox.showinfo(title, "There is no other Claude account to copy to.", parent=self)
            return
        exts, servers = self.cfx_list(src), self.cfm_list(src)
        changes = {"ext": {k: s for k, (_n, p) in exts.items() if (s := self.cfx_state(p)) is not None},
                   "mcp": dict(servers)}
        if not changes["ext"] and not changes["mcp"]:
            messagebox.showinfo(title, "No extensions found for this shortcut.", parent=self)
            return
        all_values = self.cfc_values(src)
        diff = self.cfc_diff(targets, exts, changes, all_values)
        if not diff:
            messagebox.showinfo(title, "All accounts are already the same.", parent=self)
            return
        got = self.cfc_pick(src, diff)
        if not got:
            return
        picks, with_values = got
        targets = [i for i in targets if i["id"] in picks]
        specs = self.cfc_specs(src)
        values = all_values if with_values else ({}, {})
        running = any(self.states.get(i["id"]) == "running" for i in targets)
        failed = self.cfs_save(targets, None, False, True, self,
                               apply=lambda: self.cfc_apply(targets, picks, changes, values, specs),
                               has=lambda i: bool(picks[i["id"]][1]) or self.cfx_has(i))  # مقصد خالی هم قبل از نوشتن بسته شود
        if failed is None:
            return
        self.log(f"claude copy: targets={len(targets)}, failed={len(failed)}, values={bool(values[0] or values[1])}")
        if failed:
            messagebox.showinfo(title, "\n".join(
                [fa_text("Not changed (check the shortcut and its installed extensions):")] + failed), parent=self)
        else:
            self.flash(fa_text("Restarting..." if running else "Saved."), 5)

    def cfs_dialog(self):
        items = [i for i in self.selected_items() if self.cfs_is_claude(i)]
        if not items:
            messagebox.showinfo("Claude file access", "Select a Claude shortcut first.", parent=self)
            return
        dlg = tk.Toplevel(self)
        dlg.title("Claude file access")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        current = tk.StringVar()

        def refresh():
            current.set("\n".join(f"{i.get('name', '')}:  {self.cfs_state(i)}" for i in items))

        refresh()
        ttk.Label(frm, textvariable=current, justify="left", wraplength=500).pack(anchor="w", pady=(0, 10))
        ttk.Label(frm, text="New folder").pack(anchor="w")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(2, 0))
        var = tk.StringVar()
        recent = [d for d in self.settings.get("cfs_recent", []) if isinstance(d, str) and os.path.isdir(d)]
        entry = ttk.Combobox(row, textvariable=var, values=recent, width=48)       # تایپ یا انتخاب از اخیرها
        entry.pack(side="left", fill="x", expand=True)

        def browse():
            path = filedialog.askdirectory(parent=dlg, mustexist=True)
            if path:
                var.set(os.path.normpath(path))

        ttk.Button(row, text="Browse...", command=browse).pack(side="left", padx=(6, 0))

        def run(folder, add=False, again=False):
            running = [i for i in items if self.states.get(i["id"]) == "running"]
            failed = self.cfs_save(items, folder, add, again, dlg)
            if failed is None:
                return
            entry.configure(values=self.settings.get("cfs_recent", []))
            var.set("")               # «ذخیره و ری‌استارت» بعدی پوشه‌های افزوده را جایگزین نکند
            refresh()
            manual = running and not again and len(failed) < len(items)
            text = fa_text("Saved. Kill and Start these shortcuts to apply.") if manual else (
                fa_text("Saved.") if len(failed) < len(items) else "")
            if failed:
                head = fa_text("Not changed (install the Filesystem extension in that account once, or check the shortcut):")
                text = f"{text}\n\n{head}\n" + "\n".join(failed)
            messagebox.showinfo("Claude file access", text.strip(), parent=dlg)

        def set_folder(add=False, again=False):
            path = var.get().strip().strip('"')
            if not os.path.isdir(path):
                messagebox.showwarning("Claude file access", "Choose an existing folder.", parent=dlg)
                return
            run(os.path.abspath(path), add, again)

        def save_restart():
            if var.get().strip():                       # پوشه‌ی نوشته‌شده = ثبت و بعد ری‌استارت
                set_folder(again=True)
                return
            if not any(self.states.get(i["id"]) == "running" for i in items):
                messagebox.showinfo("Claude file access", "None of the selected programs is running.", parent=dlg)
                return
            if self.cfs_save(items, None, False, True, dlg, write=False) is not None:
                self.flash(fa_text("Restarting..."), 5)
                dlg.destroy()

        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(12, 0))
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Save and restart", command=save_restart, style="Accent.TButton").pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Set folder", command=set_folder).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Add folder", command=lambda: set_folder(True)).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="Turn off access", command=lambda: run(None)).pack(side="left")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg, max(580, dlg.winfo_reqwidth()))
        self._modal(dlg, entry)

