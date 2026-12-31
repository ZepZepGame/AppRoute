    # ---------- UI3-4/UI3-5/UI3-7: آیکون کلیدهای اصلی، رنگ نرم منو، انیمیشن کوتاه تب ----------
    # آیکون‌ها در خود برنامه کشیده می‌شوند (بدون فایل و کتابخانه)؛ هر آیکون یک PhotoImage است که با تعویض تم از نو رنگ می‌شود.
    ICON_LABELS = (("restart", "restart"), ("start", "play"), ("stop", "stop"), ("add", "plus"),
                   ("refresh", "restart"), ("update", "restart"), ("delete", "cross"), ("remove", "cross"),
                   ("kill", "stop"), ("reset", "restart"))
    DANGER_WORDS = ("kill", "delete", "remove")          # ZH6: دکمه‌ی قرمز

    @staticmethod
    def icon_hit(kind, x, y):
        """آیا نقطه‌ی (x, y) در مربع 0..1 جزو شکل است."""
        if kind == "play":
            return 0.22 <= x <= 0.86 and abs(y - 0.5) <= 0.36 * (0.86 - x) / 0.64
        if kind == "stop":
            return 0.22 <= x <= 0.78 and 0.22 <= y <= 0.78
        if kind == "plus":
            return (abs(x - 0.5) <= 0.09 and 0.14 <= y <= 0.86) or (abs(y - 0.5) <= 0.09 and 0.14 <= x <= 0.86)
        if kind == "cross":
            return 0.2 <= x <= 0.8 and 0.2 <= y <= 0.8 and min(abs(x - y), abs(x + y - 1)) <= 0.11
        if kind == "restart":
            dx, dy = x - 0.5, y - 0.53
            ring = 0.23 <= (dx * dx + dy * dy) ** 0.5 <= 0.39 and not (dx > 0 and dy < 0)      # ربع بالا-راست باز است
            head = 0.5 <= x <= 0.8 and abs(y - 0.19) <= 0.19 * (0.8 - x) / 0.3                   # نوک فلش
            return ring or head
        return False

    def icon_paint(self, img, kind, color, under, size):
        img.blank()
        for py in range(size):
            for px in range(size):
                cover = sum(1 for i in range(3) for j in range(3)
                            if self.icon_hit(kind, (px + (i + 0.5) / 3) / size, (py + (j + 0.5) / 3) / size)) / 9.0
                if cover > 0.15:
                    img.put(mix(under, color, cover), to=(px, py))

    def icon_images(self, kind, accent, danger=False):
        """-> (عادی, خاموش)؛ کش بر اساس نوع و نوع دکمه، رنگ‌ها با تم فعلی."""
        pal = self._pal
        cache = self.__dict__.setdefault("_btn_icons", {})
        k = max(1.0, self.winfo_fpixels("1i") / 96.0)
        size = int(round(14 * k))
        quiet = mix(pal["bg"], pal["surface2"], 0.7)
        under = DANGER_BG if danger else pal["accent"] if accent else quiet
        color = "#ffffff" if danger else pal["accent_fg"] if accent else pal["fg"]
        slot = (kind, "danger" if danger else accent)
        want = (color, under, pal["dim"])
        entry = cache.get(slot)
        if entry is None:
            # یک ستون خالی سمت راست = فاصله تا متن
            entry = cache[slot] = [None, tk.PhotoImage(master=self, width=size + 4, height=size),
                                             tk.PhotoImage(master=self, width=size + 4, height=size)]
        if entry[0] != want:
            entry[0] = want
            self.icon_paint(entry[1], kind, color, under, size)
            self.icon_paint(entry[2], kind, pal["dim"], quiet, size)
        return entry[1], entry[2]

    def icon_kind(self, text):
        """نوع آیکون از برچسب انگلیسی دکمه؛ برچسبی که خودش نشانه دارد (▶ ＋ …) دست‌نخورده می‌ماند."""
        raw = str(text or "").strip()
        fn = globals().get("en_text")
        if fn and raw:
            raw = str(fn(raw)).strip()
        if not raw or not raw[0].isalpha():
            return None
        word = raw.split()[0].strip(".…:").lower()
        return next((kind for label, kind in self.ICON_LABELS if word == label), None)

    def button_icons(self, root=None):
        """آیکون کنار کلیدهای اصلی (و رنگ‌آمیزی دوباره بعد از تعویض تم)."""
        if not getattr(self, "_pal", None):
            return
        stack = [root or self]
        while stack:
            w = stack.pop()
            try:
                stack.extend(w.winfo_children())
                if w.winfo_class() not in ("TButton", "TMenubutton"):
                    continue
                kind = self.icon_kind(w.cget("text"))
                if kind is None:
                    continue
                if str(w.cget("image")) and not getattr(w, "_icon_kind", None):
                    continue                                # دکمه‌ای که تصویر خودش را دارد
                style = str(w.cget("style"))
                accent = style.endswith("Accent.TButton")
                raw = str(w.cget("text")).strip()
                fn = globals().get("en_text")
                word = str(fn(raw) if fn else raw).split()[0].strip(".…:").lower()
                danger = w.winfo_class() == "TButton" and not accent and word in self.DANGER_WORDS
                if danger:
                    w.configure(style="Danger.TButton")
                img, off = self.icon_images(kind, accent, danger)
                w._icon_kind = kind
                w.configure(image=(img, "disabled", off), compound="left")
            except tk.TclError:
                pass

    def menu_colors(self, menu):
        """UI3-5: هایلایت ملایم (نه رنگ پر accent) برای منوها، از جمله منوهایی که قبل از تعویض تم ساخته شده‌اند."""
        pal = self._pal
        try:
            menu.configure(background=pal["surface"], foreground=pal["fg"], selectcolor=pal["fg"],
                           activebackground=mix(pal["surface"], pal["accent"], 0.3), activeforeground=pal["fg"],
                           disabledforeground=pal["dim"], relief="flat", activeborderwidth=0)
        except tk.TclError:
            pass

    def tab_sweep(self, key):
        """UI3-7: خط نازک accent که هنگام تعویض تب از روی صفحه می‌گذرد. فقط با Effects=On؛ بعدش تایمری نمی‌ماند."""
        pal, page = getattr(self, "_pal", None), self.tab_frames.get(key)
        if not pal or page is None or self.settings.get("effects", "on") != "on":
            return
        lines = self.__dict__.setdefault("_sweep_lines", {})
        try:
            line = lines.get(key)
            if line is None:
                line = lines[key] = tk.Frame(page, height=2, bd=0, highlightthickness=0)
            line.configure(background=pal["accent"])
        except tk.TclError:
            return

        def step(t):
            line.place(x=0, y=0, relwidth=max(0.02, t))
            line.lift()
        self.fx.run("tabsweep", 180, step, line.place_forget)
