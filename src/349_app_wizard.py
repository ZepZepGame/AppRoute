    # ---------- 9C.12: زبان و ویزارد اولیه ----------
    def lang_set(self, code):
        code = lang_normalize(code)
        self.settings["lang"] = code
        set_lang(code)
        self.save()
        self.log(f"lang: {code}")
        try:
            self.build_menu()                              # منو با زبان تازه ساخته شود
        except tk.TclError:
            pass
        self.lang_sync()                                   # 10.9c: بقیه‌ی رابط هم ترجمه/برگردد
        self.flash(tr("lang.changed"), 3)

    def lang_menu_fill(self, menu):
        """زیرمنوی Language (Options، منوهای Mini)؛ همان متغیر o_lang مشترک با Settings."""
        self.settings_vars()
        for code, name in LANGS:                        # after_idle: منو وسط اجرای دستور خودش دوباره ساخته نشود
            menu.add_radiobutton(label=name, value=code, variable=self.o_lang,
                                 command=lambda c=code: self.after_idle(self.lang_menu_pick, c))

    def lang_menu_pick(self, code):
        """تعویض زبان از منو/نوار Mini/سینی؛ نوار Mini با متن‌های تازه دوباره ساخته می‌شود."""
        if lang_normalize(code) == get_lang():
            return
        try:
            self.settings_vars()
            self.lang_set(code)
            self.o_lang.set(get_lang())
        except Exception as ex:
            self.log(f"lang: switch failed: {type(ex).__name__}: {ex}")
            return
        if self.mini_active():
            self._mini_txt = ""
            self.mini_build()
            self.mini_text_now()

    def wizard_init(self):
        """نصب تازه (نه برنامه، نه اکانت) -> ویزارد؛ کاربر قدیمی بی‌صدا done می‌شود."""
        if self.settings.get("wizard_done"):
            return
        if "--minimized" in sys.argv or self.locked:
            return
        if wizard_needed(self.settings, len(self.items), len(self.tstore.data.get("accounts") or [])):
            self.after(700, lambda: self.wizard_dialog(first=True))
        else:
            self.settings["wizard_done"] = True
            self.save_soon()

    def wizard_dialog(self, first=False):
        self.mini_guard()
        pages = wizard_pages()
        dlg = tk.Toplevel(self)
        dlg.title(tr("wiz.title"))
        dlg.transient(self)
        dlg.resizable(False, False)
        head = ttk.Label(dlg, font=("", 12, "bold"))
        head.pack(anchor="w", padx=14, pady=(12, 0))
        step = ttk.Label(dlg, style="Dim.TLabel")
        step.pack(anchor="w", padx=14)
        desc = ttk.Label(dlg, wraplength=440, justify="left")
        desc.pack(anchor="w", padx=14, pady=(8, 4))
        body = ttk.Frame(dlg, padding=(14, 4))
        body.pack(fill="both", expand=True)
        note = ttk.Label(dlg, style="Dim.TLabel", wraplength=440, justify="left")
        note.pack(anchor="w", padx=14)
        bar = ttk.Frame(dlg, padding=14)
        bar.pack(fill="x")
        st = {"i": 0}
        v_lang = tk.StringVar(value=get_lang())
        v_auto = tk.BooleanVar(value=bool(self.settings.get("autostart")))
        v_ui = tk.StringVar(value="simple" if self.settings.get("ui_mode") == "simple" else "advanced")      # Y15

        def finish(_=None):
            self.settings["wizard_done"] = True
            self.save()
            self.log("wizard: done")
            dlg.destroy()

        def lang_pick():
            self.lang_set(v_lang.get())
            render()

        def ui_pick():
            self.ui_mode_set(v_ui.get())                         # Y3: تعویض زنده؛ هیچ تنظیم/قفلی خاموش نمی‌شود

        def auto_pick():
            self.o_autostart.set(bool(v_auto.get()))
            self.apply_autostart()
            v_auto.set(bool(self.o_autostart.get()))

        def btn(text, cmd):
            ttk.Button(body, text=text, command=cmd).pack(anchor="w", pady=2)

        def render():
            for w in body.winfo_children():
                w.destroy()
            key = pages[st["i"]]
            dlg.title(tr("wiz.title"))
            head.config(text=tr(f"wiz.{key}.t"))
            step.config(text=tr("wiz.step", i=st["i"] + 1, n=len(pages)))
            desc.config(text=tr(f"wiz.{key}.d"))
            note.config(text="")
            if key == "account":
                row = ttk.Frame(body)
                row.pack(anchor="w")
                for code, name in LANGS:
                    ttk.Radiobutton(row, text=name, value=code, variable=v_lang, command=lang_pick).pack(side="left", padx=(0, 10))
                txt = tk.Text(body, width=56, height=4, wrap="char")
                txt.pack(fill="x", pady=6)

                def add_text():
                    if self.add_submit(txt.get("1.0", "end")):
                        txt.delete("1.0", "end")
                        note.config(text=tr("wiz.account.ok"))
                btn(tr("wiz.account.add"), add_text)
                btn(tr("wiz.import.clip"), lambda: (self.acc_paste(), None)[1])
                btn(tr("wiz.import.file"), self.acc_from_file)
                btn(tr("wiz.import.v2rayn"), self.acc_from_v2rayn)
            elif key == "progs":
                btn(tr("wiz.progs.installed"), self.add_installed_dialog)
                btn(tr("wiz.progs.btn"), self.add_files_dialog)
            elif key == "connect":
                for value, label in (("simple", "wiz.ui.simple"), ("advanced", "wiz.ui.adv")):
                    ttk.Radiobutton(body, text=tr(label), value=value, variable=v_ui, command=ui_pick).pack(anchor="w")
                ttk.Checkbutton(body, text=tr("wiz.auto.chk"), variable=v_auto, command=auto_pick).pack(anchor="w", pady=(8, 4))

                def connect_now():
                    finish()
                    if not self.connect_is_on():
                        self.connect_toggle()
                ttk.Button(body, text=tr("wiz.connect.btn"), style="Accent.TButton", command=connect_now).pack(anchor="w", pady=4)
            b_back.config(text=tr("wiz.back"))
            b_skip.config(text=tr("wiz.skip"))
            b_next.config(text=tr("wiz.finish") if st["i"] == len(pages) - 1 else tr("wiz.next"))
            b_back.state(["disabled"] if st["i"] == 0 else ["!disabled"])
            dlg.update_idletasks()                                  # صفحه‌ی بلندتر (مثلا تم: سه گزینه) دکمه‌های پایین را نبرد
            need = dlg.winfo_reqheight()
            if dlg.winfo_height() > 1 and need > dlg.winfo_height():
                dlg.geometry(f"{dlg.winfo_width()}x{need}")

        def go(d):
            if d > 0 and st["i"] == len(pages) - 1:
                finish()
                return
            st["i"] = max(0, min(len(pages) - 1, st["i"] + d))
            render()

        b_skip = ttk.Button(bar, command=finish)
        b_skip.pack(side="left")
        b_next = ttk.Button(bar, command=lambda: go(1))
        b_next.pack(side="right")
        b_back = ttk.Button(bar, command=lambda: go(-1))
        b_back.pack(side="right", padx=6)
        dlg.protocol("WM_DELETE_WINDOW", finish if first else dlg.destroy)
        dlg.bind("<Escape>", lambda e: (finish() if first else dlg.destroy()))
        render()
        self._center(dlg, 480)
        dlg.lift()
        dlg.focus_force()

