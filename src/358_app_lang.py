    # ---------- 10.9c: ترجمه‌ی خودکار رابط (حالت fa) با دیکشنری FA_UI و fa_text از 156 ----------
    # پیمایشگر: متن دکمه/لیبل/چک‌باکس/منو/تب/هدر جدول/عنوان پنجره را در حالت fa فارسی می‌کند و با برگشت به en اصل انگلیسی را
    # برمی‌گرداند. متن انگلیسی اصلی هر ویجت نگه داشته می‌شود (اگر کد بعدا متن تازه‌ای گذاشت، همان متن جدید ترجمه می‌شود).
    # V4: ترجمه‌ی اصلی همان لحظه‌ی ساخت/configure با هوک مرکزی در 156b انجام می‌شود (ویجت‌ها از اول فارسی ساخته می‌شوند)؛
    # این پیمایشگر فقط یک بار موقع شروع/عوض شدن زبان اجرا می‌شود و هیچ تایمری ندارد. برچسب‌های بی‌ترجمه
    # در sm_data\untranslated.txt جمع می‌شوند تا به FA_UI اضافه شوند.
    LANG_TEXT_CLASSES = ("TButton", "TLabel", "TCheckbutton", "TRadiobutton", "TMenubutton", "TLabelframe",
                         "Button", "Label", "Checkbutton", "Radiobutton", "Menubutton", "Labelframe")

    def lang_init(self):
        self._i18n_orig, self._i18n_seen, self._i18n_job, self._i18n_saved = _I18N_REG, _I18N_SEEN, None, 0
        self.lang_sync()

    def lang_sync(self):
        """زبان فعلی را یک‌بار روی همه‌ی ویجت‌ها اعمال می‌کند (شروع برنامه و بعد از عوض شدن زبان). تایمر ندارد (V4)."""
        if not hasattr(self, "_i18n_orig"):
            return
        if self._i18n_job:
            try:
                self.after_cancel(self._i18n_job)
            except (tk.TclError, ValueError):
                pass
            self._i18n_job = None
        try:
            i18n_reset_vars()                  # متغیرهای برچسب/دکمه از انگلیسی اصل در زبان جدید ست می‌شوند
            self.lang_walk(self)
            self.lang_titles()
            self.lang_combos()
        except Exception as e:
            self.log(f"lang sync: {type(e).__name__}")

    def i18n_combo(self, box, var, words, static=True):
        """UI3-9: مقدارهای ثابت words در کومبوباکس ترجمه دیده شوند؛ خواننده‌ها با ui_canon مقایسه می‌کنند.
        static=False: فهرست پویاست و سازنده‌اش values را خودش پر می‌کند."""
        def show(*_):
            cur = var.get()
            eng = ui_canon(cur)
            if eng in words and cur != ui_word(eng):
                var.set(ui_word(eng))
        var.trace_add("write", show)
        self.__dict__.setdefault("_i18n_combos", []).append((box, words if static else None, show))
        if static:
            box.configure(values=[ui_word(w) for w in words])
        show()

    def lang_combos(self):
        for box, words, show in self.__dict__.get("_i18n_combos", []):
            try:
                if words:
                    box.configure(values=[ui_word(w) for w in words])
                show()
            except tk.TclError:
                pass

    def lang_on_map(self, e):
        """دیالوگ تازه‌ساخته‌شده: بعد از کامل شدن ساخت ویجت‌هایش ترجمه شود."""
        if get_lang() != "fa" and not self._i18n_orig:
            return
        try:
            if e.widget.winfo_class() == "Toplevel":
                self.after(40, lambda w=e.widget: self.lang_walk_safe(w))
        except tk.TclError:
            pass

    def lang_walk_safe(self, w):
        try:
            if w.winfo_exists():
                self.lang_walk(w)
        except Exception as e:
            self.log(f"lang walk: {type(e).__name__}")

    def lang_walk(self, root):
        fa = get_lang() == "fa"
        if not fa and not self._i18n_orig:
            return
        if len(self._i18n_orig) > 20000:
            i18n_prune(self)                   # فقط رکورد ویجت‌های از بین‌رفته؛ انگلیسی اصل بقیه حفظ می‌شود
        stack = [root]
        while stack:
            w = stack.pop()
            try:
                cls = w.winfo_class()
                stack.extend(w.winfo_children())
            except tk.TclError:
                continue
            if cls in self.LANG_TEXT_CLASSES:
                self.lang_opt(w, "text", fa)
            elif cls == "Menu":
                self.lang_menu(w, fa)
            elif cls == "TNotebook":
                self.lang_tabs(w, fa)
            elif cls == "Treeview":
                self.lang_heads(w, fa)
            elif cls in ("Toplevel", "Tk"):
                self.lang_title(w, fa)
        if fa:
            self.lang_flush()

    def lang_pick(self, key, cur, fa):
        """-> (انگلیسی اصل، متن مناسب زبان فعلی)؛ رکورد را به‌روز می‌کند."""
        rec = self._i18n_orig.get(key)
        eng = rec[0] if rec and cur == rec[1] else en_text(cur)      # رکورد نبود: برگشت با دیکشنری معکوس FA_REV
        new = fa_ui(eng, self._i18n_seen) if fa else eng
        self._i18n_orig[key] = (eng, new)
        return new

    def lang_opt(self, w, opt, fa):
        try:
            cur = str(w.cget(opt))
        except tk.TclError:
            return
        if not cur:
            return
        new = self.lang_pick((str(w), opt), cur, fa)
        if new != cur:
            try:
                w.configure(**{opt: new})
            except tk.TclError:
                pass

    def lang_menu(self, m, fa):
        try:
            last = m.index("end")
        except tk.TclError:
            return
        if last is None:
            return
        for i in range(last + 1):
            try:
                if m.type(i) in ("separator", "tearoff"):
                    continue
                cur = str(m.entrycget(i, "label"))
            except tk.TclError:
                continue
            if not cur:
                continue
            new = self.lang_pick((str(m), f"m{i}"), cur, fa)
            if new != cur:
                try:
                    m.entryconfigure(i, label=new)
                except tk.TclError:
                    pass

    def lang_tabs(self, nb, fa):
        try:
            tabs = nb.tabs()
        except tk.TclError:
            return
        for t in tabs:
            try:
                cur = str(nb.tab(t, "text"))
            except tk.TclError:
                continue
            if cur:
                new = self.lang_pick((str(nb), f"t{t}"), cur, fa)
                if new != cur:
                    try:
                        nb.tab(t, text=new)
                    except tk.TclError:
                        pass

    def lang_heads(self, tv, fa):
        try:
            cols = ["#0"] + list(tv["columns"])           # AG2: سرستون درخت (Name) هم ترجمه شود
        except tk.TclError:
            return
        for c in cols:
            try:
                cur = str(tv.heading(c, "text"))
            except tk.TclError:
                continue
            if cur:
                new = self.lang_pick((str(tv), f"h{c}"), cur, fa)
                if new != cur:
                    try:
                        tv.heading(c, text=new)
                    except tk.TclError:
                        pass

    def lang_title(self, w, fa):
        try:
            cur = str(w.title())
        except tk.TclError:
            return
        if cur:
            new = self.lang_pick((str(w), "title"), cur, fa)
            if new != cur:
                try:
                    w.title(new)
                except tk.TclError:
                    pass

    def lang_titles(self):
        """عنوان ستون‌های جدول Programs (COL_TITLES) هم زبان‌دار شوند تا هر بار که کد هدرها را دوباره می‌نویسد فارسی بمانند."""
        if not hasattr(self, "_col_titles_en"):
            try:
                self._col_titles_en = dict(COL_TITLES)
            except (TypeError, ValueError):
                self._col_titles_en = {}
        fa = get_lang() == "fa"
        try:
            for k, v in self._col_titles_en.items():
                COL_TITLES[k] = fa_text(v, self._i18n_seen) if fa else v
        except TypeError:
            return
        tree = getattr(self, "tree", None)
        if tree is not None and self._col_titles_en:
            try:
                for c in ALL_COLS:
                    tree.heading(c, text=COL_TITLES[c])
                self.update_sort_heading()
            except (tk.TclError, KeyError):
                pass

    def lang_flush(self):
        """برچسب‌های بی‌ترجمه -> sm_data\\untranslated.txt (فقط وقتی مجموعه بزرگ‌تر شده)."""
        if len(self._i18n_seen) == self._i18n_saved:
            return
        self._i18n_saved = len(self._i18n_seen)
        try:
            with open(os.path.join(SM_DIR, "untranslated.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(sorted(self._i18n_seen)) + "\n")
        except OSError:
            pass

