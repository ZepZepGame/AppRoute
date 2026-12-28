    # ---------- 10.7: داشبورد تب Tunnel (بنر Protected، چیپ delay، آیکون پروتکل + پرچم، sparkline ترافیک، گیج سرعت) ----------
    # یک Canvas کم‌ارتفاع زیر نوار هسته؛ فقط وقتی تب Tunnel دیده می‌شود هر ثانیه از tunnel_ui_tick (300) به‌روز می‌شود.
    # داده‌ها همان poll موجود Clash API است (tdash_feed) و هیچ درخواست یا تایمر اضافه‌ای ندارد.
    def tdash_build(self, parent):
        self._tdash = {"g": 0.0, "delay": 0, "spin": "", "stop": None, "peak": 0.0, "total": 0.0, "down": 0.0, "up": 0.0}
        self._tdash_down, self._tdash_up, self._tdash_flags = [], [], {}
        cv = tk.Canvas(parent, height=60, highlightthickness=1, bd=0)
        cv.pack(fill="x", padx=8, pady=(0, 4))
        cv.bind("<Configure>", lambda e: self.tdash_draw())
        self.tdash_cv = cv
        self.tip(cv, fa_text("Protection state, active account with protocol/flag/delay, last 60 seconds of traffic and a speed gauge. It gets data only while the core is on."))
        return cv

    def tdash_feed(self, up, down):
        """نمونه‌ی ترافیک (B/s) از poll موجود؛ (None, None) = هسته خاموش و نمودار پاک می‌شود."""
        d = self._tdash
        if up is None or down is None:
            self._tdash_down.clear()
            self._tdash_up.clear()
            d.update(peak=0.0, total=0.0, down=0.0, up=0.0, cap=0.0)
            self.tdash_gauge_to(0.0)
            return
        down, up = smooth_speed(d["down"], down), smooth_speed(d["up"], up)      # نمونه‌ی خام هر ثانیه می‌پرد
        self._tdash_down.append(down)
        self._tdash_up.append(up)
        del self._tdash_down[:-SPARK_SAMPLES], self._tdash_up[:-SPARK_SAMPLES]
        peak = max(max(self._tdash_down), max(self._tdash_up), 1.0)
        # سقف مقیاس = بیشترین سرعتی که تا حالا دیده شده (میانگین ۳ نمونه تا یک جهش لحظه‌ای مقیاس را خراب نکند)
        recent = [a + b for a, b in zip(self._tdash_down[-3:], self._tdash_up[-3:])]
        cap = max(d.get("cap", 0.0), sum(recent) / len(recent), 131072.0)
        d.update(peak=peak, down=down, up=up, total=down + up, cap=cap)
        self.tdash_gauge_to(min(1.0, d["total"] / cap))

    def top_app_icon(self, size):
        """آیکون برنامه‌ی پرمصرف همین لحظه برای وسط گیج (Mini و تب Tunnel)؛ None = ترافیک ناچیز یا هسته خاموش."""
        col = getattr(self, "traffic", None)
        rates = {}
        if col is not None and self.core.running():
            for key, s in col.counter.snapshot().items():
                # خود هسته‌ها ترافیک بقیه را دوباره عبور می‌دهند و نباید «پرمصرف» حساب شوند
                if key == UNKNOWN_APP or traffic_app_name(key) in ("sing-box.exe", "xray.exe"):
                    continue
                rate = s["speed_up"] + s["speed_down"]
                if rate >= 5120:
                    rates[key] = rate
        if col is None or not self.core.running():
            self._top_app = None
            return None
        # آیکون نپرد: برنامه‌ی تازه باید 3 ثانیه جلو بماند و برنامه‌ی قبلی تا 4 ثانیه بعد از آرام شدن می‌ماند (زمانی؛ تعداد رسم مهم نیست)
        now = time.monotonic()
        old = getattr(self, "_top_app", None)
        big = {k: r for k, r in rates.items() if r >= 20480}
        best = max(big, key=big.get) if big else None
        if old in rates:
            self._top_seen = now
        if old is None or now - self._top_seen > 4:
            old, self._top_next = best, None
            self._top_seen = now
        elif best is None or best == old or big[best] < rates.get(old, 0) * 1.25:
            self._top_next = None
        elif self._top_next is None or self._top_next[0] != best:
            self._top_next = (best, now)
        elif now - self._top_next[1] >= 3:
            old, self._top_next = best, None
            self._top_seen = now
        self._top_app = old
        if old is None:
            return None
        return self.mini_app_icon(old, traffic_app_name(old), size)[0]

    def tdash_gauge_to(self, new):
        """گیج نرم به مقدار جدید می‌رسد (Effects=Off فوری)؛ بدون انیمیشن جاری تایمری وجود ندارد."""
        d = self._tdash
        old = d["g"]
        if abs(new - old) < 0.003:
            return

        def step(t):
            d["g"] = old + (new - old) * t
            self.tdash_draw()
        self.fx.run("tdash_g", 350, step)

    def tdash_account(self):
        """اکانتی که داشبورد نشان می‌دهد: مقصد System tunnel، وگرنه اکانت پیش‌فرض؛ گروه = بهترین delay. None = نامشخص/Manual."""
        data = self.tstore.data
        ref = (self.tunnel_all_ref() if self.tunnel_all_on() else "") or next(
            (r for r in self.tunnel_live.values() if str(r).startswith(CHAIN_PREFIX)), "") or data.get("default_account") or ""
        if not ref or ref in ("manual", "none"):
            return None
        if str(ref).startswith(CHAIN_PREFIX):                  # زنجیره: پرچم و پروتکل حلقه‌ی خروجی، نام و delay خود زنجیره
            c = find_chain(data, ref)
            last = self.tstore.get_account(c["hops"][-1]) if c and c.get("hops") else None
            if not last:
                return None
            ms = getattr(self, "_chain_ms", {}).get(ref, c.get("delay_ms") or 0)
            return dict(last, name=c.get("name") or "Chain", delay_ms=ms)
        if str(ref).startswith(GROUP_PREFIX):
            g = find_group(data, ref)
            ok = [a for a in (group_members(data, g) if g else []) if (a.get("delay_ms") or 0) > 0]
            return min(ok, key=lambda a: a["delay_ms"]) if ok else None
        return self.tstore.get_account(ref)

    def tdash_flag(self, cc, width=22):
        cc = str(cc or "").upper()[:2]
        if not cc:
            return None
        key = (cc, width)
        if key not in self._tdash_flags:
            img = None
            try:
                px = flag_pixels(cc, width)
                if px:
                    img = tk.PhotoImage(master=self, data=base64.b64encode(rgba_png(px[0], px[1], px[2])))
            except Exception:
                img = None
            self._tdash_flags[key] = img
        return self._tdash_flags[key]

    def tdash_state(self):
        """-> (level, متن بنر، اکانت|None)."""
        acct = self.tdash_account()
        name = (acct.get("name") or acct.get("address") or "") if acct else ""
        listed = 0
        try:
            listed = sum(1 for it in self.items if self.tunnel_ref(it))
        except Exception:
            listed = 0
        level, text = protected_state(self.core.running(), self.lockdown_on(), self.tunnel_all_on(), listed, name[:26])
        return level, text, acct

    def tdash_update(self):
        """هر ثانیه از tunnel_ui_tick: اسپینر هنگام Start/Stop هسته، count-up عدد delay، سپس رسم."""
        d = self._tdash
        busy = bool(self._core_busy)
        if busy and d["stop"] is None:
            def put(s):
                d["spin"] = s
                self.tdash_draw()
            d["stop"] = self.fx_spin(put, "Core is changing state…")
        elif not busy and d["stop"] is not None:
            d["stop"]()
            d["stop"], d["spin"] = None, ""
        acct = self.tdash_account()
        ms = int((acct or {}).get("delay_ms") or 0)
        if ms != d["delay"]:
            old = d["delay"]
            d["delay"] = ms
            d["delay_shown"] = old if ms > 0 and old > 0 else ms
            if ms > 0 and old > 0:
                def put_ms(v):
                    d["delay_shown"] = v
                    self.tdash_draw()
                self.fx_count("tdash_delay", old, ms, put_ms, 400)
        self.tdash_draw()

    def tdash_draw(self):
        cv, pal = getattr(self, "tdash_cv", None), getattr(self, "_pal", None)
        if cv is None or not pal:
            return
        try:
            if not cv.winfo_exists():
                return
            W, H = max(cv.winfo_width(), 200), max(cv.winfo_height(), 40)
            d = self._tdash
            cv.delete("all")
            cv.configure(background=pal["surface"], highlightbackground=pal["border"], highlightcolor=pal["border"])
            fam = ui_font_family(self)
            fb, fs = theme_fonts(self.settings.get("font_scale", 100))["base"], theme_fonts(self.settings.get("font_scale", 100))["small"]
            level, text, acct = self.tdash_state()
            col = PROTECT_COLORS.get(level, "#6b7a90")
            show_gauge, show_spark = W >= 420, W >= 600
            x_right = W - 8
            if show_gauge:                                                     # گیج نیم‌دایره (راست)
                gx1, gx0, gy0, gy1 = x_right, x_right - 54, H - 8 - 54 + 14, H - 8 + 14
                box = (gx0, gy0, gx1, gy1)
                cv.create_line(gauge_points(box, 0, 1), fill=pal["border"], width=6)
                frac = max(0.0, min(1.0, d["g"]))
                down, up = d["down"], d["up"]                  # دانلود آبی از چپ، آپلود قرمز از راست (g = سهم کل، انیمیشن‌دار)
                part = frac / (down + up) if down + up > 0 else 0.0
                for pts, color in ((gauge_points(box, 0, down * part), pal["accent"]), (gauge_points(box, 1 - up * part, 1), "#e5484d")):
                    if pts:
                        cv.create_line(pts, fill=color, width=6)
                cv.create_text((gx0 + gx1) / 2, H - 6, text=fmt_speed(d["total"]), fill=pal["dim"], font=(fam, fs - 1), anchor="s")
                icon = self.top_app_icon(20)
                if icon is not None:
                    cv.create_image((gx0 + gx1) / 2, H - 30, image=icon)
                x_right = gx0 - 14
            if show_spark:                                                     # sparkline (↓ accent، ↑ کمرنگ)
                sw = 150
                sx0 = x_right - sw
                cv.create_rectangle(sx0, 6, x_right, H - 6, outline=pal["border"], fill=pal["field"])
                vmax = d.get("cap") or 131072.0
                for series, color in ((self._tdash_up, pal["dim"]), (self._tdash_down, pal["accent"])):
                    pts = spark_points(series[-SPARK_SAMPLES:], sw - 2, H - 14, vmax)
                    if pts:
                        cv.create_line(*[v + (sx0 + 1 if i % 2 == 0 else 7) for i, v in enumerate(pts)], fill=color, width=2)
                cv.create_text(sx0 + 4, 8, text=f"\u2193 {fmt_speed(d['down'])}", fill=pal["accent"], font=(fam, fs - 1), anchor="nw")
                cv.create_text(x_right - 4, 8, text=f"\u2191 {fmt_speed(d['up'])}", fill=pal["dim"], font=(fam, fs - 1), anchor="ne")
                x_right = sx0 - 14
            if acct is not None and x_right > 330:                             # فلگ + آیکون پروتکل + چیپ delay
                chip_w = 150
                cx = x_right - chip_w
                flag = self.tdash_flag((account_geo(acct) or {}).get("cc"))
                x = cx
                if flag is not None:
                    cv.create_image(x, H // 2, image=flag, anchor="w")
                    x += flag.width() + 6
                label, hue = protocol_chip(acct.get("protocol"))
                cv.create_rectangle(x, H // 2 - 10, x + 28, H // 2 + 10, outline=hue, fill=hue)
                cv.create_text(x + 14, H // 2, text=label, fill=contrast_fg(hue), font=(fam, fs, "bold"))
                x += 36
                lvl = delay_level(d["delay"])
                dcol = {"good": "#2e9d57", "mid": "#d9a400", "bad": "#d64545"}.get(lvl, pal["dim"])
                shown = d.get("delay_shown", d["delay"]) or 0
                cv.create_oval(x, H // 2 - 4, x + 8, H // 2 + 4, outline=dcol, fill=dcol)
                cv.create_text(x + 13, H // 2, text=f"{shown} ms" if d["delay"] > 0 else "no delay", fill=pal["fg"], font=(fam, fs), anchor="w")
                x_right = cx - 14
            bw = max(120, x_right - 8)                                          # بنر Protected (چپ)
            cv.create_rectangle(8, 8, 14, H - 8, outline=col, fill=col)
            cv.create_text(24, H // 2, text=d["spin"] or text, fill=pal["fg"], font=(fam, fb, "bold"), anchor="w", width=bw - 24)
        except tk.TclError:
            pass
