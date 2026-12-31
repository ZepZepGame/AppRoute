    # ---------- 10.2/10.3/10.11: تم، ظاهر و افکت (کمک: 157_theme.py) ----------
    def theme_init(self):
        theme_normalize(self.settings)
        self._pal, self._theme_job = None, None
        self._sys_light = mini_system_light()
        self.fx = Animator(self, lambda: self.settings.get("effects", "on"))
        self.theme_apply(first=True)
        self.bind_class("Toplevel", "<Map>", self.theme_on_map, add="+")
        self.bind_class("ComboboxPopdown", "<Map>", self.popdown_place, add="+")
        self.after(80, self.theme_dwm_all)
        self._theme_job = self.after(6000, self.theme_watch)

    def popdown_place(self, e):
        """لیست کشویی Combobox گاهی گوشه‌ی صفحه باز می‌شد: بعد از نمایش زیر خود Combobox گذاشته می‌شود."""
        path = str(e.widget)
        if path.endswith(".popdown"):
            self.after_idle(self.popdown_move, path)

    def popdown_move(self, path):
        cb = path[:-len(".popdown")]

        def num(what, w):
            return int(self.tk.call("winfo", what, w))
        try:
            x, y, ch = num("rootx", cb), num("rooty", cb), num("height", cb)
            w = num("width", cb)
            h = num("height", path)
            if h <= 1:
                h = num("reqheight", path)
            if y + ch + h > num("screenheight", cb) and y - h >= 0:
                y -= h                                   # جا نیست: بالای Combobox
            else:
                y += ch
            self.tk.call("wm", "geometry", path, f"{w}x{h}+{x}+{y}")
        except (tk.TclError, ValueError):
            pass

    def theme_mode(self):
        return theme_resolve(self.settings.get("theme"), self._sys_light)

    def theme_rowheight(self):
        try:
            import tkinter.font as tkfont
            k = max(1.0, self.winfo_fpixels("1i") / 96.0)          # ZH7: حدود 32 پیکسل در 100٪
            return max(int(round(32 * k)), int(tkfont.nametofont("TkDefaultFont").metrics("linespace")) + 12)
        except (tk.TclError, RuntimeError, ValueError):
            return 32

    def theme_apply(self, first=False):
        """پالت را از settings می‌سازد و روی ttk / ویجت‌های tk / عنوان ویندوز اعمال می‌کند (زنده، بدون ری‌استارت)."""
        pal = theme_palette(self.theme_mode(), self.settings.get("accent"))
        FONT_OVERRIDE[0] = str(self.settings.get("font_family") or "")[:60]      # V8: نام فونت کاربر (خالی = پیش‌فرض)
        old, self._pal = self._pal, pal
        msgbox_theme(pal)                                        # مسیج‌باکس تیره در تم تیره (157b)
        fam, scale = ui_font_family(self), self.settings.get("font_scale", 100)
        theme_tk_options(self, pal, fam, scale)
        theme_style(ttk.Style(self), pal, fam, scale, self.theme_rowheight())
        tab_pad = int(round(12 * max(1.0, self.winfo_fpixels("1i") / 96.0)))      # U8: جای نشانگر دو برابر در ردیف تب
        ttk.Style(self).configure("Main.TNotebook.Tab", padding=(14, tab_pad))
        ttk.Style(self).map("Main.TNotebook.Tab", padding=[("selected", (14, tab_pad))])   # وگرنه تب انتخاب‌شده کوچک می‌شود
        try:
            self.configure(background=pal["bg"])
        except tk.TclError:
            pass
        if old and not first:
            theme_recolor(self, theme_remap(old, pal))
        tree = getattr(self, "tree", None)
        if tree is not None:
            self.theme_tree_tags(tree)
        self.menubar_colors()                                   # 10.9
        stack = [self]                                          # ND1: تیک منوهای ازقبل‌ساخته‌شده هم دیده شود
        while stack:
            w = stack.pop()
            stack.extend(w.winfo_children())
            if w.winfo_class() == "Menu":
                self.menu_colors(w)                             # UI3-5
        self.theme_level_tags()                                 # UI3-1
        self.button_icons()                                     # UI3-4
        grid = getattr(self, "grid_view", None)
        if grid is not None:
            try:
                grid.theme_refresh()                            # 10.9: نمای آیکونی هم‌تم
            except tk.TclError:
                pass
        self.theme_dwm_all()
        if not first and self.mini_active():                    # V1: Mini هم با تعویض تم زنده هم‌رنگ شود
            try:
                self.mini.set_theme(self.theme_mode() == "light")
                self._mini_txt = ""
                self.mini_build()
            except Exception as e:
                self.log(f"theme mini refresh: {type(e).__name__}")
        if not first:
            try:
                self.update_rows()
            except Exception as e:
                self.log(f"theme refresh: {type(e).__name__}")

    def theme_level_tags(self):
        """UI3-1: رنگ وضعیت جدول اکانت‌ها، ترافیک و لاگ هسته با تم هماهنگ می‌شود."""
        pal = getattr(self, "_pal", None)
        if not pal:
            return
        c = level_colors(pal["mode"])
        txt = getattr(self, "clog_text", None)
        try:
            if txt is not None:
                txt.tag_configure("warn", foreground=c["mid"])
                txt.tag_configure("error", foreground=c["bad"])
            # جدول‌ها: فقط متن ردیف رنگی (زمینه همان پیش‌فرض جدول)؛ جدول اکانت‌ها نقطه‌ی رنگی هم دارد
            k = max(1.0, self.winfo_fpixels("1i") / 96.0)
            dots = self.__dict__.setdefault("_dot_imgs", {})
            for name, tags in (("acc_tree", (("good", "good"), ("mid", "mid"), ("bad", "bad"))),
                               ("tr_tree", (("Guarded", "good"), ("Direct", "mid"), ("Free", "mid"), ("Blocked", "bad")))):
                tv = getattr(self, name, None)
                if tv is None:
                    continue
                for tag, level in tags:
                    if name == "acc_tree":
                        img = dots.get(c[level])
                        if img is None:
                            img = dots[c[level]] = self.dot_image(c[level], int(round(10 * k)))
                        tv.tag_configure(tag, image=img)
                    tv.tag_configure(tag, foreground=c[level])
                if name == "acc_tree":                  # تست از طریق زنجیره: بنفش، جدا از سبز/زرد/قرمز
                    tv.tag_configure("grp", foreground=pal["fg"], background=pal["surface2"])      # سرگروه اشتراک
                    vc = "#c39bff" if pal["mode"] == "dark" else "#7b2fbf"
                    img = dots.get(vc)
                    if img is None:
                        img = dots[vc] = self.dot_image(vc, int(round(10 * k)))
                    tv.tag_configure("via", image=img, foreground=vc)
        except tk.TclError as e:
            self.log(f"level tags: {type(e).__name__}")

    def dot_image(self, color, d):
        """دایره‌ی توپر؛ بیرونش شفاف (تا روی ردیف انتخاب‌شده هم درست باشد)."""
        img = tk.PhotoImage(master=self, width=d, height=d)
        for y in range(d):
            for x in range(d):
                if round_coverage(x, y, d, d, d / 2.0, 0, False) >= 0.5:
                    img.put(color, to=(x, y))
        return img

    def dialog_button_gap(self, win):
        """UI2-4: فاصله‌ی دکمه‌های کنار هم در دیالوگ‌ها یکدست (۴ پیکسلی‌ها -> ۶)."""
        fix = {"2": "3", "0 4": "0 6", "4 0": "6 0"}
        stack = [win]
        while stack:
            w = stack.pop()
            try:
                stack.extend(w.winfo_children())
                if w.winfo_class() != "TButton" or w.winfo_manager() != "pack":
                    continue
                info = w.pack_info()
                px = info.get("padx", 0)
                key = " ".join(str(v) for v in px) if isinstance(px, (tuple, list)) else str(px)
                if str(info.get("side")) in ("left", "right") and key in fix:
                    w.tk.call("pack", "configure", str(w), "-padx", fix[key])      # مستقیم: آینه‌ی RTL دوباره اعمال نشود
            except tk.TclError:
                pass

    def theme_tree_tags(self, tree):
        """ردیف idle با سطح تم هماهنگ می‌شود؛ 10.5: رنگ وضعیت (سبز/قرمز/زرد) فقط یک tint ملایم از سطح تم است (در تیره تیره)."""
        pal = getattr(self, "_pal", None)
        if pal:
            try:
                tree.tag_configure("idle", background=pal["surface"], foreground=pal["fg"])
                tree.tag_configure("idle_z", background=pal["zebra"], foreground=pal["fg"])      # 10.4: زبرا
                tree.tag_configure("idle_h", background=pal["hover"], foreground=pal["fg"])      # 10.4: hover
                tree.tag_configure("chg", background=pal["surface"], foreground=pal["fg"])         # 10.6: هایلایت تغییر وضعیت (fade در row_flash)
                for st, (bgc, fgc) in status_tints(pal).items():                                  # 10.5: زمینه‌ی ملایم؛ چیپ متنی در ستون Status نشان‌دهنده‌ی اصلی است
                    tree.tag_configure(st, background=bgc, foreground=fgc)
            except tk.TclError:
                pass

    def tip(self, widget, text):
        """10.4: tooltip هم‌تم (توضیح فارسی طبق R7)."""
        Tip(widget, text, lambda: getattr(self, "_pal", None))
        return widget

    def row_retag(self, iid):
        try:
            if not iid or not self.tree.exists(iid):
                return
            st = self.states.get(iid, "idle")
            self.tree.item(iid, tags=(row_tag(st, self.tree.index(iid), iid == getattr(self, "_hover_iid", None)),))
        except tk.TclError:
            pass

    def row_hover_set(self, iid):
        old = getattr(self, "_hover_iid", None)
        if iid == old:
            return
        self._hover_iid = iid
        self.row_retag(old)
        self.row_retag(iid)

    def row_hover(self, e):
        """10.4: ردیف زیر موس (فقط idle) هایلایت می‌شود؛ فقط روی تغییر ردیف کار می‌کند (CPU بیکار ≈ 0)."""
        try:
            self.row_hover_set(self.tree.identify_row(e.y) or None)
        except tk.TclError:
            pass

    def row_hover_leave(self, e=None):
        self.row_hover_set(None)

    def theme_set(self, key, value):
        self.settings[key] = value
        theme_normalize(self.settings)
        self.save_soon()
        self.theme_apply()
        self.log(f"appearance: {key}={self.settings.get(key)}")

    def theme_menu(self, parent):
        """Options > Appearance."""
        m = tk.Menu(parent, tearoff=0)
        self.o_theme = tk.StringVar(value=self.settings.get("theme"))
        for code, name in THEMES:
            m.add_radiobutton(label=name, value=code, variable=self.o_theme, command=lambda c=code: self.theme_set("theme", c))
        m.add_separator()
        for label, key, var_name, choices in (
                ("Accent color", "accent", "o_accent", [(a, a.title()) for a in ACCENTS]),
                ("Effects", "effects", "o_effects", list(EFFECT_LEVELS)),
                ("Font size", "font_scale", "o_fscale", [(s, f"{s}%") for s in FONT_SCALES])):
            sub = tk.Menu(m, tearoff=0)
            var = tk.StringVar(value=str(self.settings.get(key)))
            setattr(self, var_name, var)
            for code, name in choices:
                sub.add_radiobutton(label=name, value=str(code), variable=var,
                                    command=lambda k=key, c=code: self.theme_set(k, c))
            m.add_cascade(label=label, menu=sub)
        return m

    def theme_watch(self):
        """تم System: اگه ویندوز عوض شد، برنامه هم دنبالش می‌آید (یک خواندن رجیستری هر 6 ثانیه)."""
        try:
            if self.settings.get("theme") == "system":
                cur = mini_system_light()
                if cur != self._sys_light:
                    self._sys_light = cur
                    self.theme_apply()
        except Exception as e:
            self.log(f"theme watch: {type(e).__name__}")
        self._theme_job = self.after(6000, self.theme_watch)

    def theme_dwm(self, widget):
        if not IS_WIN or not self._pal:
            return
        try:
            hwnd = int(widget.wm_frame(), 16)
        except (tk.TclError, ValueError):
            hwnd = 0
        if hwnd:
            pal = self._pal
            caption = mix(pal["surface2"], pal["accent"], 0.22)      # نوار عنوان جدا از بدنه‌ی پنجره
            dwm_style(hwnd, pal["mode"] == "dark", caption, self.settings.get("effects") != "off",
                      mix(pal["border"], pal["accent"], 0.45))

    def theme_dwm_all(self):
        if not IS_WIN:
            return
        self.theme_dwm(self)
        for w in self.winfo_children():
            try:
                if w.winfo_class() == "Toplevel" and not w.wm_overrideredirect():
                    self.theme_dwm(w)
            except tk.TclError:
                pass

    # ---------- 10.9: نوار منوی خودساخته (tk.Menu نوار روی ویندوز همیشه سفید است) ----------
    def menubar_build(self, mb):
        """mb = tk.Menu نوار (مثل قبل ساخته می‌شود)؛ به‌جای config(menu=mb) هر cascade یک Menubutton در یک Frame هم‌تم می‌شود.
        زیرمنوها همان منوهای tk.Menu هستند (رنگشان از option_add تم). با عوض شدن زبان دوباره ساخته می‌شود."""
        old_bar, old_src = getattr(self, "_menubar", None), getattr(self, "_menubar_src", None)
        for w in (old_bar, old_src):
            if w is not None:
                try:
                    w.destroy()
                except tk.TclError:
                    pass
        bar = tk.Frame(self, bd=0, highlightthickness=0)
        self._menubar, self._menubar_src, self._menubar_btns = bar, mb, []
        try:
            last = mb.index("end")
        except tk.TclError:
            last = None
        for i in range(0 if last is not None else 1, (last + 1) if last is not None else 0):
            try:
                label, sub = mb.entrycget(i, "label"), mb.entrycget(i, "menu")
                menu = self.nametowidget(sub)
                b = tk.Label(bar, text=label, bd=0, padx=12, pady=6, cursor="arrow")      # باز شدن با tk_popup (Menubutton با منوی فرزندنبوده مشکل داشت)
            except (tk.TclError, KeyError):
                continue
            b.bind("<Button-1>", lambda e, m=menu, w=b: self.menubar_popup(w, m))
            b.bind("<Enter>", lambda e, w=b: self.menubar_hover(w, True))
            b.bind("<Leave>", lambda e, w=b: self.menubar_hover(w, False))
            b.menu = menu                                           # NW1
            b.pack(side="left")
            self._menubar_btns.append(b)
        nb = getattr(self, "nb", None)
        try:
            if nb is not None and nb.winfo_exists():
                bar.pack(side="top", fill="x", before=nb)
            else:
                bar.pack(side="top", fill="x")
        except tk.TclError:
            bar.pack(side="top", fill="x")
        self.menubar_colors()

    def menubar_colors(self):
        pal, bar = getattr(self, "_pal", None), getattr(self, "_menubar", None)
        if not pal or bar is None:
            return
        try:
            bar.configure(background=pal["surface"])
            font = (ui_font_family(self), theme_fonts(self.settings.get("font_scale", 100))["base"])
            for b in self._menubar_btns:
                b.configure(background=pal["surface"], foreground=pal["fg"], font=font)
        except tk.TclError:
            pass

    def menubar_hover(self, w, on):
        pal = getattr(self, "_pal", None)
        if pal:
            end = pal["hover"] if on else pal["surface"]
            try:                                                    # UI3-7: محو کوتاه؛ Effects=Off فوری
                start = str(w.cget("background"))
                self.fx.run(("mbh", str(w)), 110, lambda t: w.configure(background=mix(start, end, t)))
            except tk.TclError:
                pass

    def menubar_popup(self, w, menu):
        """منو زیر دکمه‌ی نوار باز می‌شود (tk_popup همان کاری است که منوی راست‌کلیک می‌کند).
        NW1: تا منو باز است، بردن ماوس روی عنوان دیگر همان را باز می‌کند (فقط ویندوز)."""
        state = {"open": True, "next": None}

        def watch():
            if not state["open"]:
                return
            try:
                x, y = self.winfo_pointerxy()
                for b in self._menubar_btns:
                    bx, by = b.winfo_rootx(), b.winfo_rooty()
                    if b is not w and bx <= x < bx + b.winfo_width() and by <= y < by + b.winfo_height():
                        state["next"] = b
                        ctypes.windll.user32.EndMenu()
                        return
                self.after(60, watch)
            except (tk.TclError, AttributeError, OSError):
                pass

        self.menubar_hover(w, True)
        try:
            if os.name == "nt":
                self.after(60, watch)
            menu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())
        except tk.TclError:
            pass
        finally:
            state["open"] = False
            try:
                menu.grab_release()
            except tk.TclError:
                pass
            self.menubar_hover(w, False)
        nxt = state["next"]
        if nxt is not None and getattr(nxt, "menu", None) is not None:
            self.after(10, lambda: self.menubar_popup(nxt, nxt.menu))

    def dialog_minsize(self, w):
        """10.10: دیالوگ قابل تغییر اندازه نتواند کوچک‌تر از محتوایش شود (بدون بریده‌شدن دکمه/متن)؛ سقف = صفحه منهای یک مارجین.
        دیالوگی که خودش minsize گذاشته یا غیرقابل تغییر است دست‌نخورده می‌ماند."""
        try:
            rw, rh = w.resizable()
            mw, mh = w.minsize()
            if not (rw and rh) or mw > 1 or mh > 1:
                return
            w.update_idletasks()
            cw = min(w.winfo_reqwidth(), max(300, w.winfo_screenwidth() - 120))
            ch = min(w.winfo_reqheight(), max(200, w.winfo_screenheight() - 160))
            w.minsize(cw, ch)
        except (tk.TclError, ValueError, TypeError):
            pass

    def dialog_fit(self, w):
        """U4: دیالوگ از ناحیه‌ی کار صفحه بزرگ‌تر نشود؛ اگر بلندتر بود، بدنه اسکرول‌دار می‌شود
        (دکمه‌هایی که مستقیم روی دیالوگ با side=bottom پک شده‌اند ثابت می‌مانند)."""
        try:
            rw, rh = w.resizable()
            mw, mh = w.minsize()
            if not (rw and rh) or mw > 1 or mh > 1:
                return
            w.update_idletasks()
            left, top, right, bottom = work_area(self, w.winfo_rootx(), w.winfo_rooty())
            maxw, maxh = right - left - 16, bottom - top - 48      # حاشیه‌ی قاب و عنوان پنجره
            reqw, reqh = w.winfo_reqwidth(), w.winfo_reqheight()
            if reqw <= maxw and reqh <= maxh:
                return
            if reqh > maxh and self.dialog_scroll(w):
                reqw += 24                                          # جای اسکرول‌بار
            cw, ch = min(reqw, maxw), min(reqh, maxh)
            x = max(left, min(w.winfo_rootx(), right - cw - 16))
            y = max(top, min(w.winfo_rooty() - 32, bottom - ch - 48))
            w.minsize(min(cw, 420), min(ch, 280))
            w.geometry(f"{cw}x{ch}+{x}+{y}")
        except (tk.TclError, ValueError, TypeError, OSError) as ex:
            self.log(f"dialog fit: {type(ex).__name__}")

    def dialog_resize(self, dlg, body, foot):
        """U5: بعد از باز/بسته شدن بخش، ارتفاع دیالوگ تنظیم می‌شود (حداکثر ناحیه‌ی کار؛ بیشتر = اسکرول)."""
        try:
            dlg.update_idletasks()
            _left, top, _right, bottom = work_area(self, dlg.winfo_rootx(), dlg.winfo_rooty())
            maxh = bottom - top - 48
            need = body.winfo_reqheight() + foot.winfo_reqheight()
            if need > maxh:
                self.dialog_scroll(dlg)
            h = min(need, maxh)
            y = max(top, min(dlg.winfo_rooty() - 32, bottom - h - 48))
            dlg.geometry(f"{dlg.winfo_width()}x{h}+{dlg.winfo_rootx()}+{y}")
        except (tk.TclError, OSError) as ex:
            self.log(f"dialog resize: {type(ex).__name__}")

    def dialog_scroll(self, dlg):
        """تنها قاب اصلی دیالوگ را داخل Canvas اسکرول‌دار می‌گذارد. چیدمان غیر از این = دست‌نخورده."""
        mains = [c for c in dlg.winfo_children()
                 if c.winfo_manager() == "pack" and str(c.pack_info().get("side")) == "top"]
        if len(mains) != 1 or mains[0].winfo_class() not in ("TFrame", "Frame"):
            return False
        body = mains[0]
        body.pack_forget()
        cv = tk.Canvas(dlg, highlightthickness=0, bd=0, width=body.winfo_reqwidth(), height=200)
        pal = getattr(self, "_pal", None)
        if pal:
            cv.configure(background=pal["bg"])
        sb = ttk.Scrollbar(dlg, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        win = cv.create_window(0, 0, window=body, anchor="nw")
        body.lift()                                                 # body بالای Canvas دیده شود
        last = [None]

        def sync(_e=None):
            if not cv.winfo_exists() or not body.winfo_exists():
                return
            size = (cv.winfo_width(), max(cv.winfo_height(), body.winfo_reqheight()))
            if size != last[0]:
                last[0] = size
                cv.itemconfigure(win, width=size[0], height=size[1])
                cv.configure(scrollregion=(0, 0, size[0], size[1]))

        def poll():                                                 # محتوای پویا (قالب‌ها/بخش بازشونده)
            if cv.winfo_exists():
                sync()
                cv.after(400, poll)

        def wheel(e):
            try:
                if e.widget.winfo_class() in ("Text", "Listbox", "Treeview", "TCombobox"):
                    return
                if cv.yview() != (0.0, 1.0):
                    cv.yview_scroll(-3 if e.delta > 0 else 3, "units")
            except (AttributeError, tk.TclError):
                pass                                                # مثلا لیست کشویی Combobox
        cv.configure(yscrollincrement=20)
        cv.bind("<Configure>", sync)
        dlg.bind("<MouseWheel>", wheel, add="+")
        poll()
        return True

    def theme_on_map(self, e):
        """هر دیالوگ تازه: عنوان هم‌تم + fade-in کوتاه (در Effects=Off یا ریدیوس‌ریدکشن فوری/بدون)."""
        w = e.widget
        try:
            if w.winfo_class() != "Toplevel" or w.wm_overrideredirect():
                return
        except tk.TclError:
            return
        self.dialog_place(w)                        # WP2
        self.theme_dwm(w)
        self.button_icons(w)                        # UI3-4
        self.dialog_button_gap(w)
        self.dialog_fit(w)
        self.dialog_minsize(w)
        if self.settings.get("effects") == "off":
            return
        try:
            if float(w.attributes("-alpha")) < 0.99:
                return                                  # پنجره‌ای که خودش شفافیت دارد (مثل انتخاب ناحیه)
            w.attributes("-alpha", 0.0)
        except (tk.TclError, ValueError):
            return
        self.fx.run(("map", str(w)), 140, lambda t: w.attributes("-alpha", 1.0 if t >= 1 else t))

    def dialog_place(self, w):
        """WP2: دیالوگی که خودش جایی تعیین نکرده، وسط پنجره‌ی اصلی (یا وسط صفحه وقتی پنهان است) باز می‌شود."""
        try:
            if w.wm_positionfrom() == "user":           # geometry با +x+y داده شده: دست نمی‌خورد
                return
            w.update_idletasks()
            x, y = self.dialog_spot(w.winfo_width(), w.winfo_height())
            w.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def dialog_spot(self, width, height):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        if self.winfo_viewable():
            x = self.winfo_rootx() + (self.winfo_width() - width) // 2
            y = self.winfo_rooty() + (self.winfo_height() - height) // 3
            left, top = self.winfo_vrootx(), self.winfo_vrooty()
            # مانیتور دوم مختصات منفی یا بزرگ‌تر از صفحه‌ی اصلی دارد؛ پس به صفحه‌ی اصلی محدود نمی‌شود
            return max(left, x), max(top, y)
        return max(0, (sw - width) // 2), max(0, (sh - height) // 3)

    # ---------- 10.6: انیمیشن‌ها (Animator از 157؛ Effects: On / Reduced / Off؛ مینیمایز = فوری) ----------
    def fx_level(self):
        return self.settings.get("effects", "on")

    def row_flash(self, iids):
        """هایلایت کوتاه ردیف‌هایی که وضعیتشان عوض شد: تگ 'chg' از accent_soft به سطح عادی fade می‌شود
        (۶۰۰ms، کمتر از تیک یک‌ثانیه‌ای جدول). Effects=Off یا بدون پالت = هیچ کاری."""
        pal, tree = getattr(self, "_pal", None), getattr(self, "tree", None)
        iids = [i for i in iids if i]
        if not pal or tree is None or not iids or self.fx_level() == "off" or getattr(self, "fx", None) is None:
            return
        try:
            for iid in iids:
                if tree.exists(iid):
                    tree.item(iid, tags=("chg",))
        except tk.TclError:
            return

        def step(t):
            try:
                tree.tag_configure("chg", background=flash_tint(pal, t), foreground=pal["fg"])
            except tk.TclError:
                pass

        def done():
            for iid in iids:
                self.row_retag(iid)
        self.fx.run("rowchg", 600, step, done)

    def toast(self, msg, sec=4):
        """پیام کوتاه موقت روی پایین پنجره‌ی اصلی با fade (تایمری فقط تا وقتی نمایش هست)."""
        pal = getattr(self, "_pal", None)
        if not pal or not msg:
            return
        lbl = getattr(self, "_toast_lbl", None)
        try:
            if lbl is None or not lbl.winfo_exists():
                lbl = tk.Label(self, justify="center", padx=14, pady=7, wraplength=640, relief="flat", borderwidth=0,
                               highlightthickness=1, font=(ui_font_family(self), theme_fonts(self.settings.get("font_scale", 100))["base"]))
                self._toast_lbl = lbl
            job = getattr(self, "_toast_job", None)
            if job:
                self.after_cancel(job)
                self._toast_job = None
            lbl.configure(text=str(msg), highlightbackground=pal["border"])
            lbl.place(relx=0.5, rely=1.0, anchor="s", y=-16)
            lbl.lift()

            def paint(t):
                try:
                    lbl.configure(background=mix(pal["bg"], pal["surface2"], t), foreground=mix(pal["bg"], pal["fg"], t))
                except tk.TclError:
                    pass
            self.fx.run("toast", 160, paint)
            self._toast_job = self.after(int(max(1.0, sec) * 1000), self.toast_hide)
        except tk.TclError:
            self._toast_lbl = None

    def toast_hide(self):
        lbl, pal = getattr(self, "_toast_lbl", None), getattr(self, "_pal", None)
        self._toast_job = None
        if lbl is None or not pal:
            return

        def paint(t):
            try:
                lbl.configure(background=mix(pal["surface2"], pal["bg"], t), foreground=mix(pal["fg"], pal["bg"], t))
            except tk.TclError:
                pass

        def done():
            try:
                lbl.place_forget()
            except tk.TclError:
                pass
        self.fx.run("toast", 200, paint, done)

    def fx_spin(self, setter, text=""):
        """اسپینر متنی: setter(frame + text) هر 90ms تا stop() صدا زده شود. Effects=Off یا مینیمایز = نشانه‌ی ثابت (بدون تایمر پرتکرار)."""
        st = {"i": 0, "job": None, "on": True}

        def tick():
            st["job"] = None
            if not st["on"]:
                return
            if self.fx_level() == "off":
                setter("\u2026 " + text)
                return
            setter(spinner_frame(st["i"]) + " " + text)
            st["i"] += 1
            try:
                hidden = self.state() in ("iconic", "withdrawn")
                st["job"] = self.after(1000 if hidden else 90, tick)
            except tk.TclError:
                st["on"] = False

        def stop():
            st["on"] = False
            if st["job"]:
                try:
                    self.after_cancel(st["job"])
                except (tk.TclError, ValueError):
                    pass
                st["job"] = None
        tick()
        return stop

    def fx_count(self, key, start, end, setter, ms=500):
        """count-up عدد از start به end با setter(int) (با Effects=Off فوری می‌رسد به end)."""
        self.fx.run(("count", key), ms, lambda t: setter(count_value(start, end, t)))

