    # ---------- CH12: نقشه‌ی زنجیره + تست درجای هر حلقه ----------
    CHAIN_LIVE_TTL = 120            # ثانیه؛ نتیجه‌ی تازه دوباره تست نمی‌شود
    CHAIN_MAP_COLORS = {"ok": "#3ecf6a", "bad": "#e25555", "test": "#f0c040", "": "#6aa8e8"}

    def chain_map_fa(self):
        for en, fa in (("You", "شما"), ("Location unknown: {0}", "مکان نامشخص: {0}"),
                       ("Pick the accounts to see the chain on the map", "اکانت‌ها را انتخاب کنید تا زنجیره روی نقشه دیده شود"),
                       ("Testing hop {0}...", "در حال تست حلقه‌ی {0}..."),
                       ("All hops answer: {0} ms", "همه‌ی حلقه‌ها جواب می‌دهند: {0} میلی‌ثانیه")):
            FA_UI.setdefault(en, fa)
            FA_REV.setdefault(FA_UI[en], en)

    def chain_map_build(self, parent):
        self.chain_map_fa()
        self._hop_cache, self._hop_state = {}, {}      # (h1..hn) -> (ok, ms, ts) | (h1..hn) -> "test"
        self._hop_pending = self._hop_force = False
        self._hop_job = self._hop_anim = None
        self._cmap_view = [1.0, 0.0, 0.0]              # زوم و جابه‌جایی دستی روی قاب خودکار
        self._cmap_land, self._cmap_drag, self._cmap_arcs, self._cmap_tick_n = None, None, [], 0
        note = self.chain_map_note = ttk.Label(parent, text="", justify="left")
        note.pack(side="bottom", fill="x", padx=4)
        cv = self.chain_cv = tk.Canvas(parent, highlightthickness=0, width=200, height=200)
        cv.pack(fill="both", expand=True)

        def press(e):
            self._cmap_drag = (e.x, e.y)

        def drag(e):
            if self._cmap_drag:
                self._cmap_view[1] += e.x - self._cmap_drag[0]
                self._cmap_view[2] += e.y - self._cmap_drag[1]
                self._cmap_drag = (e.x, e.y)
                self.chain_map_draw()

        def zoom(e):
            old = self._cmap_view[0]
            z = min(8.0, max(0.5, old * (1.25 if e.delta > 0 else 0.8)))
            cx, cy = e.x - cv.winfo_width() / 2, e.y - cv.winfo_height() / 2
            self._cmap_view = [z, cx - (cx - self._cmap_view[1]) * z / old, cy - (cy - self._cmap_view[2]) * z / old]
            self.chain_map_draw()

        def reset(_e=None):
            self._cmap_view = [1.0, 0.0, 0.0]
            self.chain_map_draw()
        cv.bind("<Configure>", lambda e: self.chain_map_draw())
        cv.bind("<Map>", lambda e: self.chain_map_draw())
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", drag)
        cv.bind("<MouseWheel>", zoom)
        cv.bind("<Double-Button-1>", reset)

    # --- حلقه‌های فرم ---
    def chain_form_hops(self):
        """-> [(شماره‌ی ردیف فرم، id اکانت)] برای ردیف‌هایی که اکانت معتبر دارند."""
        with self.tstore.lock:
            known = {a["id"] for a in self.tstore.accounts}
        out = []
        for row, var in enumerate(self.v_chain_hops):
            text = var.get().strip()
            aid = self._chain_map.get(text, text)
            if aid in known:
                out.append((row, aid))
        return out

    def chain_hops_later(self, _e=None):
        if self._hop_job:
            self.after_cancel(self._hop_job)
        self._hop_job = self.after(250, self.chain_hops_changed)

    def chain_hops_changed(self):
        """کاربر اکانتی گذاشت/برداشت: نقشه تازه و حلقه‌های تست‌نشده همان لحظه تست شوند."""
        self._hop_job = None
        hops = [a for _r, a in self.chain_form_hops()]
        if hops != getattr(self, "_hop_last", None):
            self._hop_last = hops
            self._cmap_view = [1.0, 0.0, 0.0]
            self.chain_hop_show()
            self.chain_hop_run()

    def chain_hop_result_of(self, key):
        """-> ("ok"|"bad"|"test"|"", ms) برای پیشوند زنجیره."""
        if key in self._hop_state:
            return "test", 0
        got = self._hop_cache.get(key)
        if not got:
            return "", 0
        return ("ok" if got[0] else "bad"), got[1]

    def chain_hop_show(self):
        """برچسب کنار هر حلقه + رسم نقشه."""
        for lbl in self.chain_hop_lbls:
            lbl.config(text="")
        rows = self.chain_form_hops()
        for n, (row, _aid) in enumerate(rows, 1):
            st, ms = self.chain_hop_result_of(tuple(a for _r, a in rows[:n]))
            text = {"ok": f"\u2714 {ms} ms", "bad": "\u2716", "test": "\u2026"}.get(st, "")
            self.chain_hop_lbls[row].config(text=text, foreground=self.CHAIN_MAP_COLORS[st])
        self.chain_map_draw()

    # --- تست درجا ---
    def chain_hop_run(self, force=False):
        hops = [a for _r, a in self.chain_form_hops()]
        self._hop_force = self._hop_force or force
        if not hops:
            return
        if self._test_busy:                              # بعد از تست در جریان
            if not self._hop_pending:
                self._hop_pending = True
                self.after(700, self.chain_hop_retry)
            return
        force, self._hop_force = self._hop_force, False
        with self.tstore.lock:
            accts = {a["id"]: a for a in self.tstore.accounts}
        prefixes, problem = [], ""
        for n in range(1, len(hops) + 1):
            if n == 1:
                err = ""                                 # VG6c: OpenVPN هم حلقه‌ی اول می‌شود
            else:
                err = chain_check(hops[:n], accts)[0]
            if err:
                problem = err
                break
            prefixes.append(tuple(hops[:n]))
        if problem:
            self.chain_result.config(text=fa_text(problem))
        now, todo = time.time(), []
        for p in prefixes:
            got = self._hop_cache.get(p)
            if not force and got and now - got[2] < self.CHAIN_LIVE_TTL:
                if not got[0]:
                    break                                # حلقه‌ی قبلی خراب است
                continue
            todo.append(p)
        need_geo = {p[-1] for p in prefixes
                    if (account_geo(accts[p[-1]]) or {}).get("src") not in ("manual", "exit")}
        for p in prefixes:          # حلقه‌ی سالمِ کش‌شده که هنوز مکان ندارد دوباره پرسیده شود
            got = self._hop_cache.get(p)
            if got and got[0] and p[-1] in need_geo and not account_geo(accts[p[-1]]) and p not in todo:
                todo.append(p)
        todo.sort(key=len)
        if not todo:
            self.chain_hop_finish(hops)
            return
        url, tmo = self.test_cfg("test_url"), int(self.test_cfg("test_timeout_ms"))
        # حلقه‌ی تنها هم می‌آید (رد می‌شود، ولی کانفیگ تست اکانت OpenVPN آن را می‌سازد)
        chains = [{"id": f"live{len(p)}", "name": "live", "hops": list(p)} for p in prefixes]
        info_url = self.test_cfg("info_url")
        self._test_busy = True
        self._test_cancel.clear()
        self._hop_state = {p: "test" for p in todo}
        self.chain_result.config(text=fa_text("Testing hop {0}...").format(len(todo[0])))
        self.chain_hop_show()

        def job():
            tags, skipped, clash = self.test_core_ready(extra_chains=chains)
            for p in todo:
                if self._test_cancel.is_set():
                    return
                n = len(p)
                tag = tags.get(p[0]) if n == 1 else tags.get(f"{CHAIN_PREFIX}live{n}")
                ms, info = 0, None
                if tag:
                    for factor in (1, 2):                # یک تلاش دوباره با مهلت بیشتر
                        try:
                            ms = clash.delay(tag, url, min(tmo * factor * (1 if n == 1 else 2), 60000))
                        except Exception:
                            ms = 0
                        if ms > 0 or self._test_cancel.is_set():
                            break
                    tc = self.tcore
                    if ms <= 0 and (tc is None or not tc.running() or tc.clash is not clash):
                        return                           # هسته‌ی تست متوقف شده: نتیجه‌ای نداریم
                if ms > 0 and p[-1] in need_geo:         # کشور خروجی از خود همین مسیر (آدرس سرور جایی فرستاده نمی‌شود)
                    try:
                        with self._sel_lock:
                            clash.select("proxy-select", tag)
                            info = info_lookup(self.tcore.session["mixed_port"], info_url, False, self._test_cancel)
                    except Exception:
                        info = None
                self._bgq.put((self.chain_hop_one, (True, (p, max(0, ms), info))))
                if ms <= 0:
                    return

        def done(ok, res):
            self._test_busy = False
            self._hop_state = {}
            self._tcore_last = time.time()
            self.after(int(self.test_cfg("test_core_idle_s")) * 1000 + 500, self.tcore_idle_check)
            if not ok:
                self.log(f"chain live test failed: {type(res).__name__}: {mask_secret(str(res))}")
                self.chain_result.config(text=mask_secret(str(res)))
                self.chain_hop_show()
                return
            now_hops = [a for _r, a in self.chain_form_hops()]
            if now_hops == hops:
                self.chain_hop_finish(hops)
            else:
                self.chain_hop_run()                     # وسط تست عوض شده
        self.run_bg(job, done)

    def chain_hop_retry(self):
        self._hop_pending = False
        self.chain_hop_run()

    def chain_hop_one(self, ok, payload):                # thread اصلی
        p, ms, info = payload
        self._hop_cache[p] = (ms > 0, ms, time.time())
        self._hop_state.pop(p, None)
        cc = str((info or {}).get("country", "")).upper()
        if cc in COUNTRIES:
            with self.tstore.lock:
                a = self.tstore.get_account(p[-1])
                if a is not None and (a.get("geo") or {}).get("src") != "manual":
                    a["geo"] = {"cc": cc, "lat": info.get("lat"), "lon": info.get("lon"), "src": "exit", "ts": int(time.time())}
            self.tstore.save()
        if ms > 0 and len(p) > 1:
            self.chain_hop_record(p, ms)
        self.chain_hop_show()

    def chain_hop_record(self, p, ms):
        """اکانتی که هیچ پینگ موفقی ندارد و پشت زنجیره جواب داد: پینگ زنجیره و واسطه(ها) در تب اکانت‌ها ثبت شود."""
        with self.tstore.lock:
            a = self.tstore.get_account(p[-1])
            if a is None or (a.get("delay_ms") or 0) > 0 or (a.get("via_ms") or 0) > 0:
                return
            a.update(via_ms=int(ms), via_relay=p[-2], via_hops=list(p[:-1]), via_ts=int(time.time()))
            self.acc_msg.pop(p[-1], None)
        self.tstore.save()
        if not getattr(self, "_acc_refresh_pending", False):
            self._acc_refresh_pending = True
            self.after(self._acc_gap, self._acc_refresh_later)

    def chain_hop_finish(self, hops):
        """پیام نتیجه؛ اگر فرم با زنجیره‌ی ذخیره‌شده یکی است نتیجه در آن هم ثبت می‌شود."""
        self.chain_hop_show()
        names = self.chain_names()
        ms, fail = 0, 0
        for n in range(1, len(hops) + 1):
            got = self._hop_cache.get(tuple(hops[:n]))
            if not got:
                return
            if not got[0]:
                fail, ms = n, 0
                break
            ms = got[1]
        if fail:
            self.chain_result.config(text=fa_text("Hop {0} ({1}) does not answer").format(fail, names.get(hops[fail - 1], "?")))
        elif len(hops) > 1:
            self.chain_result.config(text=fa_text("All hops answer: {0} ms").format(ms))
        else:
            self.chain_result.config(text="")
        c = next((x for x in self.chain_list() if x["id"] == self._chain_id), None)
        if c and list(c.get("hops") or []) == hops and len(hops) > 1:
            with self.tstore.lock:
                c.update(delay_ms=ms, last_test=int(time.time()), fail_hop=fail)
            self.tstore.save()
            self.log(f"tunnel: chain path test {'OK' if ms else 'failed'}")
            self.chain_refresh()
            self.acc_refresh()

    # --- رسم نقشه ---
    def chain_map_points(self):
        """-> (نقطه‌ها [{lat, lon, cc, name, n}]، نام اکانت‌های بدون مکان)."""
        with self.tstore.lock:
            me = dict(self.tstore.data.get("geo_me") or {})
            accts = {a["id"]: dict(a) for a in self.tstore.accounts}
        pts, lost = [], []
        mp = geo_me_point(me)
        if mp:
            pts.append({"lat": mp[0], "lon": mp[1], "cc": me.get("cc"), "name": fa_text("You"), "n": 0, "st": ""})
        rows = self.chain_form_hops()
        by_addr = {}                                  # اکانت‌های هم‌سرور: مکان معلومِ یکی برای نمایش بقیه
        for a in accts.values():
            g = account_geo(a)
            if g and a.get("address"):
                by_addr.setdefault(a["address"], g)
        for n, (_row, aid) in enumerate(rows, 1):
            a = accts.get(aid)
            if a is None:
                continue
            g = account_geo(a) or by_addr.get(a.get("address"))
            name = str(a.get("name") or a.get("address") or "?")
            st = self.chain_hop_result_of(tuple(x for _r, x in rows[:n]))[0]
            if not g:
                lost.append(f"{n}. {name[:24]}")
                pts.append({"lat": None, "lon": None, "cc": None, "name": name + " (?)", "n": n, "st": st})
                continue
            pts.append({"lat": g["lat"], "lon": g["lon"], "cc": g["cc"], "name": name, "n": n, "st": st})
        # حلقه‌ی بدون مکان حذف نمی‌شود: بین دو همسایه‌ی معلوم گذاشته می‌شود تا ترتیب مسیر درست بماند
        known = [(i, p["lat"], p["lon"]) for i, p in enumerate(pts) if p["lat"] is not None]
        for i, p in enumerate(pts):
            if p["lat"] is None:
                near = [k for k in known if k[0] < i][-1:] + [k for k in known if k[0] > i][:1]
                p["lat"] = sum(k[1] for k in near) / len(near) if near else 15.0
                p["lon"] = sum(k[2] for k in near) / len(near) if near else 0.0
                if len(near) == 1:
                    p["lon"] += 12.0
        return pts, lost

    def chain_map_draw(self):
        cv = getattr(self, "chain_cv", None)
        if cv is None:
            return
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 20 or h < 20:
            return
        light = bool(self.settings.get("map_light"))
        bg, land_c, edge, fg = (("#e6eff6", "#c8d6c3", "#8fa58f", "#102030") if light
                                else ("#10222f", "#2f4f4a", "#5d8078", "#e8f0f4"))
        cv.config(bg=bg)
        cv.delete("all")
        if self._cmap_land is None:
            rings = [r for r in world_rings(os.path.join(SM_DIR, "world.json")) if isinstance(r, list) and len(r) >= 3]
            self._cmap_land = [(r, min(p[0] for p in r), max(p[0] for p in r), min(p[1] for p in r), max(p[1] for p in r))
                               for r in rings]
        pts, lost = self.chain_map_points()
        # قاب خودکار دور همه‌ی نقطه‌ها
        if pts:
            lons, lats = [p["lon"] for p in pts], [p["lat"] for p in pts]
            clon, clat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
            span_x = max(50.0, (max(lons) - min(lons)) * 1.35)
            span_y = max(35.0, (max(lats) - min(lats)) * 1.6)
        else:
            clon, clat, span_x, span_y = 0.0, 15.0, 360.0, 150.0
        z, dx, dy = self._cmap_view
        k = max(min(w / span_x, h / span_y), min(w / 360.0, h / 180.0)) * z

        def xy(lon, lat):
            return w / 2 + (lon - clon) * k + dx, h / 2 - (lat - clat) * k + dy
        for ring, x0, x1, y0, y1 in self._cmap_land:
            left, top = xy(x0, y1)
            right, bottom = xy(x1, y0)
            if right < 0 or left > w or bottom < 0 or top > h:
                continue
            cv.create_polygon([c for lon, lat in ring for c in xy(lon, lat)], fill=land_c, outline=edge)
        # هر حلقه: نقطه‌های هم‌مکان کنار هم چیده می‌شوند
        placed = []
        for p in pts:
            x, y = xy(p["lon"], p["lat"])
            while any(abs(x - q) < 30 and abs(y - r) < 30 for q, r in placed):
                x, y = x + 34, y + 12
            placed.append((x, y))
        self._cmap_arcs = []
        for i in range(1, len(pts)):
            (ax, ay), (bx, by) = placed[i - 1], placed[i]
            dist = max(1.0, ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5)
            lift = min(90.0, dist * 0.22)
            nx, ny = -(by - ay) / dist, (bx - ax) / dist
            if ny > 0:                                   # خمیدگی همیشه رو به بالا
                nx, ny = -nx, -ny
            mx, my = (ax + bx) / 2 + nx * lift * 2, (ay + by) / 2 + ny * lift * 2
            path = []
            for s in range(41):
                t = s / 40.0
                px = (1 - t) ** 2 * ax + 2 * (1 - t) * t * mx + t * t * bx
                py = (1 - t) ** 2 * ay + 2 * (1 - t) * t * my + t * t * by
                if (px - ax) ** 2 + (py - ay) ** 2 > 13 ** 2 and (px - bx) ** 2 + (py - by) ** 2 > 13 ** 2:
                    path.append((px, py))
            if len(path) < 2:
                continue
            st = pts[i]["st"]
            cv.create_line([c for pt in path for c in pt], fill=self.CHAIN_MAP_COLORS[st], width=3,
                           arrow="last", arrowshape=(13, 16, 6), dash=(6, 4) if st in ("bad", "test") else "")
            if st in ("ok", "test"):
                self._cmap_arcs.append(path)
        for p, (x, y) in zip(pts, placed):
            color = "#b46bff" if not p["n"] else self.CHAIN_MAP_COLORS[p["st"]]
            cv.create_oval(x - 10, y - 10, x + 10, y + 10, fill=color, outline="white", width=2)
            if p["n"]:
                cv.create_text(x, y, text=str(p["n"]), fill="#10222f", font=("Segoe UI", 9, "bold"))
            flag = self.tdash_flag(p["cc"], 26) if p["cc"] in COUNTRIES else None
            if flag:
                cv.create_image(x, y + 13, image=flag, anchor="n")      # زیر نقطه تا نوک فلش دیده شود
            name = p["name"] if len(p["name"]) <= 22 else p["name"][:21] + "\u2026"
            label = f"{name}\n{COUNTRIES[p['cc']][0]}" if p["cc"] in COUNTRIES else name
            cv.create_text(x, y + (33 if flag else 13), text=label, fill=fg, anchor="n", justify="center", font=("Segoe UI", 8, "bold"))
        if not any(p["n"] for p in pts) and not lost:
            cv.create_text(w / 2, 18, text=fa_text("Pick the accounts to see the chain on the map"), fill=fg, width=w - 20)
        self.chain_map_note.config(text=fa_text("Location unknown: {0}").format(", ".join(lost)) if lost else "",
                                   wraplength=max(100, w - 8))
        self.chain_map_animate()

    def chain_map_animate(self):
        """نقطه‌ی متحرک روی مسیر؛ فقط وقتی تب دیده می‌شود و افکت‌ها روشن است."""
        if self._hop_anim:
            return

        def tick():
            self._hop_anim = None
            cv = self.chain_cv
            cv.delete("dot")
            if not (self._cmap_arcs and cv.winfo_ismapped()) or self.settings.get("effects") == "off":
                return
            self._cmap_tick_n += 1
            for path in self._cmap_arcs:
                x, y = path[self._cmap_tick_n % len(path)]
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill="white", outline="", tags="dot")
            self._hop_anim = self.after(60, tick)
        self._hop_anim = self.after(60, tick)
