    # ---------- LF: تبدیل چیدمان کیبورد با کلیک میانبر ----------
    # کلید تنظیم -> ((Ctrl, Alt, Shift, دکمه: 0=چپ 1=وسط), انگلیسی, فارسی)
    LF_COMBOS = {
        "shift+left": ((False, False, True, 0), "Shift + left click", "شیفت + کلیک چپ"),
        "ctrl+shift+left": ((True, False, True, 0), "Ctrl + Shift + left click", "کنترل + شیفت + کلیک چپ"),
        "alt+left": ((False, True, False, 0), "Alt + left click", "آلت + کلیک چپ"),
        "ctrl+alt+left": ((True, True, False, 0), "Ctrl + Alt + left click", "کنترل + آلت + کلیک چپ"),
        "shift+middle": ((False, False, True, 1), "Shift + middle click", "شیفت + کلیک وسط"),
        "ctrl+middle": ((True, False, False, 1), "Ctrl + middle click", "کنترل + کلیک وسط"),
    }

    def layoutfix_key(self):
        key = self.settings.get("layoutfix_combo")
        return key if key in self.LF_COMBOS else "shift+left"

    def layoutfix_combo(self):
        return self.LF_COMBOS[self.layoutfix_key()][0]

    def layoutfix_taken(self):
        """همین ترکیب الان دست میانبرهای AI است؟"""
        ai = getattr(self, "ai_hook", None)
        return ai is not None and ai.running() and self.layoutfix_combo() in ai.filter.bindings

    def layoutfix_settings(self, lf):
        """تیک و انتخاب میانبر در Settings > General > Behavior (359)."""
        title = "Fix text typed with the wrong keyboard language"
        help_text = ("Example: you meant to type in Persian but the keyboard was on English. Hold {0} on that text "
                     "and it is rewritten in the right language. Only the selected text changes; with no selection, "
                     "only the clicked line.")
        FA_UI.setdefault(title, "اصلاح متنی که با زبان اشتباه کیبورد تایپ شده")
        FA_UI.setdefault(help_text, "مثلا می‌خواستید فارسی بنویسید ولی کیبورد انگلیسی بوده. روی آن متن {0} بزنید "
                                    "تا به زبان درست بازنویسی شود. فقط متن انتخاب‌شده عوض می‌شود؛ اگر "
                                    "چیزی انتخاب نشده باشد، فقط سطر زیر کلیک.")
        FA_UI.setdefault("Shortcut:", "میانبر:")
        for _combo, en, fa in self.LF_COMBOS.values():
            FA_UI.setdefault(en, fa)
        var = tk.BooleanVar(value=bool(self.settings.get("layoutfix_enabled")))

        def toggle():
            on = bool(var.get()) and self.layoutfix_pick_langs()
            var.set(on)
            self.settings["layoutfix_enabled"] = on
            self.save_soon()
            self.layoutfix_apply()
        ttk.Checkbutton(lf, text=title, variable=var, command=toggle).pack(anchor="w")
        keys = list(self.LF_COMBOS)
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(4, 0))
        ttk.Label(row, text="Shortcut:").pack(side="left")
        box = ttk.Combobox(row, state="readonly", width=26, values=[fa_text(self.LF_COMBOS[k][1]) for k in keys])
        box.current(keys.index(self.layoutfix_key()))
        box.pack(side="left", padx=6)

        def described():
            return fa_text(help_text).format(fa_text(self.LF_COMBOS[self.layoutfix_key()][1]))
        hint = self.settings_hint(lf, described())

        def pick(_e=None):
            self.settings["layoutfix_combo"] = keys[box.current()]
            self.save_soon()
            self.layoutfix_apply()
            hint.configure(text=described())
            if self.layoutfix_taken():
                messagebox.showinfo("AppRoute", fa_text('This shortcut is already used by an AI mouse shortcut; choose another one.'),
                                    parent=getattr(self, "_set_win", None) or self)
        box.bind("<<ComboboxSelected>>", pick)
        self.layoutfix_hotkey_row(lf)

    LF_HOTKEYS = ("Ctrl+Alt+K", "Ctrl+Alt+J", "Ctrl+Alt+Insert", "Ctrl+Shift+F12")

    def layoutfix_hotkey(self):
        """RQ8: میانبر کیبورد؛ "" = خاموش."""
        return str(self.settings.get("layoutfix_hotkey", self.LF_HOTKEYS[0]) or "").strip()

    def layoutfix_hotkey_row(self, lf):
        label = "Keyboard shortcut (no mouse):"
        note = "Rewrites the selected text, or the line with the text cursor. Leave empty to turn it off."
        FA_UI.setdefault(label, "میانبر کیبورد (بدون موس):")
        FA_UI.setdefault(note, "متن انتخاب‌شده، وگرنه سطری که مکان‌نما در آن است، بازنویسی می‌شود. خالی = خاموش.")
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(4, 0))
        ttk.Label(row, text=label).pack(side="left")
        var = tk.StringVar(value=self.layoutfix_hotkey())
        box = ttk.Combobox(row, textvariable=var, width=18, values=self.LF_HOTKEYS)
        box.pack(side="left", padx=6)
        self.settings_hint(lf, fa_text(note))
        status = ttk.Label(lf, text="")
        status.pack(anchor="w")

        def save(_e=None):
            text = var.get().strip()
            if text == self.layoutfix_hotkey():
                return
            if text:
                _ok, errs = hotkey_validate({"layout": text})
                if errs:
                    status.configure(text=errs["layout"])
                    return
            self.settings["layoutfix_hotkey"] = text
            self.save_soon()
            err = ""
            if self.settings.get("layoutfix_enabled") and IS_WIN:
                err = self.layoutfix_hotkey_apply()
            status.configure(text=err)
        for event in ("<<ComboboxSelected>>", "<Return>", "<FocusOut>"):
            box.bind(event, save)

    def layoutfix_hotkey_apply(self):
        """-> "" یا متن خطای ثبت."""
        keys = getattr(self, "_lf_keys", None)
        if keys is None:
            keys = self._lf_keys = HotkeyManager(lambda _key: self._bgq.put((self.layoutfix_key_fire, ())))
        err = keys.apply({"layout": self.layoutfix_hotkey()}).get("layout", "")
        if err:
            self.log(f"layout fix: keyboard shortcut not registered: {err}")
        return err

    def layoutfix_pick_langs(self):
        """دو زبان نصب = خودکار؛ بیشتر = پرسیدن؛ کمتر = روشن نمی‌شود. -> True/False"""
        langs = list(lf_installed_layouts())
        if len(langs) < 2:
            messagebox.showinfo("AppRoute", fa_text('Two keyboard languages must be installed in Windows.'),
                                parent=getattr(self, "_set_win", None) or self)
            return False
        if len(langs) == 2:
            picked = langs
        else:
            picked = self.layoutfix_dialog(langs)
            if not picked:
                return False
        self.settings["layoutfix_lang_a"], self.settings["layoutfix_lang_b"] = picked
        return True

    def layoutfix_dialog(self, langs):
        parent = getattr(self, "_set_win", None) or self
        win = tk.Toplevel(parent)
        win.title(fa_text('Keyboard languages'))
        win.transient(parent)
        win.resizable(False, False)
        box = ttk.Frame(win, padding=14)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text=fa_text('Choose exactly two languages.')).pack(anchor="w", pady=(0, 8))
        old = (self.settings.get("layoutfix_lang_a"), self.settings.get("layoutfix_lang_b"))
        checks = [(lang, tk.BooleanVar(value=lang in old)) for lang in langs]
        out = []

        def sync():
            ok.state(["!disabled"] if sum(v.get() for _, v in checks) == 2 else ["disabled"])

        def accept():
            out.extend(lang for lang, v in checks if v.get())
            win.destroy()
        for lang, v in checks:
            ttk.Checkbutton(box, text=lf_lang_name(lang), variable=v, command=sync).pack(anchor="w")
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(12, 0))
        ok = ttk.Button(bar, text="OK", command=accept)
        ok.pack(side="right")
        ttk.Button(bar, text="Cancel", command=win.destroy).pack(side="right", padx=(0, 8))
        win.bind("<Escape>", lambda e: win.destroy())
        sync()
        win.wait_visibility()
        win.grab_set()
        self.wait_window(win)
        return out

    def layoutfix_apply(self):
        """هوک موس جدا از هوک AI؛ فقط وقتی تنظیم روشن است."""
        on = bool(self.settings.get("layoutfix_enabled")) and IS_WIN
        hook = getattr(self, "_lf_hook", None)
        if not on:
            self.layoutfix_stop()
            return
        if hook is None:
            hook = self._lf_hook = MouseHook(lambda action, ctx: self._bgq.put((self.layoutfix_fire, (ctx,))))
            hook.allow_own = True
            hook.gate = self.layoutfix_gate
            self._lf_uia = UiaServer(script=LF_UIA)
            self._lf_busy = threading.Lock()
        hook.filter.bindings = {self.layoutfix_combo(): ("layout", None)}
        self.layoutfix_hotkey_apply()                                   # RQ8
        err = hook.start()
        if err:
            self.log(f"layout fix: mouse hook failed: {err}")
            return
        uia = self._lf_uia
        threading.Thread(target=lambda: uia.query(-1, -1, 15), daemon=True).start()      # گرم‌کردن PowerShell

    def layoutfix_stop(self):
        if getattr(self, "_lf_keys", None) is not None:
            self._lf_keys.stop()
        if getattr(self, "_lf_hook", None) is not None:
            self._lf_hook.stop()
            self._lf_uia.stop()

    def layoutfix_gate(self):
        """از thread هوک، فقط برای ترکیب میانبر خودمان."""
        if self.layoutfix_taken():
            return False                                    # کاربر همین ترکیب را به AI داده
        return lf_ibeam()

    def layoutfix_converter(self):
        """-> تابع متن->متن یا None."""
        a, b = self.settings.get("layoutfix_lang_a"), self.settings.get("layoutfix_lang_b")
        layouts = lf_installed_layouts()
        if a not in layouts or b not in layouts or a == b:
            return None
        map_a, map_b = lf_layout_map(layouts[a]), lf_layout_map(layouts[b])
        return lambda text: lf_convert_text(text, a, map_a, b, map_b)

    def layoutfix_fire(self, ctx):
        convert = self.layoutfix_converter()
        if convert is None:
            self.log("layout fix: the selected keyboard languages are not installed")
            return
        if ctx.get("own"):
            self.layoutfix_own(ctx, convert)
            return
        exe = ctx.get("exe", "").rsplit("\\", 1)[-1].lower()
        if exe in TERMINAL_EXES or not self._lf_busy.acquire(False):
            return
        self.layoutfix_external(ctx.get("hwnd"), exe, {"x": ctx["x"], "y": ctx["y"]}, convert, ctx["x"], ctx["y"])

    def layoutfix_key_fire(self):
        """RQ8: میانبر کیبورد (thread اصلی)."""
        convert = self.layoutfix_converter()
        if convert is None:
            self.log("layout fix: the selected keyboard languages are not installed")
            return
        hwnd, exe, own = lf_foreground()
        if own:
            try:
                widget = self.focus_get()
            except (tk.TclError, KeyError):
                return
            self.layoutfix_own({"widget": widget}, convert)
            return
        if not hwnd or exe in TERMINAL_EXES or not self._lf_busy.acquire(False):
            return
        self.layoutfix_external(hwnd, exe, {"x": -1, "y": -1, "focus": True}, convert, None, None)

    def layoutfix_external(self, hwnd, exe, query, convert, x, y):
        """برنامه‌های دیگر، در thread؛ _lf_busy از قبل گرفته شده. x=None یعنی بدون موس."""
        def work():
            try:
                res = self._lf_uia.request(query)
                if not res or res.get("password") or not res.get("edit"):
                    code = "no text box"
                else:
                    code = lf_replace_external(hwnd, res.get("selection"), convert, x, y)
            except Exception as e:
                code = type(e).__name__          # فقط نوع خطا؛ متن هرگز لاگ نمی‌شود (R6)
            finally:
                self._lf_busy.release()
            if code != "ok":
                self._bgq.put((self.log, (f"layout fix: {code} ({exe})",)))
        threading.Thread(target=work, daemon=True).start()

    def layoutfix_own(self, ctx, convert):
        """کادرهای خود همین برنامه (Tk): انتخاب، وگرنه فقط سطر زیر کلیک (یا سطر مکان‌نما)."""
        try:
            keyboard = "widget" in ctx
            w = ctx["widget"] if keyboard else self.winfo_containing(ctx["x"], ctx["y"])
            if isinstance(w, tk.Text):
                if str(w.cget("state")) != "normal":
                    return
                rng = w.tag_ranges("sel")
                if rng:
                    start, end = str(rng[0]), str(rng[1])
                else:
                    at = w.index("insert" if keyboard else
                                 f"@{ctx['x'] - w.winfo_rootx()},{ctx['y'] - w.winfo_rooty()}")
                    start, end = w.index(f"{at} display linestart"), w.index(f"{at} display lineend")
                text = w.get(start, end)
            elif isinstance(w, (tk.Entry, ttk.Entry)):
                if str(w.cget("state")) in ("disabled", "readonly") or str(w.cget("show")):
                    return
                start, end = ((w.index("sel.first"), w.index("sel.last")) if w.selection_present()
                              else (0, w.index("end")))
                text = w.get()[start:end]
            else:
                return
            new = convert(text)
            if new != text:
                w.delete(start, end)
                w.insert(start, new)
        except (tk.TclError, KeyError, AttributeError):
            return

    FA_UI.setdefault('This shortcut is already used by an AI mouse shortcut; choose another one.',
                     'این میانبر را یکی از میانبرهای موس هوش مصنوعی گرفته است؛ یکی دیگر انتخاب کنید.')
    FA_UI.setdefault('Two keyboard languages must be installed in Windows.', 'باید دو زبان کیبورد در ویندوز نصب باشد.')
    FA_UI.setdefault('Keyboard languages', 'زبان‌های کیبورد')
    FA_UI.setdefault('Choose exactly two languages.', 'دقیقا دو زبان را انتخاب کنید.')
