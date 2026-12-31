# ---------------------------------------------------------------------------
# MP1-MP15: قوس‌های متحرک روی نقشه (acc_map). فقط وقتی نقشه دیده می‌شود کار می‌کند.
# قطعه‌ی خط‌چین با جابه‌جا کردن تکه‌خط‌ها ساخته می‌شود (dashoffset در Tk ویندوز برای خط پهن کار نمی‌کند).
# ---------------------------------------------------------------------------
for _k, _v in (("map_anim", True), ("map_icons", True), ("map_width", True), ("map_card", True), ("map_fps", "normal")):
    DEFAULT_SETTINGS.setdefault(_k, _v)
MAPFX_FPS = {"low": 8, "normal": 18}
MAPFX_MAX_ARCS, MAPFX_MAX_ICONS, MAPFX_SAMPLES = 12, 4, 32
MAPFX_COLORS = {"ok": "#3ecf6a", "slow": "#f0c040", "down": "#e25555", "direct": "#9aa4ab"}


def mapfx_curve(p0, p1, k, samples=MAPFX_SAMPLES):
    """نقطه‌های قوس درجه‌دو از p0 به p1؛ k = شماره‌ی قوس (خمیدگی و سمت متفاوت تا روی هم نیفتند)."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    size = (dx * dx + dy * dy) ** 0.5
    nx, ny = (dy / size, -dx / size) if size > 1 else (0.0, -1.0)
    if ny > 0:                                            # قوس اول رو به بالا
        nx, ny = -nx, -ny
    bend = max(30.0, size * (0.22 + 0.13 * (k // 2))) * (1 if k % 2 == 0 else -0.7)
    cx, cy = (x0 + x1) / 2 + nx * bend, (y0 + y1) / 2 + ny * bend
    out = []
    for i in range(samples + 1):
        t = i / samples
        u = 1 - t
        out.append((u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1))
    return out


def mapfx_join(legs):
    """چند تکه‌ی پشت‌سرهم (مسیر زنجیره) -> یک خط؛ نقطه‌ی مشترک یک بار."""
    out = list(legs[0])
    for leg in legs[1:]:
        out += leg[1:]
    return out


def mapfx_offset(points, dist):
    """همان قوس با فاصله‌ی عمودی dist (کنار هم)؛ دو سر به هم نزدیک می‌شوند."""
    import math
    n, out = len(points) - 1, []
    for i, (x, y) in enumerate(points):
        (ax, ay), (bx, by) = points[max(0, i - 1)], points[min(n, i + 1)]
        size = math.hypot(bx - ax, by - ay) or 1.0
        d = dist * (0.25 + 0.75 * math.sin(math.pi * i / n))
        out.append((x - (by - ay) / size * d, y + (bx - ax) / size * d))
    return out


def mapfx_at(points, t):
    n = len(points) - 1
    f = min(1.0, max(0.0, t)) * n
    i = min(n - 1, int(f))
    f -= i
    (ax, ay), (bx, by) = points[i], points[i + 1]
    return ax + (bx - ax) * f, ay + (by - ay) * f


def mapfx_width(rate, by_speed=True):
    if not by_speed:
        return 2.0
    import math
    return round(1.5 + min(4.5, math.log10(1 + max(0.0, rate) / 1024.0) * 1.5), 1)


def mapfx_state(acc):
    """رنگ قوس یک اکانت: تست شکست‌خورده = قطع؛ 500ms به بالا = کند؛ وگرنه سالم."""
    d = (acc or {}).get("delay_ms") or 0
    if acc is None or (acc.get("last_test") and d <= 0):
        return "down"
    return "slow" if d >= 500 else "ok"


def mapfx_links(snap, prev, dt):
    """snapshot شمارنده -> {(app, out): [down/s, up/s]} برای مسیرهای acct-*، chain-* و direct (همه‌ی مستقیم‌ها یکی).
    -> (links, totals جدید، برنامه‌های مسیر مستقیم). فقط برنامه‌هایی که اتصال باز دارند."""
    totals, links, direct = {}, {}, set()
    for app, s in snap.items():
        for out, (up, down) in (s.get("by_out") or {}).items():
            if out != "direct" and not out.startswith(("acct-", CHAIN_PREFIX)):
                continue
            if out != "direct" and app.endswith("\\xray.exe"):    # حلقه‌ی Xray زنجیره به حلقه‌ی قبل (via-)
                continue
            totals[(app, out)] = (up, down)
            if not s.get("conns") or (app, out) not in prev or dt <= 0:
                continue
            du, dd = max(0, up - prev[(app, out)][0]), max(0, down - prev[(app, out)][1])
            if not (du or dd):
                continue
            key = ("", "direct") if out == "direct" else (app, out)
            if out == "direct":
                direct.add(app)
            rate = links.setdefault(key, [0.0, 0.0])
            rate[0] += dd / dt
            rate[1] += du / dt
    return links, totals, direct


def mapfx_direct_split(snap, dest, prev, dt, cc_of, skip=""):
    """ترافیک مستقیم به تفکیک کشور مقصد: -> ({("", "direct:DE"): [down/s, up/s]}, {out: برنامه‌ها}).
    cc_of(host): کد کشور، "" = نامعلوم (قوس بدون پرچم)، None = هنوز در حال پرسیدن."""
    links, apps = {}, {}
    if prev is None or dt <= 0:
        return links, apps
    for (app, host), (up, down) in dest.items():
        old = prev.get((app, host), (0, 0))
        du, dd = max(0, up - old[0]), max(0, down - old[1])
        if not (du or dd) or app == skip or not (snap.get(app) or {}).get("conns"):
            continue
        cc = cc_of(host)
        if cc is None:
            continue
        out = "direct:" + cc if cc else "direct"
        rate = links.setdefault(("", out), [0.0, 0.0])
        rate[0] += dd / dt
        rate[1] += du / dt
        apps.setdefault(out, set()).add(app)
    return links, apps


def mapfx_blend(a, b, t):
    """t=0 -> a، t=1 -> b (#rrggbb)."""
    pa, pb = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def mapfx_flag_width(ms):
    """عرض پرچم از روی پینگ: تا 100ms = 44، از 2000ms به بالا = 16 (لگاریتمی؛ گام 2 تا کش کوچک بماند)."""
    import math
    t = math.log(min(2000.0, max(100.0, ms)) / 100.0) / math.log(20.0)
    return int(round((44 - 28 * t) / 2)) * 2


def mapfx_country(cc):
    """نام کشور به زبان رابط."""
    name = COUNTRIES[cc][0]
    if get_lang() == "fa":
        name = next((a for a, c in COUNTRY_ALIASES if c == cc and not a.isascii() and "\u0600" <= a[:1] <= "\u06ff"), name)
    return name


def mapfx_tags_under(cv, tag):
    """tagهای بالاترین آیتم زیر نشانگر که tag را دارد، حتی اگر خط ترافیک رویش باشد؛ نبود = ()."""
    x, y = cv.winfo_pointerx() - cv.winfo_rootx(), cv.winfo_pointery() - cv.winfo_rooty()
    for item in reversed(cv.find_overlapping(x, y, x, y)):
        tags = cv.gettags(item)
        if tag in tags:
            return tags
    return ()


class MapArcs:
    KEEP_S, END_S = 8.0, 1.2            # بدون ترافیک تا این‌قدر می‌ماند؛ محو شدن هنگام قطع

    def __init__(self, app, cv, win, xy, groups, me, background):
        self.app, self.cv, self.win, self.xy = app, cv, win, xy
        self.groups, self.me, self.background = groups, me, background
        self.links, self.totals, self.direct = {}, {}, set()
        self.chains = {}
        self.dest_prev, self.direct_apps, self.want, self.busy, self.asked = None, {}, set(), False, False
        self.dragging = lambda: False
        self.t_sample, self.t_frame, self.hot, self.card_cc, self.spent = 0.0, time.monotonic(), None, None, [0.0, 0]
        cv.bind("<ButtonPress-1>", self.click, add="+")
        self.loop()

    def cfg(self, key):
        return self.app.settings.get(key, DEFAULT_SETTINGS.get(key))

    def animating(self):
        return bool(self.cfg("map_anim")) and self.app.settings.get("effects", "on") != "off"

    def origin(self):
        pt = geo_me_point(self.me())
        lat, lon = pt if pt else (35.7, 51.4)            # موقعیت نامعلوم = تهران
        return self.xy(lon, lat)

    def account(self, out):
        return self.app.tstore.get_account(out[5:])

    def chain_info(self, ref):
        """-> {name, delay, state, hops [(n, id, نام, geo یا None)]} یا None."""
        c = next((x for x in self.app.chain_list() if chain_ref(x) == ref), None)
        if c is None:
            return None
        hops = []
        for n, hid in enumerate(c.get("hops") or [], 1):
            a = self.app.tstore.get_account(hid)
            name = str((a or {}).get("name") or (a or {}).get("address") or "?")
            hops.append((n, hid, name, account_geo(a) if a else None))
        state = "down" if self.app.chain_break(c)[0] else mapfx_state(c)          # CH9
        return {"name": str(c.get("name") or "?"), "delay": c.get("delay_ms") or 0, "state": state, "hops": hops}

    def state_of(self, out):
        if out.startswith("direct"):
            return "direct"
        if out.startswith(CHAIN_PREFIX):
            info = self.chains.get(out)
            return info["state"] if info else "down"
        return mapfx_state(self.account(out))

    def chain_stops(self, out):
        """-> [([شماره‌ی حلقه‌ها], cc, نقطه)]؛ حلقه‌های پشت‌سرهم یک کشور یکی، حلقه‌ی بی‌مکان رد می‌شود."""
        stops = []
        for n, _hid, _name, geo in (self.chains.get(out) or {}).get("hops", ()):
            if not geo:
                continue
            if stops and stops[-1][1] == geo["cc"]:
                stops[-1][0].append(n)
            else:
                stops.append(([n], geo["cc"], self.xy(geo["lon"], geo["lat"])))
        return stops

    def place(self, out):
        """-> (cc, نقطه‌ی روی صفحه) اکانت؛ روی نقشه نیست = None."""
        if out.startswith("direct"):
            return None
        aid = out[5:]
        for cc, (lat, lon, accs) in self.groups().items():
            if any(a["id"] == aid for a in accs):
                return cc, self.xy(lon, lat)
        return None

    def sample(self, now):
        core = getattr(self.app, "core", None)
        snap = self.app.traffic.counter.snapshot() if core is not None and core.running() else {}
        dt = now - self.t_sample if self.t_sample else 0.0
        self.t_sample = now
        live, self.totals, direct = mapfx_links(snap, self.totals, dt)
        if direct:
            self.direct = direct
        if self.app.settings.get("map_dest_geo"):          # پرچم کشور مقصد برای مسیر مستقیم
            dest = self.app.traffic.counter.dest_snapshot() if snap else {}
            split, apps = mapfx_direct_split(snap, dest, self.dest_prev, dt, self.dest_cc,
                                             traffic_app_key(sys.executable))
            self.dest_prev = dest if snap else None
            self.direct_apps.update(apps)
            live.pop(("", "direct"), None)
            live.update(split)
            self.lookup()
        else:
            self.dest_prev = None
            if ("", "direct") in live and self.app.settings.get("map_dest_geo") is None and not self.asked:
                self.asked = True
                self.cv.after(100, self.ask)
        refs = {k[1] for k in (*live, *self.links) if k[1].startswith(CHAIN_PREFIX)}
        chains = {ref: self.chain_info(ref) for ref in refs}
        changed = any(ref in self.chains and (self.chains[ref] or {}).get("hops") != (info or {}).get("hops")
                      for ref, info in chains.items())
        self.chains = chains
        for key, rate in live.items():
            link = self.links.get(key)
            if link is None:
                # icon/next_icon/turn/icon_app: [آپلود، دانلود]
                link = self.links[key] = {"phase": 0.0, "icon": [None, None], "next_icon": [now + 0.5, now + 1.6],
                                          "turn": [-1, -1], "icon_app": [None, None], "items": None}
                changed = True
            link.update(rate=rate, seen=now, end=0.0)
        for key, link in list(self.links.items()):
            app, out = key
            if key not in live:
                link["rate"] = [0.0, 0.0]
            gone = not snap or now - link["seen"] > self.KEEP_S or (app and not (snap.get(app) or {}).get("conns"))
            if not out.startswith("direct") and self.state_of(out) == "down" and key not in live:
                gone = True
            if gone and not link["end"]:
                link["end"] = now + self.END_S
            if link["end"] and now >= link["end"]:
                del self.links[key]
                changed = True
        return changed

    # ---------- کشور مقصد لینک مستقیم ----------
    def ask(self):
        """IP مقصدها به سرویس بیرونی می‌رود؛ یک بار با تایید کاربر (بعدا: تیک بالای نقشه)."""
        if self.app.settings.get("map_dest_geo") is not None or not self.win.winfo_exists():
            return
        ok = messagebox.askyesno(
            "Map", fa_text('To show the destination country flag on direct lines, the IP addresses your direct connections go to are sent to {0}. Nothing is saved to disk.\n\nContinue?').format(GEO_HOST),
            icon="warning", parent=self.app)
        self.app.settings["map_dest_geo"] = bool(ok)
        var = getattr(self.app, "_map_dest_var", None)
        if var is not None:
            var.set(bool(ok))
        self.app.save_soon()

    def dest_cc(self, host):
        cache = self.app.__dict__.setdefault("_dest_cc", {})
        hit = cache.get(host)
        if hit and (hit[0] or time.time() - hit[1] < 600):
            return hit[0]
        if len(cache) >= 1500:                            # سقف پرسش در هر نشست
            return ""
        self.want.add(host)
        return None

    def lookup(self):
        if self.busy or not self.want or not self.app.geo_me_path()[0]:
            return
        batch, self.busy = list(self.want)[:5], True

        def job():
            out = []
            for host in batch:
                try:
                    out.append((host, geo_lookup_server(host, timeout=5)["cc"]))
                except (OSError, CoreError, ValueError):
                    out.append((host, ""))
            return out

        def done(ok, res):
            self.busy = False
            cache = self.app.__dict__.setdefault("_dest_cc", {})
            for host, cc in res if ok else [(h, "") for h in batch]:
                cache[host] = (cc, time.time())
                self.want.discard(host)
        self.app.run_bg(job, done)

    # ---------- رسم ----------
    def redraw(self):
        """بعد از هر رسم کامل نقشه (و وقتی مجموعه‌ی قوس‌ها عوض شد)."""
        cv = self.cv
        cv.delete("fx")
        self.hot = None
        for link in self.links.values():
            link["items"] = None
        o = self.origin()
        order = sorted(self.links, key=lambda k: -sum(self.links[k].get("rate", (0, 0))))[:MAPFX_MAX_ARCS]
        same = {}
        for n, key in enumerate(sorted(order)):
            link = self.links[key]
            tag = f"fxa{n}"
            via = []                                       # نقطه‌های میانی (حلقه‌های زنجیره)
            if key[1].startswith(CHAIN_PREFIX):
                c = next((x for x in self.app.chain_list() if chain_ref(x) == key[1]), None)
                if c and self.app.chain_break(c)[0]:       # CH9: مسیر قطع جدا رسم می‌شود (broken_chains)
                    continue
                stops = self.chain_stops(key[1])
                if not stops:
                    continue
                cc, end = stops[-1][1], stops[-1][2]
                via = [s[2] for s in stops[:-1]]
                k = same.get(cc, 0)
                same[cc] = k + 1
                self.hop_marks(key, stops, tag)
            elif key[1].startswith("direct"):
                cc, k = key[1][7:], 1
                # پرچم و خط فقط روی جای واقعی خود کشور؛ کشور خود کاربر یا نامعلوم = فقط نوشته زیر نشانگر You
                if cc not in COUNTRIES or cc == (self.me() or {}).get("cc"):
                    if not cv.find_withtag("fxhome"):
                        cv.create_text(o[0], o[1] + 38, text=fa_text("Direct"), fill=MAPFX_COLORS["direct"],
                                       font=(ui_font_family(), 8), tags=("fx", "fxhome"))
                    continue
                end = self.xy(COUNTRIES[cc][2], COUNTRIES[cc][1])
                self.direct_mark(end, cc)
            else:
                found = self.place(key[1])
                if not found:
                    continue
                cc, end = found
                k = same.get(cc, 0)
                same[cc] = k + 1
            stops_xy = [o] + via + [end]
            legs = [mapfx_curve(a, b, k if i == 0 else i % 2) for i, (a, b) in enumerate(zip(stops_xy, stops_xy[1:]))]
            pts = mapfx_join(legs)
            size = sum(((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5
                       for i in range(len(pts) - 1))
            count = min(10 * len(legs), max(3, int(size / 26)))
            lanes = []                                    # 0 = آپلود (رفت)، 1 = دانلود (برگشت: نقطه‌ها برعکس)
            for path in (mapfx_join([mapfx_offset(x, 4.5) for x in legs]),
                         mapfx_join([mapfx_offset(x, -4.5) for x in legs])[::-1]):
                base = cv.create_line(*[c for p in path for c in p], width=1, tags=("fx", "fxline", tag))
                dashes = [cv.create_line(0, 0, 0, 0, capstyle="round", tags=("fx", "fxline", tag))
                          for _ in range(count)]
                lanes.append({"pts": path, "base": base, "dashes": dashes, "look": None, "icon": None})
            link["items"] = {"lanes": lanes, "legs": len(legs)}
            cv.tag_bind(tag, "<Enter>", lambda e, key=key: self.enter(key, e))
            cv.tag_bind(tag, "<Leave>", lambda e: self.leave())
            self.paint(link, key, time.monotonic())
        self.labels()
        cv.tag_raise("me")
        cv.tag_raise("fxline")                            # خط‌های ترافیک روی همه‌ی اجزای نقشه (نقطه، پرچم، نوشته)
        self.broken_chains(o)
        cv.tag_raise("tip")                               # کادرهای راهنما و کارت‌ها روی خط‌ها بمانند
        self.card()
        self.server_card()

    def broken_chains(self, origin):
        """CH9: زنجیره‌ی خرابِ در استفاده: خط تا آخرین حلقه‌ی سالم، ضربدر روی محل قطع؛ بعد از آن چیزی رسم نمی‌شود."""
        used = {self.app.tunnel_ref(it) for it in self.app.items}
        cv, color = self.cv, MAPFX_COLORS["down"]
        for c in self.app.chain_list():
            n = self.app.chain_break(c)[0]
            if not n or chain_ref(c) not in used:
                continue
            pts, target = [origin], None
            for num, hid in enumerate(c.get("hops") or [], 1):
                a = self.app.tstore.get_account(hid)
                geo = account_geo(a) if a else None
                if geo:
                    pt = self.xy(geo["lon"], geo["lat"])
                    if num < n:
                        pts.append(pt)
                    elif num == n:
                        target = pt
                if num >= n:
                    break
            for p, q in zip(pts, pts[1:]):
                cv.create_line(*p, *q, fill=color, width=2, tags=("fx", "fxbroken"))
            last = pts[-1]
            if target and target != last:
                x, y = (last[0] + target[0]) / 2, (last[1] + target[1]) / 2
            else:                                          # حلقه‌ی حذف‌شده/بی‌مکان: کنار آخرین نقطه
                x, y = last[0] + 34, last[1] - 26
            cv.create_line(*last, x, y, fill=color, width=2, dash=(4, 3), tags=("fx", "fxbroken"))
            for dx in (-7, 7):
                cv.create_line(x - dx, y - 7, x + dx, y + 7, fill=color, width=4, capstyle="round",
                               tags=("fx", "fxbroken"))
            cv.create_text(x, y + 18, text=fa_text("Blocked at hop {0}: {1}").format(n, c.get("name") or "?"),
                           font=(ui_font_family(), 8, "bold"), fill=color, tags=("fx", "fxbroken"))

    def hop_marks(self, key, stops, tag):
        """شماره‌ی هر حلقه کنار کشورش (کشور بدون نقطه‌ی سرور: نقطه و پرچم هم)."""
        cv, color = self.cv, MAPFX_COLORS[self.state_of(key[1])]
        for nums, cc, (x, y) in stops:
            if cc not in self.groups():
                cv.create_oval(x - 6, y - 6, x + 6, y + 6, fill=color, outline="white", tags=("fx", tag))
                flag = self.app.tdash_flag(cc, 22)
                if flag:
                    cv.create_image(x + 8, y, image=flag, anchor="sw", tags=("fx", tag))
            t = cv.create_text(x - 16, y - 12, text=",".join(map(str, nums)), fill="black",
                               font=(ui_font_family(), 8, "bold"), tags=("fx", "fxhop", tag))
            x0, y0, x1, y1 = cv.bbox(t)
            r = cv.create_oval(x0 - 4, y0 - 2, x1 + 4, y1 + 2, fill="#ffffff", outline=color, width=2,
                               tags=("fx", "fxhop", tag))
            cv.tag_raise(t, r)

    def direct_mark(self, end, cc):
        """مقصد لینک مستقیم: پرچم و نام کشور مقصد و زیرش «مستقیم» (کشور نامعلوم = فقط «مستقیم»)."""
        cv, (x, y) = self.cv, end
        if cc in COUNTRIES and cc not in self.groups():        # کشور دارای سرور خودش پرچم دارد
            flag = self.app.tdash_flag(cc, 28)
            if flag:
                cv.create_image(x, y, image=flag, anchor="s", tags=("fx",))
            light = self.background() > "#888888"
            cv.create_text(x, y + 9, text=mapfx_country(cc), font=(ui_font_family(), 9, "bold"),
                           fill="#0d3b66" if light else "#ffffff", tags=("fx",))
            y += 15
        cv.create_text(x, y + 9, text=fa_text("Direct"), fill=MAPFX_COLORS["direct"],
                       font=(ui_font_family(), 8), tags=("fx",))

    def paint(self, link, key, now):
        """رنگ/ضخامت (فقط وقتی عوض شده) و جای تکه‌خط‌ها."""
        state = self.state_of(key[1])
        for i, lane in enumerate(link["items"]["lanes"]):
            color = "#4aa8ff" if i == 1 and state == "ok" else MAPFX_COLORS[state]     # دانلودِ سالم = آبی
            self.paint_lane(link, key, lane, color, link["rate"][1 - i], now)        # rate = [down, up]

    def paint_lane(self, link, key, it, color, rate, now):
        cv, bg = self.cv, self.background()
        if link["end"]:                                   # MP11: چشمک و محو شدن
            left = max(0.0, link["end"] - now) / self.END_S
            color = mapfx_blend(color, bg, 1 - left) if int(left * 8) % 2 else bg
        elif self.hot is not None and self.hot != key:
            color = mapfx_blend(color, bg, 0.75)
        width = mapfx_width(rate, self.cfg("map_width"))
        look = (color, width)
        if look != it["look"]:
            it["look"] = look
            cv.itemconfigure(it["base"], fill=mapfx_blend(color, bg, 0.55), width=1)
            for d in it["dashes"]:
                cv.itemconfigure(d, fill=color, width=width)
        n, phase = len(it["dashes"]), link["phase"]
        for j, d in enumerate(it["dashes"]):
            t0 = ((j + phase) % n) / n
            t1 = min(1.0, t0 + 0.5 / n)
            (ax, ay), (mx, my), (bx, by) = (mapfx_at(it["pts"], t) for t in (t0, (t0 + t1) / 2, t1))
            cv.coords(d, ax, ay, mx, my, bx, by)

    def move_icon(self, key, link, now, dt):
        """MP2: گاهی آیکون برنامه روی خط می‌رود (نمادین): آپلود از مبدا به سرور، دانلود از سرور به مبدا."""
        cv, items = self.cv, link["items"]
        apps = (sorted(self.direct_apps.get(key[1]) or self.direct) if key[1].startswith("direct")
                else [key[0]] if key[0] else [])
        for i, lane in enumerate(items["lanes"]):          # 0 = آپلود، 1 = دانلود (pts برعکس است)
            pos = link["icon"][i]
            if not apps or not self.cfg("map_icons"):
                pos = None
            elif pos is None:
                busy = sum(1 for x in self.links.values() if x["icon"][i] is not None)
                if (now >= link["next_icon"][i] and busy < MAPFX_MAX_ICONS and not link["end"]
                        and link["rate"][1 - i] > 0):     # rate = [down, up]
                    pos = 0.0
                    link["turn"][i] += 1                   # کمان مستقیم مشترک است: برنامه‌ها به نوبت
                    link["icon_app"][i] = apps[link["turn"][i] % len(apps)]
            else:
                pos += dt / (2.2 * items["legs"])
                if pos >= 1.0:
                    pos, link["next_icon"][i] = None, now + 2.5 + (hash((key, i)) % 25) / 10.0
            link["icon"][i] = pos
            if pos is None:
                if lane["icon"] is not None:
                    cv.delete(lane["icon"])
                    lane["icon"] = None
                continue
            x, y = mapfx_at(lane["pts"], pos)
            if lane["icon"] is None:
                app = link["icon_app"][i] or apps[0]
                img, _has = self.app.mini_app_icon(app, traffic_app_name(app), 16)
                lane["icon"] = cv.create_image(x, y, image=img, tags=("fx",))
            else:
                cv.coords(lane["icon"], x, y)

    def labels(self):
        """MP13: پرچم و بهترین تأخیر کنار هر سرور."""
        cv = self.cv
        light = self.background() > "#888888"
        linked = {found[0] for found in (self.place(k[1]) for k in self.links if not k[1].startswith("direct")) if found}
        linked |= {g["cc"] for info in self.chains.values() if info for _n, _i, _m, g in info["hops"] if g}
        self.beat_size = 9
        for cc, (lat, lon, accs) in self.groups().items():
            x, y = self.xy(lon, lat)
            if not (0 <= x <= cv.winfo_width() and 0 <= y <= cv.winfo_height()):
                continue
            ds = [a["delay_ms"] for a in accs if (a.get("delay_ms") or 0) > 0]
            fw = mapfx_flag_width(min(ds)) if ds else 16
            flag = self.app.tdash_flag(cc, fw)
            if flag:
                cv.create_image(x + 10, y, image=flag, anchor="sw", tags=("fx",))
            if cc in linked:                              # نام کشور متصل (با تپش در step)
                name = mapfx_country(cc)
                cv.create_text(x, y - max(24, round(fw * 3 / 4) + 8), text=name, font=(ui_font_family(), 9, "bold"),
                               fill="#0d3b66" if light else "#ffffff", tags=("fx", "fxcc"))
            if ds:
                cv.create_text(x + 12, y + 8, text=f"{min(ds)} ms", anchor="w", font=(ui_font_family(), 8),
                               fill="#1b2b36" if light else "#d5e2ea", tags=("fx",))

    def box(self, x, y, text, tag, anchor="nw"):
        t = self.cv.create_text(x, y, anchor=anchor, text=text, fill="black", font=(ui_font_family(), 9),
                                tags=("fx", tag))
        r = self.cv.create_rectangle(self.cv.bbox(t), fill="#fffbe6", outline="#c9b458", tags=("fx", tag))
        self.cv.tag_raise(t, r)

    def card(self):
        """MP14: سرعت کل و پرمصرف‌ترین برنامه‌ها."""
        self.cv.delete("fxcard")
        if not self.cfg("map_card") or not self.links:
            return
        down = sum(x["rate"][0] for x in self.links.values())
        up = sum(x["rate"][1] for x in self.links.values())
        per = {}
        for (app, _out), link in self.links.items():
            if app:
                per[app] = per.get(app, 0.0) + sum(link["rate"])
        lines = [f"\u2193 {fmt_speed(down)}   \u2191 {fmt_speed(up)}"]
        lines += [f"{traffic_app_name(a)}  {fmt_speed(v)}" for a, v in sorted(per.items(), key=lambda p: -p[1])[:3]]
        self.box(self.cv.winfo_width() - 10, 10, "\n".join(lines), "fxcard", "ne")

    def enter(self, key, e):
        """MP8"""
        link = self.links.get(key)
        if not link:
            return
        self.hot = key
        app, out = key
        if out.startswith("direct"):
            head = fa_text("Direct")
            if out[7:] in COUNTRIES:
                head += " - " + mapfx_country(out[7:])
            lines = [head] + sorted(traffic_app_name(a) for a in self.direct_apps.get(out) or self.direct)[:8]
        elif out.startswith(CHAIN_PREFIX):
            info = self.chains.get(out) or {"name": "?", "delay": 0, "hops": []}
            lines = [traffic_app_name(app), fa_text("Chain: {0}").format(info["name"])]
            lines += [f"{n}. {name}" + (f" - {mapfx_country(g['cc'])}" if g else " - ?")
                      for n, _i, name, g in info["hops"]]
            if info["delay"] > 0:
                lines.append(fa_text("ping {0}").format(info["delay"]) + " ms")
        else:
            acc = self.account(out) or {}
            lines = [traffic_app_name(app), str(acc.get("name") or acc.get("address") or "?")]
            if (acc.get("delay_ms") or 0) > 0:
                lines.append(fa_text("ping {0}").format(acc["delay_ms"]) + " ms")
        lines.append(f"\u2193 {fmt_speed(link['rate'][0])}   \u2191 {fmt_speed(link['rate'][1])}")
        self.cv.delete("fxtip")
        self.box(e.x + 14, e.y + 14, "\n".join(lines), "fxtip")
        self.repaint()

    def leave(self):
        self.hot = None
        self.cv.delete("fxtip")
        self.repaint()

    def repaint(self):
        now = time.monotonic()
        for key, link in self.links.items():
            if link["items"]:
                self.paint(link, key, now)

    def click(self, _e=None):
        """MP9: کلیک روی سرور = برنامه‌های وصل به آن؛ کلیک جای دیگر = بستن."""
        tags = mapfx_tags_under(self.cv, "dot")           # نقطه‌ی زیر خط‌ها هم کلیک‌پذیر است
        self.card_cc = tags[1] if len(tags) > 1 else None
        self.server_card()

    def server_card(self):
        self.cv.delete("fxserver")
        group = self.groups().get(self.card_cc) if self.card_cc else None
        if not group:
            return
        lat, lon, accs = group
        attached = self.app.acc_apps_map()
        here = {x["id"] for x in accs}
        outs = {"acct-" + i for i in here}
        outs |= {ref for ref, info in self.chains.items() if info and any(h[1] in here for h in info["hops"])}
        live = {traffic_app_name(a) for (a, out) in self.links if a and out in outs}
        names = sorted(live | {n for x in accs for n in attached.get(x["id"], [])})
        lines = [fa_text("Programs on this server:")]
        lines += [("\u25cf " if n in live else "\u25cb ") + n for n in names[:12]] or [fa_text("(none)")]
        x, y = self.xy(lon, lat)
        self.box(x + 16, y + 20, "\n".join(lines), "fxserver")

    def beat(self, now):
        """تپش دوضربه‌ای نام کشورهای متصل (مثل قلب)."""
        import math
        t = now % 1.3
        bump = max(math.exp(-((t - 0.12) / 0.07) ** 2), 0.7 * math.exp(-((t - 0.38) / 0.07) ** 2))
        size = 9 + round(4 * bump)
        if size != getattr(self, "beat_size", 9):
            self.beat_size = size
            self.cv.itemconfigure("fxcc", font=(ui_font_family(), size, "bold"))

    # ---------- حلقه ----------
    def step(self, now):
        """یک قاب. -> فاصله‌ی قاب بعد (میلی‌ثانیه)."""
        dt = min(0.5, now - self.t_frame)
        self.t_frame = now
        if self.dragging():                               # MP12: هنگام کشیدن نقشه، قوس‌ها با بقیه جابه‌جا می‌شوند
            return 100
        if now - self.t_sample >= 1.0:
            if self.sample(now):
                self.redraw()
            else:
                self.card()
                if not self.animating():
                    self.repaint()
        if not self.links or not self.animating():
            return 1000
        t0 = time.perf_counter()
        self.beat(now)
        for key, link in self.links.items():
            if link["items"]:
                link["phase"] += dt * 2.0
                self.paint(link, key, now)
                self.move_icon(key, link, now, dt)
        self.spent[0] += time.perf_counter() - t0
        self.spent[1] += 1
        if self.spent[1] >= 600:                          # MP4: سنجش مصرف
            avg = self.spent[0] * 1000 / self.spent[1]
            if avg > 8:
                self.app.log(f"time: map frame {avg:.1f} ms")
            self.spent = [0.0, 0]
        return int(1000 / MAPFX_FPS.get(self.cfg("map_fps"), MAPFX_FPS["normal"]))

    def loop(self):
        if not self.win.winfo_exists():
            return
        delay = 1000
        try:
            if self.win.winfo_ismapped() and self.win.winfo_toplevel().state() != "iconic":
                delay = self.step(time.monotonic())
            else:
                self.t_sample, self.totals, self.dest_prev = 0.0, {}, None
        except tk.TclError:
            pass
        except Exception as e:                            # نقشه نباید به‌خاطر انیمیشن از کار بیفتد
            self.app.log(f"map fx: {type(e).__name__}")
            delay = 5000
        self.win.after(delay, self.loop)


for _en, _fa in (("Destination flags", "پرچم مقصد"),
                 ("To show the destination country flag on direct lines, the IP addresses your direct connections go to are sent to {0}. Nothing is saved to disk.\n\nContinue?",
                  "برای نشان دادن پرچم کشور مقصد روی خط‌های مستقیم، نشانی مقصد اتصال‌های مستقیم شما به {0} فرستاده می‌شود. چیزی روی دیسک ذخیره نمی‌شود.\n\nادامه می‌دهید؟"),
                 ("Direct", "مستقیم"), ("Chain: {0}", "زنجیره: {0}"), ("Programs on this server:", "برنامه‌های این سرور:"), ("(none)", "(هیچ)"),
                 ("Map", "نقشه"), ("Animate connection lines", "خط‌های متحرک اتصال"),
                 ("App icon moving on the line", "آیکون برنامه روی خط"),
                 ("Line width follows speed", "ضخامت خط بر اساس سرعت"), ("Speed card in the corner", "کارت سرعت گوشه‌ی نقشه"),
                 ("Frame rate", "روانی حرکت"), ("Low", "کم"), ("Normal", "معمولی"),
                 ("Light mode (all off)", "حالت سبک (همه خاموش)"),
                 ("Green <500ms | Yellow <1500 | Red: slow | Bigger flag: better ping | White ring: active | Blue: selected",
                  "سبز: زیر ۵۰۰ | زرد: زیر ۱۵۰۰ | قرمز: کند | پرچم بزرگ‌تر: پینگ بهتر | حلقه‌ی سفید: فعال | آبی: انتخاب‌شده")):
    FA_UI.setdefault(_en, _fa)


