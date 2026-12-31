    # ---------- N9/N10/N11: پنل «افزودن» یکپارچه ----------
    for _k, _v in {
            "Add from clipboard (Ctrl+V)": "افزودن از حافظه ویندوز (Ctrl+V)",
            "Paste a tunnel account link, subscription link or program path here (or drop a file):":
                "لینک اکانت تونل، لینک اشتراک یا مسیر برنامه را اینجا بچسبانید (یا فایل را رها کنید):",
            "Tunnel account added. Press Connect to connect.": "اکانت تونل اضافه شد؛ برای اتصال Connect را بزنید",
            "Getting the subscription...": "در حال دریافت اشتراک...",
            "This text was not recognized. Paste an account link, a subscription link or a program file path.":
                "این متن را نشناختم. لینک اکانت، لینک اشتراک یا مسیر فایل برنامه را بچسبانید.",
            "The clipboard is empty": "حافظه ویندوز خالی است",
            "already added": "قبلا اضافه شده",
            # tooltipهای تب Programs (300)
            "One-click connect: picks a healthy account and starts the core (a copied link is added too)":
                "اتصال یک‌کلیکی: اکانت سالم انتخاب و هسته روشن می‌شود (لینک کپی‌شده هم اضافه می‌شود)",
            "Add a program, tunnel or shortcut (you can also drop files)":
                "افزودن برنامه، تونل یا شورتکات (فایل‌ها را هم می‌شود رها کرد)",
            "Start the selected program (warns if it is in cooldown)":
                "اجرای برنامه‌ی انتخاب‌شده (اگر در کول‌دان باشد هشدار می‌دهد)",
            "Close the selected program and start its cooldown": "بستن برنامه‌ی انتخاب‌شده و شروع کول‌دان",
            "Reset the cooldown timer of the selected programs": "صفر کردن تایمر کول‌دان برنامه‌های انتخاب‌شده",
            "One click: send the selected program through the VPN or directly":
                "یک کلیک: برنامه‌ی انتخاب‌شده از VPN برود یا مستقیم"}.items():
        FA_UI.setdefault(_k, _v)
    FA_UI.setdefault("Add program...", "افزودن برنامه...")
    FA_UI.setdefault("Add tunnel", "افزودن تونل")
    FA_UI.setdefault("Add shortcut...", "افزودن شورتکات...")
    FA_UI.setdefault("Advanced add...", "افزودن پیشرفته...")
    FA_UI.setdefault("Installed programs", "برنامه‌های نصب‌شده")
    FA_UI.setdefault("Add selected", "افزودن انتخاب‌شده‌ها")

    @staticmethod
    def add_detect(text):
        """-> (نوع, مقدار): files | sub | accounts | unknown. متن اکانت هرگز لاگ نمی‌شود (R6)."""
        lines = [x.strip().strip('"') for x in text.splitlines() if x.strip()]
        if not lines:
            return "unknown", None
        if all(os.path.isfile(x) for x in lines):
            return "files", [os.path.normpath(x) for x in lines]
        urls, rest = split_sub_links(text)
        if urls and not rest.strip():
            return "sub", urls
        try:
            accts, _errs = parse_text_blob(rest)
        except Exception:
            accts = []
        if accts:
            return "accounts", text                 # اگر اشتراک هم دارد، tunnel_import_text جدایش می‌کند
        return ("sub", urls) if urls else ("unknown", None)

    @staticmethod
    def start_menu_apps(roots):
        """-> [(اسم, مسیر lnk)] از منوی Start، بدون حذف‌کننده‌ها و تکراری‌ها."""
        found = {}
        for root in roots:
            for folder, _dirs, files in os.walk(root):
                for fn in files:
                    name, ext = os.path.splitext(fn)
                    if ext.lower() == ".lnk" and "uninstall" not in name.lower():
                        found.setdefault(name.lower(), (name, os.path.join(folder, fn)))
        return [found[k] for k in sorted(found)]

    def clipboard_files(self):
        """فایل‌هایی که در Explorer کپی شده‌اند (CF_HDROP)؛ غیر ویندوز/نبود = []."""
        if not IS_WIN:
            return []
        import ctypes
        u32, s32 = ctypes.WinDLL("user32"), ctypes.WinDLL("shell32")
        u32.OpenClipboard.argtypes = [ctypes.c_void_p]
        u32.GetClipboardData.argtypes = [ctypes.c_uint]
        u32.GetClipboardData.restype = ctypes.c_void_p
        s32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
        s32.DragQueryFileW.restype = ctypes.c_uint
        if not u32.OpenClipboard(self.winfo_id()):
            return []
        out = []
        try:
            h = u32.GetClipboardData(15)                # CF_HDROP
            if h:
                for i in range(s32.DragQueryFileW(h, 0xFFFFFFFF, None, 0)):
                    n = s32.DragQueryFileW(h, i, None, 0)
                    buf = ctypes.create_unicode_buffer(n + 1)
                    s32.DragQueryFileW(h, i, buf, n + 1)
                    out.append(buf.value)
        finally:
            u32.CloseClipboard()
        return out

    def add_from_clipboard(self):
        files = self.clipboard_files()
        if files:
            self.on_drop(files)
            return True
        try:
            text = self.clipboard_get()
        except tk.TclError:
            text = ""
        if not text.strip():
            self.flash("The clipboard is empty")
            return False
        return self.add_submit(text)

    def add_submit(self, text):
        kind, val = self.add_detect(text)
        if kind == "files":
            self.select_tab("programs")
            self.add_paths(val)
        elif kind == "accounts":
            self.acc_imported(lambda: self.tunnel_import_text(val))
            self.flash("Tunnel account added. Press Connect to connect.", 8)
        elif kind == "sub" and len(val) > 1:
            self.flash("Getting the subscription...", 8)
            self.sub_bulk_add(val)
        elif kind == "sub":
            val = val[0]
            sub = next((s for s in self.tstore.data["subs"] if s["url"] == val), None)
            if not sub:
                sub = self.tstore.add_sub(urllib.parse.urlsplit(val).hostname or "Subscription", val)
                self.tstore.save()
            self.flash("Getting the subscription...", 8)
            self.sub_update_async(sub["id"], self.sub_added_done)
        else:
            messagebox.showinfo("Add", "This text was not recognized. Paste an account link, a subscription link or a program file path.",
                                parent=self._add_dlg if getattr(self, "_add_dlg", None) is not None and self._add_dlg.winfo_exists() else self)
        return kind != "unknown"

    def add_panel(self):
        old = getattr(self, "_add_dlg", None)
        if old is not None and old.winfo_exists():
            return old.lift()
        dlg = self._add_dlg = tk.Toplevel(self)
        dlg.title("Add")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Paste a tunnel account link, subscription link or program path here (or drop a file):").pack(anchor="w")
        txt = tk.Text(frm, width=64, height=5, wrap="char")
        txt.pack(fill="x", pady=6)

        def close():
            dlg.destroy()

        def submit():
            if self.add_submit(txt.get("1.0", "end")):
                close()

        def then(fn):
            close()
            fn()
        top = ttk.Frame(frm)
        top.pack(fill="x")
        ttk.Button(top, text="Add", style="Accent.TButton", command=submit).pack(side="right")

        def from_clip():
            close()
            self.add_from_clipboard()
        ttk.Button(top, text="Add from clipboard (Ctrl+V)", command=from_clip).pack(side="left")

        def paste_files(e):
            """Ctrl+V در کادر متن: اگر در حافظه فایل است اضافه شود؛ متن مثل قبل چسبانده می‌شود."""
            k = EditEntry.VK.get(e.keycode) if IS_WIN else (e.keysym or "").lower()
            if k == "v" and self.clipboard_files():
                from_clip()
                return "break"
        txt.bind("<Control-KeyPress>", paste_files)
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(10, 0))
        for label, fn in (("Add program...", self.add_files_dialog), ("Installed programs", self.add_installed_dialog),
                          ("Add shortcut...", self.special_dialog)):      # U5: Advanced add داخل همین دیالوگ
            ttk.Button(row, text=label, command=lambda f=fn: then(f)).pack(side="left", padx=3)

        def dropped(files):
            then(lambda: self.on_drop(files))
        try:
            hook = DropHook(dlg, dropped)
            self._add_hooks = getattr(self, "_add_hooks", []) + [hook]     # باید زنده بماند
            hook.hook()
        except Exception:
            pass                                                            # غیر ویندوز: فقط چسباندن
        dlg.bind("<Escape>", lambda e: close())
        self._center(dlg)
        txt.focus_set()

    def add_installed_dialog(self):
        apps = self.start_menu_apps([os.path.join(os.environ[v], "Microsoft", "Windows", "Start Menu", "Programs")
                                     for v in ("APPDATA", "PROGRAMDATA") if os.environ.get(v)])
        dlg = tk.Toplevel(self)
        dlg.title("Installed programs")
        dlg.transient(self)
        query = tk.StringVar()
        ttk.Entry(dlg, textvariable=query).pack(fill="x", padx=10, pady=(10, 4))
        box = ttk.Frame(dlg)
        box.pack(fill="both", expand=True, padx=10)
        ttk.Style(dlg).configure("Add.Treeview", rowheight=30)    # جای آیکون 24px
        tv = ttk.Treeview(box, show="tree", selectmode="browse", height=12, style="Add.Treeview")
        sb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.column("#0", width=420)
        tv.tag_configure("have", foreground="gray")
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        have = {str(it.get("name", "")).lower() for it in self.items}    # تکراری‌ها: هم‌نام با لیست فعلی
        picked, images = set(), {}

        def row_text(n, p):
            if n.lower() in have:
                return f" ✓ {n}  ({fa_text('already added')})"
            return f" {'☑' if p in picked else '☐'} {n}"

        def fill(*_):
            q = query.get().strip().lower()
            tv.delete(*tv.get_children())
            for n, p in apps:
                if q in n.lower():
                    images[p] = self.mini_app_icon(p, n)[0]
                    tv.insert("", "end", iid=p, text=row_text(n, p), image=images[p],
                              tags=("have",) if n.lower() in have else ())

        def toggle(p):
            name = next((n for n, x in apps if x == p), None)
            if name is None or name.lower() in have:
                return
            picked.symmetric_difference_update({p})
            tv.item(p, text=row_text(name, p))

        def icons_poll(left=20):            # آیکون‌ها در پس‌زمینه استخراج می‌شوند
            if not dlg.winfo_exists() or left <= 0:
                return
            for n, p in apps:
                if tv.exists(p):
                    images[p] = self.mini_app_icon(p, n)[0]
                    tv.item(p, image=images[p])
            dlg.after(700, icons_poll, left - 1)

        def ok():
            paths = [p for _n, p in apps if p in picked]
            dlg.destroy()
            if paths:
                self.select_tab("programs")
                self.add_paths(paths)
        tv.bind("<ButtonRelease-1>", lambda e: toggle(tv.identify_row(e.y)))
        tv.bind("<space>", lambda e: toggle(tv.focus()))
        query.trace_add("write", fill)
        ttk.Button(dlg, text="Add selected", style="Accent.TButton", command=ok).pack(pady=8)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        fill()
        self._center(dlg)
        dlg.after(700, icons_poll)
